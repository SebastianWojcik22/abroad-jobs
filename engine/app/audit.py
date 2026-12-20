"""Audyt klasyfikacji: przelicza poziom, kategorię i twarde wymagania dla aktywnych ofert i pokazuje różnice
względem bazy. Nic nie zapisuje (zapis robi `python -m app score`)."""

from __future__ import annotations

from collections import Counter
from typing import Any

from app.classify import place, styrk_code
from app.scoring import reclassify

LEVEL_PL = {"none": "bez doświadczenia", "some": "z doświadczeniem", "specialist": "fachowiec"}


def audit_jobs(conn, limit_examples: int = 40) -> dict[str, Any]:
    import psycopg

    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(
            "select j.id, j.title, j.description, j.review_status, j.experience_level, j.category, j.country,"
            " j.salary_min, s.slug, j.title_tr, j.content_tr, j.occupation, j.segment, j.subcategory,"
            " r.payload -> 'categoryList' as styrk, r.payload ->> 'metiercodedimeco' as dimeco"
            " from public.jobs j join public.sources s on s.id = j.primary_source_id"
            " left join public.raw_jobs r on r.id = j.raw_job_id"
            " where j.review_status in ('pending', 'approved')"
        )
        rows = cur.fetchall()

    stats: Counter[str] = Counter()
    labels: Counter[str] = Counter()
    by_source: dict[str, Counter[str]] = {}
    examples: list[dict[str, Any]] = []
    approved_blocked: list[dict[str, Any]] = []
    moved: list[str] = []  # każda zatwierdzona oferta, która zmienia sekcję lub branżę – pełna lista do przeglądu
    for j in rows:
        level, cat, reqs = reclassify(j)
        tr = j.get("title_tr") or {}
        title_pl = tr.get("pl") if tr.get("src") == j["title"] else None
        seg, level, cat, _sub = place(
            j["title"], level, cat, j.get("occupation"), title_pl, styrk_code({"categoryList": j.get("styrk") or []})
        )
        if j["review_status"] == "approved" and (seg != j.get("segment") or cat != j["category"]):
            stats[f"approved:segment {j.get('segment')}->{seg}"] += seg != j.get("segment")
            moved.append(
                f"{j.get('segment')}/{j['experience_level']}/{j['category']} -> {seg}/{level}/{cat} | "
                f"{(title_pl or j['title'] or '')[:70]}"
            )
        st = j["review_status"]
        stats[f"{st}:total"] += 1
        src = by_source.setdefault(j["slug"], Counter())
        src["total"] += 1
        for lb in reqs:
            labels[lb.split(" ")[0] if lb[0].isdigit() else lb] += 1
        lv_changed = level != j["experience_level"]
        cat_changed = cat != j["category"]
        if lv_changed:
            stats[f"{st}:level {j['experience_level']}->{level}"] += 1
            src["level_changed"] += 1
        if cat_changed:
            stats[f"{st}:category_changed"] += 1
            src["category_changed"] += 1
        if reqs:
            src["with_requirements"] += 1
        row = {
            "id": str(j["id"])[:8], "src": j["slug"], "st": st, "title": (j["title"] or "")[:80],
            "level": f"{j['experience_level']}->{level}" if lv_changed else level,
            "cat": f"{j['category']}->{cat}" if cat_changed else cat, "req": reqs,
        }  # fmt: skip
        if st == "approved" and j["experience_level"] in ("none", "some") and level == "specialist":
            approved_blocked.append(row)
        if (lv_changed or cat_changed) and len(examples) < limit_examples and st == "approved":
            examples.append(row)
    return {
        "stats": dict(sorted(stats.items())),
        "labels": dict(labels.most_common()),
        "by_source": {k: dict(v) for k, v in sorted(by_source.items())},
        "approved_was_simple_now_specialist": approved_blocked,
        "examples": examples,
        "approved_moved": sorted(moved),
    }


def suspect_none(conn, sample: int = 15) -> dict[str, Any]:
    """Codzienny, darmowy (bez AI) test sensu: oferty z etykietą „Bez doświadczenia”, które mają niezależny sygnał
    specjalisty. Po `score` powinno ich być 0. Każda pozycja to luka w regułach klasyfikacji (audyt 20.12.2026 (2):
    kierownik z kodem STYRK 1330 i nauczyciele miały „Bez doświadczenia”, a kontrola tego nie sprawdzała, bo
    porównywała tylko stawkę, kraj i opis, a nie sensowność samej etykiety)."""
    import random

    import psycopg

    from app.classify import (
        GENERIC_PL,
        SIMPLE_PL,
        classify_segment,
        required_degree,
        required_experience,
        required_years,
        styrk_code,
    )
    from app.scoring import verified_requirements

    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(
            "select j.id, j.title, j.review_status, j.country, j.content_tr, j.title_tr,"
            " r.payload -> 'categoryList' as styrk"
            " from public.jobs j left join public.raw_jobs r on r.id = j.raw_job_id"
            " where j.review_status in ('pending', 'approved') and j.experience_level = 'none'"
        )
        rows = cur.fetchall()
    by_signal: Counter[str] = Counter()
    found: list[dict[str, Any]] = []
    for j in rows:
        verified = verified_requirements(j)
        tr = j.get("title_tr") or {}
        title_pl = tr.get("pl") if tr.get("src") == j["title"] else None
        code = styrk_code({"categoryList": j.get("styrk") or []})
        signals = []
        # polski tytuł prostej pracy („Sprzątacz w administracji”, „Pracownik produkcji”) wygrywa z kodem i słowami
        # w tytule – tak samo jak w `place` i `reclassify`, więc nie jest to luka reguł
        plain = bool(title_pl and (SIMPLE_PL.search(title_pl.strip()) or GENERIC_PL.search(title_pl.strip())))
        if not plain and code and code[0] in "0123":
            signals.append("kod_zawodu_0-3")
        if not plain and (
            classify_segment(j["title"])[0] == "pro" or (title_pl and classify_segment(title_pl)[0] == "pro")
        ):
            signals.append("tytul_specjalisty")
        if required_degree(verified):
            signals.append("studia_w_wymaganiach")
        if required_years(verified) >= 2:
            signals.append("lata_doswiadczenia")
        if required_experience(verified):
            signals.append("wymagane_doswiadczenie")
        for s in signals:
            by_signal[s] += 1
        if signals:
            found.append({"id": str(j["id"])[:8], "st": j["review_status"], "title": (title_pl or j["title"])[:70],
                          "signals": signals})  # fmt: skip
    approved = [f for f in found if f["st"] == "approved"]
    return {
        "none_total": len(rows),
        "suspects": len(found),
        "suspects_approved": len(approved),
        "by_signal": dict(by_signal),
        "sample": random.sample(found, min(sample, len(found))),
        "approved_all": approved[:40],
    }
