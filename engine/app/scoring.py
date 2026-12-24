"""Oceny ofert bez LLM (deterministyczne, wytłumaczalne).

pay_score (0–1): realna wartość miesięczna w walucie marki vs progi marki dla kraju
  (brand_pay_thresholds: min / target), + bonus za darmowe zakwaterowanie/wyżywienie,
  - koszt płatnego zakwaterowania. Brak stawki -> 0.1 ("stawka do ustalenia", nie odrzucamy).
quality_score (0–1): kompletność danych + dostępność dla Polaka bez języka lokalnego i doświadczenia.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.classify import (
    GENERIC_PL,
    SENIOR_YEARS,
    SIMPLE_PL,
    classify_full,
    implied_language,
    label_languages,
    place,
    required_degree,
    required_experience,
    required_languages,
    required_qualification,
    required_trade_papers,
    required_years,
    styrk_code,
)
from app.facts import deadline_from_text, extract_facts, merge_source_fields
from app.fx.convert import WEEKS_PER_MONTH, to_monthly
from app.regions import city_from_text
from app.requirements import extract
from app.verify import salary_quote

NO_SALARY_SCORE = Decimal("0.1")

LOCAL_LANG_REQUIRED = re.compile(
    r"(wymagan\w*|obowiązkow\w*|konieczn\w*|required|fluent|biegł\w*)[^\n.]{0,40}"
    r"(niderlandzk\w*|holendersk\w*|niemieck\w*|norwesk\w*|szwedzk\w*|duńsk\w*|fińsk\w*|islandzk\w*|"
    r"dutch|german|norwegian|swedish|danish|finnish|icelandic|nederlands|deutsch)"
    r"|(niderlandzk\w*|holendersk\w*|niemieck\w*|norwesk\w*|szwedzk\w*|dutch|german|norwegian|swedish)"
    r"[^\n.]{0,25}(wymagan\w*|required|obowiązkow\w*)"
    r"|norsk\s+(muntlig|skriftlig)|behersk\w*\s+norsk|krav\s+(til|om)\s+norsk|flytende\s+norsk"
    r"|svenska\s+i\s+tal|krav\s+på\s+svenska|talar\s+och\s+skriver\s+svenska",
    re.I,
)
NO_EXPERIENCE = re.compile(
    r"bez\s+doświadczenia|nie\s+wymagamy\s+doświadczenia|doświadczenie\s+(nie\s+jest\s+wymagane|mile\s+widziane)"
    r"|no\s+experience|experience\s+not\s+required|przeszkolimy|szkolenie\s+na\s+miejscu|training\s+provided"
    r"|ingen\s+erfaring\s+(nødvendig|kreves)|opplæring\s+gis|ingen\s+erfarenhet|inga\s+krav\s+på\s+erfarenhet|erfarenhet\s+krävs\s+ej|vi\s+lär\s+upp",
    re.I,
)
EXPERIENCE_REQUIRED = re.compile(
    r"(wymagane|min\.?|minimum)\s+\d+\s*(lat|rok|miesi)\w*\s+doświadczeni|\d+\+?\s*years?\s+(of\s+)?experience"
    r"|doświadczenie\s+(jest\s+)?wymagane",
    re.I,
)


@dataclass(frozen=True)
class Thresholds:
    monthly_min: Decimal
    monthly_target: Decimal
    accommodation_bonus: Decimal
    meals_bonus: Decimal


def monthly_value(job: dict[str, Any], rate: Decimal, hours_per_week: Decimal, th: Thresholds) -> Decimal | None:
    if job.get("salary_min") is None or not job.get("salary_period") or not rate:
        return None
    value = to_monthly(Decimal(str(job["salary_min"])), job["salary_period"], hours_per_week) * rate
    acc = job.get("accommodation")
    if acc == "included":
        value += th.accommodation_bonus
    elif acc == "paid" and job.get("accommodation_cost") is not None and job.get("accommodation_cost_rate"):
        cost = Decimal(str(job["accommodation_cost"])) * Decimal(str(job["accommodation_cost_rate"]))
        per = job.get("accommodation_cost_period")
        value -= cost * (WEEKS_PER_MONTH if per == "week" else Decimal(30) if per == "day" else Decimal(1))
    if job.get("meals_included"):
        value += th.meals_bonus
    return value


def monthly_pln(job: dict[str, Any], rate: Decimal | None, hours_per_week: Decimal) -> Decimal | None:
    """Kwota miesięczna w zł z salary_min (zaokrąglona do 100) – ta sama, którą klient widzi na karcie."""
    if job.get("salary_min") is None or not job.get("salary_period") or not rate:
        return None
    value = to_monthly(Decimal(str(job["salary_min"])), job["salary_period"], hours_per_week) * rate
    return (value / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP) * 100


def pay_score(value: Decimal | None, th: Thresholds) -> Decimal:
    if value is None:
        return NO_SALARY_SCORE
    lo, hi = th.monthly_min, th.monthly_target
    if value < lo:
        s = Decimal("0.2") * max(value, Decimal(0)) / lo
    elif value < hi:
        s = Decimal("0.2") + Decimal("0.6") * (value - lo) / (hi - lo)
    else:
        s = Decimal("0.8") + Decimal("0.2") * min(Decimal(1), (value - hi) / hi)
    return s.quantize(Decimal("0.001"))


def quality_score(job: dict[str, Any]) -> Decimal:
    text = f"{job.get('title') or ''}\n{job.get('description') or ''}"
    s = Decimal(0)
    s += Decimal("0.25") if job.get("salary_min") is not None else 0
    s += Decimal("0.10") if job.get("city") else 0
    s += Decimal("0.10") if job.get("start_date") else 0
    s += Decimal("0.15") if job.get("accommodation") not in (None, "unknown") else 0
    s += Decimal("0.05") if len(job.get("description") or "") > 400 else 0
    langs = [str(x.get("lang", "")).lower() for x in (job.get("languages_required") or []) if isinstance(x, dict)]
    local_required = any(
        lang and not lang.startswith(("engels", "english", "angiel", "polsk", "polish")) for lang in langs
    )
    s += Decimal("0.0") if (local_required or LOCAL_LANG_REQUIRED.search(text)) else Decimal("0.20")
    if NO_EXPERIENCE.search(text):
        s += Decimal("0.15")
    elif not EXPERIENCE_REQUIRED.search(text):
        s += Decimal("0.07")
    return min(Decimal(1), s).quantize(Decimal("0.001"))


def verified_pl(j: dict) -> bool:
    """Czy oferta ma polski opis, który przeszedł kontrolę AI (content_tr.pl.check.ok)."""
    loc = (j.get("content_tr") or {}).get("pl") or {}
    return bool((loc.get("check") or {}).get("ok"))


def verified_requirements(j: dict) -> list[str]:
    """Wymagania z polskiego opisu, który przeszedł kontrolę (content_tr.pl)."""
    if not verified_pl(j):
        return []
    loc = j["content_tr"]["pl"]
    return [i for s in loc.get("sections") or [] if s.get("k") == "requirements" for i in s.get("items") or []]


# cytaty AI, które nie są kwalifikacją zawodową mimo werdyktu „required” (raport 22.12.2026: „Har førerkort
# klasse B”, „minimaal mbo werk- en denkniveau”, „Guide Certification (or willingness to obtain one)”)
NOT_QUALIFICATION = re.compile(
    r"(f[øo]rerkort|k[öo]rkort|f[üu]hrerschein|rijbewijs|driv\w*\s+licen[cs]e|prawo\s+jazdy|permis)\W+"
    r"(\w+\W+){0,2}B\b|\bB[-\s]?(k[öo]rkort|f[øo]rerkort|rijbewijs)|denkniveau|willingness|bereitschaft|vilje\s+til",
    re.I,
)


def vote_level(j: dict) -> tuple[str | None, dict[str, str | None]]:
    """Głosowanie D23 (21.12.2026): regex na oryginale, sprawdzony polski opis, AI-sędzia z cytatem.

    Głos AI: required z cytatem, który stoi w ogłoszeniu = some; preferred/none = none; required bez
    poprawnego cytatu = brak głosu. Większość 2 z 3 decyduje; brak większości (np. 1:1 przy dwóch głosach)
    = „some” (ostrożnie) i oferta trafia na listę rozbieżności. Bez głosu AI zwraca None (zostaje obecna reguła).
    """
    ai = j.get("ai_experience")
    if ai is None:
        return None, {}
    # reguły na oryginale: poziom z classify_full (tytuł „Senior”, lata, fachowiec) albo jawny wymóg z extract
    rule = j.get("_rule_level")
    regex_some = (rule is not None and rule != "none") or extract(j["title"], j.get("description")).experience
    # AI: wymagane doświadczenie ALBO wymagane kwalifikacje (dyplom, Abschluss, fagbrev) = nie „bez doświadczenia”
    # (próba 22.12: „Pflegehelfer/in SRK”, „Industrimekaniker / Sveiser” – experience none, ale kwalifikacja wymagana)
    required = ai == "required" or (
        j.get("ai_qualification") == "required" and not NOT_QUALIFICATION.search(j.get("ai_quote") or "")
    )
    votes: dict[str, str | None] = {
        "regex": "some" if regex_some else "none",
        "pl": ("some" if required_experience(verified_requirements(j)) else "none") if verified_pl(j) else None,
        "ai": ("some" if j.get("ai_quote_ok") else None) if required else "none",
    }
    given = [v for v in votes.values() if v]
    for level in ("some", "none"):
        if given.count(level) >= 2 or (len(given) == 1 and given[0] == level):
            return level, votes
    return "some", {**votes, "disputed": "1"}


def reclassify(j: dict, apply_votes: bool = False) -> tuple[str, str, list[str]]:
    """Klasyfikacja aktywnej oferty z bazy. Źródła z własnym kodem zawodu (Le Forem/DIMECO) zachowują swoją
    kategorię i poziom – chyba że ogłoszenie ma twarde blokery (wtedy: specialist).

    `apply_votes` (D23, po „Tak” właściciela – ai_budget.apply_votes): przy ocenie AI-sędziego etykieta prostej
    oferty (none/some) = większość z 3 głosów (`vote_level`) zamiast samych reguł."""
    tr = j.get("title_tr") or {}
    title_pl = tr.get("pl") if tr.get("src") == j["title"] else None
    level, cat, reqs = classify_full(
        j["title"], j.get("description"), {"categoryList": j.get("styrk") or []}, title_pl=title_pl
    )
    j["_rule_level"] = level
    verified = verified_requirements(j)
    if (
        level == "specialist"
        and title_pl
        and GENERIC_PL.search(title_pl.strip())
        and verified_pl(j)
        and not required_qualification(verified)
        and required_years(verified) < SENIOR_YEARS
    ):
        # ogólny tytuł („Pracownik produkcji…”) bez uprawnień i bez 5+ lat w sprawdzonych wymaganiach to prosta
        # praca, nawet gdy obcy tytuł brzmi zawodowo („Elektromonteur”, „Zimmerer”) – audyt 14.12
        level = "some" if required_experience(verified) else "none"
    if level != "specialist" and verified_pl(j):
        # sprawdzony polski opis rozstrzyga: „mile widziane doświadczenie” w obcym tekście dawało
        # „Z doświadczeniem” 169 ofertom (audyt 14.12), a „3 lata na stanowisku” bywało „Bez doświadczenia”
        level = "some" if required_experience(verified) else "none"
    if level == "none" and extract(j["title"], j.get("description")).experience:
        # polski opis AI pomijał wymóg („Du har tidigare erfarenhet av truckkörning” – próba AI 20.12): twardy,
        # jawny wymóg w oryginale wygrywa z polskim „brak”; „mile widziane” rozpoznaje extract (też bloki opcjonalne)
        level = "some"
    if level != "specialist" and required_degree(verified) and not (title_pl and SIMPLE_PL.search(title_pl.strip())):
        level = "specialist"  # „wykształcenie wyższe na poziomie magisterskim” to nie „Bez doświadczenia” (audyt 20.12)
    if level != "specialist" and required_trade_papers(verified, reqs):
        level = "specialist"  # „świadectwo instalatora rur”, „dyplom zawodowy elektromechanik” (audyt 24.12)
    if level != "specialist" and required_years(verified) >= SENIOR_YEARS:
        level = "specialist"  # „co najmniej 7 lat doświadczenia” to praca dla fachowca (audyt 14.12)
    if j.get("dimeco") and j.get("experience_level"):
        keep = "specialist" if level == "specialist" and reqs else j["experience_level"]
        return keep, j.get("category") or cat, reqs
    if level in ("none", "some"):
        voted, votes = vote_level(j)
        if voted:
            j["_votes"], j["_vote_disputed"] = votes, bool(votes.get("disputed"))
            if apply_votes:
                level = voted
    return level, cat, reqs


def job_facts(j: dict[str, Any]) -> dict[str, Any]:
    """Fakty do karty oferty + zdanie z ogłoszenia, z którego wzięliśmy stawkę."""
    facts = merge_source_fields(extract_facts(j.get("description")), j)
    quote = salary_quote(j)
    if quote:
        facts["salary_quote"] = quote
    return facts


AI_JUDGE_MODEL = "claude-haiku-5-5"  # werdykty AI-sędziego w model_verdicts (D23)


def _apply_votes(cur) -> bool:
    """Czy etykiety mają już iść za głosowaniem 2 z 3 (ai_budget.apply_votes – włącza właściciel po raporcie)."""
    cur.execute(
        "select exists (select 1 from information_schema.columns where table_schema = 'public'"
        " and table_name = 'ai_budget' and column_name = 'apply_votes')"
    )
    if not _first(cur.fetchone()):
        return False
    cur.execute("select apply_votes from public.ai_budget where id = 1")
    return bool(_first(cur.fetchone()))


def _first(row):
    if row is None:
        return None
    return next(iter(row.values())) if isinstance(row, dict) else row[0]


def score_jobs(conn, brand_slug: str = "pl", only_unscored: bool = False) -> int:
    """Przelicza oceny dla aktywnych ofert (pending/approved) wg progów marki i najnowszych kursów."""
    import psycopg
    from psycopg.types.json import Jsonb

    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(
            """select t.country, t.monthly_pln_min, t.monthly_pln_target, t.accommodation_bonus, t.meals_bonus
               from public.brand_pay_thresholds t join public.brands b on b.id = t.brand_id where b.slug = %s""",
            (brand_slug,),
        )
        ths = {
            r["country"]: Thresholds(
                Decimal(r["monthly_pln_min"]), Decimal(r["monthly_pln_target"]),
                Decimal(r["accommodation_bonus"]), Decimal(r["meals_bonus"]),
            )
            for r in cur.fetchall()
        }  # fmt: skip
        cur.execute(
            """select distinct on (from_currency) from_currency, rate from public.fx_rates
               where to_currency = 'PLN' order by from_currency, rate_date desc"""
        )
        rates = {r["from_currency"]: Decimal(r["rate"]) for r in cur.fetchall()}
        rates["PLN"] = Decimal(1)
        cur.execute("select country, hours_per_week from public.country_settings")
        hours = {r["country"]: Decimal(r["hours_per_week"]) for r in cur.fetchall()}
        apply_votes = _apply_votes(cur)
        cur.execute(
            "select j.*, r.payload -> 'categoryList' as styrk, r.payload ->> 'metiercodedimeco' as dimeco,"
            " v.experience as ai_experience, v.qualification as ai_qualification, v.quote_ok as ai_quote_ok,"
            " v.quote as ai_quote from public.jobs j"
            " left join public.raw_jobs r on r.id = j.raw_job_id"
            " left join public.model_verdicts v on v.job_id = j.id and v.model = %s"
            " where j.review_status in ('pending','approved')" + (" and j.pay_score is null" if only_unscored else ""),
            (AI_JUDGE_MODEL,),
        )
        jobs = cur.fetchall()

        updated = 0
        for j in jobs:
            th = ths.get(j["country"]) or ths.get("*")
            if th is None:
                continue
            rate = rates.get(j["salary_currency"] or "")
            j["accommodation_cost_rate"] = rates.get(j.get("accommodation_currency") or "")
            hpw = hours.get(j["country"], Decimal(40))
            val = monthly_value(j, rate, hpw, th) if rate else None
            level, cat, reqs = reclassify(j, apply_votes=apply_votes)
            tr = j.get("title_tr") or {}
            title_pl = tr.get("pl") if tr.get("src") == j["title"] else None
            langs = required_languages(verified_requirements(j)) or [
                x for x in (j.get("languages_required") or []) if isinstance(x, dict) and not x.get("inferred")
            ]
            known = {x.get("lang") for x in langs}
            langs = [*langs, *(x for x in label_languages(reqs) if x["lang"] not in known)]
            if lang := implied_language(j["country"], j["title"], title_pl, [x.get("lang", "") for x in langs]):
                langs = [*langs, {"lang": lang, "level": "komunikatywny", "inferred": True}]
                reqs = [*reqs, f"{lang} (prawdopodobnie wymagany – praca z klientem)"]
            isco = styrk_code({"categoryList": j.get("styrk") or []})
            segment, level, cat, sub = place(j["title"], level, cat, j.get("occupation"), title_pl, isco)
            cur.execute(
                "update public.jobs set pay_score = %s, quality_score = %s, experience_level = %s, category = %s,"
                " requirements = %s, segment = %s, subcategory = %s, monthly_pln = %s, facts = %s,"
                " application_deadline = coalesce(application_deadline, %s), city = coalesce(city, %s),"
                " languages_required = %s where id = %s",
                (
                    pay_score(val, th),
                    quality_score(j),
                    level,
                    cat,
                    reqs,
                    segment,
                    sub,
                    monthly_pln(j, rate, hpw),
                    Jsonb(job_facts(j)),
                    deadline_from_text(j.get("description")),
                    # agencje nie podają miasta w danych – z tytułu albo kodu pocztowego (skan 19.12.2026)
                    None if j.get("city") else city_from_text(j["title"], j.get("description"), j["country"]),
                    # języki z poziomem ze sprawdzonego polskiego opisu; bez niego to, co podało źródło (skan 19.12)
                    Jsonb(langs) if langs else None,
                    j["id"],
                ),
            )
            updated += 1
    conn.commit()
    return updated
