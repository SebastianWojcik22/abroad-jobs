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
