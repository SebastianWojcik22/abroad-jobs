"""Test tłumaczeń modelem lokalnym (21.12.2026): ten sam prompt i ten sam kod co opisy Haiku (`draft_batch`).

Krok 1 (Actions, `tr-export`): 20 ofert ze strony, które mają już sprawdzony polski opis Haiku → plik JSONL.
Krok 2 (komputer właściciela, `tr-run`): model zgodny z OpenAI (Ollama) pisze opis przez `draft_batch`, wynik
przechodzi darmowe kontrole w kodzie (`draft_issues`). Nic nie trafia do bazy ani na stronę.
Krok 3 (`tr-compare`): plik Markdown – oryginał, Haiku i model lokalny obok siebie.
"""

from __future__ import annotations

import json
import logging
import os
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import httpx

from app.judge import no_think
from app.localize import content_for, draft_batch, draft_issues

log = logging.getLogger(__name__)

SEED = "gbj-tr-2026-12-21"


class OpenAICompatMessages:
    """Udaje `client.messages.create` z SDK Anthropic, żeby `draft_batch` działał bez zmian (ten sam prompt)."""

    def __init__(
        self, base_url: str, model: str, api_key: str | None = None, timeout_s: float = 900, think: bool = True
    ):
        self.model, self.think = model, think
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.http = httpx.Client(base_url=base_url.rstrip("/"), headers=headers, timeout=timeout_s)
        self.messages = self

    def create(self, *, system: str, messages: list[dict[str, Any]], output_config: dict[str, Any], **_: Any):
        schema = output_config["format"]["schema"]
        body = {
            "model": self.model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system + '\nOdpowiedz wyłącznie JSON-em: {"items": [...]}.'},
                *messages,
            ],
            "response_format": {"type": "json_schema", "json_schema": {"name": "items", "schema": schema}},
        }
        if not self.think:
            no_think(body)
        r = self.http.post("/chat/completions", json=body)
        r.raise_for_status()
        data = r.json()
        u = data.get("usage") or {}
        choice = (data.get("choices") or [{}])[0]
        text = (choice.get("message") or {}).get("content") or ""
        if "</think>" in text:
            text = text.split("</think>", 1)[1]
        text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        return SimpleNamespace(
            usage=SimpleNamespace(
                input_tokens=int(u.get("prompt_tokens") or 0), output_tokens=int(u.get("completion_tokens") or 0)
            ),
            stop_reason="max_tokens" if choice.get("finish_reason") == "length" else "end_turn",
            content=[SimpleNamespace(type="text", text=text)],
            _request_id=data.get("id", ""),
        )


def _jsonable(o: Any) -> Any:
    return float(o) if isinstance(o, Decimal) else str(o)


def export(conn, path: str, n: int = 20) -> int:
    """Oferty ze strony z gotowym opisem Haiku (proste prace, różne kraje), zawsze te same (seed)."""
    import psycopg.rows

    from app.review import JOB_COLS

    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(
            f"select {JOB_COLS} from public.jobs where review_status = 'approved' and segment = 'basic'"
            " and content_tr->'pl'->'check'->>'ok' = 'true' and length(description) > 400"
            " order by md5(id::text || %s) limit 400",
            (SEED,),
        )
        rows = cur.fetchall()
    picked, per_country = [], {}
    for j in rows:  # najwyżej 4 z jednego kraju – żeby test objął różne języki
        if per_country.get(j["country"], 0) < 4:
            per_country[j["country"]] = per_country.get(j["country"], 0) + 1
            picked.append(j)
        if len(picked) >= n:
            break
    with open(path, "w", encoding="utf-8") as f:
        for j in picked:
            f.write(json.dumps(dict(j), ensure_ascii=False, default=_jsonable) + "\n")
    return len(picked)


def run(client, in_path: str, out_path: str) -> dict[str, Any]:
    """Opis każdej oferty z pliku modelem `client`; przerwany przebieg rusza od miejsca przerwania."""
    with open(in_path, encoding="utf-8") as f:
        jobs = [json.loads(line) for line in f if line.strip()]
    done: set[str] = set()
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            done = {json.loads(line)["id"] for line in f if line.strip()}
    usage: dict[str, int] = {}
    stats = {"ok": 0, "issues": 0, "no_answer": 0}
    with open(out_path, "a", encoding="utf-8") as out:
        for j in jobs:
            if j["id"] in done:
                continue
            try:
                drafts = draft_batch(client, [j], {}, "pl", usage)
            except (httpx.HTTPError, ValueError) as e:
                log.warning("oferta %s: %s", j["id"], e)
                drafts = {}
            draft = drafts.get(j["id"])
            if draft is None:
                stats["no_answer"] += 1
                row = {"id": j["id"], "draft": None, "issues": ["model nie odpowiedział czytelnie"]}
            else:
                issues = draft_issues(j, draft)
                stats["issues" if issues else "ok"] += 1
                row = {"id": j["id"], "draft": draft, "issues": issues}
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            log.info("oferta %s: %s", j["id"], "OK" if not row["issues"] else row["issues"])
    return {**stats, **usage}


def _render(c: dict[str, Any] | None) -> list[str]:
    if not c:
        return ["_brak opisu_"]
    out = [f"**{c.get('title', '')}**", "", c.get("summary") or ""]
    for sec in c.get("sections") or []:
        out.append(f"- _{sec['k']}_: " + " · ".join(sec["items"]))
    return out


def compare(in_path: str, out_path: str, md_path: str) -> int:
    """Markdown: oryginał (początek), opis Haiku ze strony, opis modelu lokalnego i wynik kontroli w kodzie."""
    with open(in_path, encoding="utf-8") as f:
        jobs = {(j := json.loads(line))["id"]: j for line in f if line.strip()}
    with open(out_path, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    lines = ["# Test tłumaczeń: Haiku (na stronie) i model lokalny", ""]
    for i, r in enumerate(rows, 1):
        j = jobs.get(r["id"])
        if not j:
            continue
        lines += [f"## {i}. {j['title']} ({j['country']})", "", "Oryginał (początek):", ""]
        lines += ["> " + (j.get("description") or "")[:500].replace("\n", " "), "", "### Haiku", ""]
        lines += _render(content_for(j)) + ["", "### Model lokalny", ""]
        lines += _render(r.get("draft"))
        lines += ["", "Kontrola w kodzie: " + ("OK" if not r["issues"] else "; ".join(r["issues"])), ""]
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return len(rows)
