"""Próba AI: niezależna ocena poziomu doświadczenia na losowej próbce ofert (audyt 20.12.2026 (3)).

Nic nie zapisuje do bazy ani nie publikuje. AI czyta oryginalne ogłoszenie i zwraca: doświadczenie
(required / preferred / none), kwalifikacje (required / preferred / none), czy to prosta praca oraz CYTAT.
Werdykt liczy się tylko wtedy, gdy cytat naprawdę stoi w ogłoszeniu (sprawdza kod). Raport pokazuje
rozbieżności z naszą klasyfikacją – z nich powstają nowe reguły w kodzie (dzięki temu AI jest potrzebne coraz
rzadziej). Koszt ogranicza twardy limit tokenów wejścia (`--max-input-tokens`).
"""

from __future__ import annotations

import logging
import re
from collections import Counter
from typing import Any

from app.llm import call_items

log = logging.getLogger(__name__)

BATCH = 8
DESC_MAX = 3500
LEVELS = ["required", "preferred", "none"]
SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "experience": {"type": "string", "enum": LEVELS},
                    "qualification": {"type": "string", "enum": LEVELS},
                    "simple_job": {"type": "boolean"},
                    "quote": {"type": "string"},
                },
                "required": ["id", "experience", "qualification", "simple_job", "quote"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}
SYSTEM = (
    "Oceniasz ogłoszenia o pracę (różne języki) pod kątem tego, czego pracodawca wymaga od kandydata. "
    "Dla każdej oferty zwróć:\n"
    "- experience: required, gdy ogłoszenie stawia doświadczenie w zawodzie lub podobnej pracy jako WARUNEK "
    "(także gdy pisze o nim inaczej niż „wymagane”, np. „Du har erfaring…”, „Sie bringen mit…”, „Erfaren”, "
    "wymieniono je w liście wymagań); preferred, gdy to atut, mile widziane, zaleta lub „nie jest wymagane”; "
    "none, gdy nie ma o nim mowy albo ogłoszenie mówi, że przyuczy.\n"
    "- qualification: to samo dla dyplomu, uprawnień, certyfikatu, wykształcenia zawodowego (np. EFZ, CFC, "
    "fagbrev, Ausbildung, studia, prawo jazdy C/D); samo prawo jazdy B i znajomość języka to none.\n"
    "  Też none (test modeli 21.12.2026 – to nie jest doświadczenie ani zawód): ukończona szkoła średnia "
    "(gymnasieutbildning, videregående), uprawnienia na wózek widłowy (truckkort, heftruckcertificaat, reachtruck), "
    "zaświadczenie o niekaralności lub zdrowiu (politiattest, helseattest), kurs BHP/VCA.\n"
    "- simple_job: true, gdy praca nie wymaga zawodu ani wiedzy (sprzątanie, magazyn, zbiory, produkcja, "
    "sprzedaż w sklepie, pomoc kuchenna, obsługa), a false dla fachowców, specjalistów i kierowników.\n"
    "- quote: dosłowny, krótki cytat z ogłoszenia (do 160 znaków), który dowodzi wyniku experience albo "
    "qualification; pusty tekst, gdy oba to none. Nie tłumacz i nie zmieniaj cytatu.\n"
    "Nie zgaduj; opieraj się tylko na tekście ogłoszenia."
)
_WS = re.compile(r"\s+")


def _norm(s: str) -> str:
    return _WS.sub(" ", s).strip().lower()


def quote_ok(quote: str, text: str) -> bool:
    q = _norm(quote or "")
    return bool(q) and q in _norm(text)


def verdict_mismatch(job: dict[str, Any], ai: dict[str, Any]) -> str | None:
    """Rozbieżność naszej etykiety z werdyktem AI (tylko gdy cytat jest prawdziwy)."""
    needs = ai["experience"] == "required" or ai["qualification"] == "required"
    free = ai["experience"] != "required" and ai["qualification"] != "required"
    level, seg = job["experience_level"], job["segment"]
    if needs and not ai.get("quote_ok"):
        return None  # werdykt „wymagane” bez prawdziwego cytatu się nie liczy
    if level == "none" and needs:
        return "bez_doswiadczenia_a_AI_wymagane"
    if level == "some" and free and ai["experience"] == "none":
        return "z_doswiadczeniem_a_AI_brak"
    if seg == "pro" and level == "specialist" and free and ai["simple_job"]:
        return "specjalista_a_AI_prosta_praca"
    return None


def sample_jobs(conn, n: int) -> list[dict[str, Any]]:
    """Losowo: 50% „Bez doświadczenia”, 25% „Z doświadczeniem”, 25% fachowcy (trades) – aktywne oferty."""
    import psycopg

    parts = [("j.experience_level = 'none'", n // 2), ("j.experience_level = 'some'", n // 4),
             ("j.experience_level = 'specialist' and j.category = 'trades'", n - n // 2 - n // 4)]  # fmt: skip
    out: list[dict[str, Any]] = []
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        for cond, k in parts:
            cur.execute(
                "select j.id, j.title, j.description, j.country, j.review_status, j.experience_level, j.segment,"
                " j.category from public.jobs j where j.review_status in ('pending','approved')"
                f" and {cond} and length(coalesce(j.description,'')) > 200 order by random() limit %s",
                (k,),
            )
            out += cur.fetchall()
    return out


def run(conn, client, n: int = 200, max_input_tokens: int = 600_000, dry_run: bool = False) -> dict[str, Any]:
    jobs = sample_jobs(conn, n)
    stats: Counter[str] = Counter()
    found: list[dict[str, Any]] = []
    usage: dict[str, int] = {}
    if dry_run or client is None:
        return {"dry_run": True, "sampled": len(jobs)}
    for i in range(0, len(jobs), BATCH):
        if usage.get("input_tokens", 0) >= max_input_tokens:
            log.warning("Limit tokenów wejścia osiągnięty – przerywam po %d ofertach", i)
            break
        chunk = jobs[i : i + BATCH]
        payload = [
            {"id": str(j["id"]), "title": j["title"], "text": (j["description"] or "")[:DESC_MAX]} for j in chunk
        ]
        items = call_items(client, SYSTEM, payload, SCHEMA, max_tokens=2500, what="Audyt doświadczenia", usage=usage)
        by_id = {str(j["id"]): j for j in chunk}
        for it in items:
            j = by_id.get(str(it.get("id")))
            if not j:
                continue
            stats["judged"] += 1
            it["quote_ok"] = quote_ok(it.get("quote", ""), j["description"] or "")
            stats[f"ai_exp_{it['experience']}"] += 1
            if it.get("quote") and not it["quote_ok"]:
                stats["quote_invented"] += 1
            kind = verdict_mismatch(j, it)
            if kind:
                stats[kind] += 1
                found.append({"kind": kind, "status": j["review_status"], "country": j["country"],
                              "title": (j["title"] or "")[:80], "ours": j["experience_level"],
                              "ai": f"exp={it['experience']} kw={it['qualification']} prosta={it['simple_job']}",
                              "quote": it.get("quote", "")[:160]})  # fmt: skip
    return {"sampled": len(jobs), "stats": dict(stats), "usage": usage, "mismatches": found}
