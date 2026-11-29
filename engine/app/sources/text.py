"""Narzędzia tekstowe: HTML -> tekst, pola z etykietami, deterministyczne parsowanie stawek.

Parsowanie jest celowo konserwatywne: jeśli nie mamy pewności, zwracamy None (zasada: nie zgadujemy).
"""

from __future__ import annotations

import html as html_lib
import re
from dataclasses import dataclass
from decimal import Decimal

_DROP = re.compile(r"<(script|style|noscript|svg|header|footer|nav)\b.*?</\1>", re.S | re.I)
_TAG = re.compile(r"<[^>]+>")


def html_to_text(html: str) -> str:
    """HTML -> tekst z zachowaniem podziału na linie (jedna linia na element)."""
    t = _DROP.sub("\n", html)
    t = re.sub(r"<br\s*/?>|</(p|div|li|h[1-6]|tr|dt|dd)>", "\n", t, flags=re.I)
    t = _TAG.sub("\n", t)
    t = html_lib.unescape(t).replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in t.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def trim_text(text: str, start: list[str] | None = None, end: list[str] | None = None) -> str:
    """Wycina treść oferty: od pierwszej linii zaczynającej się znacznikiem `start` do pierwszego `end`.

    Brak znacznika = brak cięcia z tej strony (bezpieczniej mieć za dużo niż zgubić treść).
    """
    lines = text.splitlines()
    lo, hi = 0, len(lines)
    if start:
        lo = next((i for i, ln in enumerate(lines) if any(ln.startswith(m) for m in start)), 0)
    if end:
        hi = next((i for i, ln in enumerate(lines) if i > lo and any(ln.startswith(m) for m in end)), hi)
    return "\n".join(lines[lo:hi])


def extract_labeled(text: str, labels: dict[str, str]) -> dict[str, str]:
    """Pola w stylu 'Lokalizacja:' + wartość w tej samej lub następnej linii.

    labels: {nazwa_pola: etykieta}, np. {"city": "Lokalizacja"}.
    """
    lines = text.splitlines()
    out: dict[str, str] = {}
    for field, label in labels.items():
        pat = re.compile(rf"^{re.escape(label)}\s*:?\s*(.*)$", re.I)
        for i, ln in enumerate(lines):
            m = pat.match(ln)
            if not m:
                continue
            value = m.group(1).strip() or (lines[i + 1].strip() if i + 1 < len(lines) else "")
            if value:
                out[field] = value
                break
    return out


@dataclass(frozen=True)
class ParsedSalary:
    min: Decimal
    max: Decimal | None
    currency: str
    period: str  # hour/day/week/month/year
    type: str  # gross/net/unknown
    raw: str


_CUR = {
    "€": "EUR",
    "eur": "EUR",
    "euro": "EUR",
    "zł": "PLN",
    "pln": "PLN",
    "nok": "NOK",
    "sek": "SEK",
    "dkk": "DKK",
    "chf": "CHF",
    "isk": "ISK",
    "kr": None,
}
_NUM = r"\d{1,3}(?:[ .]\d{3})*(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"
_SAL = re.compile(
    rf"(?P<c1>€|eur|euro|zł|pln|nok|sek|dkk|chf|isk)?\s*(?P<a>{_NUM})\s*(?:[-–]\s*(?P<b>{_NUM}))?\s*"
    rf"(?P<c2>€|euro|eur|zł|pln|nok|sek|dkk|chf|isk|kronor|kr|:-)?",
    re.I,
)
_PERIOD = [
    (
        re.compile(
            r"/\s*h\b|za\s+godz|na\s+godz|godzin|per\s+hour|/hour|hourly|stunde|/std|/\s*tim|i\s+timmen|per\s+timme|timlön|timme|per\s+time\b|i\s+timen|timelønn|kr/t\b",
            re.I,
        ),
        "hour",
    ),
    (
        re.compile(
            r"/\s*mies|miesi|per\s+month|monat|/month|monthly|/\s*mån|i\s+månaden|per\s+månad|månadslön|per\s+måned|i\s+måneden|månedslønn",
            re.I,
        ),
        "month",
    ),
    (re.compile(r"tydz|tygodn|per\s+week|/week|woche", re.I), "week"),
    (re.compile(r"dzie[nń]|dziennie|per\s+day|/day|\btag\b", re.I), "day"),
    (re.compile(r"rok|rocznie|per\s+year|/year|jahr", re.I), "year"),
]


def _num(s: str) -> Decimal:
    s = s.replace(" ", "")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", s):  # 1.250 -> 1250
        s = s.replace(".", "")
    return Decimal(s.replace(",", "."))


