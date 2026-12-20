import httpx
import respx

from app.config import Settings
from app.sources.bundesagentur import API, BundesagenturSource, refnr_id
from app.sources.http import PoliteClient


def _src(**cfg):
    return BundesagenturSource("ba_test", {"queries": ["Lagerhelfer"], "delay_s": 0, **cfg},
                               client=PoliteClient(Settings.from_env(), delay_s=0))  # fmt: skip


@respx.mock
def test_fetch_and_normalize():
    respx.get("https://rest.arbeitsagentur.de/robots.txt").mock(return_value=httpx.Response(404))
    respx.get(f"{API}/jobs").mock(return_value=httpx.Response(200, json={"stellenangebote": [
        {"refnr": "10000-1-S", "titel": "Lagerhelfer (m/w/d)", "arbeitgeber": "Muster GmbH"},
        {"refnr": "10000-2-S", "titel": "Praktikum Lager", "arbeitgeber": "X"},
    ]}))  # fmt: skip
    respx.get(f"{API}/jobdetails/{refnr_id('10000-1-S')}").mock(return_value=httpx.Response(200, json={
        "titel": "Lagerhelfer (m/w/d)", "refnr": "10000-1-S", "arbeitgeber": "Muster GmbH",
        "stellenbeschreibung": "Wir zahlen 15,50 Euro pro Stunde. Unterkunft wird gestellt.",
        "arbeitsort": {"ort": "Köln", "region": "Nordrhein-Westfalen", "land": "Deutschland"},
        "kontakt": {"email": "x@y.de"},
    }))  # fmt: skip
    src = _src()
    raws = src.fetch()
    assert [r.external_id for r in raws] == ["10000-1-S"]  # praktyka odrzucona
    assert "kontakt" not in raws[0].payload
    job = src.normalize(raws[0])
    assert job and job.country == "DE" and job.city == "Köln"
    assert job.job_url.endswith("/jobdetail/10000-1-S")


def test_foreign_country_skipped():
    from app.sources.base import RawJob

    raw = RawJob(source_slug="ba_test", external_id="1", payload={
        "titel": "Helfer", "refnr": "1", "arbeitsort": {"land": "Österreich"}})  # fmt: skip
    assert _src().normalize(raw) is None
