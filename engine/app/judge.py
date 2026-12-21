"""Test modeli: ta sama ocena ofert przez różne modele AI (Haiku w chmurze, model lokalny, inne API).

Po co: na stałym zestawie testowym zmierzyć, który sposób kontroli myli się najrzadziej i najtaniej: nasze
reguły (experience_level, country, stawka), Haiku, model lokalny na Radeonie właściciela, tańsze API
(wątek 21.12.2026). Instrukcja jak w `exp_audit` + kraj pracy i czy ogłoszenie podaje kwotę. Werdykt zapisujemy
w `model_verdicts` (job_id, model) – oferty, etykiety i strona zostają bez zmian.

Rozstrzygnięcie (prawda): gdzie reguły i modele się różnią, ogłoszenie czyta człowiek albo najmocniejszy model
z cytatem; dodatkowo losowa próbka ofert, w których wszyscy się zgadzają (wspólne błędy).

Dostawcy:
- `anthropic` – Claude Haiku 5.5, klucz ANTHROPIC_API_KEY, paczki po 8 ofert.
- `openai` – każde API zgodne z OpenAI Chat Completions: Ollama lokalnie (http://localhost:11434/v1, bez klucza),
  Mistral, DeepSeek, Groq itd. (JUDGE_BASE_URL, JUDGE_MODEL, opcjonalnie JUDGE_API_KEY). Po 1 ofercie naraz.
"""

from __future__ import annotations

import copy
import json
import logging
from collections import Counter
from typing import Any

import httpx

from app.exp_audit import DESC_MAX, quote_ok
from app.exp_audit import SCHEMA as EXP_SCHEMA
from app.exp_audit import SYSTEM as EXP_SYSTEM

log = logging.getLogger(__name__)

SYSTEM = EXP_SYSTEM + (
    "\n- work_country: kod ISO-2 kraju, w którym wykonuje się pracę (np. CH, NO, DE), według ogłoszenia – "
    "nie kraj agencji ani portalu; pusty tekst, gdy nie da się ustalić.\n"
    "- pay_stated: true, gdy ogłoszenie podaje kwotę wynagrodzenia (stawkę godzinową, miesięczną lub roczną); "
    "false, gdy kwoty nie ma (same „atrakcyjne wynagrodzenie”, układ zbiorowy bez kwoty; dodatki to nie stawka)."
)
SCHEMA = copy.deepcopy(EXP_SCHEMA)
_ITEM = SCHEMA["properties"]["items"]["items"]
_ITEM["properties"]["work_country"] = {"type": "string"}
_ITEM["properties"]["pay_stated"] = {"type": "boolean"}
_ITEM["required"] = [*_ITEM["required"], "work_country", "pay_stated"]

# Zestaw testowy, stały dla każdego modelu: (grupa, warunek SQL, liczba ofert). Kolejność md5(id || SEED) jest
# losowa, ale powtarzalna, więc każdy model ocenia dokładnie te same oferty.
SEED = "gbj-test-2026-12-21"
TEST_SET: list[tuple[str, str, int]] = [
    ("strona_bez_dosw", "j.review_status = 'approved' and j.experience_level = 'none'", 150),
    ("strona_z_dosw", "j.review_status = 'approved' and j.experience_level = 'some'", 100),
    ("czeka_bez_dosw", "j.review_status = 'pending' and j.experience_level = 'none'", 50),
    ("czeka_z_dosw", "j.review_status = 'pending' and j.experience_level = 'some'", 50),
    ("czeka_specjalista", "j.review_status = 'pending' and j.experience_level = 'specialist'", 50),
]
LEVELS = ("required", "preferred", "none")


