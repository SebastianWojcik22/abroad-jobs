"""Weryfikacja doświadczenia AI-sędzią (DECISIONS D23, od 22.12.2026).

Każda prosta oferta (experience_level none/some), ze strony i z kolejki, jest oceniana RAZ przez Haiku na
oryginalnym ogłoszeniu – ta sama instrukcja co w teście modeli 21.12 (`judge.SYSTEM`, 400 ofert, 1 pomyłka).
Werdykt + dosłowny cytat (kod sprawdza, że stoi w ogłoszeniu) idzie do `model_verdicts` (model claude-haiku-5-5).

Etykieta = większość z 3 głosów (`scoring.vote_level`): regex na oryginale, sprawdzony polski opis, AI.
Głosowanie zmienia etykiety dopiero po „Tak” właściciela (`ai_budget.apply_votes`); do tego czasu ten krok
pisze tylko raport: które oferty zmieniłyby etykietę, z cytatem. Definicja „bez doświadczenia” (D18) bez zmian.
"""

from __future__ import annotations

import logging
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import Any

log = logging.getLogger(__name__)

BATCH = 8
# wszystkie proste oferty (strona i kolejka, decyzja właściciela 22.12: „całą analizą wszystko, co czeka”);
# pomijamy tylko te, których AI nie oceni: opis za krótki albo termin minął. Dawny filtr „stawka albo grupa
# zawodu” odcinał 829 ofert ze strony – stawka bywa w innych polach (salary_raw_text, monthly_pln).
CANDIDATES = (
    "select j.id, j.title, j.description, 'd23'::text as stratum from public.jobs j"
    " where j.review_status in ('approved', 'pending') and j.experience_level in ('none', 'some')"
    " and length(coalesce(j.description, '')) > 200"
    " and (j.application_deadline is null or j.application_deadline >= current_date)"
    " and not exists (select 1 from public.model_verdicts v where v.job_id = j.id and v.model = %s)"
    " order by (j.review_status = 'approved') desc, (j.experience_level = 'none') desc, j.published_at desc nulls last"
)


def candidates(conn, model: str) -> list[dict[str, Any]]:
    import psycopg

    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(CANDIDATES, (model,))
        rows = cur.fetchall()
    conn.commit()
    return rows


def judge_jobs(conn, client, limit: int) -> dict[str, Any]:
    """Ocena AI nowych prostych ofert (do `limit`); zapis werdyktów, bez zmian etykiet."""
    import anthropic

    from app.judge import AnthropicJudge, payload_for, save
    from app.llm import MODEL, workers

    todo = candidates(conn, MODEL)
    out: dict[str, Any] = {"waiting": len(todo)}
    todo = todo[:limit]
    if client is None or not todo:
        return {**out, "judged": 0}
    judge = AnthropicJudge(client)
    chunks = [todo[i : i + BATCH] for i in range(0, len(todo), BATCH)]

    def one(chunk):
        try:
            return chunk, judge.judge(payload_for(chunk), {}), False
        except (anthropic.APIStatusError, anthropic.APIConnectionError) as e:
            log.error("AI-sędzia: błąd API: %s", e)
            return chunk, [], True

    stats: Counter[str] = Counter()
    with ThreadPoolExecutor(max_workers=workers(client, len(chunks), 4)) as ex:
        for chunk, items, err in ex.map(one, chunks):
            by_id = {str(j["id"]): j for j in chunk}
            pairs = [(by_id[str(it["id"])], it) for it in items if str(it.get("id")) in by_id]
            stats["judged"] += len(pairs)
            stats["no_answer"] += len(chunk) - len(pairs)
            stats["api_errors"] += err
            if pairs:
                save(conn, MODEL, pairs)
    return {**out, **stats}


def vote_report(conn, examples: int = 40) -> dict[str, Any]:
    """Co zmieniłoby głosowanie 2 z 3 (bez zapisu): liczby i przykłady z cytatem AI."""
    import psycopg

    from app.scoring import reclassify

    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(
            "select j.*, r.payload -> 'categoryList' as styrk, r.payload ->> 'metiercodedimeco' as dimeco,"
            " v.experience as ai_experience, v.qualification as ai_qualification, v.quote_ok as ai_quote_ok,"
            " v.quote as ai_quote"
            " from public.jobs j left join public.raw_jobs r on r.id = j.raw_job_id"
            " join public.model_verdicts v on v.job_id = j.id and v.model = %s"
            " where j.review_status in ('pending', 'approved') and j.experience_level in ('none', 'some')",
            (_model(),),
        )
        rows = cur.fetchall()
    conn.commit()
    stats: Counter[str] = Counter()
    items: list[dict[str, Any]] = []
    for j in rows:
        now, _, _ = reclassify(j)
        new, _, _ = reclassify(j, apply_votes=True)
        st = j["review_status"]
        stats[f"{st}:judged"] += 1
        if j.get("_vote_disputed"):
            stats[f"{st}:no_majority"] += 1
        if new != now:
            stats[f"{st}:{now}->{new}"] += 1
            if len(items) < examples:
                tr = j.get("title_tr") or {}
                items.append({
                    "id": str(j["id"]), "status": st, "change": f"{now}->{new}",
                    "title": (tr.get("pl") or j["title"] or "")[:90], "votes": j.get("_votes"),
                    "ai_quote": (j.get("ai_quote") or "")[:160],
                })  # fmt: skip
    return {"stats": dict(sorted(stats.items())), "changes": items}


def _model() -> str:
    from app.llm import MODEL

    return MODEL
