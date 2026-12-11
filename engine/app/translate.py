"""Polskie tytuły ofert z obcych źródeł (NAV, JobTech, Recruitee, Greenhouse…).

Tłumaczymy tylko tytuł – nic nie dopisujemy. Wynik w `jobs.title_tr` = {"pl", "src", "by", "at"};
`src` to tytuł źródłowy, więc zmiana tytułu u źródła unieważnia tłumaczenie.
Bez klucza ANTHROPIC_API_KEY polecenie tylko liczy i wypisuje, co czeka na tłumaczenie.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.lang import needs_translation

log = logging.getLogger(__name__)

MODEL = "claude-sonnet-5-5"  # PLAN.md: tłumaczenie PL – Sonnet 5.5
BATCH = 40
CONTEXT_CHARS = 300

SYSTEM = (
    "Tłumaczysz tytuły ogłoszeń o pracę na polski dla polskich pracowników.\n"
    "Zasady:\n"
    "- Tłumacz tylko to, co jest w tytule. Nie dopisuj stawek, warunków ani niczego spoza tytułu.\n"
    "- Fragment opisu (context) służy wyłącznie do zrozumienia, jaki to zawód.\n"
    "- Usuń oznaczenia płci typu (m/w/d), (m/k/n), (all genders), (h/f).\n"
    "- Nazwy firm, miejscowości, produktów i technologii zostaw bez zmian (np. Elasticsearch, Schiphol).\n"
    "- Styl jak tytuł oferty w polskim portalu pracy: zwięźle, pierwsza litera wielka, bez cudzysłowów.\n"
    "- Jeśli tytuł już jest po polsku, zwróć go bez zmian.\n"
    "Zwróć tłumaczenie dla każdego id z wejścia."
)

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"id": {"type": "string"}, "pl": {"type": "string"}},
                "required": ["id", "pl"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}

_WS = re.compile(r"\s+")


@dataclass
class TranslateResult:
    waiting: int = 0  # ile ofert czeka na polski tytuł
    translated: int = 0
    failed: int = 0
    items: list[dict[str, str]] = field(default_factory=list)  # podgląd: id, tytuł

    def stats(self) -> dict[str, int]:
        return {"waiting": self.waiting, "translated": self.translated, "failed": self.failed}


def _snippet(text: str | None) -> str:
    return _WS.sub(" ", text or "")[:CONTEXT_CHARS]


def _valid(pl: str) -> str | None:
    pl = _WS.sub(" ", pl or "").strip().strip("\"'„”")
    return pl if 3 <= len(pl) <= 160 else None


def translate_batch(client, jobs: list[dict[str, Any]]) -> dict[str, str]:
    """{id: polski tytuł} dla jednej paczki (puste przy odmowie lub błędzie odpowiedzi)."""
    payload = [
        {"id": str(j["id"]), "title": j["title"], "country": j.get("country"), "context": _snippet(j["description"])}
        for j in jobs
    ]
    resp = client.beta.messages.create(
        model=MODEL,
        max_tokens=8000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=SYSTEM,
        messages=[{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
    )
    if resp.stop_reason in ("refusal", "max_tokens"):
        log.warning("Tłumaczenie przerwane (%s), request %s", resp.stop_reason, resp._request_id)
        return {}
    text = next((b.text for b in resp.content if b.type == "text"), "")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        log.warning("Nieczytelna odpowiedź tłumaczenia, request %s", resp._request_id)
        return {}
    ids = {p["id"] for p in payload}
    out: dict[str, str] = {}
    for it in data.get("items", []):
        pl = _valid(it.get("pl", ""))
        if it.get("id") in ids and pl:
            out[it["id"]] = pl
    return out


def translate_titles(conn, client=None, limit: int = 400, apply: bool = True) -> TranslateResult:
    """Tłumaczy tytuły czekających i zatwierdzonych ofert (najpierw zatwierdzone, potem ze stawką)."""
    import psycopg
    from psycopg.types.json import Jsonb

    res = TranslateResult()
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(
            "select id, title, description, country, title_tr from public.jobs"
            " where review_status in ('pending', 'approved')"
            " order by (review_status = 'approved') desc, (salary_min is not null) desc, published_at desc nulls last"
        )
        todo = [j for j in cur.fetchall() if needs_translation(j)]
        res.waiting = len(todo)
        todo = todo[:limit]
        res.items = [{"id": str(j["id"]), "title": j["title"]} for j in todo]
        if client is None or not apply:
            return res
        import anthropic

        for i in range(0, len(todo), BATCH):
            batch = todo[i : i + BATCH]
            try:
                got = translate_batch(client, batch)
            except anthropic.APIStatusError as e:  # klucz, limit, zła prośba – nie psujemy reszty przebiegu
                log.error("Tłumaczenie: błąd API %s: %s", e.status_code, e.message)
                res.failed += len(todo) - i
                break
            except anthropic.APIConnectionError:
                log.error("Tłumaczenie: brak połączenia z API")
                res.failed += len(todo) - i
                break
            at = datetime.now(UTC).isoformat(timespec="seconds")
            for j in batch:
                pl = got.get(str(j["id"]))
                if not pl:
                    res.failed += 1
                    continue
                tr = {"pl": pl, "src": j["title"], "by": MODEL, "at": at}
                cur.execute("update public.jobs set title_tr = %s where id = %s", (Jsonb(tr), j["id"]))
                res.translated += 1
            conn.commit()
    return res
