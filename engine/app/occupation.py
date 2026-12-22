"""Grupa zawodów oferty bez stawki – do szacunku z oficjalnej statystyki płac (python -m app occupation).

Dotyczy ofert bez kwoty w ogłoszeniu i bez oficjalnego minimum, w krajach z tabelą public.wage_estimates
(CH: BFS LSE 2024, CH-ISCO-19; NO: SSB 2025, STYRK-08; SE: SCB 2025, SSYK 2012 3-cyfrowy; NL: CBS 2025, BRC 2014;
DE: Entgeltatlas BA 2025, KldB 2010 grupa × poziom wymagań; DK: Danmarks Statistik 2025, DISCO-08 3-cyfrowy;
CA: Job Bank 2024–2025, NOC 2021 5-cyfrowy). Claude wybiera tylko
grupę zawodu z zamkniętej listy kraju oferty – nigdy kwotę. Kwota pochodzi wyłącznie z tabeli urzędu statystycznego.

Kontrola: dwie niezależne klasyfikacje tej samej oferty (druga z innym poleceniem i odwrotną kolejnością listy).
Grupa zostaje zapisana tylko, gdy obie się zgadzają; inaczej oferta nie dostaje szacunku (czeka jak dotąd).
Później opis oferty i jego kontrola (app.localize) widzi nazwę grupy i może ją jeszcze odrzucić („occupation:”).
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.llm import call_items, items_schema

log = logging.getLogger(__name__)

BATCH = 25
SNIPPET = 700
MAX_ATTEMPTS = 2
NONE = "none"

SYSTEM = (
    "Przypisujesz ogłoszenie o pracę do jednej grupy zawodów z podanej listy (kod z listy, oficjalna klasyfikacja\n"
    "zawodów kraju oferty).\n"
    "Zasady:\n"
    "- Wybierz grupę, która opisuje to stanowisko (co ta osoba będzie robić), nie branżę firmy.\n"
    "- Listy ISCO (kody liczbowe 2–3 cyfry, np. 25, 932), pierwsza cyfra: kierownik / szef / Leiter / Manager /\n"
    "  chef / leder = 1; specjalista z dyplomem = 2; technik, fachowiec biurowy = 3; praca fizyczna z zawodem = 7;\n"
    "  operator maszyn, kierowca = 8; praca prosta, pomocnik, sprzątanie = 9.\n"
    "- Lista niemiecka (kod „grupa-poziom”, np. 513-1): poziom 1 Helfer = praca prosta bez wykształcenia,\n"
    "  2 Fachkraft = wykształcenie zawodowe, 3 Spezialist = mistrz/technik/licencjat, 4 Experte = magister,\n"
    "  praca złożona. Kierownik działu to zwykle 3 albo 4 w grupie swojej dziedziny.\n"
    "- Lista kanadyjska NOC 2021 (kod 5 cyfr, np. 65310): druga cyfra to TEER – 0 kierownik, 1 dyplom\n"
    "  uczelni, 2–3 zawód/technik po szkole lub praktyce, 4–5 praca prosta lub krótkie przyuczenie.\n"
    "- Inne listy (np. holenderska BRC): kieruj się nazwą i opisem grupy.\n"
    "- Gdy nie da się tego jednoznacznie ustalić z tytułu i opisu (np. kilka różnych stanowisk, staż, praktyka,\n"
    "  praca dla studentów, ogłoszenie ogólne), wpisz „none”.\n"
    "- Zwróć dla każdej oferty: id i code (kod z listy albo „none”). Nic poza tym."
)
SECOND = (
    "\nTo druga, niezależna klasyfikacja. Nie zakładaj, że ktoś już ją zrobił. Czytaj tytuł i opis od nowa; "
    "przy wątpliwości wybierz „none”."
)
SCHEMA = items_schema("code")


@dataclass
class OccupationResult:
    candidates: int = 0
    agreed: int = 0
    disagreed: int = 0
    none: int = 0
    usage: dict[str, int] = field(default_factory=dict)
    items: list[dict[str, Any]] = field(default_factory=list)

    def stats(self) -> dict[str, Any]:
        return {
            "candidates": self.candidates,
            "agreed": self.agreed,
            "disagreed": self.disagreed,
            "none": self.none,
            "usage": self.usage,
        }


def load_groups(cur) -> dict[str, dict[str, str]]:
    """Kraj -> {kod: nazwa grupy} z tabeli szacunków."""
    cur.execute(
        "select distinct country, occupation, occupation_label from public.wage_estimates where is_active"
        " order by country, occupation"
    )
    out: dict[str, dict[str, str]] = {}
    for r in cur.fetchall():
        out.setdefault(r["country"], {})[r["occupation"]] = r["occupation_label"]
    return out


def _payload(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "id": str(j["id"]),
            "title": j.get("title") or "",
            "city": j.get("city") or "",
            "description": (j.get("description") or "")[:SNIPPET],
        }
        for j in jobs
    ]


def _system(groups: dict[str, str], second: bool) -> str:
    lst = sorted(groups.items(), reverse=second)
    return SYSTEM + ("\n\nLista grup:\n" + "\n".join(f"{k}: {v}" for k, v in lst)) + (SECOND if second else "")


def classify(client, jobs: list[dict[str, Any]], groups: dict[str, str], usage: dict[str, int], second: bool):
    items = call_items(
        client,
        _system(groups, second),
        _payload(jobs),
        SCHEMA,
        max_tokens=4000,
        what="Grupa zawodu" + (" (2.)" if second else ""),
        usage=usage,
    )
    ids = {str(j["id"]) for j in jobs}
    out: dict[str, str] = {}
    for it in items:
        code = str(it.get("code", "")).strip().lower()
        if it.get("id") in ids and (code in groups or code == NONE):
            out[it["id"]] = code
    return out


def decide(a: str | None, b: str | None) -> str | None:
    """Grupa tylko przy zgodzie obu klasyfikacji (i gdy to nie „none”)."""
    return a if a and a == b and a != NONE else None


def _candidates(cur, groups_by_country: dict[str, dict[str, str]], country: str | None = None) -> list[dict[str, Any]]:
    from app.localize import CONTENT_FAILS, NO_AI, ai_scope
    from app.regions import region_for
    from app.review import JOB_COLS, load_context
    from app.verify import check_job, min_wage_for, part_time

    ctx = load_context(cur)
    cur.execute(
        f"select {JOB_COLS} from public.jobs where review_status in ('pending', 'approved')"
        " and salary_min is null and occupation is null and country = any(%s)"
        " order by published_at desc nulls last",
        ([country] if country else list(groups_by_country),),
    )
    out = []
    for j in cur.fetchall():
        j["region"] = j.get("region") or region_for(j)  # kanton liczy też kontrola; tu przed jej zapisem
        chk = j.get("occupation_check") or {}
        if (
            chk.get("attempts", 0) >= MAX_ATTEMPTS
            or j["review_manual"]
            or ai_scope(j) == NO_AI  # specjalista: bez szacunku płacy (20.12.2026)
            or min_wage_for(j, ctx)
            or part_time(j)
        ):
            continue
        other = [f for f in check_job(j, ctx) if f not in CONTENT_FAILS and f != "no_salary"]
        if not other:
            out.append(j)
    # limit dzienny (--limit) najpierw na oferty bez doświadczenia, potem proste z doświadczeniem; dalej od
    # najnowszych. 22.12.2026: kolejność tylko po dacie oddawała limit specjalistom i krajom z dużym napływem.
    out.sort(key=lambda j: (j.get("experience_level") != "none", j.get("segment") != "basic"))
    return out


def classify_jobs(
    conn, client=None, limit: int = 500, apply: bool = True, country: str | None = None
) -> OccupationResult:
    import psycopg
    from psycopg.types.json import Jsonb

    res = OccupationResult()
    now = datetime.now(UTC).isoformat(timespec="seconds")
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        groups_by_country = load_groups(cur)
        if not groups_by_country:
            return res
        jobs = _candidates(cur, groups_by_country, country)[:limit]
        res.candidates = len(jobs)
        conn.commit()  # bez otwartej transakcji w czasie zapytań do Claude/stron (blokowałaby migracje bazy)
        if client is None or not apply:
            return res
        from app.llm import workers

        tasks = []
        for country, groups in groups_by_country.items():
            mine = [j for j in jobs if j["country"] == country]
            for i in range(0, len(mine), BATCH):
                tasks.append((mine[i : i + BATCH], groups))

        def one(t):
            part, groups = t
            return classify(client, part, groups, res.usage, False), classify(client, part, groups, res.usage, True)

        # z Batch API wszystkie paczki naraz (jedna paczka Batch na obie klasyfikacje po kolei)
        with ThreadPoolExecutor(max_workers=workers(client, len(tasks), 1)) as ex:
            answers = list(ex.map(one, tasks))
        updates = []
        for (part, groups), (a, b) in zip(tasks, answers, strict=True):
            for j in part:
                jid = str(j["id"])
                if jid not in a or jid not in b:
                    continue  # brak odpowiedzi – spróbuje w następnym przebiegu
                code = decide(a[jid], b[jid])
                if code:
                    res.agreed += 1
                elif a[jid] == b[jid] == NONE:
                    res.none += 1
                else:
                    res.disagreed += 1
                    if len(res.items) < 30:
                        res.items.append({"id": jid, "title": (j["title"] or "")[:100], "a": a[jid], "b": b[jid]})
                prev = (j.get("occupation_check") or {}).get("attempts", 0)
                check = {
                    "a": a[jid],
                    "b": b[jid],
                    "ok": bool(code),
                    "label": groups.get(code or "", ""),
                    "attempts": prev + 1,
                    "at": now,
                }
                updates.append((code, Jsonb(check), j["id"]))
        cur.executemany("update public.jobs set occupation = %s, occupation_check = %s where id = %s", updates)
    conn.commit()
    return res
