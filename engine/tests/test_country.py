"""Kraj pracy (błąd z 19.12.2026: oferty NAV z pracą na Cyprze pokazane jako „Norwegia, 6 000 zł”)."""

import copy
from decimal import Decimal

from app.countries import countries_in_title, nav_country, title_country_mismatch
from app.sources.base import RawJob
from app.sources.nav import NavSource
from app.verify import CheckContext, check_job
from tests.test_nav import ENTRY

CTX = CheckContext(
    max_monthly_pln={"*": Decimal(30000)},
    currency={"NO": "NOK", "BE": "EUR", "CH": "CHF"},
    countries=frozenset({"NO", "BE", "CH", "IS"}),
    min_monthly_pln={"NO": Decimal(8000), "BE": Decimal(7000), "*": Decimal(5000)},
)


def job(**kw):
    base = {
        "title": "Customer Support Advisor",
        "description": "Salary 1350 EUR per month gross.",
        "country": "NO",
        "category": "office",
        "salary_min": Decimal(1350),
        "salary_max": None,
        "salary_currency": "EUR",
        "salary_period": "month",
        "salary_raw_text": None,
        "monthly_pln": Decimal(9000),
    }
    base.update(kw)
    return base


def test_nav_country_map():
    assert nav_country("KYPROS") == "CY"
    assert nav_country("Spania") == "ES"
    assert nav_country("SVEITS") == "CH"
    assert nav_country("NORGE") == "NO"
    assert nav_country(None) == "NO"  # brak kraju w ogłoszeniu NAV = Norwegia
    assert nav_country("ATLANTIS") == "XX"  # nie zgadujemy


def _raw(country: str) -> RawJob:
    ad = copy.deepcopy(ENTRY["ad_content"])
    ad["title"] = "Norwegian-Speaking Customer Support Advisor Gaming Industry | Cyprus"
    ad["workLocations"] = [{"country": country, "city": None, "county": None, "municipal": None}]
    return RawJob(source_slug="nav_no", external_id=ad["uuid"], url=ad["link"], payload=ad, hash_fields=["uuid"])


def test_nav_normalize_takes_work_country_from_ad():
    src = NavSource("nav_no", {"delay_s": 0})
    assert src.normalize(_raw("KYPROS")).country == "CY"
    assert src.normalize(_raw("NORGE")).country == "NO"
    assert src.employer_info(_raw("SPANIA"))["country"] == "ES"


def test_unsupported_country_is_not_published():
    assert "country_unsupported" in check_job(job(country="CY"), CTX)
    assert "country_unsupported" in check_job(job(country="XX"), CTX)
    assert "country_unsupported" not in check_job(job(country="NO"), CTX)


def test_title_names_other_country():
    # zgłoszone oferty: kraj NO, a w tytule Cypr / Hiszpania / Grecja / „på Island”
    for t in (
        "Norwegian-Speaking Customer Support Advisor Digital Services | Cyprus",
        "Norwegian Customer Consultant in Torrevieja, Spain",
        "Norwegian speaking jobs in Greece",
        "Islandsktalende legespesialist søkes til rus- og avhengighetsklinikk på Island",
    ):
        assert title_country_mismatch(t, "NO"), t
        assert "country_mismatch" in check_job(job(title=t), CTX)
    # polski tytuł też się liczy
    pl = {"pl": "Konsultant obsługi klienta, Cypr", "src": "Customer Support Advisor"}
    assert "country_mismatch" in check_job(job(title_tr=pl), CTX)


def test_title_country_no_false_positives():
    # „Norwegian-speaking” to język; nazwa własnego kraju, części kraju i kilka krajów z naszym – OK
    ok = [
        ("Norwegian-Speaking Customer Support Advisor", "NO"),
        ("Tjen godt på salg - mens du reiser og opplever hele Norge!", "NO"),
        ("Vernepleier til varierte oppdrag i vakre Nord-Norge", "NO"),
        ("Accountmanager New Business | Zuid-holland", "NL"),
        ("Enterprise Sales Engineer - UK/Ireland", "IE"),
        ("Hydraulik (Austria) (m / k / n)", "AT"),
        ("Order Picker (K/M), Gent, Belgia", "BE"),
        ("Island Resort Housekeeper", "NO"),  # „island” po angielsku to wyspa
        ("Pracownik magazynu", "NL"),
    ]
    for t, c in ok:
        assert not title_country_mismatch(t, c), (t, countries_in_title(t))


def test_low_pay_goes_to_manual_review():
    # 6 000 zł/mies. w Norwegii: tyle co w Polsce – oferta czeka na ręczną ocenę (nie jest odrzucana)
    assert "pay_low" in check_job(job(monthly_pln=Decimal(6000)), CTX)
    assert "pay_low" not in check_job(job(monthly_pln=Decimal(9000)), CTX)
    # próg kraju, a bez progu kraju – próg ogólny '*'
    assert "pay_low" not in check_job(job(country="CH", salary_currency="CHF", monthly_pln=Decimal(6000)), CTX)
    assert "pay_low" in check_job(job(country="CH", salary_currency="CHF", monthly_pln=Decimal(4000)), CTX)
