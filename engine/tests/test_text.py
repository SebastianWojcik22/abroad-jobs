from decimal import Decimal
from pathlib import Path

import pytest

from app.sources.text import (
    detect_accommodation,
    extract_labeled,
    html_to_text,
    parse_salary,
    salary_type_from_text,
    trim_text,
)

FIX = Path(__file__).parent / "fixtures"


def test_html_to_text_keeps_lines_and_drops_scripts():
    t = html_to_text("<div>A&nbsp;b</div><script>x()</script><p>C &amp; D</p>")
    assert t == "A b\n\nC & D"  # akapit <p> oddzielony pustą linią


def test_extract_labeled_value_on_next_line():
    text = "Lokalizacja:\nBarneveld\nStawka:\n17.33 € za godzinę\nDla par: Nie"
    got = extract_labeled(text, {"city": "Lokalizacja", "salary": "Stawka", "pairs": "Dla par", "x": "Brak"})
    assert got == {"city": "Barneveld", "salary": "17.33 € za godzinę", "pairs": "Nie"}


@pytest.mark.parametrize(
    "text,expected",
    [
        ("17.33 € za godzinę", (Decimal("17.33"), None, "EUR", "hour", "unknown")),
        ("atrakcyjną stawkę 18,72 € brutto/h", (Decimal("18.72"), None, "EUR", "hour", "gross")),
        ("€ 14,50 - 16,00 brutto/h", (Decimal("14.50"), Decimal("16.00"), "EUR", "hour", "gross")),
        ("Wynagrodzenie 2.400 EUR netto miesięcznie", (Decimal("2400"), None, "EUR", "month", "net")),
        ("Lønn 230 NOK per hour", (Decimal("230"), None, "NOK", "hour", "unknown")),
        ("12 000 zł brutto / mies.", (Decimal("12000"), None, "PLN", "month", "gross")),
        ("Ski Rental Assistant – 4,200–4,800 CHF/month", (Decimal("4200"), Decimal("4800"), "CHF", "month", "unknown")),
        (
            "Sous Chef Ireland – Cork | 45,000–50,000 EUR/year. Shifts per hour",
            (Decimal("45000"), Decimal("50000"), "EUR", "year", "unknown"),
        ),
        (
            "Crane Operator | 5,800–6,500 CHF/month, overtime per hour",
            (Decimal("5800"), Decimal("6500"), "CHF", "month", "unknown"),
        ),
        ("2800 EUR netto / miesiąc", (Decimal("2800"), None, "EUR", "month", "net")),
        ("3000,00 EUR netto / miesiąc", (Decimal("3000.00"), None, "EUR", "month", "net")),
        ("24,59 EUR brutto / godzina", (Decimal("24.59"), None, "EUR", "hour", "gross")),
    ],
)
def test_parse_salary(text, expected):
    s = parse_salary(text)
    assert s is not None
    assert (s.min, s.max, s.currency, s.period, s.type) == expected


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        "atrakcyjne wynagrodzenie",
        "Pakiet 500 EUR",
        "8% dodatku",
        "Bonus SEK 2,400 Stor- och flyttstädare",
        "Pensja 45000 EUR/h",
    ],
)
def test_parse_salary_refuses_to_guess(text):
    assert parse_salary(text) is None


def test_real_abpraca_page_fields():
    text = html_to_text((FIX / "wp_abpraca_detail_wozek.html").read_text())
    f = extract_labeled(text, {"city": "Lokalizacja", "start": "Start pracy", "salary": "Stawka", "pairs": "Dla par"})
    assert f["city"] == "Barneveld" and f["start"] == "2026-12-07" and f["pairs"] == "Nie"
    s = parse_salary(f["salary"])
    assert (s.min, s.currency, s.period) == (Decimal("17.33"), "EUR", "hour")


def test_salary_type_from_text_only_for_same_amount():
    text = "stawka podstawowa 17,33 € brutto/h; premia 50 € netto"
    assert salary_type_from_text(Decimal("17.33"), text) == "gross"
    assert salary_type_from_text(Decimal("50"), text) == "net"
    assert salary_type_from_text(Decimal("16.00"), text) == "unknown"


def test_trim_text():
    t = "Menu\nTytuł\nOpis\nStopka\nInne"
    assert trim_text(t, ["Tytuł"], ["Stopka"]) == "Tytuł\nOpis"
    assert trim_text(t, None, ["Brak"]) == t  # brak znacznika = bez cięcia


@pytest.mark.parametrize(
    "text,expected",
    [
        ("– zakwaterowanie certyfikowane SNF (€129/tydz., pokoje 2-osobowe),", ("paid", Decimal("129"), "EUR", "week")),
        ("Zakwaterowanie 450 zł / mies.", ("paid", Decimal("450"), "PLN", "month")),
        ("Oferujemy darmowe zakwaterowanie", ("included", None, None, None)),
        ("Opcja 2 (darmowa kwatera) 16,08 € brutto/h + 20 €/dzień", ("included", None, None, None)),
        ("Staff accommodation provided, meals included", ("included", None, None, None)),
        ("Zakwaterowanie we własnym zakresie", ("not_included", None, None, None)),
        ("Pomoc w znalezieniu zakwaterowania", ("unknown", None, None, None)),
        ("", ("unknown", None, None, None)),
    ],
)
def test_detect_accommodation(text, expected):
    a = detect_accommodation(text)
    assert (a.status, a.cost, a.currency, a.period) == expected


