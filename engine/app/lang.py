"""Czy tytuł oferty jest po polsku? (bez LLM – słowa funkcyjne opisu + znaczniki w tytule)."""

from __future__ import annotations

import re
from typing import Any

_WORD = re.compile(r"[a-ząćęłńóśźżäöüåæøß]+", re.IGNORECASE)
_PL_LETTERS = re.compile(r"[ąćęłńóśźż]", re.IGNORECASE)
# polskie nazwy stanowisk: tytuł z nimi jest polski, nawet gdy w nawiasie stoi obcy termin (reachtruck)
_PL_JOB = re.compile(
    r"\b(pracowni\w*|magazyn\w*|operator\w*|kierowc\w*|kompletowani\w*|monter\w*|spawacz\w*|"
    r"opiekun\w*|sprz[aą]ta\w*|pomocnik\w*|kucharz\w*|elektryk\w*|mechanik\w*|stolarz\w*|cie[sś]l\w*|"
    r"murarz\w*|tynkarz\w*|malarz\w*|hydraulik\w*|ogrodnik\w*|piel[eę]gniar\w*)\b",
    re.IGNORECASE,
)
_HARD_FOREIGN = re.compile(r"\b(order\s*picker|kfz|hausmeister)\b", re.IGNORECASE)

# słowa typowe dla polskiego tekstu (bez dwuznacznych „i”, „to”, „do”, „o”)
_PL_WORDS = frozenset(
    "się oraz jest dla nie przy lub że w z na od po za pracy praca oferujemy wymagania wynagrodzenie mile "
    "widziane będzie osoba umowa pracownik pracownika godzin zakwaterowanie doświadczenie język znajomość "
    "mieszkanie stawka tygodniu miesięcznie brutto netto kandydat zadania obowiązki".split()
)
# słowa funkcyjne norweskiego, szwedzkiego, duńskiego, niderlandzkiego, niemieckiego, angielskiego
_OTHER_WORDS = frozenset(
    "og på er som med til av att och är för det ett een het van voor zijn wij je und der die das mit für "
    "ist wir sie auf the and of with you we are our your will ikke vi du har kan skal ska vil eller".split()
)
# obce nazwy stanowisk, które polskie agencje przepisują bez tłumaczenia
_FOREIGN_TITLE = re.compile(
    r"\b(order\s*picker|picker|medewerker|mitarbeiter\w*|hausmeister|kfz|helfer\w*|fahrer\w*|worker|"
    r"assistant|engineer|developer|chauffeur|schoonmaker|reachtruck|heftruck|productie\w*|lagerist\w*|"
    r"medarbeider\w*|sjåfør|renholder|arbeider|montør|snickare|städare|koch|köchin|servicekraft|"
    r"handwerker|elektriker\b|maler\b)",
    re.IGNORECASE,
)


def word_counts(text: str) -> tuple[int, int]:
    words = [w.lower() for w in _WORD.findall(text)]
    return sum(w in _PL_WORDS for w in words), sum(w in _OTHER_WORDS for w in words)


def text_is_polish(text: str) -> bool:
    pl, other = word_counts(text[:4000])
    return pl >= 3 and pl > other * 1.5


def title_is_polish(title: str, description: str | None) -> bool:
    """Tytuł polski: polskie litery albo polski opis bez obcej nazwy stanowiska w tytule."""
    t = title or ""
    desc = (description or "").strip()
    desc_pl = len(desc) < 200 or text_is_polish(desc)
    if _FOREIGN_TITLE.search(t):
        if _HARD_FOREIGN.search(t):
            return False
        return bool(_PL_LETTERS.search(t)) or bool(_PL_JOB.search(t) and desc_pl)
    if _PL_LETTERS.search(t) or (_PL_JOB.search(t) and desc_pl):
        return True
    if len(desc) >= 200:
        return text_is_polish(desc)
    pl, other = word_counts(t)
    return pl > 0 and other == 0


def pl_title(job: dict[str, Any]) -> str | None:
    """Aktualne polskie tłumaczenie tytułu (None, gdy brak albo tytuł źródłowy się zmienił)."""
    tr = job.get("title_tr") or {}
    if tr.get("pl") and tr.get("src") == (job.get("title") or ""):
        return tr["pl"]
    return None


def needs_translation(job: dict[str, Any]) -> bool:
    return not title_is_polish(job.get("title") or "", job.get("description")) and pl_title(job) is None


