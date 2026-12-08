import json
from pathlib import Path

import httpx
import respx

from app.config import Settings
from app.sources.http import PoliteClient
from app.sources.jobtech import API, JobTechSource
from app.sources.text import detect_accommodation, parse_salary

HITS = json.loads((Path(__file__).parent / "fixtures" / "jobtech_hits_sample.json").read_text())


def src(cfg=None):
    return JobTechSource(
        "jobtech_se", {"queries": ["städare"], "per_query": 100, **(cfg or {})},
        client=PoliteClient(Settings.from_env(), delay_s=0),
    )  # fmt: skip


@respx.mock
def test_fetch_dedups_and_normalizes():
    respx.get("https://jobsearch.api.jobtechdev.se/robots.txt").mock(return_value=httpx.Response(404))
    respx.get(url__startswith=API).mock(return_value=httpx.Response(200, json={"hits": HITS + HITS[:1]}))
    s = src()
    raws = s.fetch()
    assert len(raws) == len(HITS)  # duplikat odrzucony
    job = s.normalize(raws[0])
    assert job.country == "SE" and job.title and job.job_url.startswith("https://")
    assert job.salary_min is None or job.salary_currency == "SEK"
    assert job.accommodation in ("unknown", "included", "paid", "not_included")


@respx.mock
def test_skips_ads_outside_sweden():
    respx.get("https://jobsearch.api.jobtechdev.se/robots.txt").mock(return_value=httpx.Response(404))
    abroad = {**HITS[0], "id": "x1", "workplace_address": {"country_code": "155"}}
    respx.get(url__startswith=API).mock(return_value=httpx.Response(200, json={"hits": [abroad]}))
    assert src().fetch() == []


def test_swedish_salary_and_housing_phrases():
    s = parse_salary("Timlön 145 kr/tim enligt avtal", kr_currency="SEK")
    assert (s.min, s.currency, s.period) == (145, "SEK", "hour")
    # bez okresu: 145 SEK (~13 EUR) realnie może być tylko stawką godzinową
    assert parse_salary("Lön 145 kr", kr_currency="SEK").period == "hour"
    assert parse_salary("Lön 9000 kr", kr_currency="SEK") is None  # ~780 EUR: tydzień czy miesiąc? nie zgadujemy
    assert parse_salary("145 kr/tim") is None  # bez wskazania kraju "kr" ignorujemy
    assert detect_accommodation("Fritt boende ingår under säsongen").status == "included"
