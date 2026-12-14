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


_INLINE = re.compile(
    r"</?(a|abbr|b|bdi|bdo|cite|code|em|font|i|kbd|mark|q|s|small|span|strong|sub|sup|u|time|label|wbr)\b[^>]*>", re.I
)
_PARA_END = re.compile(
    r"<hr\b[^>]*>|</(p|ul|ol|h[1-6]|table|section|article|blockquote)>|<(h[1-6]|ul|ol)\b[^>]*>", re.I
)


def html_to_text(html: str) -> str:
    """HTML -> czytelny tekst: akapity oddzielone pustą linią, punkty list z „• ”.

    Znaczniki w linii (pogrubienie, link, span) nie łamią wiersza – „od <b>17,</b>58 EUR” zostaje jednym zdaniem.
    """
    t = re.sub(r"<!--.*?-->", "", html, flags=re.S)  # komentarze HTML to nie treść oferty
    t = _DROP.sub("\n", t)
    t = _INLINE.sub("", t)
    t = re.sub(r"<li\b[^>]*>", "\n• ", t, flags=re.I)
    t = _PARA_END.sub("\n\n", t)
    t = re.sub(r"<br\s*/?>|</(div|li|tr|dt|dd)>", "\n", t, flags=re.I)
    t = _TAG.sub("\n", t)
    t = html_lib.unescape(t).replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in t.splitlines()]
    lines = [ln for ln in lines if ln not in ("•", "• ")]
    out = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    out = re.sub(r"\n\n+(?=• )", "\n", out)  # punkty listy jeden pod drugim
    return re.sub(r"^• *\n+", "", out, flags=re.M)


def _bare(line: str) -> str:
    return line.lstrip("•").strip()


def trim_text(text: str, start: list[str] | None = None, end: list[str] | None = None) -> str:
    """Wycina treść oferty: od pierwszej linii zaczynającej się znacznikiem `start` do pierwszego `end`.

    Brak znacznika = brak cięcia z tej strony (bezpieczniej mieć za dużo niż zgubić treść).
    """
    lines = text.splitlines()
    lo, hi = 0, len(lines)
    if start:
        lo = next((i for i, ln in enumerate(lines) if any(_bare(ln).startswith(m) for m in start)), 0)
    if end:
        hi = next((i for i, ln in enumerate(lines) if i > lo and any(_bare(ln).startswith(m) for m in end)), hi)
    return "\n".join(lines[lo:hi])


