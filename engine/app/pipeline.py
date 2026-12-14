"""Ingest: źródła -> raw_jobs -> jobs (+ job_source_links), z zapisem przebiegu w ingest_runs.

Zasady: błąd jednego źródła nie zatrzymuje reszty; zapis idempotentny (ponowny run nie dubluje).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from app.classify import classify_full, place
from app.sources import registry
from app.sources.base import NormalizedJob, RawJob, Source, make_dedup_hash
from app.sources.http import RobotsDisallowed
from app.sources.text import clean_description, scrub_contacts

log = logging.getLogger(__name__)

# Przebieg dłuższy niż limit zadania w GitHub Actions (6 h) na pewno już nie żyje (anulowany/zabity).
STALE_RUN_HOURS = 6

JOB_COLUMNS = [
    "title", "description", "employer_name", "country", "region", "city", "industry", "contract_type",
    "seasonality", "start_date", "end_date", "application_deadline", "published_at", "salary_min",
    "salary_max", "salary_currency", "salary_period", "salary_type", "salary_raw_text", "accommodation",
    "accommodation_cost", "accommodation_currency", "accommodation_cost_period",
    "meals_included", "languages_required", "experience_years_min", "drivers_license", "job_url", "apply_url",
    "experience_level", "category", "requirements", "segment", "subcategory",
]  # fmt: skip


@dataclass
class SourceResult:
    slug: str
    fetched: int = 0
    new_raw: int = 0
    created: int = 0
    updated: int = 0
    skipped: int = 0
    expired: int = 0
    error: str | None = None


@dataclass
class RunResult:
    run_id: str
    sources: list[SourceResult] = field(default_factory=list)

    @property
    def status(self) -> str:
        errs = sum(1 for s in self.sources if s.error)
        if not self.sources or errs == 0:
            return "success"
        return "failed" if errs == len(self.sources) else "partial"


def adapter_kind(row: dict[str, Any]) -> str:
    return (row.get("config") or {}).get("adapter") or row["slug"].split("_")[0]


def load_sources(conn: psycopg.Connection, slugs: list[str] | None) -> list[dict[str, Any]]:
    q = "select id, slug, name, config from public.sources where is_enabled"
    params: list[Any] = []
    if slugs:
        q += " and slug = any(%s)"
        params.append(slugs)
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(q + " order by slug", params)
        return list(cur.fetchall())


def save_raw(cur: psycopg.Cursor, source_id: str, raw: RawJob) -> tuple[str, bool]:
    cur.execute(
        """insert into public.raw_jobs (source_id, external_id, content_hash, payload, fetched_at)
           values (%s, %s, %s, %s, %s)
           on conflict (source_id, content_hash) do nothing returning id""",
        (source_id, raw.external_id, raw.content_hash, Jsonb(raw.payload), raw.fetched_at),
    )
    row = cur.fetchone()
    if row:
        return str(row[0]), True
    cur.execute(
        "select id from public.raw_jobs where source_id = %s and content_hash = %s",
        (source_id, raw.content_hash),
    )
    return str(cur.fetchone()[0]), False


def upsert_job(cur: psycopg.Cursor, source_id: str, raw_id: str, raw: RawJob, job: NormalizedJob) -> tuple[bool, str]:
    """Zwraca True, gdy oferta nowa. Status przeglądu zostaje, chyba że zatwierdzonej ofercie zmieniła się treść
    (tytuł, opis, stawka) – wtedy wraca do przejrzenia (nowy opis i kontrola), poza statusem ustawionym ręcznie."""
    data = job.model_dump()
    data["description"] = clean_description(scrub_contacts(data.get("description")))
    level, cat, reqs = classify_full(job.title, job.description, raw.payload)
    if not data.get("experience_level"):
        data["experience_level"], data["category"] = level, cat
    elif reqs and level == "specialist":  # źródło podało poziom, ale ogłoszenie ma twarde blokery
        data["experience_level"] = "specialist"
    data["requirements"] = data.get("requirements") or reqs
    # specjaliści (IT, biuro…) i fachowcy (spawacz, elektryk…) -> zakładka „Specjalistyczne”
    data["segment"], data["experience_level"], data["category"], data["subcategory"] = place(
        job.title, data["experience_level"], data["category"]
    )
    values = [Jsonb(data[c]) if c == "languages_required" and data[c] is not None else data[c] for c in JOB_COLUMNS]
    cols = ", ".join(JOB_COLUMNS)
    sets = ", ".join(f"{c} = excluded.{c}" for c in JOB_COLUMNS)
    cur.execute(
        f"""insert into public.jobs (dedup_hash, primary_source_id, raw_job_id, {cols}, last_verified_at)
            values (%s, %s, %s, {", ".join(["%s"] * len(JOB_COLUMNS))}, now())
            on conflict (dedup_hash) do update set {sets}, raw_job_id = excluded.raw_job_id,
              last_verified_at = now(),
              content_tr = case when jobs.title is distinct from excluded.title
                or jobs.description is distinct from excluded.description
                or jobs.salary_raw_text is distinct from excluded.salary_raw_text then null else jobs.content_tr end,
              -- zmieniona treść zatwierdzonej oferty: zdejmujemy ją ze strony od razu (nowy opis + kontrola),
              -- zamiast pokazywać do następnej kontroli bez polskiego opisu
              review_status = case when jobs.review_status = 'approved' and not jobs.review_manual
                and (jobs.title is distinct from excluded.title
                  or jobs.description is distinct from excluded.description
                  or jobs.salary_raw_text is distinct from excluded.salary_raw_text)
                then 'pending' else jobs.review_status end
            returning id, (xmax = 0) as inserted""",
        [job.dedup_hash, source_id, raw_id, *values],
    )
    job_id, inserted = cur.fetchone()
    cur.execute(
        """insert into public.job_source_links (job_id, source_id, external_id, source_url)
           values (%s, %s, %s, %s)
           on conflict (job_id, source_id) do update set seen_at = now(), source_url = excluded.source_url""",
        (job_id, source_id, raw.external_id, raw.url),
    )
    return bool(inserted), str(job_id)


ANONYMOUS_EMPLOYER = re.compile(r"^(klient|pracodawca)\b", re.I)


def clean_website(url: str | None) -> str | None:
    """'' -> None; 'firma.no' -> 'https://firma.no'; bez parametrów (gclid, utm...) i fragmentu."""
    if not url or not url.strip() or " " in url.strip():
        return None
    u = url.strip()
    if "://" not in u:
        u = "https://" + u
    u = re.sub(r"[?#].*$", "", u).rstrip("/")
    return u if re.match(r"^https?://[A-Za-z0-9.-]+\.[A-Za-z]{2,}", u) else None


def upsert_employer(cur: psycopg.Cursor, source_id: str, info: dict[str, Any] | None) -> str | None:
    """Katalog pracodawców z ofert: (kraj, nazwa) unikalne. Tylko dane firmowe."""
    if not info or not info.get("name") or ANONYMOUS_EMPLOYER.match(info["name"]):
        return None
    info = {**info, "website_url": clean_website(info.get("website_url"))}
    cur.execute(
        """insert into public.employers (name, country, city, website_url, org_number, industry, source_id)
           values (%(name)s, %(country)s, %(city)s, %(website_url)s, %(org_number)s, %(industry)s, %(source_id)s)
           on conflict (country, lower(name)) do update set
             last_seen_at = now(),
             city = coalesce(public.employers.city, excluded.city),
             website_url = coalesce(public.employers.website_url, excluded.website_url),
             org_number = coalesce(public.employers.org_number, excluded.org_number),
             industry = coalesce(public.employers.industry, excluded.industry)
           returning id""",
        {"city": None, "website_url": None, "org_number": None, "industry": None, **info, "source_id": source_id},
    )
    return str(cur.fetchone()[0])


def expire_inactive(cur: psycopg.Cursor, slug: str, external_ids: set[str]) -> int:
    """Ogłoszenia oznaczone przez źródło jako nieaktywne -> 'expired' (warunki np. NAV)."""
    if not external_ids:
        return 0
    hashes = [make_dedup_hash(slug, x) for x in external_ids]
    cur.execute(
        """update public.jobs set review_status = 'expired', expires_at = coalesce(expires_at, now())
           where dedup_hash = any(%s) and review_status <> 'expired'""",
        (hashes,),
    )
    return cur.rowcount


def expire_missing(cur: psycopg.Cursor, source_id: str, seen_hashes: set[str]) -> int:
    """Źródło z pełną listą ofert: czego już nie ma u źródła, tego nie pokazujemy (oferta obsadzona/zdjęta)."""
    cur.execute(
        """update public.jobs set review_status = 'expired', expires_at = coalesce(expires_at, now())
           where primary_source_id = %s and review_status in ('pending', 'approved')
             and not (dedup_hash = any(%s))""",
        (source_id, list(seen_hashes)),
    )
    return cur.rowcount


def expire_past_deadline(conn: psycopg.Connection) -> int:
    """Termin aplikacji minął -> oferta wygasła."""
    with conn.cursor() as cur:
        cur.execute(
            """update public.jobs set review_status = 'expired', expires_at = coalesce(expires_at, now())
               where review_status in ('pending', 'approved') and application_deadline < current_date"""
        )
        n = cur.rowcount
    conn.commit()
    return n


def ingest_source(conn: psycopg.Connection, row: dict[str, Any], source: Source) -> SourceResult:
    res = SourceResult(slug=row["slug"])
    try:
        raws = source.fetch()
        res.fetched = len(raws)
        with conn.cursor() as cur:
            for raw in raws:
                raw_id, is_new = save_raw(cur, row["id"], raw)
                res.new_raw += is_new
                job = source.normalize(raw)
                if job is None:
                    res.skipped += 1
                    continue
                inserted, job_id = upsert_job(cur, row["id"], raw_id, raw, job)
                res.created += inserted
                res.updated += not inserted
                info = source.employer_info(raw) if hasattr(source, "employer_info") else None
                info = info or {"name": job.employer_name, "country": job.country, "city": job.city}
                if emp_id := upsert_employer(cur, row["id"], info):
                    cur.execute("update public.jobs set employer_id = %s where id = %s", (emp_id, job_id))
            res.expired = expire_inactive(cur, row["slug"], getattr(source, "inactive_external_ids", set()))
            if getattr(source, "full_listing", False) and raws:
                listed = getattr(source, "listed_external_ids", None) or {r.external_id for r in raws if r.external_id}
                seen = {make_dedup_hash(row["slug"], x) for x in listed}
                res.expired += expire_missing(cur, row["id"], seen)
            cur.execute(
                "update public.sources set last_fetched_at = now(), last_error = null where id = %s",
                (row["id"],),
            )
        conn.commit()
    except RobotsDisallowed as e:
        # robots.txt zabrania – szanujemy to i wyłączamy źródło, żeby nie psuło każdego kolejnego przebiegu.
        # Włączenie z panelu dopiero po zmianie robots.txt albo pisemnej zgodzie właściciela danych.
        conn.rollback()
        res.error = f"RobotsDisallowed: {e}"[:1000]
        log.warning("Źródło %s: %s – wyłączam źródło", row["slug"], e)
        with conn.cursor() as cur:
            cur.execute(
                """update public.sources set is_enabled = false, robots_ok = false, robots_checked_at = now(),
                     last_error = %s where id = %s""",
                (f"Wyłączone automatycznie: {e}"[:1000], row["id"]),
            )
        conn.commit()
    except Exception as e:  # jedno źródło nie może zatrzymać reszty
        conn.rollback()
        res.error = f"{type(e).__name__}: {e}"[:1000]
        log.exception("Źródło %s padło", row["slug"])
        with conn.cursor() as cur:
            cur.execute("update public.sources set last_error = %s where id = %s", (res.error, row["id"]))
        conn.commit()
    return res


def close_stale_runs(conn: psycopg.Connection, hours: float = STALE_RUN_HOURS) -> int:
    """Przebiegi wiszące jako 'running' dłużej niż `hours` (proces zabity bez sprzątania) -> 'failed'."""
    with conn.cursor() as cur:
        cur.execute(
            """update public.ingest_runs set status = 'failed', completed_at = now(),
                 errors = coalesce(errors, '{}'::jsonb) || jsonb_build_object('_przebieg', %s::text)
               where status = 'running' and started_at < now() - make_interval(secs => %s)""",
            (f"Przerwany bez zakończenia (ponad {hours:g} h jako 'w toku'), zamknięty automatycznie", hours * 3600),
        )
        n = cur.rowcount
    conn.commit()
    return n


def _mark_run_aborted(conn: psycopg.Connection, run_id: str, exc: BaseException) -> None:
    """Przebieg przerwany wyjątkiem/sygnałem (np. anulowanie w GitHub Actions) – zapisz 'failed' zamiast 'running'."""
    try:
        conn.rollback()
        with conn.cursor() as cur:
            cur.execute(
                """update public.ingest_runs set status = 'failed', completed_at = now(),
                     errors = coalesce(errors, '{}'::jsonb) || jsonb_build_object('_przebieg', %s::text)
                   where id = %s and status = 'running'""",
                (f"Przerwany: {type(exc).__name__} {exc}".strip()[:1000], run_id),
            )
        conn.commit()
    except Exception:  # połączenie mogło już paść – wtedy posprząta close_stale_runs przy następnym przebiegu
        log.exception("Nie udało się oznaczyć przebiegu %s jako przerwanego", run_id)


def run_ingest(
    conn: psycopg.Connection,
    slugs: list[str] | None = None,
    trigger: str = "manual",
    build=registry.build,
) -> RunResult:
    if n := close_stale_runs(conn):
        log.warning("Zamknięto %d wiszących przebiegów (status 'running' bez zakończenia)", n)
    rows = load_sources(conn, slugs)
    with conn.cursor() as cur:
        cur.execute(
            "insert into public.ingest_runs (trigger, sources_run, status) values (%s, %s, 'running') returning id",
            (trigger, [r["slug"] for r in rows]),
        )
        result = RunResult(run_id=str(cur.fetchone()[0]))
    conn.commit()

    try:
        for row in rows:
            kind = adapter_kind(row)
            if kind not in registry.adapter_kinds():
                log.info("Pomijam %s: brak adaptera '%s' (jeszcze nie zbudowany)", row["slug"], kind)
                continue
            r = ingest_source(conn, row, build(kind, row["slug"], row["config"]))
            err = f", BŁĄD: {r.error}" if r.error else ""
            log.info("%s: pobrano %d, nowe surowe %d, nowe oferty %d, zaktualizowane %d, wygaszone %d%s",
                     r.slug, r.fetched, r.new_raw, r.created, r.updated, r.expired, err)  # fmt: skip
            result.sources.append(r)

        log.info("Wygaszono %d ofert po terminie aplikacji", expire_past_deadline(conn))
        errors = {s.slug: s.error for s in result.sources if s.error}
        with conn.cursor() as cur:
            cur.execute(
                """update public.ingest_runs set completed_at = now(), status = %s, total_fetched = %s,
                     new_raw = %s, jobs_created = %s, jobs_updated = %s, errors = %s where id = %s""",
                (
                    result.status,
                    sum(s.fetched for s in result.sources),
                    sum(s.new_raw for s in result.sources),
                    sum(s.created for s in result.sources),
                    sum(s.updated for s in result.sources),
                    Jsonb(errors) if errors else None,
                    result.run_id,
                ),
            )
        conn.commit()
    except BaseException as e:  # KeyboardInterrupt/SystemExit (anulowanie, SIGTERM) też
        _mark_run_aborted(conn, result.run_id, e)
        raise
    return result
