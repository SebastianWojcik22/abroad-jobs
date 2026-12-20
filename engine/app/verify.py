"""Weryfikacja oferty przed zatwierdzeniem (deterministycznie, bez LLM).

1. salary_quote(): zdanie z ogłoszenia, z którego wzięliśmy stawkę (dowód w panelu; klient widzi opis).
2. check_job(): lista powodów, dla których oferta NIE może być zatwierdzona automatycznie
   (w tym: opis w języku strony musi przejść kontrolę – app/localize.py).
   Pusta lista = oferta przechodzi. Kody tłumaczy panel (web/locales: check.<kod>).

Zasada projektu: zatwierdzamy tylko oferty ze stawką z ogłoszenia. Minimalna stawka branżowa
jest wyłącznie dodatkiem na karcie, nigdy powodem zatwierdzenia.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from app.classify import NOT_ADULT_JOB
from app.countries import title_country_mismatch
from app.fx.convert import to_monthly
from app.lang import needs_translation, pl_title, title_issues, untranslated_head
from app.localize import NO_AI, ai_scope, content_for, content_status, draft_issues
from app.sources.text import benefit_context, fix_broken_numbers, parse_salary, plausible_salary, scrub_contacts

QUOTE_MAX = 220
_BULLET = re.compile(r"^[\s•·*▪◦●○■□➢➤✓✔–—-]+")
_SENT_END = re.compile(r"(?<=[.!?])\s+(?=[A-ZĄĆĘŁŃÓŚŹŻÅÄÖÆØÜ„\"(])")
_WS = re.compile(r"[ \t\xa0 ]+")
_EMOJI = re.compile("[\U0001f000-\U0001faff\u2600-\u27bf\ufe0f\u200d]")
# kody kontroli (kolejność = kolejność w panelu)
_PAY_WORD = re.compile(
    r"wynagrodz|stawk|płac|zarob|salar|gehalt|lohn|loon|salaris|lön|lønn|løn|\bpay\b|wage|vergütung|rémunération", re.I
)
CHECKS = (
    "no_salary",
    "amount_mismatch",
    "title_vs_text",
    "salary_is_benefit",
    "implausible",
    "pay_too_high",
    "pay_low",
    "below_min_wage",
    "country_unsupported",
    "country_mismatch",
    "not_adult_job",
    "no_title",
    "title_not_job",
    "title_foreign",
    "title_style",
    "currency_odd",
    "no_pln",
    "range_wide",
    "no_link",
    "expired",
    "stale",
    "commission_pay",
    "duplicate",
    "spot_salary_missing",
    "no_pl_title",
    "no_pl_content",
    "pl_content_failed",
)
# blokują tylko nowe oferty; zatwierdzonych z tego powodu nie cofamy (opis i poprawiony tytuł dojdą w nocy)
SOFT_FAILS: frozenset[str] = frozenset()  # właściciel 12.2026: na stronie tylko oferty po pełnej kontroli
RANGE_MAX = Decimal("2.5")  # widełki szersze niż 2,5× = podejrzane (błąd odczytu albo „od-do” z różnych stanowisk)


def _norm(s: str) -> str:
    return _WS.sub(" ", s)


def amount_variants(x: Decimal | float | str) -> list[str]:
    """Zapisy kwoty spotykane w ogłoszeniach: 15.58 -> 15,58 / 15.58; 3000 -> 3000 / 3 000 / 3.000 / 3,000."""
    d = Decimal(str(x))
    out: list[str] = []
    if d == d.to_integral_value():
        n = int(d)
        s = str(n)
        out.append(s)
        if n >= 1000:
            grouped = f"{n:,}"
            out += [grouped, grouped.replace(",", "."), grouped.replace(",", " "), grouped.replace(",", "'")]
        out += [f"{n},00", f"{n}.00", f"{n},-"]
    else:
        q = d.quantize(Decimal("0.01")) if d.as_tuple().exponent < -2 else d  # type: ignore[operator]
        s = f"{q:f}"
        whole, frac = s.split(".")
        frac2 = frac.ljust(2, "0")
        for w in {whole, f"{int(whole):,}".replace(",", "."), f"{int(whole):,}".replace(",", " ")}:
            out += [f"{w},{frac}", f"{w}.{frac}", f"{w},{frac2}", f"{w}.{frac2}"]
    return list(dict.fromkeys(out))


def _find_amount(text: str, amount: Decimal | float | str) -> int | None:
    """Pozycja kwoty w tekście (jako osobnej liczby, nie fragmentu większej)."""
    for v in amount_variants(amount):
        for m in re.finditer(rf"(?<![\d.,'’]){re.escape(v)}(?![\d]|[.,]\d)", text):
            return m.start()
    return None


def _benefit_only(text: str, amount: Decimal) -> bool:
    """Kwota stawki stoi w ogłoszeniu wyłącznie przy diecie albo dodatku (np. „25,00 € diety za dzień”)."""
    hits = [
        (m.start(), m.end())
        for v in amount_variants(amount)
        for m in re.finditer(rf"(?<![\d.,'’]){re.escape(v)}(?![\d]|[.,]\d)", text)
    ]
    return bool(hits) and all(benefit_context(text, a, b) for a, b in hits)


def _sentence_at(text: str, pos: int) -> str:
    start = text.rfind("\n", 0, pos) + 1
    end = text.find("\n", pos)
    end = len(text) if end < 0 else end
    line = text[start:end]
    rel = pos - start
    # zdanie w obrębie wiersza
    cuts = [m.end() for m in _SENT_END.finditer(line)]
    s0 = max([c for c in cuts if c <= rel], default=0)
    s1 = min([c for c in cuts if c > rel], default=len(line))
    sent = line[s0:s1].strip()
    if s0 == 0:
        sent = _join_prev(text, start, sent)
    sent = _BULLET.sub("", _norm(_EMOJI.sub("", sent))).strip()
    if len(sent) > QUOTE_MAX:
        rel = sent.find(_norm(line[rel : rel + 8]).strip()) if line[rel : rel + 8].strip() else -1
        rel = max(rel, 0)
        a = max(0, rel - QUOTE_MAX // 2)
        b = min(len(sent), a + QUOTE_MAX)
        a = max(0, b - QUOTE_MAX)
        head = sent[a:b]
        if a > 0:
            head = "…" + head[head.find(" ") + 1 :]
        if b < len(sent):
            head = head[: head.rfind(" ")] + "…"
        sent = head
    return sent


def _join_prev(text: str, start: int, sent: str) -> str:
    """Dokleja wiersz wyżej, gdy zdanie jest rozbite („Wynagrodzenie:”, „od 17,” + „58 EUR”, „k” + „onkurencyjne”)."""
    for _ in range(3):
        if start <= 0:
            break
        prev_start = text.rfind("\n", 0, start - 1) + 1
        prev = text[prev_start : start - 1].strip()
        if not prev:
            break
        if len(prev) <= 2 and prev.isalpha():
            glue = ""
        elif prev.endswith(",") and prev[-2:-1].isdigit() and sent[:1].isdigit():
            glue = ""
        elif prev[-1] in ",–-" and len(prev) <= 80:
            glue = " "
        elif prev.endswith(":") and len(prev) <= 60 and len(sent) < 40:
            glue = " "
        elif (sent[:1].isdigit() or sent[:1] in "€£") and len(prev) <= 60 and _PAY_WORD.search(prev):
            glue = " "  # „konkurencyjne wynagrodzenie” + „70 000€ brutto rocznie”
        else:
            break
        sent = f"{prev}{glue}{sent}"
        start = prev_start
    return sent


def salary_quote(job: dict[str, Any]) -> dict[str, str] | None:
    """{"t": zdanie z opisu ogłoszenia, "src": "text"} albo None (stawka z tytułu lub z pola danych)."""
    if job.get("salary_min") is None:
        return None
    desc = fix_broken_numbers(job.get("description") or "")
    raw = (job.get("salary_raw_text") or "").strip()
    pos = None
    if raw and len(raw) >= 2:
        i = _norm(desc).find(_norm(raw))
        if i >= 0:
            pos = _map_norm_pos(desc, i)
    if pos is None:
        pos = _find_amount(desc, job["salary_min"])
    if pos is None:
        return None
    quote = scrub_contacts(_sentence_at(desc, pos)) or ""
    if len(quote) < 4:
        return None
    return {"t": quote, "src": "text"}


def _map_norm_pos(text: str, norm_pos: int) -> int:
    """Pozycja w tekście oryginalnym odpowiadająca pozycji w tekście ze zwiniętymi spacjami."""
    j = 0
    i = 0
    while i < len(text) and j < norm_pos:
        if _WS.match(text[i]):
            k = i
            while k < len(text) and _WS.match(text[k]):
                k += 1
            i = k
        else:
            i += 1
        j += 1
    return i


@dataclass(frozen=True)
class CheckContext:
    """Dane z bazy potrzebne do kontroli (progi w zł, minima branżowe, kursy, godziny)."""

    max_monthly_pln: dict[str, Decimal] = field(default_factory=dict)  # kraj lub '*'
    min_wages: dict[tuple[str, str], tuple[Decimal, str, str]] = field(default_factory=dict)  # (kraj, kat.)
    # minima regionalne (CH: kantony) – mają pierwszeństwo przed ogólnokrajowymi; klucz (kraj, kat., region)
    region_min_wages: dict[tuple[str, str, str], tuple[Decimal, str, str]] = field(default_factory=dict)
    # szacunek ze statystyki płac (BFS, SSB, SCB): (kraj, region, grupa) -> (p25, mediana, waluta, okres)
    wage_estimates: dict[tuple[str, str, str], tuple[Decimal, Decimal, str, str]] = field(default_factory=dict)
    kr_currency: dict[str, str] = field(default_factory=dict)  # kraj -> waluta „kr”
    hours: dict[str, Decimal] = field(default_factory=dict)
    currency: dict[str, str] = field(default_factory=dict)  # kraj -> waluta kraju (dozwolone: ta albo EUR)
    # kraje obsługiwane przez stronę (country_settings.is_enabled); puste = bez kontroli kraju
    countries: frozenset[str] = frozenset()
    # „niska stawka” w zł/mies. (Ustawienia: monthly_pln_min; kraj lub '*') – poniżej oferta czeka na ręczną ocenę
    min_monthly_pln: dict[str, Decimal] = field(default_factory=dict)
    today: date | None = None  # do kontroli terminu; None = bez kontroli
    require_content: bool = False  # kontrola ofert: opis w języku strony musi przejść kontrolę (app.localize)


def min_wage_for(job: dict[str, Any], ctx: CheckContext) -> tuple[Decimal, str, str] | None:
    """Oficjalne minimum dla oferty: najpierw region oferty (kanton), potem cały kraj."""
    key = (job.get("country") or "", job.get("category") or "")
    if job.get("region"):
        hit = ctx.region_min_wages.get((*key, job["region"]))
        if hit:
            return hit
    return ctx.min_wages.get(key)


def part_time(job: dict[str, Any]) -> bool:
    """Oferta na część etatu (fakty z ogłoszenia: harmonogram „part”)."""
    sched = (job.get("facts") or {}).get("schedule") or []
    return any(isinstance(x, dict) and x.get("k") == "part" for x in sched)


def estimate_for(job: dict[str, Any], ctx: CheckContext) -> tuple[Decimal, Decimal, str, str] | None:
    """Szacunek dla oferty z ustaloną grupą zawodu (app.occupation): region oferty, potem cały kraj."""
    occ = job.get("occupation")
    if not occ or part_time(job):
        return None  # szacunek jest dla pełnego etatu – przy części etatu zawyżałby zarobki
    country = job.get("country") or ""
    return ctx.wage_estimates.get((country, job.get("region") or "", occ)) or ctx.wage_estimates.get((country, "", occ))


_NET = re.compile(r"\bnett?o\b|\bnet\b|na rękę|after tax|nach steuern|na hand", re.IGNORECASE)


def _is_net(job: dict[str, Any], title: str, raw: str) -> bool:
    q = salary_quote(job)
    return bool(_NET.search(" ".join([title, raw, q["t"] if q else ""])))


def _ranges_overlap(a: tuple[Decimal, Decimal], b: tuple[Decimal, Decimal]) -> bool:
    return a[0] <= b[1] and b[0] <= a[1]


def _day(x: Any) -> date | None:
    if isinstance(x, datetime):
        return x.date()
    if isinstance(x, date):
        return x
    if isinstance(x, str) and len(x) >= 10:
        try:
            return date.fromisoformat(x[:10])
        except ValueError:
            return None
    return None


def _expired(job: dict[str, Any], today: date) -> bool:
    days = [_day(job.get("application_deadline")), _day(job.get("expires_at"))]
    return any(d is not None and d < today for d in days)


# sprzedaż za prowizję / od drzwi do drzwi: kwota w ogłoszeniu to „możliwe zarobki”, nie pensja (audyt 14.12.2026:
# ABMARKETING, NO, „42 000 kr”)
COMMISSION = re.compile(
    r"provisjons?basert|basert\s+på\s+provisjon|kun\s+provisjon|provisionsbaser|endast\s+provision|provisionsbasis"
    r"|provisjons(modell|lønn)|provisions(modell|lön|lohn)|commissiemodel|dør(team|salg)|dörrförsälj|haustürverkauf"
    r"|nur\s+(auf|gegen)\s+provision|auf\s+provisionsbasis|commission[\s-]+(only|based|basis)|on\s+commission"
    r"|op\s+provisiebasis|provisiebasis|prowizyjn|dør[\s-]+til[\s-]+dør|dörr[\s-]+till[\s-]+dörr|door[\s-]+to[\s-]+door"
    r"|von\s+tür\s+zu\s+tür|haustürgeschäft|porte[\s-]+à[\s-]+porte|deur[\s-]+aan[\s-]+deur",
    re.I,
)
STALE_DAYS = 365  # ogłoszenie opublikowane ponad rok temu – „wieczne” ogłoszenie agencji, nie aktualny wakat


def commission_pay(job: dict[str, Any]) -> bool:
    return bool(COMMISSION.search(f"{job.get('title') or ''}\n{job.get('description') or ''}"))


def check_job(job: dict[str, Any], ctx: CheckContext) -> list[str]:
    """Powody blokujące automatyczne zatwierdzenie (puste = OK)."""
    fails: list[str] = []
    title = (job.get("title") or "").strip()
    if len(title) < 4:
        fails.append("no_title")
    if title and needs_translation(job):  # obcy tytuł bez polskiej wersji nie trafia do klientów
        fails.append("no_pl_title")
    elif title:  # tytuł, który zobaczy klient: nazwa stanowiska, po polsku, bez krzyku i stawki
        fails += title_issues(pl_title(job) or title)
        if (
            pl_title(job)
            and untranslated_head(pl_title(job), title, job.get("description"))
            and "title_foreign" not in fails
        ):
            fails.append("title_foreign")  # „Butikschef”, „Overlege w onkologii” – stanowisko nieprzetłumaczone
    if "job_url" in job or "apply_url" in job:
        if not (job.get("apply_url") or job.get("job_url")):
            fails.append("no_link")
    if ctx.today is not None and _expired(job, ctx.today):
        fails.append("expired")
    pub = _day(job.get("published_at"))
    if ctx.today is not None and pub is not None and (ctx.today - pub).days > STALE_DAYS:
        fails.append("stale")
    if commission_pay(job):
        fails.append("commission_pay")
    # kraj pracy (19.12.2026: „Norwegia, 6 000 zł”, a praca na Cyprze)
    country = job.get("country") or ""
    if ctx.countries and country not in ctx.countries:
        fails.append("country_unsupported")
    if NOT_ADULT_JOB.search(title) or NOT_ADULT_JOB.search(pl_title(job) or ""):
        fails.append("not_adult_job")  # praktyki, nauka zawodu, praca dyplomowa, służba cywilna (audyt CH 20.12)
    if title_country_mismatch(title, country) or title_country_mismatch(pl_title(job), country):
        fails.append("country_mismatch")
    # specjalista bez sygnału prostej pracy: bez opisu AI (20.12.2026), karta z naszych pól
    if ctx.require_content and ai_scope(job) != NO_AI:
        st = content_status(job)
        if st == "missing":
            fails.append("no_pl_content")
        elif st == "failed":
            fails.append("pl_content_failed")
        elif draft_issues(job, content_for(job) or {}):  # kontrola w kodzie powtarzana codziennie
            fails.append("pl_content_failed")
    smin, cur, per = job.get("salary_min"), job.get("salary_currency"), job.get("salary_period")
    if smin is None or not cur or not per:
        # bez stawki: tylko gdy jest oficjalne minimum dla kraju i branży (strona pokazuje je z dopiskiem,
        # że stawki nie podano); inaczej oferta nie trafia na stronę
        if min_wage_for(job, ctx) is None and estimate_for(job, ctx) is None:
            fails.append("no_salary")
        return fails
    smin = Decimal(str(smin))
    smax = Decimal(str(job["salary_max"])) if job.get("salary_max") is not None else smin
    desc = fix_broken_numbers(job.get("description") or "")
    raw = (job.get("salary_raw_text") or "").strip()

    # kwota musi stać w ogłoszeniu (opis, tytuł albo pole „wynagrodzenie”); bez tekstu = dane z API pracodawcy
    if raw or desc:
        haystack = f"{title}\n{desc}\n{raw}"
        if _find_amount(haystack, smin) is None:
            fails.append("amount_mismatch")

    # kwota stawki to w ogłoszeniu dieta albo dodatek, a nie wynagrodzenie (błąd odczytu przy pobraniu)
    if desc and _benefit_only(f"{title}\n{desc}", smin):
        fails.append("salary_is_benefit")

    # stawka w tytule sprzeczna ze stawką w opisie (agencje lubią zawyżać tytuł)
    # (kwota z tytułu obecna też w opisie = spójne, np. stawka rosnąca 14,96 → 15,69 €)
    in_title = _find_amount(title, smin) is not None
    if in_title and desc and _find_amount(desc, smin) is None:
        d = parse_salary(desc, ctx.kr_currency.get(job.get("country") or ""))
        if d and d.currency == cur and d.period == per:
            if not _ranges_overlap((smin, smax), (d.min, d.max or d.min)):
                fails.append("title_vs_text")

    if smax < smin or not plausible_salary(smin, cur, per):
        fails.append("implausible")
    elif smin > 0 and smax > smin * RANGE_MAX:
        fails.append("range_wide")

    # stawka musi dać się przeliczyć na złotówki; waluta = waluta kraju albo EUR (PLN za granicą = pomyłka)
    if ctx.currency and cur not in {ctx.currency.get(country), "EUR"}:
        fails.append("currency_odd")
    if "monthly_pln" in job and job.get("monthly_pln") is None:
        fails.append("no_pln")

    mp = job.get("monthly_pln")
    cap = ctx.max_monthly_pln.get(job.get("country") or "") or ctx.max_monthly_pln.get("*")
    if mp is not None and cap is not None and Decimal(str(mp)) > cap:
        fails.append("pay_too_high")
    # niska stawka jak na kraj (np. 6 000 zł – tyle co w Polsce): nie odrzucamy, oferta czeka na ręczną ocenę
    # w panelu (może mieć inne zalety); zatwierdzenie ręczne zostaje (review_manual)
    low = ctx.min_monthly_pln.get(country) or ctx.min_monthly_pln.get("*")
    if mp is not None and low is not None and Decimal(str(mp)) < low:
        fails.append("pay_low")

    # minimum jest brutto – kwot netto (często po potrąceniu zakwaterowania) z nim nie porównujemy
    mw = min_wage_for(job, ctx)
    if mw and mw[1] == cur and not _is_net(job, title, raw):
        hpw = ctx.hours.get(job.get("country") or "", Decimal(40))
        try:
            mine = to_monthly(smin, per, hpw)
            floor = to_monthly(mw[0], mw[2], hpw)
        except (KeyError, ValueError, ArithmeticError):
            mine = floor = None
        if mine is not None and floor is not None and mine < floor * Decimal("0.9"):
            fails.append("below_min_wage")
    return fails
