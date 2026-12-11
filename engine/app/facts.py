# ruff: noqa: E501  (tabele wzorców – czytelniej w jednej linii)
"""Fakty z ogłoszenia do karty oferty (deterministycznie, bez LLM): dodatki, grafik, umowa, start, termin.

Zasada projektu: tylko to, co stoi w tekście ogłoszenia. Czego nie ma – nie zgadujemy (karta pokazuje
„brak informacji”). Wynik to kody (teksty wyświetla web z locales) + surowe kwoty/daty z ogłoszenia.

  {"benefits": [{"k": "diet", "v": "7,50 €/h"}, {"k": "overtime", "v": "25%"}, ...],
   "schedule": [{"k": "hours", "v": "40"}, {"k": "shifts", "v": "3"}, {"k": "night"}, ...],
   "contract": {"k": "employment", "c": "DE"} | {"k": "permanent"} | ... | None,
   "start": {"k": "asap"} | {"k": "date", "v": "2027-01-15"} | {"k": "month", "v": 1, "y": 2027} | None}
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

RX = lambda p: re.compile(p, re.I)  # noqa: E731

AMOUNT = r"(\d{1,3}(?:[.,]\d{1,2})?)\s*(?:€|eur\w*)"
# kontekst, w którym „dodatek” nie jest dodatkiem (płaci pracownik / brak)
NEGATIVE = RX(
    r"pokrywa\s+pracownik|we\s+własnym\s+zakresie|na\s+własny\s+koszt|płaci\s+pracownik|nie\s+zapewnia|brak\s+|bez\s+"
)

PER = [
    (
        RX(
            r"^\W{0,3}(?:netto\s+|brutto\s+)?(?:/|za|na|do)\s*(?:każd\w+\s+)?(?:przepracowan\w+\s+)?(godz|h\b|hour|stund|uur|time)"
        ),
        "h",
    ),
    (
        RX(
            r"^\W{0,3}(?:netto\s+|brutto\s+)?(?:/|za|na|do)\s*(?:każd\w+\s+)?(?:przepracowan\w+\s+)?(dzie|dni|day|tag|dag)"
        ),
        "day",
    ),
    (RX(r"^\W{0,3}(?:netto\s+|brutto\s+)?(?:dzienn|daily|täglich)"), "day"),
    (RX(r"^\W{0,3}(?:netto\s+|brutto\s+)?(?:godzinow|hourly|stündlich)"), "h"),
    (RX(r"^\W{0,3}(?:netto\s+|brutto\s+)?(?:/|za|na)\s*(tydz|tydzień|week|woche|uke|vecka)"), "week"),
]

BENEFITS: list[tuple[str, re.Pattern[str]]] = [
    (
        "shift",
        RX(
            r"dodat\w+\s+(?:za\s+)?(?:pracę\s+)?(?:w\s+)?(?:system\w*\s+)?zmianow|dodatki\s+za\s+system\s+zmianowy|ploegentoeslag|skifttillegg|ob-tillägg|schichtzulage|shift\s+allowance"
        ),
    ),
    (
        "holiday",
        RX(
            r"dodat\w+\s+(?:wakacyjn|urlopow)|vakantiegeld|feriepenger|semesterersättning|urlaubsgeld|holiday\s+allowance"
        ),
    ),
    (
        "meals",
        RX(
            r"(?:darmow\w+|bezpłatn\w+|ciepł\w+|zapewnion\w+|dofinansowan\w+)\s+(?:\w+\s+)?(?:posił|obiad|wyżywien)|stołówk|wyżywienie\s+(?:zapewnione|w\s+cenie|gratis)|free\s+meals?|kantine\b|gratis\s+lunsj"
        ),
    ),
    (
        "transport",
        RX(
            r"transport\s+(?:do|z)\s+(?:i\s+z\s+)?(?:pracy|miejsca\s+pracy|zakładu)|dojazd\w*\s+do\s+pracy\s+(?:zapewnion|opłacon|organizowan|bezpłatn)|(?:bezpłatn\w+|darmow\w+|zapewnion\w+|firmow\w+)\s+(?:transport|dojazd)|samoch[óo]d\w*\s+(?:służbow|firmow)|auto\s+(?:służbowe|firmowe)|firmabil|tjänstebil|firmenwagen"
        ),
    ),
    ("fuel", RX(r"dodat\w+\s+paliwow|zwrot\w*\s+(?:koszt\w+\s+)?(?:paliwa|dojazd|przejazd)|kilometergeld|fahrtkosten")),
    (
        "clothing",
        RX(
            r"odzież\w*\s+(?:robocz|ochronn)|ubrani\w+\s+robocz|arbeitskleidung|arbeidstøy|arbetskläder|werkkleding|workwear"
        ),
    ),
    (
        "weekly_pay",
        RX(
            r"wypłat\w+\s+(?:w\s+systemie\s+)?tygodniow|tygodniow\w+\s+wypłat|wypłacan\w+\s+(?:w\s+systemie\s+)?(?:co\s+tydzień|tygodniow)|weekly\s+pay|wekelijks\s+(?:uitbetaald|loon)"
        ),
    ),
    ("bonus", RX(r"\bpremi[aei]\b|\bpremie\b|\bbonus(?:y|es)?\b|\bbonusse\b|prämie")),
    ("paid_leave", RX(r"płatn\w+\s+urlop|urlop\s+płatn|paid\s+(?:holiday|leave|vacation)|bezahlter\s+urlaub")),
    (
        "insurance",
        RX(
            r"ubezpieczeni\w+\s+(?:zdrowotn|dla\s+pracownik|na\s+życie|grupow)|prywatn\w+\s+opiek\w+\s+medyczn|health\s+insurance"
        ),
    ),
    ("trips_home", RX(r"zjazd\w*\s+do\s+polski|regularn\w+\s+zjazd|przejazd\w*\s+do\s+polski\s+(?:opłacon|zapewnion)")),
]

DIET = [
    RX(AMOUNT + r"\s*(?:netto\s+|brutto\s+)?(?:nieopodatkowan\w+\s+)?(?:diet\w*|dodat\w+\s+dietow\w*)"),
    RX(
        r"(?:diet\w*|dodat\w+\s+dietow\w*)(?:\s+(?:w\s+wysokości|netto|brutto|nieopodatkowan\w+|dzienn\w*|godzinow\w*|do|\(|:|–|-))*\s*(?:ok\.\s*)?"
        + AMOUNT
    ),
]
OVERTIME = [RX(r"(\d{2,3})\s*%\s*(?:za\s+)?nadgodzin"), RX(r"nadgodzin\w*[^.\n]{0,25}?\+?\s*(\d{2,3})\s*%")]
OVERTIME_ANY = RX(
    r"płatne\s+nadgodziny|możliwość\s+(?:pracy\s+w\s+)?nadgodzin|nadgodziny\s+(?:płatne|dostępne)|overtime\s+(?:paid|available)|überstunden"
)

HOURS = [
    RX(
        r"(\d{2}(?:[.,]5)?)(?:\s*[-–]\s*(\d{2}))?\s*(?:godz\w*\.?|h)\s*(?:pracy\s+)?(?:tygodniowo|w\s+tygodniu|na\s+tydzień|/\s*tydz|/\s*tydzień|tyg\.)"
    ),
    RX(r"(\d{2}(?:[.,]5)?)\s*(?:timer|t)\s*(?:per|i|/)\s*(?:uke|veckan?|vecka)"),
    RX(r"(\d{2}(?:[.,]5)?)\s*(?:stunden|std\.?)\s*(?:pro|/|in\s+der|die)\s*woche"),
    RX(r"(\d{2})\s*(?:uur|uren)\s*(?:per|p/|/)\s*week"),
    RX(r"(\d{2})\s*hours?\s*(?:per|a|/)\s*week"),
    RX(r"(?:tydzie\w*|tydz\.?|week)\s+przy\s+(\d{2})\s*godzin"),
]
SHIFTS_N = [
    (RX(r"(?:system\w*\s+)?(?:dwu|2[- ]?)zmianow\w*|2\s+zmiany|dwie\s+zmiany|2[- ]schicht|tofskift|2-ploegen"), "2"),
    (RX(r"(?:system\w*\s+)?(?:trzy|3[- ]?)zmianow\w*|3\s+zmiany|trzy\s+zmiany|3[- ]schicht|treskift|3-ploegen"), "3"),
    (RX(r"(?:system\w*\s+)?(?:cztero|4[- ]?)zmianow\w*|4\s+zmiany|4[- ]schicht|4-ploegen"), "4"),
]
SHIFT_ANY = RX(
    r"prac\w+\s+zmianow|system\w*\s+zmianow|na\s+zmiany|schichtarbeit|skiftarbeid|skiftarbete|ploegendienst|shift\s+work"
)
NIGHT = RX(
    r"zmian\w*\s+nocn|nocn\w+\s+zmian|prac\w+\s+w\s+nocy|nocki|nachtschicht|nattskift|nachtdienst|night\s+shifts?"
)
WEEKEND = RX(
    r"(?:prac\w+|również|także|też|w\s+tym)\s+w\s+(?:weekend|sobot|niedziel)|soboty\s+i\s+niedziele|wochenendarbeit|helgearbeid|helgarbete|weekend\s+work"
)
WEEKDAYS = RX(
    r"(?:od\s+)?poniedział\w*\s*[-–do]+\s*piąt\w*|pon\.?\s*[-–]\s*pt\.?|montag\s*(?:bis|-)\s*freitag|mandag\s*[-–til]+\s*fredag|maandag\s*(?:t/m|tot)\s*vrijdag|monday\s*(?:to|-)\s*friday"
)
FULL = RX(r"pełn\w+\s+(?:wymiar\w*\s+)?etat|cały\s+etat|\bheltid|\bvollzeit|\bfull[- ]?time|\bvoltijd")
PART = RX(r"(?:pół|część|niepełn\w+)\s+etat|\bdeltid|\bteilzeit|\bpart[- ]?time|\bdeeltijd")

COUNTRY_ADJ = {
    "niemieck": "DE",
    "holendersk": "NL",
    "niderlandzk": "NL",
    "belgijsk": "BE",
    "norwesk": "NO",
    "szwedzk": "SE",
    "duńsk": "DK",
    "austriack": "AT",
    "szwajcarsk": "CH",
    "islandzk": "IS",
    "francusk": "FR",
    "fińsk": "FI",
    "czesk": "CZ",
    "luksembursk": "LU",
    "irlandzk": "IE",
    "polsk": "PL",
}
ADJ = "(" + "|".join(COUNTRY_ADJ) + r")\w*"
EMPLOYMENT_C = [
    RX(ADJ + r"\s+umow\w+\s+o\s+prac"),
    RX(r"umow\w+\s+o\s+prac\w*\s+(?:z\s+)?" + ADJ),
    RX(r"(?:zatrudnienie|umow\w+)\s+na\s+(?:warunkach\s+)?" + ADJ),
    RX(r"(?:zatrudnienie|umow\w+)\s+na\s+" + ADJ + r"\s+warunkach"),
]
EMPLOYMENT = RX(
    r"umow\w+\s+o\s+prac|employment\s+contract|arbeitsvertrag|arbeidskontrakt|anställningsavtal|arbeidsovereenkomst"
)
CONTRACTS = [
    ("b2b", RX(r"\bb2b\b")),
    ("mandate", RX(r"umow\w+\s+zleceni")),
    (
        "permanent",
        RX(
            r"czas\s+nieokreślon|fast\s+(?:stilling|ansettelse|anställning|jobb)|tillsvidare|festanstellung|unbefristet|vast\s+contract|vaste\s+aanstelling|permanent\s+(?:contract|position|role)"
        ),
    ),
    (
        "seasonal",
        RX(
            r"prac\w+\s+sezonow|sezonow\w+\s+prac|sesongarbeid|säsongsarbete|saisonarbeit|seizoenswerk|seasonal\s+(?:work|job)"
        ),
    ),
    (
        "temporary",
        RX(
            r"czas\s+określon|umow\w+\s+tymczasow|vikariat|midlertidig|visstid|vikariat|befristet|tijdelijk\s+contract|temporary\s+(?:contract|position)"
        ),
    ),
]

ASAP = RX(
    r"od\s+zaraz|od\s+(?:razu|już)|start\s+(?:od\s+)?(?:zaraz|natychmiast)|jak\s+najszybciej|\basap\b|as\s+soon\s+as\s+possible|ab\s+sofort|\bsofort\b|omgående|snarest|snarast|zo\s+snel\s+mogelijk|per\s+direct|immediately|immediate\s+start"
)
MONTHS_PL = {
    "stycz": 1,
    "lut": 2,
    "mar": 3,
    "kwie": 4,
    "maj": 5,
    "czerw": 6,
    "lip": 7,
    "sierp": 8,
    "wrze": 9,
    "paźdz": 10,
    "pazdz": 10,
    "listop": 11,
    "grud": 12,
}
START_MONTH = RX(
    r"(?:od|start\w*\s+(?:od|w)?|początek|rozpoczęcie\s+(?:pracy\s+)?(?:od|w)?)\s+(stycz\w*|lut\w*|mar\w*|kwie\w*|maj\w*|czerw\w*|lip\w*|sierp\w*|wrze\w*|paźdz\w*|pazdz\w*|listop\w*|grud\w*)(?:\s+(20\d{2}))?"
)
DATE = r"(\d{1,2})[./-](\d{1,2})[./-](20\d{2}|\d{2})\b|(20\d{2})-(\d{2})-(\d{2})"
START_DATE = RX(
    r"(?:start\w*|rozpoczęcie|od\s+dnia|data\s+rozpoczęcia|tiltredelse|tillträde|beginn|startdatum|start\s+date)\W{0,12}(?:od\s+)?(?:"
    + DATE
    + ")"
)
DEADLINE = RX(
    r"(?:ważn\w+\s+do|aplikuj\s+do|aplikacje\s+(?:przyjmujemy\s+)?do|termin\s+(?:składania|nadsyłania|przyjmowania)\s+\w+|zgłoszenia\s+(?:przyjmujemy\s+)?do|søknadsfrist|sista\s+ansökningsdag|ansök\s+senast|bewerbungsfrist|bewerbung\s+bis|bewerben\s+bis|sollicit\w+\s+(?:vóór|voor|tot)|reageren\s+(?:vóór|voor|tot)|deadline|apply\s+by|closing\s+date|application\s+deadline)"
    r"\W{0,12}(?:dnia\s+)?(?:" + DATE + ")"
)


def _lines(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def _neg_after(line: str, end: int) -> bool:
    return bool(NEGATIVE.search(line[end : end + 45]))


def _amount(v: str) -> str:
    return v.replace(".", ",")


def _per(rest: str) -> str | None:
    for rx, per in PER:
        if rx.search(rest):
            return per
    return None


def _to_date(m: re.Match[str], offset: int) -> date | None:
    g = m.groups()[offset : offset + 6]
    try:
        if g[0]:
            y = int(g[2]) if len(g[2]) == 4 else 2000 + int(g[2])
            return date(y, int(g[1]), int(g[0]))
        if g[3]:
            return date(int(g[3]), int(g[4]), int(g[5]))
    except ValueError:
        return None
    return None


def deadline_from_text(text: str | None, today: date | None = None) -> date | None:
    """Termin aplikacji podany w ogłoszeniu (tylko przyszły i nie dalej niż rok – inaczej to nie termin)."""
    today = today or date.today()
    for m in DEADLINE.finditer(text or ""):
        d = _to_date(m, 0)
        if d and today <= d <= date(today.year + 1, today.month, min(today.day, 28)):
            return d
    return None


def merge_source_fields(facts: dict[str, Any], job: dict[str, Any]) -> dict[str, Any]:
    """Uzupełnia fakty polami, które źródło podało w danych strukturalnych (typ umowy, sezon, data startu)."""
    ct = job.get("contract_type")
    keys = {s["k"] for s in facts["schedule"]}
    if ct in ("full_time", "part_time") and not keys & {"full", "part"}:
        facts["schedule"].append({"k": "full" if ct == "full_time" else "part"})
    if facts["contract"] is None and (ct in ("seasonal", "temporary") or job.get("seasonality")):
        facts["contract"] = {"k": "temporary" if ct == "temporary" else "seasonal"}
    sd = job.get("start_date")
    if sd and (facts["start"] is None or facts["start"]["k"] == "asap"):
        facts["start"] = {"k": "date", "v": sd.isoformat() if hasattr(sd, "isoformat") else str(sd)}
    return facts


def extract_facts(text: str | None, today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    text = text or ""
    lines = _lines(text)
    benefits: list[dict[str, str]] = []
    have: set[str] = set()

    def add(k: str, v: str | None = None) -> None:
        if k in have:
            return
        have.add(k)
        benefits.append({"k": k, "v": v} if v else {"k": k})

    # dieta (z kwotą i okresem, gdy podane)
    for ln in lines:
        for rx in DIET:
            if m := rx.search(ln):
                inner = m.group(0).lower()
                per = _per(ln[m.end() : m.end() + 45]) or (
                    "h" if "godzinow" in inner else "day" if "dzienn" in inner else None
                )
                add("diet", f"{_amount(m.group(1))} €" + (f"/{per}" if per else ""))
                break
        if "diet" in have:
            break
    if "diet" not in have and any(re.search(r"\bdiet[yaęe]?\b|dodat\w+\s+dietow", ln, re.I) for ln in lines):
        add("diet")
    for ln in lines:
        for rx in OVERTIME:
            if m := rx.search(ln):
                add("overtime", f"{m.group(1)}%")
                break
    if "overtime" not in have and any(OVERTIME_ANY.search(ln) for ln in lines):
        add("overtime")
    for k, rx in BENEFITS:
        for ln in lines:
            if (m := rx.search(ln)) and not _neg_after(ln, m.end()):
                add(k)
                break

    schedule: list[dict[str, str]] = []
    for ln in lines:
        for rx in HOURS:
            if m := rx.search(ln):
                lo = m.group(1).replace(",", ".")
                hi = m.group(2) if m.lastindex and m.lastindex >= 2 else None
                if 10 <= float(lo) <= 72:
                    schedule.append({"k": "hours", "v": f"{lo}–{hi}" if hi else lo})
                break
        if schedule:
            break
    shifts = next((n for rx, n in SHIFTS_N if any(rx.search(ln) for ln in lines)), None)
    if shifts:
        schedule.append({"k": "shifts", "v": shifts})
    elif any(SHIFT_ANY.search(ln) for ln in lines):
        schedule.append({"k": "shift"})
    for k, rx in (("night", NIGHT), ("weekend", WEEKEND), ("weekdays", WEEKDAYS)):
        if any(rx.search(ln) for ln in lines):
            schedule.append({"k": k})
    if any(PART.search(ln) for ln in lines):
        schedule.append({"k": "part"})
    elif any(FULL.search(ln) for ln in lines):
        schedule.append({"k": "full"})

    contract: dict[str, str] | None = None
    for rx in EMPLOYMENT_C:
        if m := rx.search(text):
            c = _adj(m.group(1))
            contract = {"k": "employment", "c": c} if c else {"k": "employment"}
            break
    if contract is None:
        for k, rx in CONTRACTS:
            if rx.search(text):
                contract = {"k": k}
                break
    if contract is None and EMPLOYMENT.search(text):
        contract = {"k": "employment"}

    start: dict[str, Any] | None = None
    if m := START_DATE.search(text):
        d = _to_date(m, 0)
        if d and d >= today:
            start = {"k": "date", "v": d.isoformat()}
    if start is None and (m := START_MONTH.search(text)):
        mon = next(v for p, v in MONTHS_PL.items() if m.group(1).lower().startswith(p))
        year = int(m.group(2)) if m.group(2) else (today.year if mon >= today.month else today.year + 1)
        start = {"k": "month", "v": mon, "y": year}
    if start is None and ASAP.search(text):
        start = {"k": "asap"}

    return {"benefits": benefits[:8], "schedule": schedule, "contract": contract, "start": start}


def _adj(word: str) -> str | None:
    w = word.lower()
    return next((c for p, c in COUNTRY_ADJ.items() if w.startswith(p)), None)