def parse_salary(text: str | None, kr_currency: str | None = None) -> ParsedSalary | None:
    """Pierwsza kwota z walutą I okresem. Bez okresu -> None (nie zgadujemy).

    kr_currency: jaką walutą jest "kr" w tym kraju (SE: SEK, NO: NOK, DK: DKK); bez tego "kr" ignorujemy.
    """
    if not text:
        return None
    for m in _SAL.finditer(text):
        cur_raw = (m.group("c1") or m.group("c2") or "").lower()
        currency = kr_currency if cur_raw in ("kr", "kronor", ":-") else _CUR.get(cur_raw)
        if not currency:
            continue
        ctx = text[m.start() : m.end() + 40]
        period = next((p for rx, p in _PERIOD if rx.search(ctx)), None)
        if not period:
            continue
        low = ctx.lower()
        typ = (
            "gross"
            if ("brutto" in low or "gross" in low)
            else "net"
            if ("netto" in low or " net" in low)
            else "unknown"
        )
        a, b = _num(m.group("a")), (_num(m.group("b")) if m.group("b") else None)
        if b is not None and b < a:
            a, b = b, a
        return ParsedSalary(a, b, currency, period, typ, m.group(0).strip())
    return None


def salary_type_from_text(amount: Decimal, text: str | None) -> str:
    """Typ (brutto/netto) dla TEJ kwoty, jeśli opis go podaje obok niej; inaczej 'unknown'."""
    if not text:
        return "unknown"
    q = amount.quantize(Decimal("0.01"))
    variants = {
        f"{q}",
        f"{q}".replace(".", ","),
        f"{amount.normalize():f}",
        f"{amount.normalize():f}".replace(".", ","),
    }
    for v in variants:
        for m in re.finditer(re.escape(v), text):
            ctx = text[m.end() : m.end() + 25].lower()
            if "brutto" in ctx or "gross" in ctx:
                return "gross"
            if "netto" in ctx or re.search(r"\bnet\b", ctx):
                return "net"
    return "unknown"


@dataclass(frozen=True)
class Accommodation:
    status: str  # included / paid / not_included / unknown
    cost: Decimal | None = None
    currency: str | None = None
    period: str | None = None  # day / week / month
    evidence: str | None = None


_ACC_WORD = r"(zakwaterowani\w*|nocleg\w*|kwater\w*|accommodation|housing|unterkunft|huisvesting|bolig|boende|majoitus)"
_ACC_FREE = re.compile(
    rf"(darmow\w*|bezpłatn\w*|free|gratis|kostenlos\w*)\s+{_ACC_WORD}|{_ACC_WORD}\s+(darmow\w*|bezpłatn\w*|free|gratis)"
    rf"|{_ACC_WORD}\s+(zapewnion\w*|provided|included|inkludert)|staff\s+(accommodation|housing)\s+(provided|included)"
    r"|(fritt|gratis)\s+boende|boende\s+(ingår|ordnas|erbjuds|finns\s+att\s+tillgå)"
    r"|(gratis|fri)\s+(bolig|losji)|(bolig|losji)\s+(ordnes|tilbys|inkludert|stilles\s+til\s+disposisjon)",
    re.I,
)
_ACC_NONE = re.compile(rf"(bez|brak|no|not)\s+{_ACC_WORD}|{_ACC_WORD}\s+(we\s+własnym\s+zakresie|not\s+provided)", re.I)
_ACC_COST = re.compile(
    rf"{_ACC_WORD}[^\n]{{0,60}}?(?P<c1>€|eur|zł|pln|nok|sek|dkk|chf)?\s?(?P<a>\d+(?:[.,]\d{{1,2}})?)\s?(?P<c2>€|eur|zł|pln|nok|sek|dkk|chf)?"
    r"\s*(?:/|na|per|za)\s*(?P<p>tydz\w*|tydzień|week|wk|mies\w*|month|dzień|dzien|day|noc|night)",
    re.I,
)
_PER = {
    "tydz": "week",
    "week": "week",
    "wk": "week",
    "mies": "month",
    "month": "month",
    "dzie": "day",
    "day": "day",
    "noc": "day",
    "night": "day",
}


def detect_accommodation(text: str | None) -> Accommodation:
    """Konserwatywne wykrywanie zakwaterowania. Bez jednoznacznej frazy -> 'unknown' (nie zgadujemy)."""
    if not text:
        return Accommodation("unknown")
    if m := _ACC_COST.search(text):
        cur = (m.group("c1") or m.group("c2") or "").lower()
        currency = _CUR.get(cur)
        period = next((v for k, v in _PER.items() if m.group("p").lower().startswith(k)), None)
        if currency and period:
            return Accommodation("paid", _num(m.group("a")), currency, period, m.group(0)[:120])
    if m := _ACC_FREE.search(text):
        return Accommodation("included", evidence=m.group(0)[:120])
    if m := _ACC_NONE.search(text):
        return Accommodation("not_included", evidence=m.group(0)[:120])
    return Accommodation("unknown")
