"""Import agencji zatrudnienia z rejestru KRAZ (MRPiPS).

Dokumentacja: https://stor.praca.gov.pl/api/plik/informacja/instrukcja_pobierania_kraz
Specyfikacja: https://stor.praca.gov.pl/api/plik/informacja/specyfikacja_uslugi_kraz (v2.1.0)
Warunki:      https://stor.praca.gov.pl/api/plik/informacja/warunki_udostepniania_informacji_kraz

- Klucz: nagłówek `ApiKey` (KRAZ_API_KEY). Dostęp bezpłatny, na wniosek do apikraz@praca.gov.pl.
- Okno: 17:00–07:00, max 20 zapytań na cykl, strona max 100 rekordów.
- Bierzemy agencje, które w poprzednim roku kierowały do pracy za granicą u pracodawców zagranicznych.
- Specyfikacja NIE opisuje kształtu odpowiedzi – parser jest tolerancyjny, surowy rekord trafia do kraz_raw.
  Po otrzymaniu klucza: zapisać prawdziwą odpowiedź jako fixture i zawęzić mapowanie.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

import httpx
import psycopg
from psycopg.types.json import Jsonb

from app.config import Settings
from app.sources.base import SourceNotConfigured

log = logging.getLogger(__name__)

BASE_URL = "https://storapi.praca.gov.pl/api_kraz/v1/agencje-zatrudnienia"
PAGE_SIZE = 100
MAX_REQUESTS = 18  # limit 20/cykl, zostawiamy zapas


def _items(body: Any) -> list[dict[str, Any]]:
    """Lista rekordów niezależnie od opakowania (lista / data / items / content / wynik)."""
    if isinstance(body, list):
        return body
    if isinstance(body, dict):
        for key in ("data", "items", "content", "agencjeZatrudnienia", "wynik", "result"):
            if isinstance(body.get(key), list):
                return body[key]
    return []


def _total(body: Any) -> int | None:
    if isinstance(body, dict):
        for holder in (body, body.get("meta") or {}):
            if isinstance(holder.get("totalItems"), int):
                return holder["totalItems"]
    return None


def _flat(rec: dict[str, Any]) -> dict[str, Any]:
    """JSON:API (`attributes`) albo płaski rekord -> płaski słownik."""
    return {**rec.get("attributes", {}), **{k: v for k, v in rec.items() if k != "attributes"}}


def _addr(a: Any) -> tuple[str | None, str | None]:
    if not isinstance(a, dict):
        return None, None
    city = a.get("miejscowosc") or a.get("nazwaMiejscowosci") or a.get("poczta")
    street = " ".join(str(x) for x in (a.get("ulica"), a.get("nrDomu"), a.get("nrLokalu")) if x)
    parts = [p for p in (street, a.get("kodPocztowy"), city) if p]
    return (", ".join(parts) or None), city


def map_agency(rec: dict[str, Any]) -> dict[str, Any] | None:
    r = _flat(rec)
    number = r.get("numerWRejestrze")
    name = r.get("nazwaAgencji")
    if not number or not name:
        return None
    address, city = _addr(r.get("miejsceSiedzibyAgencji"))
    legal = r.get("formaPrawna")
    return {
        "kraz_id": str(number),
        "name": str(name).strip(),
        "nip": r.get("nip"),
        "legal_form": legal.get("nazwa") if isinstance(legal, dict) else legal,
        "address": address,
        "city": city,
        "kraz_status": r.get("statusWRejestrze") if isinstance(r.get("statusWRejestrze"), str) else None,
        "kraz_raw": rec,
    }


def fetch_abroad_agencies(settings: Settings, client: httpx.Client | None = None) -> list[dict[str, Any]]:
    key = getattr(settings, "kraz_api_key", None)
    if not key:
        raise SourceNotConfigured(
            "Brak KRAZ_API_KEY. Wniosek: podpisane profilem zaufanym 'Warunki' na apikraz@praca.gov.pl "
            "(instrukcja w sources/README.md)."
        )
    own = client is None
    client = client or httpx.Client(timeout=60)
    out: list[dict[str, Any]] = []
    try:
        for page in range(1, MAX_REQUESTS + 1):
            resp = client.get(
                BASE_URL,
                headers={"ApiKey": key, "Accept": "application/json", "User-Agent": settings.user_agent},
                params={
                    "filter[czyUslugiKierowaniaDoPracyZaGranica]": "true",
                    "page[number]": page,
                    "page[size]": PAGE_SIZE,
                },
            )
            if resp.status_code == 429:
                log.warning("KRAZ: limit zapytań (429) – przerywam, reszta w kolejnym cyklu")
                break
            resp.raise_for_status()
            body = resp.json()
            items = _items(body)
            out.extend(items)
            total = _total(body)
            if not items or len(items) < PAGE_SIZE or (total is not None and len(out) >= total):
                break
    finally:
        if own:
            client.close()
    return out


def save_agencies(conn: psycopg.Connection, records: list[dict[str, Any]]) -> tuple[int, int]:
    """Upsert po numerze KRAZ. Nie nadpisuje danych CRM (status współpracy, notatki, kontakty)."""
    created = updated = 0
    now = datetime.now(UTC)
    with conn.cursor() as cur:
        for rec in records:
            a = map_agency(rec)
            if not a:
                continue
            cur.execute(
                """insert into public.agencies (kraz_id, name, nip, legal_form, address, city, kraz_status,
                                                kraz_raw, kraz_synced_at)
                   values (%(kraz_id)s, %(name)s, %(nip)s, %(legal_form)s, %(address)s, %(city)s, %(kraz_status)s,
                           %(raw)s, %(now)s)
                   on conflict (kraz_id) do update set name = excluded.name, nip = excluded.nip,
                     legal_form = excluded.legal_form, address = excluded.address, city = excluded.city,
                     kraz_status = excluded.kraz_status, kraz_raw = excluded.kraz_raw,
                     kraz_synced_at = excluded.kraz_synced_at
                   returning (xmax = 0)""",
                {**a, "raw": Jsonb(a["kraz_raw"]), "now": now},
            )
            if cur.fetchone()[0]:
                created += 1
            else:
                updated += 1
    conn.commit()
    return created, updated
