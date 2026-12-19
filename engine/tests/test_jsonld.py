import json
from decimal import Decimal

from app.sources.ats import _contract
from app.sources.base import RawJob
from app.sources.jsonld import JsonLdSitemapSource, find_job_posting, salary_from_ld, slug_text
from app.sources.text import parse_salary

PAGE = """<html><head><script type="application/ld+json">{"@context":"https://schema.org","@graph":[
{"@type":"WebPage"},{"@type":"JobPosting","title":"Mitarbeiter*in Lager","description":"<p>Kommissionieren</p>",
"identifier":{"@type":"PropertyValue","value":"abc-1"},"datePosted":"2026-12-01T08:00:00+0100",
"hiringOrganization":{"@type":"Organization","name":"Migros Verteilbetrieb"},
"jobLocation":{"@type":"Place","address":{"addressLocality":"Neuendorf","addressCountry":"CH"}},
"employmentType":"Festanstellung (unbefristet)",
"baseSalary":{"@type":"MonetaryAmount","currency":"CHF","value":{"@type":"QuantitativeValue","minValue":4300,
"unitText":"MONTH"}}}]}</script></head><body><h2>Was Sie bewegen</h2><p>Paletten</p>
<h2>Was wir Ihnen bieten</h2><p>Bonus CHF 500</p><h2>Bewerbung &amp; Kontakt</h2><p>Recruiterin</p></body></html>"""


def test_find_job_posting_in_graph():
    jp = find_job_posting(PAGE)
    assert jp and jp["title"] == "Mitarbeiter*in Lager"


def test_slug_text_drops_ids():
    u = "https://jobs.migros.ch/de/unsere-unternehmen/job/gmz/verkauferin-fleisch/acb0e332-e5af-45db-9529-65c7992918fa"
    assert slug_text(u) == "verkauferin fleisch"
    assert slug_text("https://www.jobs.aldi.ch/job/869891701") == "job"


def test_salary_from_ld():
    assert salary_from_ld({"currency": "CHF", "value": {"minValue": 4300, "unitText": "MONTH"}}) == (
        Decimal("4300"), None, "CHF", "month")  # fmt: skip
    assert salary_from_ld({"currency": "CHF", "value": {"unitText": "Month"}}) is None


def test_normalize_cuts_benefits_and_contacts():
    s = JsonLdSitemapSource("jsonld_t", {"company": "t", "country": "CH", "body_start": ["Was Sie bewegen"],
                                         "body_end": ["Was wir Ihnen bieten"]})  # fmt: skip
    from app.sources.jsonld import _BODY
    from app.sources.text import html_to_text, trim_text

    body = trim_text(html_to_text(_BODY.search(PAGE).group(1)), ["Was Sie bewegen"], ["Was wir Ihnen bieten"])
    raw = RawJob(source_slug="jsonld_t", external_id="abc-1", url="https://x/job/1",
                 payload={"ld": find_job_posting(PAGE), "body": body, "url": "https://x/job/1"})  # fmt: skip
    j = s.normalize(raw)
    assert j.country == "CH" and j.city == "Neuendorf" and j.employer_name == "Migros Verteilbetrieb"
    assert j.salary_min == Decimal("4300") and j.salary_period == "month"
    assert "Paletten" in j.description and "Bonus" not in j.description and "Recruiter" not in j.description
    assert j.contract_type == "full_time"


def test_contract_unbefristet_is_not_temporary():
    assert _contract("festanstellung (unbefristet)") == "full_time"
    assert _contract("befristet 6 monate") == "temporary"


def test_benefit_amount_is_not_salary():
    assert parse_salary("eine Entschädigung von bis zu CHF 600.– pro Monat") is None
    assert parse_salary("Freizeitbonus von max. CHF 1000.– pro Jahr") is None
    assert parse_salary("Lohn CHF 4'200 pro Monat").min == Decimal("4200")


def test_retail_title_is_not_cleaning():
    from app.classify import classify_full

    _, cat, _ = classify_full("Mitarbeiter Verkauf (m/w/d)", "Aufgaben\nKassieren\nReinigung der Filiale")
    assert cat == "other"


def test_benefit_amounts_are_not_salary():
    from app.sources.text import parse_salary

    assert parse_salary("a yearly learning budget (2,000 EUR)\n28 days paid leave") is None
    assert parse_salary("Employee Development Budget of €2,000 and four training days") is None
    assert parse_salary("You’ll receive a €100 Catavoucher when you join") is None
    assert parse_salary("Maaltijdcheques van €10\nEen eindejaarspremie") is None
    assert parse_salary("helped brands do over €15 billion’s worth of business") is None
    assert parse_salary("Commission-only | €100K + potential") is None


def test_salary_range_with_em_dash_and_newlines():
    from app.sources.text import parse_salary

    s = parse_salary("The typical starting salary range for this role is:\n€61.100\n—\n€96.600 EUR")
    assert s and s.min == 61100 and s.max == 96600 and s.period == "year"
    s = parse_salary("Pay Range:\n€5.507\n—\n€6.884 EUR")
    assert s and s.min == 5507 and s.max == 6884 and s.period == "month"


class _Resp:
    def __init__(self, text: str) -> None:
        self.text = text


class _FakeHttp:
    def __init__(self, pages: dict[str, str]) -> None:
        self.pages, self.calls = pages, []

    def get(self, url: str) -> _Resp:
        self.calls.append(url)
        return _Resp(self.pages[url])


def _ld(title: str, ident: str, country: str = "CH") -> str:
    ld = {"@type": "JobPosting", "title": title, "identifier": {"value": ident},
          "jobLocation": {"address": {"addressLocality": "Aarau", "addressCountry": country}}}  # fmt: skip
    return f'<script type="application/ld+json">{json.dumps(ld)}</script>'


