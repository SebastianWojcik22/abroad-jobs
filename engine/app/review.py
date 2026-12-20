"""Codzienna kontrola ofert przed zatwierdzeniem (python -m app review).

- Oferta „do przejrzenia”, która przechodzi wszystkie kontrole (app.verify.check_job) -> zatwierdzona.
- Oferta zatwierdzona, która przestała przechodzić (np. zniknęła stawka) -> wraca do przejrzenia
  (wyjątek: sam brak opisu w języku strony – SOFT_FAILS – blokuje tylko nowe oferty).
- Status ustawiony ręcznie w panelu (review_manual) automat zostawia w spokoju.
Wynik każdej oferty trafia do jobs.check_result, podsumowanie do review_runs (panel: Oferty).
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from app.regions import region_for
from app.verify import SOFT_FAILS, CheckContext, check_job

KR = {"SEK", "NOK", "DKK"}
ITEMS_MAX = 60  # tyle ofert z problemem zapisujemy w historii kontroli


@dataclass
class ReviewResult:
    checked: int = 0
    approved: int = 0  # nowo zatwierdzone
    demoted: int = 0  # cofnięte z zatwierdzonych
    kept_pending: int = 0
    manual_skipped: int = 0
    fails: Counter[str] = field(default_factory=Counter)
    demoted_fails: Counter[str] = field(default_factory=Counter)  # powody cofnięć
    items: list[dict[str, Any]] = field(default_factory=list)

    def stats(self) -> dict[str, Any]:
        return {
            "checked": self.checked,
            "approved": self.approved,
            "demoted": self.demoted,
            "kept_pending": self.kept_pending,
            "manual_skipped": self.manual_skipped,
            "fails": dict(self.fails.most_common()),
            "demoted_fails": dict(self.demoted_fails.most_common()),
        }


def load_context(cur, brand_slug: str = "pl") -> CheckContext:
    cur.execute(
        """select t.country, t.monthly_pln_min, t.monthly_pln_max from public.brand_pay_thresholds t
           join public.brands b on b.id = t.brand_id where b.slug = %s""",
        (brand_slug,),
    )
    ths = cur.fetchall()
    caps = {r["country"]: Decimal(r["monthly_pln_max"]) for r in ths if r["monthly_pln_max"] is not None}
    lows = {r["country"]: Decimal(r["monthly_pln_min"]) for r in ths if r["monthly_pln_min"] is not None}
    cur.execute(
        "select country, category, region, amount, currency, period from public.sector_min_wages where is_active"
    )
    mins: dict[tuple[str, str], tuple[Decimal, str, str]] = {}
    region_mins: dict[tuple[str, str, str], tuple[Decimal, str, str]] = {}
    for r in cur.fetchall():
        val = (Decimal(r["amount"]), r["currency"], r["period"])
        if r["region"]:
            region_mins[(r["country"], r["category"], r["region"])] = val
        else:
            mins[(r["country"], r["category"])] = val
    cur.execute(
        "select country, region, occupation, p25, median, currency, period from public.wage_estimates where is_active"
    )
    ests = {
        (r["country"], r["region"], r["occupation"]): (
            Decimal(r["p25"]),
            Decimal(r["median"]),
            r["currency"],
            r["period"],
        )
        for r in cur.fetchall()
    }
    cur.execute("select country, currency, hours_per_week, is_enabled from public.country_settings")
    rows = cur.fetchall()
    return CheckContext(
        max_monthly_pln=caps,
        min_wages=mins,
        region_min_wages=region_mins,
        wage_estimates=ests,
        kr_currency={r["country"]: r["currency"] for r in rows if r["currency"] in KR},
        hours={r["country"]: Decimal(r["hours_per_week"]) for r in rows},
        currency={r["country"]: r["currency"] for r in rows},
        countries=frozenset(r["country"] for r in rows if r["is_enabled"]),
        min_monthly_pln=lows,
        today=datetime.now(UTC).date(),
        require_content=True,
    )


JOB_COLS = (
    "id, title, description, country, city, region, occupation, occupation_check, category, segment, experience_level,"
    " employer_name,"
    " salary_min, salary_max, salary_currency,"
    " salary_period, salary_type, salary_raw_text, monthly_pln, review_status, review_manual, check_result,"
    " facts, title_tr, content_tr, job_url, apply_url, application_deadline, expires_at, published_at"
)


_COPY_PREFIX = re.compile(r"^(kopier|kopia|kopie|kopiera|copy(\s+of)?|kopie\s+von)\s*[-–:]\s*", re.I)


def duplicate_ids(jobs: list[dict[str, Any]], ok_ids: set[str] | None = None) -> set[str]:
    """Kopie tej samej oferty (tytuł, firma, kraj, miasto): na stronie zostaje jedna.

    Zostaje ta, która przechodzi pozostałe kontrole (ok_ids), potem zatwierdzona, potem najnowsza;
    reszta dostaje kod „duplicate”. Inaczej kopia bez stawki blokowałaby dobrą ofertę.
    """
    ok_ids = ok_ids or set()
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for j in jobs:
        # audyt 14.12.2026: ta sama oferta pod kilkoma linkami różni się drobiazgami w treści albo stawce
        # (HANOS „Orderpicker” ×3, FEBO, Migros) – klient widzi wtedy kopie; liczy się stanowisko, firma i miejsce
        key = (
            _COPY_PREFIX.sub("", " ".join((j.get("title") or "").lower().split())),
            (j.get("employer_name") or "").strip().lower(),
            j.get("country"),
            (j.get("city") or "").strip().lower(),
        )
        groups.setdefault(key, []).append(j)
    out: set[str] = set()
    for g in groups.values():
        if len(g) < 2:
            continue
        g.sort(
            key=lambda j: (
                str(j["id"]) not in ok_ids,
                j["review_status"] != "approved",
                -(j.get("published_at") or _EPOCH).timestamp(),
            )
        )
        out |= {str(j["id"]) for j in g[1:]}
    return out


_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def decide(status: str, manual: bool, fails: list[str]) -> str:
    """Nowy status oferty po kontroli."""
    if manual:
        return status
    if status == "pending" and not fails:
        return "approved"
    if status == "approved" and fails and not set(fails) <= SOFT_FAILS:
        return "pending"
    return status


def review_jobs(conn, apply: bool = True, brand_slug: str = "pl") -> ReviewResult:
    import psycopg
    from psycopg.types.json import Jsonb

    res = ReviewResult()
    now = datetime.now(UTC)
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        ctx = load_context(cur, brand_slug)
        cur.execute(f"select {JOB_COLS} from public.jobs where review_status in ('pending', 'approved')")
        jobs = cur.fetchall()
        regions: list[tuple[str, Any]] = []  # kanton z miasta (minimum kantonalne)
        base: dict[str, list[str]] = {}
        for j in jobs:
            reg = region_for(j)
            if reg and reg != j.get("region"):
                j["region"] = reg
                regions.append((reg, j["id"]))
            fails = check_job(j, ctx)
            # nocny przegląd nie znalazł kwoty na stronie ogłoszenia: blokada do czasu ponownego przeglądu
            prev = (j.get("check_result") or {}).get("fails") or []
            if "spot_salary_missing" in prev and j["review_status"] == "pending":
                fails.append("spot_salary_missing")
            base[str(j["id"])] = fails
        ok_ids = {k for k, f in base.items() if not f}
        dups = duplicate_ids(jobs, ok_ids)
        updates: list[tuple[Any, ...]] = []
        for j in jobs:
            res.checked += 1
            fails = base[str(j["id"])]
            if str(j["id"]) in dups:
                fails.append("duplicate")
            res.fails.update(fails)
            new = decide(j["review_status"], j["review_manual"], fails)
            if j["review_manual"]:
                res.manual_skipped += 1
            if new == "approved" and j["review_status"] == "pending":
                res.approved += 1
            elif new == "pending" and j["review_status"] == "approved":
                res.demoted += 1
                res.demoted_fails.update(fails)
                res.items.append({"id": str(j["id"]), "title": (j["title"] or "")[:120], "result": fails})
            elif new == "pending":
                res.kept_pending += 1
            check = {"ok": not fails, "fails": fails, "at": now.isoformat(timespec="seconds")}
            updates.append((new, new != j["review_status"], Jsonb(check), j["id"]))
        # najpierw ciekawsze powody (sprzeczności, podejrzane kwoty), sam brak stawki na końcu
        res.items.sort(key=lambda it: set(it["result"]) - SOFT_FAILS == {"no_salary"})
        del res.items[ITEMS_MAX:]
        if apply:
            if regions:
                cur.executemany("update public.jobs set region = %s where id = %s", regions)
            cur.executemany(
                "update public.jobs set review_status = %s,"
                " reviewed_at = case when %s then now() else reviewed_at end, check_result = %s where id = %s",
                updates,
            )
            cur.execute(
                "insert into public.review_runs (kind, started_at, finished_at, stats, items)"
                " values ('auto', %s, now(), %s, %s)",
                (now, Jsonb(res.stats()), Jsonb(res.items)),
            )
    if apply:
        conn.commit()
    else:
        conn.rollback()
    return res