def select_jobs(conn, model: str, redo: bool = False, limit: int = 0) -> list[dict[str, Any]]:
    """Zestaw testowy (opis > 200 znaków). Bez `redo` pomija oferty, które ten model już ocenił (przerwany
    przebieg rusza dalej). `limit` > 0 – tylko pierwsze oferty (próba)."""
    import psycopg

    out: list[dict[str, Any]] = []
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        for name, cond, n in TEST_SET:
            cur.execute(
                "select j.id, j.title, j.description, %s::text as stratum from public.jobs j"
                f" where {cond} and length(coalesce(j.description, '')) > 200"
                " order by md5(j.id::text || %s) limit %s",
                (name, SEED, n),
            )
            out += cur.fetchall()
        if not redo:
            cur.execute("select job_id from public.model_verdicts where model = %s", (model,))
            done = {str(r["job_id"]) for r in cur.fetchall()}
            out = [j for j in out if str(j["id"]) not in done]
    return out[:limit] if limit else out


def payload_for(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"id": str(j["id"]), "title": j["title"], "text": (j["description"] or "")[:DESC_MAX]} for j in jobs]


def parse_items(text: str) -> list[dict[str, Any]]:
    """Odpowiedź modelu -> lista werdyktów. Tolerancyjnie: modele lokalne bywają gadatliwe (blok ```json,
    rozumowanie <think> przed JSON-em)."""
    t = (text or "").strip()
    if "</think>" in t:
        t = t.split("</think>", 1)[1].strip()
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
        if it.get("experience") not in LEVELS or it.get("qualification") not in LEVELS:
            continue
        wc = str(it.get("work_country") or "").strip().upper()
        it["work_country"] = wc if len(wc) == 2 and wc.isalpha() else ""
        it["pay_stated"] = bool(it.get("pay_stated"))
        ok.append(it)
    return ok


def no_think(body: dict[str, Any]) -> dict[str, Any]:
    """Bez ukrytego rozumowania (szybciej): Ollama rozumie `think`/`reasoning_effort`, Qwen dopisek „/no_think”.

    Prompt i schemat zostają te same – zmienia się tylko to, czy model „myśli” przed odpowiedzią.
    """
    body["think"] = False
    body["reasoning_effort"] = "none"
    body["messages"][-1] = {**body["messages"][-1], "content": body["messages"][-1]["content"] + "\n/no_think"}
    return body


class OpenAICompatJudge:
    """Każde API zgodne z OpenAI Chat Completions (Ollama, Mistral, DeepSeek, Groq…)."""

    batch = 1

    def __init__(
        self, base_url: str, model: str, api_key: str | None = None, timeout_s: float = 600, think: bool = True
    ):
        self.model, self.think = model, think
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
        if not self.think:
            no_think(body)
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

        items = call_items(self.client, SYSTEM, payload, SCHEMA, max_tokens=3000, what="Test modeli", usage=usage)
        return parse_items(json.dumps({"items": items}))


def save(conn, model: str, verdicts: list[tuple[dict[str, Any], dict[str, Any]]]) -> None:
    rows = [
        (str(j["id"]), model, j.get("stratum") or "", it["experience"], it["qualification"],
         bool(it.get("simple_job")), (it.get("quote") or "")[:300],
         quote_ok(it.get("quote", ""), j["description"] or ""), it["work_country"], it["pay_stated"])
        for j, it in verdicts
    ]  # fmt: skip
    with conn.cursor() as cur:
        cur.executemany(
            """insert into public.model_verdicts (job_id, model, stratum, experience, qualification, simple_job,
                 quote, quote_ok, work_country, pay_stated)
               values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               on conflict (job_id, model) do update set stratum = excluded.stratum,
                 experience = excluded.experience, qualification = excluded.qualification,
                 simple_job = excluded.simple_job, quote = excluded.quote, quote_ok = excluded.quote_ok,
                 work_country = excluded.work_country, pay_stated = excluded.pay_stated, created_at = now()""",
            rows,
        )
    conn.commit()


