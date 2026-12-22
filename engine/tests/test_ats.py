import httpx
import respx

from app.config import Settings
from app.sources.ats import (
    EXCLUDE_TITLE,
    GreenhouseSource,
    PersonioSource,
    RecruiteeSource,
    country_from_text,
)
from app.sources.http import PoliteClient


def client():
    return PoliteClient(Settings.from_env(), delay_s=0)


def test_exclude_title_drops_only_trainees():
    for t in ["Küchenhilfe (m/w/d)", "Store Manager", "IT Support", "Receptionist", "Sales Advisor", "Chef de Partie"]:
        assert not EXCLUDE_TITLE.search(t), t
    for t in [
        "Werkstudent Lager",
        "Lernende/r Detailhandel",
        "Praktikum Marketing",
        "Trainee",
        "Stage cuisine",
        "Schnupperlehren",
        "Berufserkundung Detailhandel",
        "Spontanbewerbung Detailhandel LANDI",
    ]:
        assert EXCLUDE_TITLE.search(t), t


def test_country_from_text():
    assert country_from_text("Zurich") == "CH"
    assert country_from_text("Remote (Germany)") == "DE"
    assert country_from_text("Wien") == "AT"
    assert country_from_text("Nowhere") is None


@respx.mock
def test_recruitee_uses_structured_salary():
    respx.get("https://acme.recruitee.com/robots.txt").mock(return_value=httpx.Response(404))
    offers = {
        "offers": [
            {"id": 7, "title": "Magazijnmedewerker", "country_code": "NL", "city": "Venlo", "status": "published",
             "description": "<p>Werk in ons magazijn.</p>", "requirements": "", "careers_url": "https://acme.recruitee.com/o/m",
             "careers_apply_url": "https://acme.recruitee.com/o/m/c/new", "published_at": "2026-12-01 10:00:00 UTC",
             "salary": {"min": "14.5", "max": "16", "currency": "EUR", "period": "hour"}, "mailbox_email": "x@y.z"},
            {"id": 8, "title": "Stagiair HR", "country_code": "NL", "status": "published", "careers_url": "u"},
        ]
    }  # fmt: skip
    respx.get("https://acme.recruitee.com/api/offers/").mock(return_value=httpx.Response(200, json=offers))
    s = RecruiteeSource("rc_acme", {"company": "acme", "countries": ["NL"]}, client=client())
    raws = s.fetch()
    assert len(raws) == 1 and "mailbox_email" not in raws[0].payload
    job = s.normalize(raws[0])
    assert (job.salary_min, job.salary_max, job.salary_currency, job.salary_period) == (14.5, 16, "EUR", "hour")


@respx.mock
def test_greenhouse_country_from_location():
    respx.get("https://boards-api.greenhouse.io/robots.txt").mock(return_value=httpx.Response(404))
    data = {
        "jobs": [
            {"id": 1, "title": "Housekeeping Attendant", "location": {"name": "Zurich"}, "absolute_url": "https://x/1",
             "content": "&lt;p&gt;Schöne Arbeit&lt;/p&gt;", "company_name": "Ruby"},
            {"id": 2, "title": "Housekeeping Attendant", "location": {"name": "London"}, "absolute_url": "https://x/2"},
        ]
    }  # fmt: skip
    respx.get(url__startswith="https://boards-api.greenhouse.io/v1/boards/ruby/jobs").mock(
        return_value=httpx.Response(200, json=data)
    )
    s = GreenhouseSource("gh_ruby", {"company": "ruby", "countries": ["CH", "DE"]}, client=client())
    raws = s.fetch()
    assert [r.external_id for r in raws] == ["1"]
    job = s.normalize(raws[0])
    assert job.country == "CH" and job.description == "Schöne Arbeit"


@respx.mock
def test_personio_xml():
    respx.get("https://acme.jobs.personio.de/robots.txt").mock(return_value=httpx.Response(404))
    xml = """<?xml version="1.0"?><workzag-jobs><position><id>42</id><subcompany>Acme AG</subcompany>
    <office>Luzern</office><name>Mitarbeiter Produktion</name><employmentType>permanent</employmentType>
    <schedule>full-time</schedule><createdAt>2026-12-01T10:00:00+00:00</createdAt>
    <jobDescriptions><jobDescription><name>Aufgaben</name><value>&lt;p&gt;Verpackung&lt;/p&gt;</value></jobDescription>
    </jobDescriptions></position></workzag-jobs>"""
    respx.get("https://acme.jobs.personio.de/xml").mock(return_value=httpx.Response(200, text=xml))
    s = PersonioSource("ps_acme", {"company": "acme", "countries": ["CH"]}, client=client())
    raws = s.fetch()
    assert len(raws) == 1
    job = s.normalize(raws[0])
    assert job.country == "CH" and job.employer_name == "Acme AG" and "Verpackung" in job.description
    assert job.job_url == "https://acme.jobs.personio.de/job/42"


def test_salary_must_belong_to_job_country():
    from app.sources.ats import salary_for_country, title_fits_country

    multi = "Compensation range:\nParis:\n€51,000–€76,000 gross annually.\nGeneva: CHF 95,000 - 120,000 per year"
    assert salary_for_country(multi, "CH").currency == "CHF"
    assert salary_for_country("Barcelona: €49,000–€80,000 gross annually\nOther locations: tbd", "CH") is None
    assert salary_for_country("In Germany, the base salary range is EUR 61,000 - 74,000.", "DE").min == 61000
    assert salary_for_country("Praca z Polski do Holandii, stawka 15 EUR/h brutto", "NL").min == 15
    assert not title_fits_country("People Technology Analyst | Spain", "DE")
    assert title_fits_country("Kellner (m/w/d) Zürich", "CH")


