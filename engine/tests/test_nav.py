import copy
import json
from datetime import date, timedelta
from pathlib import Path

import httpx
import respx

from app.config import Settings
from app.pipeline import run_ingest
from app.sources.http import PoliteClient
from app.sources.nav import BASE, NavSource, is_simple_job

FIX = Path(__file__).parent / "fixtures"
PAGE = json.loads((FIX / "nav_feedpage.json").read_text())
ENTRY = json.loads((FIX / "nav_feedentry.json").read_text())  # policjant (STYRK 3355) -> nie prosta praca
# termin w nagranym ogłoszeniu (13.12.2026) już minął – test nie może zależeć od dzisiejszej daty
_DUE = (date.today() + timedelta(days=30)).isoformat()
ENTRY["ad_content"]["expires"] = f"{_DUE}T00:00:00+01:00"
ENTRY["ad_content"]["applicationDue"] = f"{_DUE}T00:00:00"


def simple_entry(uuid: str):
    e = copy.deepcopy(ENTRY)
    e["uuid"] = uuid
    e["ad_content"]["uuid"] = uuid
    e["ad_content"]["title"] = "Renholder hotell"
    e["ad_content"]["categoryList"] = [{"categoryType": "STYRK08", "code": "9112", "name": "Renholdere"}]
    e["ad_content"]["description"] = "<p>Lønn 210 kr per time. Gratis bolig. Ingen erfaring nødvendig.</p>"
    # termin z fixture minął 13.12.2026 – oferta wygasałaby od razu (expire_past_deadline), więc zawsze za 30 dni
    due = (date.today() + timedelta(days=30)).isoformat()
    e["ad_content"]["applicationDue"], e["ad_content"]["expires"] = f"{due}T00:00:00", f"{due}T00:00:00+01:00"
    return e


def mock_feed():
    respx.get(f"{BASE}/robots.txt").mock(return_value=httpx.Response(404))
    respx.get(f"{BASE}/api/publicToken").mock(return_value=httpx.Response(200, text="Token:\neyJabc.def.ghi"))
    page = {**PAGE, "next_url": None, "items": PAGE["items"][:4]}
    page["items"][0]["_feed_entry"]["status"] = "ACTIVE"
    page["items"][1]["_feed_entry"]["status"] = "ACTIVE"
    page["items"][2]["_feed_entry"]["status"] = "ACTIVE"
    page["items"][3]["_feed_entry"]["status"] = "INACTIVE"
    respx.get(f"{BASE}/api/v1/feed").mock(return_value=httpx.Response(200, json=page))
    u = [it["url"] for it in page["items"]]
    respx.get(BASE + u[0]).mock(return_value=httpx.Response(200, json=simple_entry("a1")))
    respx.get(BASE + u[1]).mock(return_value=httpx.Response(200, json=ENTRY))  # policjant
    respx.get(BASE + u[2]).mock(return_value=httpx.Response(200, json={"uuid": "x", "status": "INACTIVE"}))
    return page


def src():
    return NavSource("nav_no", {"delay_s": 0}, client=PoliteClient(Settings.from_env(), delay_s=0))


def test_styrk_filter():
    assert not is_simple_job(ENTRY["ad_content"])
    assert is_simple_job(simple_entry("z")["ad_content"])


@respx.mock
def test_fetch_filters_simple_jobs_strips_contacts_and_tracks_inactive():
    page = mock_feed()
    s = src()
    raws = s.fetch()
    assert [r.external_id for r in raws] == ["a1"]
    assert "contactList" not in raws[0].payload  # RODO
    assert page["items"][3]["_feed_entry"]["uuid"] in s.inactive_external_ids
    assert "x" in s.inactive_external_ids
    job = s.normalize(raws[0])
    assert job.country == "NO" and job.salary_currency == "NOK" and job.salary_period == "hour"
    assert job.accommodation == "included"
    emp = s.employer_info(raws[0])
    assert emp["org_number"] == ENTRY["ad_content"]["employer"]["orgnr"]


@respx.mock
def test_pipeline_builds_employer_directory_and_expires(pg_conn):
    mock_feed()
    with pg_conn.cursor() as cur:
        cur.execute("update public.sources set is_enabled = true where slug = 'nav_no'")
    pg_conn.commit()
    r = run_ingest(pg_conn, ["nav_no"], build=lambda k, sl, c: src())
    assert r.sources[0].created == 1
    with pg_conn.cursor() as cur:
        cur.execute(
            "select e.name, e.country, e.org_number, j.employer_id is not null "
            "from public.jobs j join public.employers e on e.id = j.employer_id"
        )
        name, country, orgnr, linked = cur.fetchone()
        assert country == "NO" and orgnr and linked
    # ogłoszenie znika ze źródła jako nieaktywne -> wygasa
    s = src()
    s.inactive_external_ids = {"a1"}
    with pg_conn.cursor() as cur:
        from app.pipeline import expire_inactive

        assert expire_inactive(cur, "nav_no", {"a1"}) == 1
        cur.execute("select review_status from public.jobs")
        assert cur.fetchone()[0] == "expired"


def test_styrk_filter_with_pro_prefixes():
    e = simple_entry("it")["ad_content"]
    e["categoryList"] = [{"categoryType": "STYRK08", "code": "2512", "name": "Programvareutviklere"}]
    assert not is_simple_job(e)
    assert is_simple_job(e, ("25",))
    assert not is_simple_job(ENTRY["ad_content"], ("25",))  # policjant (3355) dalej pomijany
