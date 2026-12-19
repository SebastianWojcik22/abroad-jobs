"""Region oferty (Szwajcaria: kanton) na podstawie miasta z ogłoszenia.

Dane: oficjalny wykaz gmin BFS (Amtliches Gemeindeverzeichnis, stan 2026-12-13,
https://www.agvchapp.bfs.admin.ch/api/communes/snapshot?date=13-12-2026) -> app/data/ch_communes.csv
(nazwa gminy -> kanton; nazwy występujące w kilku kantonach są niejednoznaczne i nie dają wyniku).
Region służy do wyboru minimum kantonalnego (sector_min_wages.region).
"""

from __future__ import annotations

import csv
import re
import unicodedata
from functools import cache
from pathlib import Path
from typing import Any

DATA = Path(__file__).parent / "data" / "ch_communes.csv"

CANTONS = {
    "AG", "AI", "AR", "BE", "BL", "BS", "FR", "GE", "GL", "GR", "JU", "LU", "NE", "NW",
    "OW", "SG", "SH", "SO", "SZ", "TG", "TI", "UR", "VD", "VS", "ZG", "ZH",
}  # fmt: skip

# Nazwy obce (angielskie, francuskie, niemieckie, włoskie) dużych miast i kantonów -> kod kantonu.
ALIASES = {
    "geneva": "GE", "geneve": "GE", "genf": "GE", "ginevra": "GE",
    "zurich": "ZH", "zuerich": "ZH",
    "basel": "BS", "bale": "BS", "basle": "BS", "basel-stadt": "BS", "basel stadt": "BS",
    "basel-landschaft": "BL", "basel-land": "BL",
    "berne": "BE", "berna": "BE",
    "lucerne": "LU", "luzern": "LU", "lucerna": "LU",
    "neuchatel": "NE", "neuenburg": "NE",
    "fribourg": "FR", "freiburg": "FR",
    "sion": "VS", "sitten": "VS", "valais": "VS", "wallis": "VS",
    "biel": "BE", "bienne": "BE", "biel/bienne": "BE",
    "st. gallen": "SG", "st gallen": "SG", "sankt gallen": "SG", "saint-gall": "SG",
    "ticino": "TI", "tessin": "TI", "vaud": "VD", "waadt": "VD", "jura": "JU",
    "graubunden": "GR", "grisons": "GR", "aargau": "AG", "argovie": "AG", "thurgau": "TG",
    "solothurn": "SO", "soleure": "SO", "schaffhausen": "SH", "zug": "ZG", "zoug": "ZG",
}  # fmt: skip


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s).strip().lower()


@cache
def _communes() -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    with DATA.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            cantons = row["cantons"].split("|")
            key = _norm(row["name"])
            val = cantons[0] if len(cantons) == 1 else None
            out[key] = None if key in out and out[key] != val else val
    return out


def _one(part: str) -> str | None:
    p = re.sub(r"^\d{4}\s+", "", part.strip())  # kod pocztowy przed nazwą
    p = re.sub(r"^(canton|kanton|cantone)\s+(of\s+|de\s+|du\s+)?", "", p, flags=re.I)
    if p.upper() in CANTONS:
        return p.upper()
    n = _norm(p)
    if not n:
        return None
    if n in ALIASES:
        return ALIASES[n]
    hit = _communes().get(n)
    if hit:
        return hit
    m = re.match(r"^(.+?)\s*\(([A-Za-z]{2})\)$", p)  # „Gossau (SG)”
    if m and m.group(2).upper() in CANTONS:
        return m.group(2).upper()
    head = re.split(r"\s*-\s*", n)[0]  # „Bern-Brünnen” -> Bern
    return ALIASES.get(head) or _communes().get(head)


def canton_for(city: str | None) -> str | None:
    """Kanton dla miasta z ogłoszenia; kilka różnych kantonów albo brak dopasowania -> None."""
    if not city:
        return None
    found = {c for part in re.split(r"[;,/|]| und | et ", city) if (c := _one(part))}
    return found.pop() if len(found) == 1 else None


def region_for(job: dict[str, Any]) -> str | None:
    if (job.get("country") or "") == "CH":
        return canton_for(job.get("city"))
    return None


