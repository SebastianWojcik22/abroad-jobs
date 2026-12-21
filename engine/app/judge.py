"""Test modeli: ta sama ocena doświadczenia ofert przez różne modele AI (Haiku w chmurze, model lokalny, inne API).

Po co: porównać na tych samych ofertach, który model ocenia najlepiej i najtaniej (wątek 21.12.2026: model
lokalny na Radeonie właściciela vs Haiku vs tańsze API konkurencji). Instrukcja i schemat odpowiedzi są te same
co w `exp_audit` – różni się tylko model. Werdykt zapisujemy w `model_verdicts` (job_id, model), nic poza tym:
oferty, etykiety i strona zostają bez zmian.

Dostawcy:
- `anthropic` – Claude (domyślnie Haiku 5.5), klucz ANTHROPIC_API_KEY, paczki po 8 ofert.
- `openai` – każde API zgodne z OpenAI Chat Completions: Ollama lokalnie (http://localhost:11434/v1, bez klucza),
  DeepSeek, Mistral, Groq itd. (JUDGE_BASE_URL, JUDGE_MODEL, opcjonalnie JUDGE_API_KEY). Paczki po 1 ofercie –
  mały model lokalny myli się rzadziej, gdy czyta jedno ogłoszenie naraz.
"""

from __future__ import annotations

import json
import logging
from collections import Counter
from typing import Any

import httpx

from app.exp_audit import DESC_MAX, SCHEMA, SYSTEM, quote_ok

log = logging.getLogger(__name__)


def select_jobs(conn, level: str, limit: int, model: str, redo: bool = False) -> list[dict[str, Any]]:
    """Oferty widoczne na stronie (approved) z danym poziomem doświadczenia, w stałej kolejności (ten sam zestaw
    dla każdego modelu). Bez `redo` pomija oferty, które ten model już ocenił (przerwany przebieg rusza dalej)."""
    import psycopg

    skip = (
        ""
        if redo
        else (" and not exists (select 1 from public.model_verdicts v where v.job_id = j.id and v.model = %s)")
    )
    params: tuple[Any, ...] = (level, model, limit) if not redo else (level, limit)
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(
            "select j.id, j.title, j.description from public.jobs j"
            " where j.review_status = 'approved' and j.experience_level = %s" + skip + " order by j.id limit %s",
            params,
        )
        return cur.fetchall()


def payload_for(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"id": str(j["id"]), "title": j["title"], "text": (j["description"] or "")[:DESC_MAX]} for j in jobs]


def parse_items(text: str) -> list[dict[str, Any]]:
    """Odpowiedź modelu -> lista werdyktów. Tolerancyjnie: modele lokalne bywają gadatliwe (blok ```json,
    rozumowanie <think> przed JSON-em)."""
    t = (text or "").strip()
    if "</think>" in t:
        t = t.split("</think>", 1)[1].strip()
    if t.startswith("```"):
        t = t.strip("`")
        t = t[4:] if t.lower().startswith("json") else t
    start, end = t.find("{"), t.rfind("}")
    if start < 0 or end <= start:
        return []
    try:
        data = json.loads(t[start : end + 1])
    except json.JSONDecodeError:
        return []
    items = data.get("items") if isinstance(data, dict) else None
    ok = []
    for it in items or []:
        if not isinstance(it, dict) or not it.get("id"):
            continue
        if it.get("experience") not in ("required", "preferred", "none"):
            continue
        if it.get("qualification") not in ("required", "preferred", "none"):
            continue
        ok.append(it)
    return ok


class OpenAICompatJudge:
    """Każde API zgodne z OpenAI Chat Completions (Ollama, DeepSeek, Mistral, Groq…)."""

    batch = 1

    def __init__(self, base_url: str, model: str, api_key: str | None = None, timeout_s: float = 600):
        self.model = model
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.http = httpx.Client(base_url=base_url.rstrip("/"), headers=headers, timeout=timeout_s)

    def judge(self, payload: list[dict[str, Any]], usage: dict[str, int]) -> list[dict[str, Any]]:
        body = {
            "model": self.model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": SYSTEM + '\nOdpowiedz wyłącznie JSON-em: {"items": [...]}.'},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            "response_format": {"type": "json_schema", "json_schema": {"name": "verdicts", "schema": SCHEMA}},
        }
        r = self.http.post("/chat/completions", json=body)
        r.raise_for_status()
        data = r.json()
        u = data.get("usage") or {}
        usage["input_tokens"] = usage.get("input_tokens", 0) + int(u.get("prompt_tokens") or 0)
        usage["output_tokens"] = usage.get("output_tokens", 0) + int(u.get("completion_tokens") or 0)
        text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        return parse_items(text)


