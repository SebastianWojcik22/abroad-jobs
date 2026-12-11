"""Bardzo krótkie podsumowanie oferty w języku strony – na karcie oferty jako „W skrócie”.

Zastępuje pokazywanie klientowi zdania z ogłoszenia (często w obcym języku i wyrwanego z kontekstu).
Wynik w `jobs.summary_tr` = {"src": skrót tytułu i opisu, "by", "at", "pl": "…", <kolejne języki strony>}.
Zmiana tytułu lub opisu u źródła unieważnia podsumowanie: import czyści kolumnę, a `src` pilnuje reszty.
Tylko fakty z ogłoszenia; bez kwot (stawka jest osobno na karcie), bez danych osób i kontaktów.
Bez klucza ANTHROPIC_API_KEY polecenie tylko liczy, ile ofert czeka.
"""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.llm import MODEL, call_items, items_schema

log = logging.getLogger(__name__)

# języki strony (web/locales/<locale>/) -> jak poprosić model o ten język; nowa wersja językowa = nowy wpis
LANGS: dict[str, str] = {"pl": "po polsku"}
BATCH = 20
TEXT_CHARS = 3000
MIN_DESC = 80
MAX_LEN = 220

SYSTEM = (
    "Piszesz bardzo krótkie podsumowanie ogłoszenia o pracę dla osoby szukającej pracy za granicą. "
    "Pisz {lang}.\n"
    "Zasady:\n"
    "- Jedno lub dwa krótkie zdania, razem najwyżej 180 znaków.\n"
    "- Na czym polega praca i gdzie, plus 1–2 najważniejsze warunki z ogłoszenia "
    "(np. zakwaterowanie, dojazd, zmiany, wymagany język, prawo jazdy).\n"
    "- Tylko to, co jest w ogłoszeniu. Niczego nie dopisuj i nie zgaduj; czego nie ma – pomiń.\n"
    "- Bez kwot, stawek i walut (stawka jest na karcie osobno).\n"
    "- Bez imion i nazwisk, telefonów, e-maili i linków.\n"
    "- Bez ocen i słów reklamowych (świetna, wyjątkowa, atrakcyjna), bez wykrzykników.\n"
    "- Nazwy firm i miejscowości zostaw bez zmian.\n"
    "- Styl rzeczowy, np.: „Kompletowanie zamówień w magazynie sklepu internetowego w Venlo. "
    "Praca na dwie zmiany, wymagana podstawowa znajomość angielskiego.”\n"
    "Zwróć podsumowanie dla każdego id z wejścia."
)
SCHEMA = items_schema("summary")

_WS = re.compile(r"\s+")
_CUR = r"€|£|\$|zł|eur|pln|kr|nok|sek|dkk|chf|gbp|usd"
# kwoty, kontakty i linki – tego w podsumowaniu być nie może (model miał ich nie pisać)
_BANNED = re.compile(
    rf"\d[\d\s.,]*\s?(?:{_CUR})(?![a-ząćęłńóśźż])|(?:€|£|\$|eur|pln|nok|sek|dkk|chf)\s?\d"
    r"|@|https?://|www\.|\+?\d[\d\s-]{7,}\d",
    re.IGNORECASE,
)


def src_hash(job: dict[str, Any]) -> str:
    raw = f"{job.get('title') or ''}\n{job.get('description') or ''}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def summary_for(job: dict[str, Any], lang: str = "pl") -> str | None:
    """Aktualne podsumowanie w danym języku (None, gdy brak albo ogłoszenie się zmieniło)."""
    tr = job.get("summary_tr") or {}
    if tr.get(lang) and tr.get("src") == src_hash(job):
        return tr[lang]
    return None


def needs_summary(job: dict[str, Any], lang: str = "pl") -> bool:
    return len((job.get("description") or "").strip()) >= MIN_DESC and summary_for(job, lang) is None


def clean_summary(text: str) -> str | None:
    s = _WS.sub(" ", text or "").strip().strip("\"'„”").strip()
    if not 20 <= len(s) <= MAX_LEN or _BANNED.search(s):
        return None
    return s


def summarize_batch(client, jobs: list[dict[str, Any]], lang: str = "pl") -> dict[str, str]:
    """{id: podsumowanie} dla jednej paczki (puste przy odmowie lub błędzie odpowiedzi)."""
    payload = [
        {
            "id": str(j["id"]),
            "title": j["title"],
            "country": j.get("country"),
            "text": _WS.sub(" ", j.get("description") or "")[:TEXT_CHARS],
        }
        for j in jobs
    ]
    system = SYSTEM.format(lang=LANGS[lang])
    items = call_items(client, system, payload, SCHEMA, max_tokens=6000, what="Podsumowania ofert")
    ids = {p["id"] for p in payload}
    out: dict[str, str] = {}
    for it in items:
        s = clean_summary(it.get("summary", ""))
        if it.get("id") in ids and s:
            out[it["id"]] = s
    return out


@dataclass
class SummaryResult:
    waiting: int = 0  # ile ofert czeka na podsumowanie
    written: int = 0
    failed: int = 0
    items: list[dict[str, str]] = field(default_factory=list)

    def stats(self) -> dict[str, int]:
        return {"waiting": self.waiting, "written": self.written, "failed": self.failed}


def summarize_jobs(conn, client=None, limit: int = 600, apply: bool = True, lang: str = "pl") -> SummaryResult:
    """Podsumowania dla zatwierdzonych ofert, potem czekających ze stawką (te zaraz mogą trafić na listę)."""
    import psycopg
    from psycopg.types.json import Jsonb

    res = SummaryResult()
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(
            "select id, title, description, country, summary_tr from public.jobs"
            " where review_status = 'approved' or (review_status = 'pending' and salary_min is not null)"
            " order by (review_status = 'approved') desc, published_at desc nulls last"
        )
        todo = [j for j in cur.fetchall() if needs_summary(j, lang)]
        res.waiting = len(todo)
        todo = todo[:limit]
        res.items = [{"id": str(j["id"]), "title": j["title"]} for j in todo[:20]]
        if client is None or not apply:
            return res
        import anthropic

        for i in range(0, len(todo), BATCH):
            batch = todo[i : i + BATCH]
            try:
                got = summarize_batch(client, batch, lang)
            except anthropic.APIStatusError as e:  # klucz, limit, zła prośba – nie psujemy reszty przebiegu
                log.error("Podsumowania: błąd API %s: %s", e.status_code, e.message)
                res.failed += len(todo) - i
                break
            except anthropic.APIConnectionError:
                log.error("Podsumowania: brak połączenia z API")
                res.failed += len(todo) - i
                break
            at = datetime.now(UTC).isoformat(timespec="seconds")
            for j in batch:
                s = got.get(str(j["id"]))
                if not s:
                    res.failed += 1
                    continue
                h = src_hash(j)
                old = j.get("summary_tr") or {}
                tr = {**(old if old.get("src") == h else {}), "src": h, "by": MODEL, "at": at, lang: s}
                cur.execute("update public.jobs set summary_tr = %s where id = %s", (Jsonb(tr), j["id"]))
                res.written += 1
            conn.commit()
    return res
