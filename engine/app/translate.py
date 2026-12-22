"""Polskie tytuły ofert z obcych źródeł (NAV, JobTech, Recruitee, Greenhouse…).

Tłumaczymy tylko tytuł – nic nie dopisujemy. Wynik w `jobs.title_tr` = {"pl", "src", "by", "at"};
`src` to tytuł źródłowy, więc zmiana tytułu u źródła unieważnia tłumaczenie.
Bez klucza ANTHROPIC_API_KEY polecenie tylko liczy i wypisuje, co czeka na tłumaczenie.
"""

from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.lang import needs_translation
from app.llm import MODEL, call_items, items_schema

log = logging.getLogger(__name__)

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
    "- Tytuł ma być nazwą stanowiska. Jeśli w źródle jest hasło albo pytanie (np. „Har du lyst å bygge "
    "karriere?”), podaj nazwę stanowiska z fragmentu opisu, np. „Doradca klienta”. Bez wykrzykników.\n"
    "- Wszystko po polsku, bez obcych słów (poza nazwami własnymi).\n"
    "Zwróć tłumaczenie dla każdego id z wejścia."
)

SCHEMA = items_schema("pl")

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
    items = call_items(client, SYSTEM, payload, SCHEMA, max_tokens=8000, what="Tłumaczenie tytułów")
    ids = {p["id"] for p in payload}
    out: dict[str, str] = {}
    for it in items:
        pl = _valid(it.get("pl", ""))
        if it.get("id") in ids and pl:
            out[it["id"]] = pl
    return out


def _priority(j: dict[str, Any]) -> int:
    """Limit dzienny najpierw na proste prace (cel strony, D21), specjaliści na końcu kolejki.
    22.12.2026: czekało 7343 tytułów przy limicie 400/dzień – kolejka bez priorytetu blokowała proste prace."""
    from app.localize import FULL, NO_AI, ai_scope

    scope = ai_scope(j)
    return 0 if scope == FULL else 2 if scope == NO_AI else 1


def translate_titles(conn, client=None, limit: int = 400, apply: bool = True) -> TranslateResult:
    """Tłumaczy tytuły czekających i zatwierdzonych ofert (najpierw zatwierdzone, potem ze stawką)."""
    import psycopg
    from psycopg.types.json import Jsonb

    res = TranslateResult()
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(
            "select id, title, description, country, title_tr, review_status, segment, experience_level, category"
            " from public.jobs"
            " where review_status in ('pending', 'approved')"
            " order by (review_status = 'approved') desc, (salary_min is not null) desc, published_at desc nulls last"
        )
        todo = [j for j in cur.fetchall() if needs_translation(j)]
        todo.sort(
            key=lambda j: (j.get("review_status") != "approved", _priority(j))
        )  # stabilnie: w obrębie grupy zostaje kolejność z zapytania
        res.waiting = len(todo)
        todo = todo[:limit]
        res.items = [{"id": str(j["id"]), "title": j["title"]} for j in todo]
        conn.commit()  # bez otwartej transakcji w czasie zapytań do Claude/stron (blokowałaby migracje bazy)
        if client is None or not apply:
            return res
        import anthropic

        from app.llm import workers

        batches = [todo[i : i + BATCH] for i in range(0, len(todo), BATCH)]

        def one(batch):
            try:
                return batch, translate_batch(client, batch), None
            except (anthropic.APIStatusError, anthropic.APIConnectionError) as e:  # nie psujemy reszty przebiegu
                return batch, {}, e

        # bez Batch po kolei (jak dotąd), z Batch wszystkie paczki naraz = jedna paczka Batch API
        with ThreadPoolExecutor(max_workers=workers(client, len(batches), 1)) as ex:
            for batch, got, err in ex.map(one, batches):
                if err is not None:
                    log.error("Tłumaczenie: błąd API: %s", err)
                    res.failed += len(batch)
                    continue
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