class AnthropicJudge:
    batch = 8

    def __init__(self, client):
        from app.llm import MODEL

        self.client, self.model = client, MODEL

    def judge(self, payload: list[dict[str, Any]], usage: dict[str, int]) -> list[dict[str, Any]]:
        from app.llm import call_items

        return call_items(self.client, SYSTEM, payload, SCHEMA, max_tokens=2500, what="Test modeli", usage=usage)


def save(conn, model: str, verdicts: list[tuple[dict[str, Any], dict[str, Any]]]) -> None:
    rows = [
        (str(j["id"]), model, it["experience"], it["qualification"], bool(it.get("simple_job")),
         (it.get("quote") or "")[:300], quote_ok(it.get("quote", ""), j["description"] or ""))
        for j, it in verdicts
    ]  # fmt: skip
    with conn.cursor() as cur:
        cur.executemany(
            """insert into public.model_verdicts (job_id, model, experience, qualification, simple_job, quote, quote_ok)
               values (%s, %s, %s, %s, %s, %s, %s)
               on conflict (job_id, model) do update set experience = excluded.experience,
                 qualification = excluded.qualification, simple_job = excluded.simple_job,
                 quote = excluded.quote, quote_ok = excluded.quote_ok, created_at = now()""",
            rows,
        )
    conn.commit()


def run(conn, judge, level: str = "none", limit: int = 1000, max_input_tokens: int = 0, redo: bool = False,
        dry_run: bool = False) -> dict[str, Any]:  # fmt: skip
    """Ocena ofert jednym modelem. `max_input_tokens` > 0 – twardy limit kosztu (dla płatnych API)."""
    jobs = select_jobs(conn, level, limit, judge.model, redo=redo)
    if dry_run:
        return {"dry_run": True, "model": judge.model, "to_judge": len(jobs)}
    stats: Counter[str] = Counter()
    usage: dict[str, int] = {}
    for i in range(0, len(jobs), judge.batch):
        if max_input_tokens and usage.get("input_tokens", 0) >= max_input_tokens:
            log.warning("Limit tokenów wejścia osiągnięty – przerywam po %d ofertach", i)
            break
        chunk = jobs[i : i + judge.batch]
        try:
            items = judge.judge(payload_for(chunk), usage)
        except httpx.HTTPError as e:
            log.warning("Błąd modelu %s: %s", judge.model, e)
            stats["errors"] += 1
            continue
        by_id = {str(j["id"]): j for j in chunk}
        pairs = [(by_id[str(it["id"])], it) for it in items if str(it.get("id")) in by_id]
        stats["judged"] += len(pairs)
        stats["unparsed"] += len(chunk) - len(pairs)
        if pairs:
            save(conn, judge.model, pairs)
        if (i // judge.batch) % 25 == 0:
            log.info("%s: %d/%d ofert", judge.model, i + len(chunk), len(jobs))
    return {"model": judge.model, "to_judge": len(jobs), "stats": dict(stats), "usage": usage}


def needs_experience(v: dict[str, Any]) -> bool:
    """Werdykt „trzeba mieć doświadczenie albo kwalifikacje” liczy się tylko z prawdziwym cytatem."""
    return (v["experience"] == "required" or v["qualification"] == "required") and bool(v["quote_ok"])


def compare_rows(rows: list[dict[str, Any]], model_a: str, model_b: str) -> dict[str, Any]:
    """rows: (job_id, title, model, experience, qualification, quote, quote_ok) dla obu modeli."""
    by_job: dict[str, dict[str, Any]] = {}
    for r in rows:
        by_job.setdefault(str(r["job_id"]), {"title": r["title"]})[r["model"]] = r
    stats: Counter[str] = Counter()
    diffs: list[dict[str, Any]] = []
    for jid, d in by_job.items():
        a, b = d.get(model_a), d.get(model_b)
        if not a or not b:
            continue
        stats["both"] += 1
        na, nb = needs_experience(a), needs_experience(b)
        stats["a_flags"] += na
        stats["b_flags"] += nb
        if na == nb:
            stats["agree"] += 1
            continue
        stats["only_a" if na else "only_b"] += 1
        diffs.append({"id": jid, "title": (d["title"] or "")[:80], "flag_by": model_a if na else model_b,
                      "quote": ((a if na else b)["quote"] or "")[:160]})  # fmt: skip
    return {"a": model_a, "b": model_b, "stats": dict(stats), "differences": diffs}


def compare(conn, model_a: str, model_b: str) -> dict[str, Any]:
    import psycopg

    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(
            "select v.job_id, j.title, v.model, v.experience, v.qualification, v.quote, v.quote_ok"
            " from public.model_verdicts v join public.jobs j on j.id = v.job_id where v.model in (%s, %s)",
            (model_a, model_b),
        )
        return compare_rows(cur.fetchall(), model_a, model_b)
