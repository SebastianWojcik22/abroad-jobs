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