def test_dedupe_urls_prefers_german_version():
    from app.sources.jsonld import dedupe_urls

    urls = [
        "https://apply.refline.ch/1/0001/pub/1/index.html",
        "https://apply.refline.ch/1/0001/pub/de/index.html",
        "https://apply.refline.ch/1/0002/pub/fr/index.html",
    ]
    out = dedupe_urls(urls, r"refline\.ch/(\d+/\d+)/", ["/pub/de/", "/pub/1/"])
    assert out == [
        "https://apply.refline.ch/1/0001/pub/de/index.html",
        "https://apply.refline.ch/1/0002/pub/fr/index.html",
    ]
    assert dedupe_urls(urls, None, None) == urls


def test_sitemaps_from_robots_and_index():
    base = "https://apply.refline.ch"
    http = _FakeHttp({
        f"{base}/robots.txt": f"User-Agent: *\nSitemap: {base}/a/sitemap.xml\nSitemap: {base}/b/sitemap.xml\n",
        f"{base}/a/sitemap.xml": f"<urlset><url><loc>{base}/1/0001/pub/1/index.html</loc></url>"
                                 f"<url><loc>{base}/1/0001/pub/de/index.html</loc></url></urlset>",
        f"{base}/b/sitemap.xml": "<sitemapindex><sitemap><loc>jobs.xml</loc></sitemap></sitemapindex>",
        f"{base}/b/jobs.xml": f"<urlset><url><loc>{base}/2/0005/pub/de/index.html</loc></url>"
                              f"<url><loc>{base}/3/0009/pub/de/index.html</loc></url></urlset>",
        f"{base}/1/0001/pub/de/index.html": _ld("Mitarbeiter:in Hauswirtschaft 80%", "0001"),
        f"{base}/2/0005/pub/de/index.html": _ld("Lagermitarbeiter (m/w/d)", "0005"),
        f"{base}/3/0009/pub/de/index.html": _ld("Produktionsmitarbeiter", "0009", "DE"),
    })  # fmt: skip
    s = JsonLdSitemapSource("jsonld_refline", {
        "company": "refline", "sitemaps_from_robots": f"{base}/robots.txt", "country": "CH", "countries": ["CH"],
        "job_key": r"refline\.ch/(\d+/\d+)/", "prefer": ["/pub/de/", "/pub/1/"]}, client=http)  # fmt: skip
    raws = s.fetch()
    assert sorted(r.external_id for r in raws) == ["1/0001", "2/0005"]  # DE odpada, wersja /pub/1/ nie jest pobierana
    assert f"{base}/1/0001/pub/1/index.html" not in http.calls


def test_only_basic_skips_specialists():
    base = "https://x.ch"
    http = _FakeHttp({
        f"{base}/sitemap.xml": f"<urlset><url><loc>{base}/job/1</loc></url><url><loc>{base}/job/2</loc></url></urlset>",
        f"{base}/job/1": _ld("Mitarbeiter:in Kommissionierung 100%", "1"),
        f"{base}/job/2": _ld("Senior Fachspezialist:in Finanzbuchhaltung", "2"),
    })  # fmt: skip
    cfg = {"company": "x", "sitemap": f"{base}/sitemap.xml", "country": "CH", "countries": ["CH"]}
    assert len(JsonLdSitemapSource("jsonld_x", cfg, client=http).fetch()) == 2
    raws = JsonLdSitemapSource("jsonld_x", {**cfg, "only_basic": True}, client=http).fetch()
    assert [r.external_id for r in raws] == ["1"]


def test_listing_pages_until_no_new_links():
    base = "https://ohws.example.ch/cc/1/"
    a = '<a class="job job-0" href="https://jobs.x.ch/offene-stellen/{0}/{1}">'
    http = _FakeHttp({
        f"{base}?offset=0": a.format("verkauf", "u1") + a.format("lager", "u2"),
        f"{base}?offset=2": a.format("kasse", "u3"),
        f"{base}?offset=4": a.format("kasse", "u3"),  # ostatnia strona powtarza się – koniec
        "https://jobs.x.ch/offene-stellen/verkauf/u1": _ld("Verkäuferin Volg", "1"),
        "https://jobs.x.ch/offene-stellen/lager/u2": _ld("Lagermitarbeiter", "2"),
        "https://jobs.x.ch/offene-stellen/kasse/u3": _ld("Kassiererin", "3"),
    })  # fmt: skip
    link = r'class="job job-\d+"[^>]*href="([^"]+)"'
    cfg = {"company": "x", "country": "CH", "countries": ["CH"],
           "listing": {"url": base + "?offset={offset}", "link": link, "step": 2}}  # fmt: skip
    raws = JsonLdSitemapSource("jsonld_x", cfg, client=http).fetch()
    assert sorted(r.external_id for r in raws) == ["1", "2", "3"]


def test_clean_title_and_city_case():
    from app.sources.jsonld import clean_title

    assert (
        clean_title("Mitarbeiter Verkauf (w/m/d)<BR />TopShop Winznau") == "Mitarbeiter Verkauf (w/m/d) TopShop Winznau"
    )
    jp = {"title": "Crew", "jobLocation": [{"address": {"addressLocality": "ZUERICH", "addressCountry": "CH"}}]}
    raw = RawJob(
        source_slug="jsonld_t", external_id="1", url="https://x/job/1", payload={"ld": jp, "url": "https://x/job/1"}
    )
    j = JsonLdSitemapSource("jsonld_t", {"company": "t", "country": "CH"}).normalize(raw)
    assert j.city == "Zuerich" and j.title == "Crew"
