"""Przeliczanie wynagrodzeń na walutę docelową marki i ich prezentacja."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from app.fx.nbp import FxTable

Period = Literal["hour", "day", "week", "month", "year"]
WEEKS_PER_MONTH = Decimal(52) / Decimal(12)
HOURS_PER_DAY_DEFAULT = Decimal(8)

CURRENCY_SYMBOLS = {
    "EUR": "€",
    "PLN": "zł",
    "CHF": "CHF",
    "SEK": "SEK",
    "NOK": "NOK",
    "DKK": "DKK",
    "ISK": "ISK",
    "GBP": "£",
    "USD": "$",
}


def to_monthly(amount: Decimal, period: Period, hours_per_week: Decimal) -> Decimal:
    """Kwota z danego okresu -> miesięcznie, przy założonych godzinach tygodniowo (per kraj)."""
    hours_per_month = hours_per_week * WEEKS_PER_MONTH
    match period:
        case "hour":
            return amount * hours_per_month
        case "day":
            days_per_week = hours_per_week / HOURS_PER_DAY_DEFAULT
            return amount * days_per_week * WEEKS_PER_MONTH
        case "week":
            return amount * WEEKS_PER_MONTH
        case "month":
            return amount
        case "year":
            return amount / 12
    raise ValueError(f"Nieznany okres: {period}")


def to_hourly(amount: Decimal, period: Period, hours_per_week: Decimal) -> Decimal:
    return to_monthly(amount, period, hours_per_week) / (hours_per_week * WEEKS_PER_MONTH)


def _round_to(value: Decimal, step: int) -> int:
    return int((value / step).quantize(Decimal(1), rounding=ROUND_HALF_UP) * step)


def fmt_int(value: int) -> str:
    """12400 -> '12 400' (polski separator tysięcy)."""
    return f"{value:,}".replace(",", " ")


def fmt_range(lo: int, hi: int | None, unit: str) -> str:
    if hi is None or hi == lo:
        return f"{fmt_int(lo)} {unit}"
    return f"{fmt_int(lo)}–{fmt_int(hi)} {unit}"


@dataclass(frozen=True)
class SalaryDisplay:
    monthly_min: int
    monthly_max: int | None
    hourly_min: int
    hourly_max: int | None
    text: str
    rate_date: str


SALARY_TYPE_LABEL = {"gross": "brutto", "net": "netto", "unknown": "brutto/netto nieznane"}


def convert_salary(
    *,
    salary_min: Decimal,
    salary_max: Decimal | None,
    currency: str,
    period: Period,
    salary_type: str,
    hours_per_week: Decimal,
    fx: FxTable,
    target_currency: str = "PLN",
) -> SalaryDisplay:
    """Np. 'ok. 20 100–21 200 zł/mies. brutto (4 500–4 750 €/mies.)'. Zawsze 'ok.' + data kursu."""
    rate = fx.rate(currency) / fx.rate(target_currency)
    m_lo = to_monthly(salary_min, period, hours_per_week) * rate
    m_hi = to_monthly(salary_max, period, hours_per_week) * rate if salary_max else None
    h_lo = to_hourly(salary_min, period, hours_per_week) * rate
    h_hi = to_hourly(salary_max, period, hours_per_week) * rate if salary_max else None

    sym = CURRENCY_SYMBOLS.get(target_currency, target_currency)
    orig_sym = CURRENCY_SYMBOLS.get(currency, currency)
    period_pl = {"hour": "h", "day": "dzień", "week": "tydz.", "month": "mies.", "year": "rok"}[period]
    orig = fmt_range(int(salary_min), int(salary_max) if salary_max else None, f"{orig_sym}/{period_pl}")

    mm_lo, mm_hi = _round_to(m_lo, 100), (_round_to(m_hi, 100) if m_hi is not None else None)
    hh_lo, hh_hi = _round_to(h_lo, 1), (_round_to(h_hi, 1) if h_hi is not None else None)
    label = SALARY_TYPE_LABEL.get(salary_type, SALARY_TYPE_LABEL["unknown"])
    text = f"ok. {fmt_range(mm_lo, mm_hi, f'{sym}/mies.')} {label} ({orig})"
    return SalaryDisplay(mm_lo, mm_hi, hh_lo, hh_hi, text, fx.rate_date.isoformat())