def extract_labeled(text: str, labels: dict[str, str]) -> dict[str, str]:
    """Pola w stylu 'Lokalizacja:' + wartość w tej samej lub następnej linii.

    labels: {nazwa_pola: etykieta}, np. {"city": "Lokalizacja"}.
    """
    lines = [_bare(ln) for ln in text.splitlines() if ln.strip()]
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
_NUM = (
    r"(?<![\d.,])(?:\d{1,3}(?:[ .,'’]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)(?![\d])"  # 3'800 = zapis szwajcarski
)
_SAL = re.compile(
    rf"(?P<c1>€|eur|euro|zł|pln|nok|sek|dkk|chf|isk|kr\.?(?=\s*\d))?\s*(?P<a>{_NUM})\s*"
    rf"(?:[-–—]\s*(?:€|eur|chf|sek|nok|dkk)?\s*(?P<b>{_NUM}))?\s*"
    rf"(?P<c2>€|euro|eur|zł|pln|nok|sek|dkk|chf|isk|kronor|kr|:-)?",
    re.I,
)
_PERIOD = [
    (
        re.compile(
            r"/\s*h\b|/\s*godz|za\s+godz|na\s+godz|godzin|per\s+hour|/hour|hourly|stunde|/std|/\s*tim|i\s+timmen|per\s+timme|timlön|timme|per\s+time\b|i\s+timen|timelønn|kr/t\b",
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
    (re.compile(r"\bdzie[nń]\b|\bdziennie\b|per\s+day|/\s*day\b|/\s*tag\b|pro\s+tag", re.I), "day"),
    (
        re.compile(
            r"\brok\b|\brocznie\b|per\s+year|/\s*year|\byearly\b|\bannual|\bjahr|per\s+år\b|/\s*år\b|\bårslön", re.I
        ),
        "year",
    ),
]


def _num(s: str) -> Decimal:
    """'1 250', '1.250', '1,250.50', '1.250,50', '17,33' -> Decimal."""
    s = s.replace(" ", "").replace("\xa0", "").replace("'", "").replace("’", "")
    if "," in s and "." in s:  # ostatni separator = dziesiętny
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        s = s.replace("." if dec == "," else ",", "").replace(dec, ".")
    elif re.fullmatch(r"\d{1,3}([.,]\d{3})+", s):  # 1.250 / 1,250 = tysiące
        s = re.sub(r"[.,]", "", s)
    else:
        s = s.replace(",", ".")
    return Decimal(s)


# Rząd wielkości w EUR na okres (min, max) – odrzuca błędne odczyty typu "45 000 EUR/h".
_EUR_APPROX = {"EUR": 1, "CHF": 1.05, "PLN": 0.23, "NOK": 0.085, "SEK": 0.087, "DKK": 0.134, "ISK": 0.0073, "GBP": 1.17}
_RANGE_EUR = {"hour": (4, 60), "day": (30, 500), "week": (150, 1600), "month": (500, 9000), "year": (8000, 110000)}


# Szwajcaria: poniżej tych kwot to dodatek, a nie pensja (najniższe minima branżowe to ok. 3700 CHF / 20 CHF/h).
_FLOOR = {("CHF", "month"): 2000, ("CHF", "hour"): 15}
# Kwota tuż po takich słowach to dodatek albo bonus, a nie stawka („Entschädigung von bis zu CHF 600.– pro Monat”).
_BENEFIT = re.compile(
    r"(entschädigung|zulage|bonus|prämie|zuschuss|gutschein|rabatt|vergünstigung|beitrag|beteilig|allowance"
    r"|indemnité|prime|toeslag|vergoeding|tillegg|tillägg|ersättning|rabat"
    r"|budget|voucher|cheque|maaltijd|meal|lunch|stipend|relocation|referral|gift|geschenk|wellbeing|wellness"
    r"|fitness|equipment|ausstattung|reimburs|erstattung|sign-on|signing|godtgj|dodat|diet|diät)\W*(?:\w+\W+){0,4}$",
    re.I,
)
# Kwota, po której (najwyżej 3 słowa, bez „/” i „+”) stoi takie słowo, to dieta lub dodatek, nie stawka:
# „25,00 € diety netto za dzień”, „20 000 kr i rekrutteringstillegg”, „25 000 kr på årslønn i tillegg”.
_BENEFIT_AFTER = re.compile(
    r"^[^\S\n]*(?:[^\W\d]+[^\S\n]+){0,3}?"
    r"(diet|diät|verpflegung|spesen|per\s+diem|\w*tillegg|\w*tillägg|\w*tillæg|bonus|premi|prämie|zulage|toeslag"
    r"|allowance|dodat|zwrot)",
    re.I,
)
# „€15 billion”, „€100K + potential” – to nie stawka.
_MAGNITUDE = re.compile(r"^\s*(?:k\b|bn\b|billion|million|mln\b|mio\b|mrd\b|milliard|miljard|miljoen|miljon)", re.I)
# Gdy okres zgadujemy z samej kwoty, w pobliżu musi stać słowo o płacy – inaczej to np. „€100 voucher”.
_PAY_CTX = re.compile(
    r"salar|salaris|gehalt|lohn|loon|\bpay\b|compensation|wage|lön|lønn|løn|vergütung|verdien|brutto|gross"
    r"|\brange\b|\brate\b|stawk|wynagrodz|płac|zarob|zarabia|earn|netto|\bnet\b|\bod\s+\d|bezahl|inkomen|uurloon|stundenlohn|\bcao\b|\bgav\b",
    re.I,
)


def _plausible(amount: Decimal, currency: str, period: str) -> bool:
    rate = _EUR_APPROX.get(currency)
    if rate is None:
        return True
    if float(amount) < _FLOOR.get((currency, period), 0):
        return False
    lo, hi = _RANGE_EUR[period]
    return lo <= float(amount) * rate <= hi


def plausible_salary(amount: Decimal, currency: str, period: str) -> bool:
    """Czy kwota pasuje do okresu (np. 2600 EUR „za godzinę” z systemu firmy – nie)."""
    return _plausible(amount, currency, period)


def infer_period(amount: Decimal, currency: str) -> str | None:
    """Okres z samej wysokości kwoty – tylko gdy dokładnie jeden okres jest realny (np. 2880 EUR -> miesiąc)."""
    rate = _EUR_APPROX.get(currency)
    if rate is None:
        return None
    eur = float(amount) * rate
    fits = [p for p, (lo, hi) in _RANGE_EUR.items() if lo <= eur <= hi]
    return fits[0] if len(fits) == 1 else None


_BROKEN_NUM = re.compile(r"(\d)([.,])[ \t]*\n[ \t]*(\d{2,3})(?!\d)")


def fix_broken_numbers(text: str) -> str:
    """Kwota rozbita przez HTML na dwa wiersze („od 17,” + „58 EUR”) -> „od 17,58 EUR”."""
    return _BROKEN_NUM.sub(r"\1\2\3", text)


_CUR_TAIL = re.compile(r"^\s*(?:€|euro?s?\b|chf|nok|sek|dkk|kronor|kroner|kr\.?|zł|pln|,-|:-|\.–)?", re.I)


def benefit_context(text: str, start: int, end: int) -> bool:
    """Czy liczba text[start:end] stoi przy diecie/dodatku („25,00 € diety”, „Zulage von CHF 600”)."""
    after = text[end:]
    after = after[_CUR_TAIL.match(after).end() :]
    before = text[max(0, start - 60) : start]
    before = before[before.rfind("=") + 1 :]  # „16,74 + 13,3% dodatku = 18,97 €”: suma po „=” to stawka
    return bool(_BENEFIT.search(before) or _BENEFIT_AFTER.match(after))


def parse_salary(text: str | None, kr_currency: str | None = None) -> ParsedSalary | None:
    """Pierwsza kwota z walutą I okresem. Bez okresu -> None (nie zgadujemy).

    kr_currency: jaką walutą jest "kr" w tym kraju (SE: SEK, NO: NOK, DK: DKK); bez tego "kr" ignorujemy.
    """
    if not text:
        return None
    text = fix_broken_numbers(text)
    for m in _SAL.finditer(text):
        cur_raw = (m.group("c1") or m.group("c2") or "").lower().rstrip(".")
        currency = kr_currency if cur_raw in ("kr", "kronor", ":-") else _CUR.get(cur_raw)
        if not currency:
            continue
        ctx = text[m.start() : m.end() + 40]
        # okres najbliższy kwocie (nie pierwszy z listy wzorców)
        after = text[m.end() : m.end() + 22]  # okres musi stać tuż przy kwocie
        hits = [(mm.start(), p) for rx, p in _PERIOD if (mm := rx.search(after))]
        period = min(hits)[1] if hits else None
        guessed = not period
        if not period:
            try:  # bez okresu: tylko gdy wysokość kwoty jednoznacznie wskazuje jeden okres
                period = infer_period(_num(m.group("a")), currency)
            except ArithmeticError:
                period = None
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
        try:
            a, b = _num(m.group("a")), (_num(m.group("b")) if m.group("b") else None)
        except ArithmeticError:
            continue
        raw = m.group(0).strip()
        if b is not None and a > 0 and b / a > 4 and not _plausible(a, currency, period):
            a, b = b, None  # „Opcja 1 – 17,71 €”: numer punktu, nie widełki
            raw = text[m.start("b") : m.end()].strip()
        if a <= 0 or not _plausible(a, currency, period):
            continue
        if _BENEFIT.search(text[max(0, m.start() - 60) : m.start()]) or _BENEFIT_AFTER.match(text[m.end() :]):
            continue
        num_end = m.end("b") if m.group("b") else m.end("a")
        if _MAGNITUDE.match(text[num_end : num_end + 14]):
            continue
        if guessed and not _PAY_CTX.search(text[max(0, m.start() - 120) : m.end() + 40]):
            continue
        if b is not None and b < a:
            a, b = b, a
        return ParsedSalary(a, b, currency, period, typ, raw)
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
    rf"{_ACC_WORD}(?:(?!\d|brutto|netto|diet|stawk|wynagr)[^\n]){{0,60}}?(?P<c1>€|eur|zł|pln|nok|sek|dkk|chf)?\s?(?P<a>\d+(?:[.,]\d{{1,2}})?)\s?(?P<c2>€|eur|zł|pln|nok|sek|dkk|chf)?"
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


# --- Kraj z polskiej nazwy / kodu (oferty agencji: "Spawacz (Holandia)", acf job_country="nl") ---
COUNTRY_NAMES_PL = {
    "NL": r"holandi\w*|niderland\w*|netherlands",
    "DE": r"niemc\w*|niemiec|germany|deutschland",
    "NO": r"norwegi\w*|norway|norge",
    "SE": r"szwecj\w*|sweden|sverige",
    "DK": r"dani[ai]\b|danii|denmark|danmark",
    "FI": r"finlandi\w*|finland|suomi",
    "IS": r"islandi\w*|iceland",
    "AT": r"austri\w*|österreich",
    "CH": r"szwajcari\w*|switzerland|schweiz",
    "BE": r"belgi\w*|belgium|belgië",
    "LU": r"luksemburg\w*|luxembourg",
    "FR": r"francj\w*|france",
    "IE": r"irlandi\w*|ireland",
    "CZ": r"czech\w*|czechy",
    "PL": r"\bpolsk[aię]\b|\bpoland\b",
}
_COUNTRY_RX = {k: re.compile(rf"(?<![\w])(?:{v})", re.I) for k, v in COUNTRY_NAMES_PL.items()}


def resolve_country(value: str | None) -> str | None:
    """'nl' / 'NL' / 'Holandia' -> 'NL'."""
    if not value:
        return None
    v = value.strip()
    if re.fullmatch(r"[A-Za-z]{2}", v):
        return v.upper()
    for code, rx in _COUNTRY_RX.items():
        if rx.search(v):
            return code
    return None


def detect_country(title: str, text: str | None = None) -> str | None:
    """Kraj z tytułu (najpierw nawias "(Holandia)"), potem z początku opisu. Nie zgadujemy przy remisie."""
    if m := re.search(r"\(([^()]{3,30})\)", title or ""):
        if c := resolve_country(m.group(1)):
            return c
    if c := resolve_country(title):
        return c
    head = (text or "")[:600]
    hits = {code for code, rx in _COUNTRY_RX.items() if code != "PL" and rx.search(head)}
    return hits.pop() if len(hits) == 1 else None


def accommodation_from_label(label: str | None) -> Accommodation | None:
    """Pole agencji o zakwaterowaniu, np. 'opłacone', 'zapewnione', 'płatne 150 €/tydz.', 'brak'."""
    if not label or not label.strip():
        return None
    low = label.lower()
    if re.search(r"opłacon|zapewnion|darmow|bezpłatn|gratis|free|included|pracodawc", low):
        return Accommodation("included", evidence=label[:120])
    acc = detect_accommodation(f"zakwaterowanie {label}")
    if acc.status != "unknown":
        return acc
    if re.search(r"płatn|odpłatn|potrąc|paid", low):
        return Accommodation("paid", evidence=label[:120])
    if re.search(r"\bbrak\b|\bnie\b|własn", low):
        return Accommodation("not_included", evidence=label[:120])
    return None


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?<![\w/=.-])(?:\+|00)?\d[\d ()-]{7,}\d(?![\w/-])(?!\.\d)")
_DATE_LIKE = re.compile(r"^\d{4}-\d{1,2}-\d{1,2}$|^\d{1,2}-\d{1,2}-\d{4}$")
CONTACT_PLACEHOLDER = "[kontakt w oryginale ogłoszenia]"


def scrub_contacts(text: str | None) -> str | None:
    """RODO: usuwa adresy e-mail i numery telefonów z opisu (kontakt jest w linku do oryginału)."""
    if not text:
        return text
    out = _EMAIL.sub(CONTACT_PLACEHOLDER, text)

    def repl(m: re.Match[str]) -> str:
        v = m.group(0)
        if _DATE_LIKE.match(v.strip()) or sum(ch.isdigit() for ch in v) < 8:
            return v
        return CONTACT_PLACEHOLDER

    return _PHONE.sub(repl, out)


# Koniec treści oferty: formularz aplikacyjny, zgody RODO, klauzule – dalej nie ma nic dla kandydata.
_DESC_END = re.compile(
    r"^(wypełnij pola|imię i nazwisko\s*\*?$|wyrażam zgodę|\*wyrażam zgodę|przeciągnij plik|maximum file size"
    r"|skrót „?m ?/ ?k ?/ ?n”? ma charakter|klauzula informacyjna|administratorem (twoich|pani|danych)"
    r"|aplikuj teraz$|aplikuj$|apply now$|jetzt bewerben$|bewirb dich jetzt$"
    r"|szukasz innych ofert|\*?więcej przydatnych informacji|oferty? powiązan|sprawdź (też|również) inne oferty)",
    re.I,
)
# RODO: linie z imieniem rekrutera („Rekruter Agata”, „Oferta pracy – Joanna”, „Kontakt: Anna”).
_PERSON_LINE = re.compile(
    r"^(?i:rekruter(ka)?|konsultant(ka)?|opiekun(ka)?|kontakt|osoba kontaktowa|ansprechpartner(in)?|contact person)\b"
    r"[:\s–-]*[A-ZŁŚŻŹĆŃÓ][a-ząćęłńóśźż]+(\s[A-ZŁŚŻŹĆŃÓ][a-ząćęłńóśźż]+)?\.?$"
    r"|^(?i:oferta pracy)\s*[–-]\s*[A-ZŁŚŻŹĆŃÓ][a-ząćęłńóśźż]+$",
)
_JUNK_LINE = re.compile(
    r"^(-->|<!--|\[kontakt w oryginale ogłoszenia\]|https?://\S+|translation \w+ -->)$|-->|<!--", re.I
)


def clean_description(text: str | None) -> str | None:
    """Treść oferty bez formularza aplikacyjnego, zgód RODO, imion rekruterów i śmieci z kodu strony."""
    if not text:
        return text
    out: list[str] = []
    for ln in text.splitlines():
        s = ln.strip()
        if _DESC_END.match(s.lstrip("•* ").strip()):
            break
        if _PERSON_LINE.match(s) or _JUNK_LINE.match(s):
            continue
        out.append(ln)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip() or None