# --- Miasto z ogłoszenia polskiej agencji (skan 19.12.2026) ---
# Agencje (injobs, link2work, eurokontakt) nie podają miasta w danych, a na karcie widać polski tytuł bez miejsca,
# więc 267 ofert ze strony nie miało miejsca pracy. Miasto bierzemy z tytułu „…, Miasto, Kraj” albo z kodu
# pocztowego w opisie („99326 Stadtilm”). Bez AI, bez zgadywania: brak pewnego wzorca = brak miasta.
COUNTRY_PL = {
    "DE": "niemcy", "NL": "holandia", "BE": "belgia", "AT": "austria", "FR": "francja", "CH": "szwajcaria",
    "NO": "norwegia", "SE": "szwecja", "DK": "dania", "IS": "islandia", "FI": "finlandia", "IE": "irlandia",
    "LU": "luksemburg", "FO": "wyspy owcze",
}  # fmt: skip
_POSTCODE = {
    "DE": re.compile(r"\b\d{5}\s+([A-ZÄÖÜ][a-zäöüß]+(?:[- ](?:am|an|im|bei|ob|in|[A-ZÄÖÜ][a-zäöüß]+))*)"),
    "NL": re.compile(r"\b\d{4}\s?[A-Z]{2}\s+([A-Z][a-z]+(?:[- ][A-Z][a-z]+)?)"),
}
_NOT_CITY = re.compile(r"\d|€|\b(netto|brutto|tydz|msc|mies|godz|praca|eu|non)\b", re.I)
# regiony w tytułach agencji („… Metten Bawaria Niemcy”) – to nie miasto
_REGION_WORD = re.compile(
    r"^(bawaria|badenia|wirtembergia|tyrol|styria|vorarlberg|saksonia|dolna|górna|szlezwik|holsztyn|turyngia|hesja"
    r"|nadrenia|westfalia|palatynat|brandenburgia|meklemburgia|pomorze|brabancja|północna|flandria|limburgia"
    r"|południowe|północne|zachodnie|wschodnie)$",
    re.I,
)
_JOIN = {"am", "im", "an", "vorm", "bei", "ob", "in", "der", "dem"}


def _city_before_country(title: str, name: str) -> str | None:
    """„Praca lakiernik Augsburg Niemcy” -> Augsburg; dwa miasta albo sam region -> None (bez zgadywania)."""
    words = title.replace(",", " ").split()
    low = [w.lower() for w in words]
    n = len(name.split())
    idx = next((i for i in range(len(words)) if " ".join(low[i : i + n]) == name), None)
    if not idx:
        return None
    run: list[str] = []
    for w in reversed(words[:idx]):
        if w[0].isupper() or (run and w.lower() in _JOIN):
            run.insert(0, w)
        elif w.lower() == "okolice" and run:
            run.insert(0, w)
            break
        else:
            break
    while run and _REGION_WORD.match(run[-1]):
        run.pop()
    if not run or run[0].lower() in _JOIN or run[0] == words[0]:
        return None
    caps = [w for w in run if w[0].isupper()]
    if len(caps) == 1 or run[0].lower() == "okolice" and len(caps) == 1:
        return " ".join(run)
    if len(caps) == 2 and (caps[0] in ("Bad", "St", "Neu", "Sankt") or any(w.lower() in _JOIN for w in run)):
        return " ".join(run)
    return None


_STATE = re.compile(
    r"^(sachsen|sachsen.anhalt|bayern|baden.württemberg|nordrhein.westfalen|niedersachsen|hessen|thüringen"
    r"|brandenburg|rheinland.pfalz|saarland|schleswig.holstein|mecklenburg.vorpommern|tirol|steiermark|kärnten"
    r"|salzburg(er)?land|ober(ö|oe)sterreich|nieder(ö|oe)sterreich|noord.brabant|gelderland|limburg|zeeland)$",
    re.I,
)


def _ok_city(cand: str) -> bool:
    return (
        bool(cand)
        and (cand[0].isupper() or cand.lower().startswith("okolice "))
        and len(cand) <= 40
        and not (_NOT_CITY.search(cand) or any(_REGION_WORD.match(w) for w in cand.split()))
    )


def _city_in_commas(title: str, name: str) -> str | None:
    """„Frezer CNC (K/M), 2800 € netto/msc, Soltau, Niemcy[, dopisek]” -> Soltau; „…, Eslohe Niemcy” -> Eslohe."""
    parts = [p.strip() for p in re.split(r",(?!\d)", title)]
    for i in range(len(parts) - 1, 0, -1):
        low = parts[i].lower()
        if low == name and i >= 2:
            cand, j = parts[i - 1], i - 1
        elif low.endswith(" " + name):
            cand, j = parts[i][: -len(name)].strip(), i
        else:
            continue
        if _STATE.match(cand) and j >= 2:
            cand = parts[j - 1]  # „Weißenfels, Sachsen-Anhalt, Niemcy”
        return cand if _ok_city(cand) else None
    return None


def city_from_text(title: str | None, description: str | None, country: str | None) -> str | None:
    """Miasto pracy z tytułu agencji („…, Soltau, Niemcy”, „Praca lakiernik Augsburg Niemcy”) albo z kodu pocztowego.

    Kod pocztowy ma pierwszeństwo przed tytułem bez przecinków („Stadtilm Erfurt Niemcy” to dwa miasta).
    """
    name = COUNTRY_PL.get(country or "")
    t = title or ""
    if name and (cand := _city_in_commas(t, name)):
        return cand
    rx = _POSTCODE.get(country or "")
    if rx and (m := rx.search(description or "")):
        return m.group(1).strip()
    if name and "," not in t:
        return _city_before_country(t, name)
    return None
