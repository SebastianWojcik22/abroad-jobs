"""Katalog pracodawców z OpenStreetMap (ODbL, © OpenStreetMap contributors).

Dane: oficjalne wycinki krajów z Geofabrik (plik .osm.pbf), filtrowane lokalnie biblioteką pyosmium.
(Publiczne serwery Overpass blokują współdzielone runnery GitHuba.)

Bierzemy tylko dane FIRMOWE opublikowane w OSM: nazwa, miejscowość, strona www, telefon firmy,
e-mail ogólny (info@, reception@...). Adresy imienne pomijamy (RODO) – tak samo jak w enrich.py.
Grupa docelowa: hotele, hostele, pensjonaty, schroniska górskie, kempingi, restauracje (sezonowa praca w turystyce).
"""

from __future__ import annotations

import logging
import re
import tempfile
from pathlib import Path
from typing import Any

import httpx
import psycopg

from app.enrich import GENERIC_LOCALPARTS
from app.pipeline import clean_website

log = logging.getLogger(__name__)

GEOFABRIK = "https://download.geofabrik.de/{path}-latest.osm.pbf"
GEOFABRIK_PATHS = {
    "CH": "europe/switzerland", "AT": "europe/austria", "NO": "europe/norway", "IS": "europe/iceland",
    "SE": "europe/sweden", "DK": "europe/denmark", "FI": "europe/finland", "NL": "europe/netherlands",
    "BE": "europe/belgium", "LU": "europe/luxembourg", "FO": "europe/faroe-islands", "LI": "europe/liechtenstein",
}  # fmt: skip
OSM_ATTRIBUTION = "© OpenStreetMap contributors (ODbL)"

# tag OSM -> branża w katalogu pracodawców
INDUSTRY = {
    ("tourism", "hotel"): "hotel",
    ("tourism", "motel"): "hotel",
    ("tourism", "hostel"): "hostel",
    ("tourism", "guest_house"): "pensjonat",
    ("tourism", "alpine_hut"): "schronisko górskie",
    ("tourism", "chalet"): "chalet",
    ("tourism", "camp_site"): "kemping",
    ("amenity", "restaurant"): "restauracja",
}


TOURISM = {"hotel", "motel", "hostel", "guest_house", "alpine_hut", "chalet", "camp_site"}
CONTACT_KEYS = ("website", "contact:website", "url", "email", "contact:email", "phone", "contact:phone")


def wanted(tags: dict[str, str], restaurants: bool = True) -> bool:
    """Obiekt z nazwą, w turystyce, z jakimkolwiek kontaktem (restauracje: tylko z www lub e-mailem)."""
    if not tags.get("name"):
        return False
    if tags.get("tourism") in TOURISM:
        return any(tags.get(k) for k in CONTACT_KEYS)
    if restaurants and tags.get("amenity") == "restaurant":
        return any(tags.get(k) for k in CONTACT_KEYS[:5])
    return False


def _first(tags: dict[str, str], *keys: str) -> str | None:
    for k in keys:
        v = (tags.get(k) or "").strip()
        if v:
            return v.split(";")[0].strip()
    return None


def generic_email(value: str | None) -> str | None:
    """Tylko adres ogólny (info@, reception@, jobs@...). Imienne (jan.kowalski@) odrzucamy."""
    if not value:
        return None
    m = re.fullmatch(r"\s*([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\s*", value)
    if not m:
        return None
    local = m.group(1).lower()
    return f"{local}@{m.group(2).lower()}" if local in GENERIC_LOCALPARTS else None


def clean_phone(value: str | None) -> str | None:
    if not value:
        return None
    v = re.sub(r"[^\d+]", "", value)
    return v if 8 <= len(v.lstrip("+")) <= 15 else None


