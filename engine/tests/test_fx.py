import json
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
import respx

from app.fx.convert import convert_salary, fmt_int, to_monthly
from app.fx.nbp import NBP_TABLE_A_URL, fetch_table_a, parse_table_a

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "nbp_table_a.json").read_text())


@pytest.fixture
def fx():
    return parse_table_a(FIXTURE)


def test_parse_table_a(fx):
    assert fx.table_no == "231/A/NBP/2026"
    assert fx.rate("EUR") == Decimal("4.4673")
    assert fx.rate("pln") == 1
    for code in ("SEK", "NOK", "DKK", "ISK", "CHF"):
        assert fx.rate(code) > 0


def test_missing_currency_raises(fx):
    with pytest.raises(KeyError, match="XYZ"):
        fx.rate("XYZ")


@respx.mock
def test_fetch_table_a_uses_nbp():
    respx.get(NBP_TABLE_A_URL).mock(return_value=httpx.Response(200, json=FIXTURE))
    assert fetch_table_a().rate_date.isoformat() == "2026-11-27"


def test_to_monthly_periods():
    h = Decimal(40)
    assert to_monthly(Decimal(100), "hour", h) == Decimal(100) * 40 * 52 / 12
    assert to_monthly(Decimal(1200), "year", h) == 100
    assert to_monthly(Decimal(5000), "month", h) == 5000


def test_fmt_int():
    assert fmt_int(12400) == "12 400"
    assert fmt_int(950) == "950"


def test_convert_monthly_eur_range(fx):
    d = convert_salary(
        salary_min=Decimal(4500),
        salary_max=Decimal(4750),
        currency="EUR",
        period="month",
        salary_type="gross",
        hours_per_week=Decimal(40),
        fx=fx,
    )
    # 4500 * 4.4673 = 20102.85 -> 20 100 ; 4750 * 4.4673 = 21219.7 -> 21 200
    assert (d.monthly_min, d.monthly_max) == (20100, 21200)
    assert d.text == "ok. 20 100–21 200 zł/mies. brutto (4 500–4 750 €/mies.)"
    assert d.rate_date == "2026-11-27"


def test_convert_hourly_sek_unknown_type(fx):
    d = convert_salary(
        salary_min=Decimal(150),
        salary_max=None,
        currency="SEK",
        period="hour",
        salary_type="unknown",
        hours_per_week=Decimal(40),
        fx=fx,
    )
    assert d.monthly_max is None and d.hourly_max is None
    assert d.hourly_min == 60  # 150 * 0.3993 = 59.9
    assert d.text.startswith("ok. ") and "brutto/netto nieznane" in d.text
