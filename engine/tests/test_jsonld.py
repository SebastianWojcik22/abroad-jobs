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
