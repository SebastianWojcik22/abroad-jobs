"""Ingest: źródła -> raw_jobs -> jobs (+ job_source_links), z zapisem przebiegu w ingest_runs.

Zasady: błąd jednego źródła nie zatrzymuje reszty; zapis idempotentny (ponowny run nie dubluje).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from app.sources import registry
from app.sources.base import NormalizedJob, RawJob, Source

log = logging.getLogger(__name__)

JOB_COLUMNS = [
    "title", "description", "employer_name", "country", "region", "city", "industry", "contract_type",
    "seasonality", "start_date", "end_date", "application_deadline", "published_at", "salary_min",
    "salary_max", "salary_currency", "salary_period", "salary_type", "salary_raw_text", "accommodation",
    "accommodation_cost", "accommodation_currency", "accommodation_cost_period",
    "meals_included", "languages_required", "experience_years_min", "drivers_license", "job_url", "apply_url",
]  # fmt: skip


@dataclass
class SourceResult:
    slug: str
    fetched: int = 0
    new_raw: int = 0
    created: int = 0
    updated: int = 0
    skipped: int = 0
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


def upsert_job(cur: psycopg.Cursor, source_id: str, raw_id: str, raw: RawJob, job: NormalizedJob) -> bool:
    """Zwraca True, gdy oferta nowa. Status przeglądu (review_status) nie jest nadpisywany."""
    data = job.model_dump()
    values = [Jsonb(data[c]) if c == "languages_required" and data[c] is not None else data[c] for c in JOB_COLUMNS]
    cols = ", ".join(JOB_COLUMNS)
    sets = ", ".join(f"{c} = excluded.{c}" for c in JOB_COLUMNS)
    cur.execute(
        f"""insert into public.jobs (dedup_hash, primary_source_id, raw_job_id, {cols}, last_verified_at)
            values (%s, %s, %s, {", ".join(["%s"] * len(JOB_COLUMNS))}, now())
            on conflict (dedup_hash) do update set {sets}, raw_job_id = excluded.raw_job_id,
              last_verified_at = now()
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
    return bool(inserted)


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
                if upsert_job(cur, row["id"], raw_id, raw, job):
                    res.created += 1
                else:
                    res.updated += 1
            cur.execute(
                "update public.sources set last_fetched_at = now(), last_error = null where id = %s",
                (row["id"],),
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


def run_ingest(
    conn: psycopg.Connection,
    slugs: list[str] | None = None,
    trigger: str = "manual",
    build=registry.build,
) -> RunResult:
    rows = load_sources(conn, slugs)
    with conn.cursor() as cur:
        cur.execute(
            "insert into public.ingest_runs (trigger, sources_run, status) values (%s, %s, 'running') returning id",
            (trigger, [r["slug"] for r in rows]),
        )
        result = RunResult(run_id=str(cur.fetchone()[0]))
    conn.commit()

    for row in rows:
        kind = adapter_kind(row)
        if kind not in registry.adapter_kinds():
            log.info("Pomijam %s: brak adaptera '%s' (jeszcze nie zbudowany)", row["slug"], kind)
            continue
        r = ingest_source(conn, row, build(kind, row["slug"], row["config"]))
        log.info("%s: pobrano %d, nowe surowe %d, nowe oferty %d, zaktualizowane %d%s", r.slug, r.fetched,
                 r.new_raw, r.created, r.updated, f", BŁĄD: {r.error}" if r.error else "")  # fmt: skip
        result.sources.append(r)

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
    return result
