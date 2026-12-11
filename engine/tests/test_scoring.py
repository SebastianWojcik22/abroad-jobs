from decimal import Decimal

from app.scoring import NO_SALARY_SCORE, Thresholds, monthly_value, pay_score, quality_score

NL = Thresholds(Decimal(6500), Decimal(11000), Decimal(1500), Decimal(500))
EUR = Decimal("4.4673")


def job(**kw):
    base = {"salary_min": Decimal("17.33"), "salary_period": "hour", "accommodation": "unknown"}
    return {**base, **kw}


def test_monthly_value_and_paid_accommodation_reduces_value():
    plain = monthly_value(job(), EUR, Decimal(40), NL)
    assert round(plain) == 13419
    acc = dict(accommodation="paid", accommodation_cost=129, accommodation_cost_period="week")
    paid = monthly_value(job(**acc, accommodation_cost_rate=EUR), EUR, Decimal(40), NL)
    assert round(plain - paid) == round(129 * EUR * Decimal(52) / 12)
    free = monthly_value(job(accommodation="included", meals_included=True), EUR, Decimal(40), NL)
    assert free - plain == 2000


def test_pay_score_bands():
    assert pay_score(None, NL) == NO_SALARY_SCORE
    assert pay_score(Decimal(3250), NL) == Decimal("0.100")
    assert pay_score(Decimal(6500), NL) == Decimal("0.200")
    assert pay_score(Decimal(11000), NL) == Decimal("0.800")
    assert pay_score(Decimal(22000), NL) == Decimal("1.000")
    assert Decimal("0.2") < pay_score(Decimal(9000), NL) < Decimal("0.8")


def test_quality_prefers_no_language_and_no_experience():
    full = dict(salary_min=1, city="Ede", start_date="2026-12-07", accommodation="paid", description="x" * 500)
    good = quality_score({**full, "description": "Praca bez doświadczenia. " + "x" * 500})
    lang = quality_score({**full, "description": "Wymagany język niderlandzki. " + "x" * 500})
    exp = quality_score({**full, "description": "Wymagane 3 lata doświadczenia. " + "x" * 500})
    assert good == Decimal("1.000")
    assert lang < good and exp < good
    assert quality_score({}) < Decimal("0.5")


def test_monthly_pln_matches_card_amount():
    from app.scoring import monthly_pln

    # 17,33 €/h × 40 h × 52/12 × 4,25 zł = 12 768,... -> 12 800 zł (jak na karcie: zaokrąglenie do 100)
    j = {"salary_min": Decimal("17.33"), "salary_period": "hour"}
    assert monthly_pln(j, Decimal("4.25"), Decimal(40)) == Decimal(12800)
    assert monthly_pln({"salary_min": None, "salary_period": "hour"}, Decimal("4.25"), Decimal(40)) is None
    assert monthly_pln({"salary_min": Decimal(3000), "salary_period": "month"}, None, Decimal(40)) is None
