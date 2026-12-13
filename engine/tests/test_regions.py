from decimal import Decimal

from app.regions import canton_for, region_for
from app.verify import CheckContext, check_job, min_wage_for


def test_canton_for_names_and_exonyms():
    assert canton_for("Zürich") == "ZH"
    assert canton_for("Geneva") == "GE"
    assert canton_for("8001 Zürich") == "ZH"
    assert canton_for("Bern-Brünnen") == "BE"
    assert canton_for("Gossau (SG)") == "SG"
    assert canton_for("Neuchâtel") == "NE"


def test_canton_for_unknown_or_ambiguous():
    assert canton_for("Gossau") is None  # gmina w SG i ZH
    assert canton_for("Switzerland") is None
    assert canton_for("Zürich; Geneva") is None  # dwa kantony
    assert canton_for(None) is None


def test_region_only_for_ch():
    assert region_for({"country": "CH", "city": "Lugano"}) == "TI"
    assert region_for({"country": "DE", "city": "Zürich"}) is None


CTX = CheckContext(
    min_wages={("CH", "construction"): (Decimal("4747"), "CHF", "month")},
    region_min_wages={("CH", "warehouse", "GE"): (Decimal("24.59"), "CHF", "hour")},
)


def test_regional_min_wage_first_then_country():
    assert min_wage_for({"country": "CH", "category": "warehouse", "region": "GE"}, CTX)[0] == Decimal("24.59")
    assert min_wage_for({"country": "CH", "category": "warehouse", "region": "ZH"}, CTX) is None
    assert min_wage_for({"country": "CH", "category": "construction", "region": "GE"}, CTX)[0] == Decimal("4747")


def test_no_salary_passes_with_cantonal_minimum():
    job = {"title": "Lagermitarbeiter", "country": "CH", "category": "warehouse", "region": "GE", "city": "Genève"}
    assert "no_salary" not in check_job(job, CTX)
    assert "no_salary" in check_job({**job, "region": "ZH", "city": "Zürich"}, CTX)