# --- kontrola tytułu, który zobaczy klient (app.verify, app.localize) ---
TITLE_MAX = 80
# słowa funkcyjne obcych języków, których nie ma w polskim tekście (bez dwuznacznych: je, van, to, in, wir, mit, we)
_FOREIGN_FN = frozenset(
    "og på er som med til av att och är för det ett een het voor zijn wij jij bent bij naar niet ook und der "
    "die das für ist eine ein nicht auch oder bei the and of with you are our your will for ikke vi du har "
    "skal ska vil eller".split()
)
# obce nazwy stanowisk i terminy, które powinny być przetłumaczone
_FOREIGN_JOB = re.compile(
    r"\b(order\s*picker|picker|picking|packer|medewerker\w*|mitarbeiter\w*|hausmeister|kfz|helfer\w*|"
    r"fahrer\w*|worker|helper|cleaner|driver|warehouse|forklift|assistant|engineer|developer|manager|"
    r"chauffeur|schoonmaker|reach\s*truck|heftruck|lagerist\w*|medarbeider\w*|sjåfør|renholder|arbeider|"
    r"montør|servitor|servitør|tekniker|utvikler|snickare|städare|koch|köchin|servicekraft|handwerker|elektriker|maler"
    r"|vacature|stelle)\b",
    re.IGNORECASE,
)
# hasło, pytanie albo zachęta zamiast nazwy stanowiska („Chcesz budować relacje z klientami…?”)
_SLOGAN = re.compile(
    r"[?!]|\b(chcesz|szukasz|jesteś|masz|możesz|lubisz|marzysz|dołącz\w*|zostań|tw(?:ój|oj\w*)|ciebie|"
    r"szukamy|poszukujemy|potrzebujemy|zatrudnimy|kopier|kopia|otwarta\s+aplikacj\w*|spontaniczn\w*\s+aplikacj\w*"
    r"|aplikacj\w*\s+spontaniczn\w*|initiativbewerbung|open\s+application|spontaneous\s+application)\b",
    re.IGNORECASE,
)
_GENDER = re.compile(r"\(\s*(?:[mkwdfhn]\s*/\s*)+[mkwdfhn]\s*\)|\ball genders\b", re.IGNORECASE)
_MONEY = re.compile(r"\d\s?(?:€|£|\$|zł|eur|pln|nok|sek|dkk|chf|kr)(?![a-ząćęłńóśźż])|(?:€|£|\$)\s?\d", re.IGNORECASE)
_PARENS = re.compile(r"\([^)]*\)")


def foreign_words(text: str, skip_parens: bool = False) -> list[str]:
    """Obce słowa w polskim tekście (słowa funkcyjne innych języków + obce nazwy stanowisk).

    skip_parens: obcy termin w nawiasie po polskim („wózek wysokiego składowania (reach truck)”) jest dozwolony.
    """
    t = _PARENS.sub(" ", text) if skip_parens else text
    found = [w for w in _WORD.findall(t) if w.lower() in _FOREIGN_FN]
    found += [m.group(0) for m in _FOREIGN_JOB.finditer(t)]
    return list(dict.fromkeys(found))


# polskie nazwy zawodów, które brzmią tak samo jak w innych językach („Operator CNC”, „Barista”)
_SAME_IN_PL = frozenset(
    "operator barista barman architekt konsultant technik monter mechanik elektryk dyspozytor instruktor trener "
    "koordynator specjalista analityk kontroler asystent agent broker steward kelner magazynier projektant "
    "programista administrator inspektor fizjoterapeuta logistyk kierownik dyrektor host tester grafik fotograf "
    "chemik biolog geolog psycholog pedagog animator promotor sommelier mechatronik elektronik konstruktor".split()
)
_ACRONYM = re.compile(r"^[A-ZÄÖÜÅÆØ]{2,5}$")


def untranslated_head(pl_title_text: str, original: str, description: str | None = None) -> str | None:
    """Pierwsze słowo „polskiego” tytułu przepisane z obcego oryginału („Butikschef”, „Sykepleier w …”).

    Audyt 14.12.2026: lista obcych słów nie łapie każdego zawodu; to łapie każde nieprzetłumaczone stanowisko.
    Skan 19.12.2026: także część obcego złożenia („Mekaniker” z „Bilmekaniker”, „Lege” z „Legevaktslege”)
    i słowo po skrócie („HMS-ansvarlig”, „IT-samordnare”, „HR Business Partner”).
    """
    if title_is_polish(original or "", description):
        return None
    words = [w for w in _WORD.findall(pl_title_text or "") if not _ACRONYM.match(w)]
    if not words:
        return None
    head = words[0]
    low = head.lower()
    if len(head) < 4 or low in _SAME_IN_PL or _PL_LETTERS.search(head):
        return None
    orig = {w.lower() for w in _WORD.findall(original or "")}
    return head if any(low in w for w in orig) else None


def title_issues(title: str) -> list[str]:
    """Kody problemów tytułu widocznego dla klienta (puste = OK).

    title_not_job – hasło, pytanie, wykrzyknik albo zachęta zamiast nazwy stanowiska;
    title_foreign – obce słowa w polskim tytule;
    title_style – WIELKIE LITERY, stawka, oznaczenie płci albo tytuł dłuższy niż TITLE_MAX znaków.
    """
    t = (title or "").strip()
    out: list[str] = []
    if _SLOGAN.search(t):
        out.append("title_not_job")
    if foreign_words(t):
        out.append("title_foreign")
    letters = [c for c in t if c.isalpha()]
    shouty = len(letters) >= 8 and sum(c.isupper() for c in letters) > 0.7 * len(letters)
    if shouty or len(t) > TITLE_MAX or _MONEY.search(t) or _GENDER.search(t):
        out.append("title_style")
    return out