@pytest.mark.parametrize(
    "raw,expected",
    [("1 250", "1250"), ("1.250", "1250"), ("1,250.50", "1250.50"), ("1.250,50", "1250.50"), ("17,33", "17.33")],
)
def test_num_formats(raw, expected):
    from app.sources.text import _num

    assert _num(raw) == Decimal(expected)


def test_silverhand_style_weekly_net():
    s = parse_salary("625-725 EUR netto / tydzień")
    assert (s.min, s.max, s.currency, s.period, s.type) == (Decimal(625), Decimal(725), "EUR", "week", "net")


def test_wp_euro_fallback_only_in_eurozone():
    from app.sources.wordpress import WordPressSource

    src = WordPressSource("x", {"base_url": "https://x", "post_type": "job", "country": "auto"})

    def raw(country):
        from app.sources.base import RawJob

        return RawJob(source_slug="x", external_id="1", payload={
            "id": 1, "title": "Monter", "link": "https://x/1", "text": "",
            "fields": {"salary": "16,00 brutto / godzinę", "country": country},
        })  # fmt: skip

    de = src.normalize(raw("de"))
    assert (de.salary_min, de.salary_currency, de.salary_period) == (Decimal("16.00"), "EUR", "hour")
    assert src.normalize(raw("no")).salary_min is None  # Norwegia: nie zgadujemy waluty


def test_scrub_contacts_keeps_numbers_like_salary_and_dates():
    from app.sources.text import CONTACT_PLACEHOLDER, scrub_contacts

    t = "Kontakt: anna.kowalska@firma.no, tel. +47 912 34 567. Stawka 210 kr/time, start 2026-12-07, 40 timer."
    out = scrub_contacts(t)
    assert "anna.kowalska" not in out and "912 34 567" not in out
    assert out.count(CONTACT_PLACEHOLDER) == 2
    assert "210 kr/time" in out and "2026-12-07" in out and "40 timer" in out


def test_clean_website():
    from app.pipeline import clean_website

    assert clean_website("") is None and clean_website(None) is None
    assert clean_website("crewmate.no") == "https://crewmate.no"
    assert clean_website("https://www.follorof.no/?gad_source=1&gclid=xyz") == "https://www.follorof.no"
    assert clean_website("http://www.klepp.kommune.no/") == "http://www.klepp.kommune.no"


def test_country_detection_whole_words_only():
    from app.sources.text import detect_country

    assert detect_country("PRACOWNIK MAGAZYNU – DSV", "TWOJE ZADANIA: załadunek, Venlo") is None  # "zadania" != Dania
    assert detect_country("Osoba sprzątająca, Berwang, Austria") == "AT"
    assert detect_country("Spawacz (Holandia) (m / k / n)") == "NL"
    assert detect_country("Praca w Danii przy zbiorach") == "DK"


@pytest.mark.parametrize(
    "text,expected",
    [
        # pole bez okresu, a dalej w tekście "tygodniowo" z innego zdania -> nie tydzień; z wysokości: miesiąc
        ("2880-3500 EUR brutto\nPraca 5 dni, 40 godzin tygodniowo", (Decimal("2880"), Decimal("3500"), "EUR", "month")),
        ("Wynagrodzenie: 17 EUR brutto", (Decimal("17"), None, "EUR", "hour")),
        ("625-725 EUR netto / tydzień", (Decimal("625"), Decimal("725"), "EUR", "week")),
    ],
)
def test_period_near_amount_or_unambiguous_magnitude(text, expected):
    s = parse_salary(text)
    assert (s.min, s.max, s.currency, s.period) == expected


def test_ambiguous_magnitude_is_not_guessed():
    assert parse_salary("Wynagrodzenie 700 EUR brutto") is None  # tydzień czy miesiąc? nie zgadujemy
    assert parse_salary("2880 EUR brutto tygodniowo") is None  # nierealne tygodniowo -> odrzucone


def test_html_to_text_inline_tags_and_lists():
    t = html_to_text(
        "<h2>Oferujemy:</h2><ul><li>wynagrodzenie od <strong>17,</strong>58 EUR</li><li>zakwaterowanie</li></ul>"
        "<p>Opis <a href=x>firmy</a>.</p>"
    )
    assert t == "Oferujemy:\n• wynagrodzenie od 17,58 EUR\n• zakwaterowanie\n\nOpis firmy."


def test_clean_description_cuts_form_and_recruiter_names():
    from app.sources.text import clean_description

    t = (
        "Francja, Nieppe\nRekruter Agata\n[kontakt w oryginale ogłoszenia]\nOferujemy:\n• 12,20 € na godzinę\n"
        "Wypełnij pola i zaznacz zgodę, aby aktywować przycisk Aplikuj!\nOferta pracy – Joanna\nImię i nazwisko\n*"
    )
    assert clean_description(t) == "Francja, Nieppe\nOferujemy:\n• 12,20 € na godzinę"
    assert clean_description("Opis.\nSkrót „m / k / n” ma charakter wyłącznie informacyjny") == "Opis."


def test_plausible_salary_rejects_monthly_amount_as_hourly():
    from decimal import Decimal

    from app.sources.text import plausible_salary

    assert not plausible_salary(Decimal(2600), "EUR", "hour")
    assert plausible_salary(Decimal(2600), "EUR", "month")


def test_html_comments_and_seo_tail_removed():
    from app.sources.text import clean_description

    assert html_to_text("<p>Opis</p><!-- skrót = idealny dla LLM --><p>Dalej</p>") == "Opis\n\nDalej"
    assert clean_description("Opis.\nSzukasz innych ofert pracy na produkcji? Sprawdź blog") == "Opis."
