from decimal import Decimal

from app.sources.text import parse_salary
from app.verify import CheckContext, amount_variants, check_job, salary_quote

CTX = CheckContext(
    max_monthly_pln={"NL": Decimal(33000), "*": Decimal(30000)},
    min_wages={("NL", "warehouse"): (Decimal("14.40"), "EUR", "hour")},
    kr_currency={"SE": "SEK", "NO": "NOK"},
    hours={"NL": Decimal(40)},
)


def job(**kw):
    base = {
        "title": "Pracownik magazynu",
        "description": "",
        "country": "NL",
        "category": "warehouse",
        "salary_min": Decimal("15.50"),
        "salary_max": None,
        "salary_currency": "EUR",
        "salary_period": "hour",
        "salary_raw_text": None,
        "monthly_pln": Decimal(11500),
    }
    base.update(kw)
    return base


def test_amount_variants():
    assert {"15,58", "15.58"} <= set(amount_variants(Decimal("15.58")))
    assert {"3000", "3 000", "3.000", "3,000"} <= set(amount_variants(Decimal(3000)))
    assert "19,00" in amount_variants(Decimal("19.00"))


def test_quote_bullet_sentence():
    j = job(
        description="Oferujemy:\n• umowę o pracę\n• wynagrodzenie 15,50 € brutto/h plus dodatek zmianowy\n"
        "• zakwaterowanie",
        salary_raw_text="15,50 €",
    )
    assert salary_quote(j) == {"t": "wynagrodzenie 15,50 € brutto/h plus dodatek zmianowy", "src": "text"}


def test_quote_label_on_previous_line():
    j = job(description="Wynagrodzenie:\n15,50 EUR brutto / godzinę\nStart od zaraz.")
    assert salary_quote(j)["t"] == "Wynagrodzenie: 15,50 EUR brutto / godzinę"


def test_quote_sentence_inside_paragraph():
    j = job(
        salary_min=Decimal(3150),
        salary_period="month",
        description="We zoeken iemand. Het salaris is €3.150 bruto per maand. Je krijgt ook reiskosten.",
    )
    assert salary_quote(j)["t"] == "Het salaris is €3.150 bruto per maand."


def test_quote_not_part_of_bigger_number():
    j = job(salary_min=Decimal(15), description="Pakket 150 sztuk dziennie. Stawka 15 € za godzinę.")
    assert salary_quote(j)["t"] == "Stawka 15 € za godzinę."


def test_quote_none_when_only_in_title_or_structured():
    assert salary_quote(job(title="Spawacz, 15,50 €/h", description="Opis bez kwoty.")) is None
    assert salary_quote(job(salary_min=None)) is None


def test_quote_long_sentence_is_trimmed_around_amount():
    long = "Bardzo długi opis " * 20 + "stawka 15,50 € brutto/h " + "i dalej tekst " * 20
    q = salary_quote(job(description=long))["t"]
    assert "15,50 €" in q and len(q) <= 222 and q.startswith("…") and q.endswith("…")


def test_quote_scrubs_contacts():
    j = job(description="Stawka 15,50 €/h, pytania: jan.kowalski@firma.pl")
    assert "@" not in salary_quote(j)["t"]


def test_check_ok():
    assert check_job(job(description="Stawka 15,50 € brutto/h."), CTX) == []


def test_check_no_salary():
    j = job(salary_min=None, salary_currency=None, salary_period=None, category="construction")
    assert check_job(j, CTX) == ["no_salary"]


def test_check_amount_mismatch_parse_error():
    j = job(salary_min=Decimal("1.25"), description="Stawka 1.250 € miesięcznie", salary_raw_text="1.250 €")
    assert "amount_mismatch" in check_job(j, CTX)


def test_check_structured_api_salary_is_trusted():
    assert check_job(job(description="", salary_raw_text=None), CTX) == []