def test_discover_slug_guesses_and_same_company():
    from app.ats_discover import same_company, slug_guesses

    assert slug_guesses("Leonardo Hotels GmbH", "https://www.leonardo-hotels.com/x")[0] == "leonardo-hotels"
    assert "leonardohotels" in slug_guesses("Leonardo Hotels GmbH")
    assert same_company("Leonardo Hotels", {"Leonardo Hotels NL"})
    assert not same_company("Obi", {"Oxygen Business Intelligence"})


@respx.mock
def test_teamtailor_rss():
    from app.sources.ats import TeamtailorSource

    rss = """<?xml version="1.0"?><rss xmlns:tt="https://teamtailor.com/locations"><channel><title>X</title>
    <item><title>Lagermedarbetare</title><description>&lt;p&gt;Lön 160 kr/h&lt;/p&gt;</description>
    <pubDate>Fri, 18 Dec 2026 09:13:51 +0100</pubDate><link>https://x.teamtailor.com/jobs/1-lager</link><guid>g1</guid>
    <tt:locations><tt:location><tt:city>Aarhus</tt:city><tt:country>Denmark</tt:country></tt:location></tt:locations>
    </item><item><title>Engineer</title><link>https://x.teamtailor.com/jobs/2</link><guid>g2</guid>
    <tt:locations><tt:location><tt:country>United States</tt:country></tt:location></tt:locations>
    </item></channel></rss>"""
    respx.get("https://x.teamtailor.com/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://x.teamtailor.com/jobs.rss").mock(return_value=httpx.Response(200, text=rss))
    src = TeamtailorSource("tt_x", {"company": "x", "countries": ["DK"]}, client=client())
    raws = src.fetch()
    assert [r.external_id for r in raws] == ["g1"]
    job = src.normalize(raws[0])
    assert job and job.country == "DK" and job.city == "Aarhus"


def test_adzuna_probe_needs_keys():
    import pytest

    from app.adzuna_probe import probe
    from app.sources.base import SourceNotConfigured

    s = Settings.from_env()
    s = s.__class__(**{**s.__dict__, "adzuna_app_id": None, "adzuna_app_key": None})
    with pytest.raises(SourceNotConfigured):
        probe(s)


def test_country_from_text_outside_europe():
    from app.sources.ats import country_from_text

    assert country_from_text("Hawke's Bay, New Zealand") == "NZ"
    assert country_from_text("Sydney NSW") == "AU"
    assert country_from_text("Banff, Alberta") == "CA"
    assert country_from_text("Zürich") == "CH"


def test_discover_license_for_every_ats():
    """20.12.2026: zapis źródeł padł na KeyError 'teamtailor' po 80 min sondowania."""
    from app.ats_discover import ATS_ORDER, LICENSE

    assert set(ATS_ORDER) <= set(LICENSE)


def test_discover_skips_firms_without_simple_jobs():
    """20.12.2026: ats-discover dodał Cresta, Teneo, Tide… – same oferty biurowe, zero prostych prac."""
    from app.ats_discover import has_simple_jobs

    assert not has_simple_jobs(["AI Deployment Manager", "Applied Data Scientist", "Commercial Counsel, EMEA"])
    assert not has_simple_jobs(["Spesialrevisor innen internkontroll", "Senior Software Engineer"])
    assert not has_simple_jobs(["Stage Campagne & Promotie", "Product Owner"])
    assert not has_simple_jobs([])
    assert has_simple_jobs(["Cleaners - Season 2027", "Forklift Supervisor"])
    assert has_simple_jobs(["Head of Sales", "Lagerhelfer / Kommissionierer (m/w/d)"])
    assert has_simple_jobs(["Vi søker Kjøkkenmedarbeider/kokk hos Jordbærpikene"])
    assert has_simple_jobs(["Restaurantmedarbeider"])
    assert has_simple_jobs(["Hausmeister (m/w/d)"])


def test_promote_skips_unknown_ats_and_office_only():
    """Nieznany ATS albo firma z samymi ofertami biurowymi nie przerywa zapisu i nie trafia do bazy."""
    from app.ats_discover import promote

    class Conn:
        def cursor(self):
            raise AssertionError("nie powinno zapisywać")

        def commit(self):
            pass

    found = [
        {"ats": "workday", "slug": "x", "name": "X", "countries": {"CH"}, "titles": ["Cleaner"]},
        {"ats": "greenhouse", "slug": "cresta", "name": "Cresta", "countries": {"DE"}, "titles": ["Data Scientist"]},
    ]
    assert promote(Conn(), found) == 0


def test_discover_respects_robots():
    """21.12.2026: 12 firm z Teamtailor (Maersk, Rema 1000…) dodano mimo zakazu w robots.txt."""
    import httpx

    from app.ats_discover import _probe

    rss = '<?xml version="1.0"?><rss><channel><title>X</title><item><title>Cleaner</title></item></channel></rss>'

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/robots.txt":
            body = "User-agent: *\nDisallow: /jobs.rss\n" if req.url.host.startswith("blocked") else ""
            return httpx.Response(200, text=body)
        return httpx.Response(200, text=rss)

    c = httpx.Client(transport=httpx.MockTransport(handler), headers={"User-Agent": "abroad-jobs-bot/0.1"})
    assert _probe(c, "teamtailor", "blocked") is None
    assert _probe(c, "teamtailor", "open")["count"] == 1