def run(conn, judge, limit: int = 0, max_input_tokens: int = 0, redo: bool = False,
        dry_run: bool = False) -> dict[str, Any]:  # fmt: skip
    """Ocena zestawu testowego jednym modelem. `max_input_tokens` > 0 – twardy limit kosztu (płatne API)."""
    jobs = select_jobs(conn, judge.model, redo=redo, limit=limit)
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


# Pełny przegląd (21.12.2026): kolejność = najpierw to, co widać na stronie, i najpierw „bez doświadczenia”;
# przerwany przebieg na komputerze rusza od miejsca przerwania, więc najważniejsze oferty są ocenione pierwsze.
SCOPES = {
    "none": "j.experience_level = 'none'",
    "basic": "j.experience_level in ('none', 'some')",
    "all": "true",
}
_PRIORITY = (
    "case when j.review_status = 'approved' then 0 else 1 end,"
    " case j.experience_level when 'none' then 0 when 'some' then 1 else 2 end"
)


def export_all(conn, path: str, scope: str = "all") -> int:
    """Wszystkie aktywne oferty (strona + oczekujące) do pliku JSONL dla modelu lokalnego, od najważniejszych."""
    import psycopg

    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(
            "select j.id, j.title, left(j.description, %s) as description,"
            " (case when j.review_status = 'approved' then 'strona_' else 'czeka_' end || j.experience_level)"
            " as stratum from public.jobs j where j.review_status in ('approved', 'pending')"
            f" and {SCOPES[scope]} and length(coalesce(j.description, '')) > 200"
            f" order by {_PRIORITY}, j.published_at desc nulls last",
            (DESC_MAX,),
        )
        rows = cur.fetchall()
    with open(path, "w", encoding="utf-8") as f:
        for j in rows:
            row = {"id": str(j["id"]), "title": j["title"], "description": j["description"], "stratum": j["stratum"]}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return len(rows)


def export_test_set(conn, path: str) -> int:
    """Zestaw testowy do pliku JSONL (id, title, description, stratum) – dla modelu lokalnego bez dostępu do bazy."""
    jobs = select_jobs(conn, model="", redo=True)
    with open(path, "w", encoding="utf-8") as f:
        for j in jobs:
            row = {"id": str(j["id"]), "title": j["title"], "description": j["description"], "stratum": j["stratum"]}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return len(jobs)


def run_file(judge, in_path: str, out_path: str, limit: int = 0) -> dict[str, Any]:
    """Ocena zestawu z pliku, wynik do pliku JSONL (bez bazy). Przerwany przebieg rusza od miejsca przerwania."""
    import os

    with open(in_path, encoding="utf-8") as f:
        jobs = [json.loads(line) for line in f if line.strip()]
    done: set[str] = set()
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            done = {json.loads(line)["id"] for line in f if line.strip()}
    jobs = [j for j in jobs if j["id"] not in done]
    if limit:
        jobs = jobs[:limit]
    stats: Counter[str] = Counter()
    usage: dict[str, int] = {}
    with open(out_path, "a", encoding="utf-8") as out:
        for i in range(0, len(jobs), judge.batch):
            chunk = jobs[i : i + judge.batch]
            try:
                items = judge.judge(payload_for(chunk), usage)
            except httpx.HTTPError as e:
                log.warning("Błąd modelu %s: %s", judge.model, e)
                stats["errors"] += 1
                continue
            by_id = {j["id"]: j for j in chunk}
            for it in items:
                j = by_id.get(str(it.get("id")))
                if not j:
                    continue
                row = {"id": j["id"], "model": judge.model, "stratum": j.get("stratum", ""),
                       "experience": it["experience"], "qualification": it["qualification"],
                       "simple_job": bool(it.get("simple_job")), "quote": (it.get("quote") or "")[:300],
                       "quote_ok": quote_ok(it.get("quote", ""), j["description"] or ""),
                       "work_country": it["work_country"], "pay_stated": it["pay_stated"]}  # fmt: skip
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()
                stats["judged"] += 1
            if (i // judge.batch) % 10 == 0:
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