def parse_elements(data: dict[str, Any], country: str) -> list[dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for el in data.get("elements", []):
        tags: dict[str, str] = el.get("tags") or {}
        name = (tags.get("name") or "").strip()
        if not name or len(name) > 120:
            continue
        industry = next((v for (k, val), v in INDUSTRY.items() if tags.get(k) == val), None)
        city = _first(tags, "addr:city", "addr:place", "addr:village", "addr:town")
        rec = {
            "name": f"{name}, {city}" if city and city.lower() not in name.lower() else name,
            "country": country.upper(),
            "city": city,
            "region": _first(tags, "addr:canton", "addr:state", "is_in:canton"),
            "website_url": clean_website(_first(tags, "website", "contact:website", "url")),
            "contact_email": generic_email(_first(tags, "email", "contact:email")),
            "contact_phone": clean_phone(_first(tags, "phone", "contact:phone")),
            "industry": industry,
            "osm_url": f"https://www.openstreetmap.org/{el.get('type')}/{el.get('id')}",
        }
        if not (rec["website_url"] or rec["contact_email"] or rec["contact_phone"]):
            continue
        key = rec["name"].lower()
        prev = out.get(key)
        if prev is None or sum(bool(rec[k]) for k in ("website_url", "contact_email", "contact_phone")) > sum(
            bool(prev[k]) for k in ("website_url", "contact_email", "contact_phone")
        ):
            out[key] = rec
    return list(out.values())


def extract_file(path: str | Path, restaurants: bool = True) -> list[dict[str, Any]]:
    """Przegląd pliku .osm.pbf / .osm – tylko tagi (bez geometrii), więc szybko i bez dużej pamięci."""
    import osmium  # pyosmium: instalowany tylko dla kroku osm

    elements: list[dict[str, Any]] = []

    class H(osmium.SimpleHandler):
        def _take(self, kind: str, o: Any) -> None:
            tags = {t.k: t.v for t in o.tags}
            if wanted(tags, restaurants):
                elements.append({"type": kind, "id": o.id, "tags": tags})

        def node(self, o: Any) -> None:
            if len(o.tags):
                self._take("node", o)

        def way(self, o: Any) -> None:
            if len(o.tags):
                self._take("way", o)

        def relation(self, o: Any) -> None:
            if len(o.tags):
                self._take("relation", o)

    H().apply_file(str(path))
    return elements


def fetch_osm(country: str, restaurants: bool = True, user_agent: str = "abroad-jobs-bot/0.1") -> list[dict[str, Any]]:
    path = GEOFABRIK_PATHS.get(country.upper())
    if not path:
        raise ValueError(f"Brak wycinka Geofabrik dla {country} (dodaj do GEOFABRIK_PATHS)")
    url = GEOFABRIK.format(path=path)
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "extract.osm.pbf"
        with httpx.stream("GET", url, timeout=600, follow_redirects=True, headers={"User-Agent": user_agent}) as r:
            r.raise_for_status()
            with f.open("wb") as out:
                for chunk in r.iter_bytes(1 << 20):
                    out.write(chunk)
        log.info("Geofabrik %s: %.0f MB", country, f.stat().st_size / 1e6)
        elements = extract_file(f, restaurants)
    log.info("OSM %s: %d obiektów z kontaktem", country, len(elements))
    return parse_elements({"elements": elements}, country)


def save_employers(conn: psycopg.Connection, source_id: str | None, rows: list[dict[str, Any]]) -> int:
    sql = """insert into public.employers (name, country, city, region, website_url, contact_email, contact_phone,
                                            contact_source_url, industry, source_id)
             values (%(name)s, %(country)s, %(city)s, %(region)s, %(website_url)s, %(contact_email)s, %(contact_phone)s,
                     %(osm_url)s, %(industry)s, %(source_id)s)
             on conflict (country, lower(name)) do update set
               last_seen_at = now(),
               city = coalesce(public.employers.city, excluded.city),
               region = coalesce(public.employers.region, excluded.region),
               website_url = coalesce(public.employers.website_url, excluded.website_url),
               contact_email = coalesce(public.employers.contact_email, excluded.contact_email),
               contact_phone = coalesce(public.employers.contact_phone, excluded.contact_phone),
               contact_source_url = coalesce(public.employers.contact_source_url, excluded.contact_source_url),
               industry = coalesce(public.employers.industry, excluded.industry)"""
    with conn.cursor() as cur:
        cur.executemany(sql, [{**r, "source_id": source_id} for r in rows])
    conn.commit()
    return len(rows)