def test_check_title_vs_text():
    j = job(
        title="Spawacz MAG (K/M), 3.000–3.200 € netto/msc",
        salary_min=Decimal(3000),
        salary_max=Decimal(3200),
        salary_period="month",
        salary_raw_text="3.000–3.200 €",
        description="Oferujemy:\n• wynagrodzenie netto\n• ok. 2.800 € miesięcznie od zaraz",
        monthly_pln=Decimal(12800),
    )
    assert "title_vs_text" in check_job(j, CTX)


def test_check_title_and_text_overlap_ok():
    j = job(
        title="Blacharz (K/M), 17–20 € brutto/h",
        salary_min=Decimal(17),
        salary_max=Decimal(20),
        salary_raw_text="17–20 €",
        description="• wynagrodzenie 19,44–20 € brutto/h",
        monthly_pln=Decimal(12000),
    )
    assert check_job(j, CTX) == ["title_style"]  # stawka w tytule – klient zobaczy tytuł z opisu


def test_check_pay_too_high_and_implausible():
    assert "pay_too_high" in check_job(job(description="15,50 €/h", monthly_pln=Decimal(45000)), CTX)
    assert "implausible" in check_job(job(description="2600 €/h", salary_min=Decimal(2600)), CTX)


def test_check_below_min_wage():
    j = job(salary_min=Decimal("9.50"), description="Stawka 9,50 € brutto/h", monthly_pln=Decimal(7000))
    assert "below_min_wage" in check_job(j, CTX)


def test_quote_joins_broken_lines_and_drops_emoji():
    j = job(
        salary_min=Decimal("17.58"),
        description="Oferujemy:\natrakcyjne wynagrodzenie –\nod 17,\n58 EUR brutto / godzinę\nk\nonkurencyjne premie",
    )
    assert salary_quote(j)["t"] == "atrakcyjne wynagrodzenie – od 17,58 EUR brutto / godzinę"
    j = job(salary_min=Decimal(55000), salary_period="year", description="Oferujemy\nk\nonkurencyjne 55,000€ rocznie")
    assert salary_quote(j)["t"] == "konkurencyjne 55,000€ rocznie"
    assert salary_quote(job(description="💶 Stawka 15,50 € brutto/h ✅"))["t"] == "Stawka 15,50 € brutto/h"


def test_parse_salary_broken_number_line():
    p = parse_salary("atrakcyjne wynagrodzenie –\nod 17,\n58 EUR brutto / godzinę")
    assert (p.min, p.currency, p.period) == (Decimal("17.58"), "EUR", "hour")


def test_quote_joins_pay_label_without_colon():
    j = job(
        salary_min=Decimal(70000),
        salary_period="year",
        description="pracę w pełnym wymiarze\nkonkurencyjne wynagrodzenie\n70 000€–80 000€ brutto rocznie\nloty",
    )
    assert salary_quote(j)["t"] == "konkurencyjne wynagrodzenie 70 000€–80 000€ brutto rocznie"


def test_check_title_amount_also_in_text_is_ok():
    j = job(
        title="Pracownik produkcji (K/M) 15,69 € brutto/h, Niemcy",
        salary_min=Decimal("15.69"),
        salary_raw_text="15,69 €",
        description="• stawkę godzinową:\n• 14,96 € brutto/h – 1. tydzień\n• 15,69 € brutto/h – od 4. tygodnia",
        country="DE",
    )
    assert "title_vs_text" not in check_job(j, CTX)


def test_check_net_pay_not_compared_with_gross_minimum():
    j = job(
        title="Operator wózka (K/M), 450–500 € netto/tydz.",
        salary_min=Decimal(450),
        salary_max=Decimal(500),
        salary_period="week",
        salary_raw_text="450–500 €",
        description="• wynagrodzenie netto: 450–500 €/tydz. (po odliczeniu podatku i zakwaterowania)",
        monthly_pln=Decimal(8300),
    )
    assert check_job(j, CTX) == ["title_style"]
