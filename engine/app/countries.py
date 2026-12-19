"""Kraj pracy: nazwy krajów w źródłach i tytułach -> kod ISO (bez AI).

Błąd z 19.12.2026: NAV (Norwegia) publikuje też oferty z pracą za granicą (Cypr, Hiszpania, Grecja, CERN w Szwajcarii).
Kraj pracy stoi w ogłoszeniu (workLocations.country), a import wpisywał na sztywno „NO”. Klient widział
„Norwegia, 6 000 zł” przy pracy na Cyprze.
"""

from __future__ import annotations

import re

# NAV workLocations.country (po norwesku, wielkimi literami)
NAV_COUNTRY = {
    "NORGE": "NO",
    "SVERIGE": "SE",
    "DANMARK": "DK",
    "FINLAND": "FI",
    "ISLAND": "IS",
    "FÆRØYENE": "FO",
    "SVEITS": "CH",
    "TYSKLAND": "DE",
    "ØSTERRIKE": "AT",
    "NEDERLAND": "NL",
    "BELGIA": "BE",
    "LUXEMBOURG": "LU",
    "FRANKRIKE": "FR",
    "IRLAND": "IE",
    "STORBRITANNIA": "GB",
    "SPANIA": "ES",
    "PORTUGAL": "PT",
    "ITALIA": "IT",
    "HELLAS": "GR",
    "KYPROS": "CY",
    "MALTA": "MT",
    "POLEN": "PL",
    "ESTLAND": "EE",
    "LATVIA": "LV",
    "LITAUEN": "LT",
    "TSJEKKIA": "CZ",
    "KROATIA": "HR",
    "BULGARIA": "BG",
    "ROMANIA": "RO",
    "TYRKIA": "TR",
}
UNKNOWN = "XX"  # kraj spoza listy: nie zgadujemy, oferta nie przejdzie kontroli (country_unsupported)


def nav_country(name: str | None) -> str:
    """'KYPROS' -> 'CY'; brak kraju = Norwegia (NAV to norweski urząd); nieznany kraj -> 'XX'."""
    n = (name or "").strip().upper()
    if not n:
        return "NO"
    return NAV_COUNTRY.get(n, UNKNOWN)


# Nazwy krajów w tytułach (EN/NO/SV/DA/DE/NL/FR/PL, po polsku też „w Hiszpanii”, „na Cyprze”).
# Tylko rzeczowniki – „Norwegian-speaking” to język, nie kraj.
# Bez skrótów (UK) i słów wieloznacznych: „Island” po angielsku to wyspa, więc dla Islandii tylko „på Island”.
_TITLE_NAMES: dict[str, tuple[str, ...]] = {
    "NO": ("norway", "norge", "noreg", "norwegen", "norwegia", "norvège", "norwegii"),
    "SE": ("sweden", "sverige", "schweden", "szwecja", "suède", "szwecji"),
    "DK": ("denmark", "danmark", "dänemark", "dania", "danemark", "danii"),
    "FI": ("finland", "finnland", "finlandia", "suomi", "finlandii"),
    "IS": ("iceland", "på island", "islandia", "islandii"),
    "CH": ("switzerland", "sveits", "schweiz", "szwajcaria", "suisse", "svizzera", "zwitserland", "szwajcarii"),
    "DE": ("germany", "tyskland", "deutschland", "niemcy", "allemagne", "duitsland", "niemczech"),
    "AT": ("austria", "østerrike", "österrike", "österreich", "oostenrijk", "autriche", "austrii"),
    "NL": ("netherlands", "nederland", "niederlande", "holandia", "holland", "pays-bas", "holandii"),
    "BE": ("belgium", "belgia", "belgien", "belgië", "belgique", "belgii"),
    "LU": ("luxembourg", "luxemburg", "luksemburg", "luksemburgu"),
    "FR": ("france", "frankrike", "frankreich", "francja", "frankrijk", "francji"),
    "IE": ("ireland", "irland", "irlandia", "ierland", "irlandii"),
    "ES": ("spain", "spania", "spanien", "hiszpania", "españa", "espagne", "spanje", "hiszpanii"),
    "PT": ("portugal", "portugalia", "portugalii"),
    "IT": ("italy", "italia", "italien", "włochy", "italie", "włoszech"),
    "GR": ("greece", "hellas", "grekland", "griechenland", "grecja", "grèce", "grecji"),
    "CY": ("cyprus", "kypros", "zypern", "cypern", "cypr", "chypre", "cyprze"),
    "MT": ("malta", "malte", "malcie"),
    "PL": ("poland", "polska", "pologne", "polsce"),
    "BG": ("bulgaria", "bulgarien", "bułgaria", "bułgarii"),
    "HR": ("croatia", "kroatia", "kroatien", "chorwacja", "chorwacji"),
    "TR": ("turkey", "tyrkia", "türkei", "turcja", "turquie", "turcji"),
    "TH": ("thailand", "tajlandia", "tajlandii"),
    "AE": ("dubai", "dubaj", "dubaju"),
}
# „Nord-Norge”, „Zuid-Holland” to części kraju – prefiks z myślnikiem i tak wskazuje ten sam kraj
_TITLE_RE = {
    iso: re.compile(r"(?<![\w-])(" + "|".join(re.escape(n) for n in names) + r")(?!\w)", re.I)
    for iso, names in _TITLE_NAMES.items()
}
_PREFIXED = re.compile(r"\w-(" + "|".join(re.escape(n) for ns in _TITLE_NAMES.values() for n in ns) + r")", re.I)


def countries_in_title(title: str | None) -> set[str]:
    """Kraje nazwane w tytule (kody ISO). „Nord-Norge” liczy się jako Norwegia."""
    t = title or ""
    found = {iso for iso, rx in _TITLE_RE.items() if rx.search(t)}
    for m in _PREFIXED.finditer(t):
        name = m.group(1).lower()
        found |= {iso for iso, ns in _TITLE_NAMES.items() if name in ns}
    return found


def title_country_mismatch(title: str | None, country: str | None) -> bool:
    """Tytuł wskazuje inny kraj pracy niż oferta („… | Cyprus” przy kraju NO).
    Tytuł z kilkoma krajami, w tym naszym („UK/Ireland”), nie jest sprzeczny."""
    found = countries_in_title(title)
    return bool(found) and bool(country) and country not in found
