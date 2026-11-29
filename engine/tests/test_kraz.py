"""Kształt odpowiedzi KRAZ nie jest opisany w specyfikacji – testujemy warianty, które parser ma obsłużyć.

Po otrzymaniu klucza: dodać prawdziwą odpowiedź jako fixture.
"""

import httpx
import pytest
import respx

from app.agencies.kraz import BASE_URL, fetch_abroad_agencies, map_agency, save_agencies
from app.config import Settings
from app.sources.base import SourceNotConfigured

REC = {
    "numerWRejestrze": "12345",
    "nazwaAgencji": "Przykładowa Agencja Sp. z o.o.",
    "nip": "1234567890",
    "formaPrawna": {"kod": "117", "nazwa": "spółka z ograniczoną odpowiedzialnością"},
    "statusWRejestrze": "AKTYWNA",
    "miejsceSiedzibyAgencji": {"ulica": "Długa", "nrDomu": "1", "kodPocztowy": "00-001", "miejscowosc": "Warszawa"},
}


def settings(key="k"):
    s = Settings.from_env()
    return Settings(**{**s.__dict__, "kraz_api_key": key})


def test_map_flat_and_jsonapi():
    a = map_agency(REC)
    assert a["kraz_id"] == "12345" and a["city"] == "Warszawa"
    assert a["address"] == "Długa 1, 00-001, Warszawa"
    assert a["legal_form"] == "spółka z ograniczoną odpowiedzialnością"
    b = map_agency({"id": "x", "type": "agencjaZatrudnienia", "attributes": REC})
    assert b["kraz_id"] == "12345"
    assert map_agency({"nazwaAgencji": "bez numeru"}) is None


def test_no_key_is_stub_not_crash():
    with pytest.raises(SourceNotConfigured, match="apikraz@praca.gov.pl"):
        fetch_abroad_agencies(settings(key=None))


@respx.mock
def test_fetch_pages_with_header_and_filter():
    route = respx.get(url__startswith=BASE_URL).mock(
        side_effect=[
            httpx.Response(200, json={"data": [REC] * 100, "totalItems": 150}),
            httpx.Response(200, json={"data": [REC] * 50, "totalItems": 150}),
        ]
    )
    out = fetch_abroad_agencies(settings())
    assert len(out) == 150 and route.call_count == 2
    req = route.calls[0].request
    assert req.headers["ApiKey"] == "k"
    assert req.url.params["filter[czyUslugiKierowaniaDoPracyZaGranica]"] == "true"


@respx.mock
def test_rate_limit_stops_gracefully():
    respx.get(url__startswith=BASE_URL).mock(return_value=httpx.Response(429))
    assert fetch_abroad_agencies(settings()) == []


def test_save_upsert_keeps_crm_fields(pg_conn):
    assert save_agencies(pg_conn, [REC]) == (1, 0)
    with pg_conn.cursor() as cur:
        cur.execute(
            "update public.agencies set partnership_status = 'contacted', outreach_notes = 'dzwoniłem' "
            "where kraz_id = '12345'"
        )
    pg_conn.commit()
    assert save_agencies(pg_conn, [{**REC, "nazwaAgencji": "Nowa nazwa"}]) == (0, 1)
    with pg_conn.cursor() as cur:
        cur.execute(
            "select name, partnership_status, outreach_notes, kraz_synced_at is not null "
            "from public.agencies where kraz_id = '12345'"
        )
        assert cur.fetchone() == ("Nowa nazwa", "contacted", "dzwoniłem", True)
