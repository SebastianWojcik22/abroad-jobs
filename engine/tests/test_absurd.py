"""Absurdalne oferty i absurdalne opisy z modelu – każda musi zostać zatrzymana przed stroną.

Część przykładów to prawdziwe tytuły i stawki z bazy (grudzień 2026), reszta – celowo przesadzone.
"""

from datetime import date
from decimal import Decimal

import pytest

from app.lang import foreign_words, title_issues
from app.localize import clean_draft, draft_issues
from app.review import duplicate_ids
from app.verify import CheckContext, check_job

CTX = CheckContext(
    max_monthly_pln={"NL": Decimal(33000), "NO": Decimal(42000), "*": Decimal(27000)},
    min_wages={("NL", "warehouse"): (Decimal("14.40"), "EUR", "hour")},
    kr_currency={"NO": "NOK", "SE": "SEK"},
    hours={"NL": Decimal(40), "NO": Decimal("37.5")},
    currency={"NL": "EUR", "NO": "NOK", "SE": "SEK", "DE": "EUR"},
    today=date(2026, 12, 11),
)


def job(**kw):
    base = {
        "title": "Pracownik magazynu",
        "description": "Kompletowanie zamówień. Wynagrodzenie 15,50 € brutto za godzinę.",
        "country": "NL",
        "category": "warehouse",
        "salary_min": Decimal("15.50"),
        "salary_max": None,
        "salary_currency": "EUR",
        "salary_period": "hour",
        "salary_raw_text": None,
        "monthly_pln": Decimal(11500),
        "job_url": "https://example.com/oferta",
        "apply_url": None,
        "application_deadline": None,
        "expires_at": None,
    }
    base.update(kw)
    return base


def test_normal_offer_passes():
    assert check_job(job(), CTX) == []


# --- stawka ---


@pytest.mark.parametrize(
    "kw, code",
    [
        ({"salary_min": Decimal(1), "salary_period": "month", "description": "Płacimy 1 € miesięcznie"}, "implausible"),
        ({"salary_min": Decimal(500), "description": "Stawka 500 € za godzinę"}, "implausible"),
        ({"salary_min": Decimal(2600), "description": "2600 € na godzinę"}, "implausible"),
        ({"description": "Bardzo dobre zarobki!"}, "amount_mismatch"),  # kwoty nie ma w ogłoszeniu
        ({"salary_min": None, "category": "construction", "description": "Stawka do uzgodnienia"}, "no_salary"),
        ({"salary_min": Decimal("9.50"), "description": "Stawka 9,50 € brutto/h"}, "below_min_wage"),
        ({"monthly_pln": Decimal(95000)}, "pay_too_high"),
        # widełki 10–50 €/h: błąd odczytu albo „od–do” z kilku stanowisk
        ({"salary_min": Decimal(10), "salary_max": Decimal(50), "description": "10–50 € brutto/h"}, "range_wide"),
        ({"salary_min": Decimal(20), "salary_max": Decimal(15), "description": "20–15 €/h"}, "implausible"),
        # prawdziwy przypadek: zdalne IT „za granicą” płatne w złotówkach
        ({"salary_currency": "PLN", "salary_min": Decimal(89), "description": "89–119 PLN/h"}, "currency_odd"),
        # korony norweskie podpisane jako euro w Holandii / euro w Norwegii jest OK, NOK w Holandii nie
        ({"salary_currency": "NOK", "salary_min": Decimal(220), "description": "220 NOK/h"}, "currency_odd"),
        ({"monthly_pln": None}, "no_pln"),  # brak kursu – nie pokażemy kwoty w złotówkach
    ],
)
def test_absurd_pay_is_stopped(kw, code):
    assert code in check_job(job(**kw), CTX)


def test_title_rate_contradicts_text():
    j = job(
        title="Spawacz, 25 € netto/h",
        salary_min=Decimal(25),
        description="Oferujemy wynagrodzenie 16,50 € netto za godzinę.",
    )
    assert "title_vs_text" in check_job(j, CTX)


# --- tytuł widoczny dla klienta ---


@pytest.mark.parametrize(
    "title, code",
    [
        ("Chcesz budować relacje z klientami jak nikt inny?", "title_not_job"),  # prawdziwy (tłum. z norw.)
        ("Chcesz zbudować karierę i przy tym bardzo dobrze zarabiać?", "title_not_job"),
        ("Dokładny i życzliwy? Zostań urzędnikiem prowadzącym sprawy", "title_not_job"),
        ("Również dla par! Kompletowanie zamówień", "title_not_job"),
        ("!!! PILNE !!! PRACA OD ZARAZ !!!", "title_not_job"),
        ("Szukamy Ciebie – dołącz do zespołu", "title_not_job"),
        ("Order Picker – magazyn Lidl", "title_foreign"),
        ("Pracownik magazynu / Warehouse Worker", "title_foreign"),
        ("Kierowca kat. C+E für Fernverkehr", "title_foreign"),
        ("ZBIÓR PIECZAREK – AGARICA B.V.", "title_style"),  # prawdziwy: same wielkie litery
        ("Operator wózka (K/M)", "title_style"),
        ("Pracownik produkcji 15,69 € brutto/h", "title_style"),
        ("Operator maszyn szlifierskich do drewna litego i płyt meblowych w zakładzie w Bawarii", "title_style"),
    ],
)
def test_absurd_titles(title, code):
    assert code in title_issues(title)
    fails = check_job(job(title=title), CTX)
    assert code in fails or (code == "title_foreign" and "no_pl_title" in fails)


@pytest.mark.parametrize(
    "title",
    ["Kompletowanie zamówień w magazynie", "Kierowca kat. C+E", "Doradca klienta", "Spawacz MIG/MAG", "Operator CNC"],
)
def test_good_titles_pass(title):
    assert title_issues(title) == []


def test_clean_polish_title_replaces_bad_one():
    """Zły tytuł źródła + dobry tytuł z opisu (title_tr) = na stronie dobry tytuł, oferta przechodzi."""
    src = "Har du lyst å bygge karriere, og tjene veldig godt samtidig?"
    tr = {"pl": "Doradca klienta", "src": src}
    assert check_job(job(title=src, title_tr=tr), CTX) == []
    bad = {"pl": "Chcesz zbudować karierę?", "src": src}
    assert "title_not_job" in check_job(job(title=src, title_tr=bad), CTX)


# --- link, termin, duplikaty ---


def test_no_link_and_expired():
    assert "no_link" in check_job(job(job_url=None, apply_url=None), CTX)
    assert "expired" in check_job(job(application_deadline=date(2026, 12, 10)), CTX)
    assert "expired" in check_job(job(expires_at="2026-11-30T00:00:00+00:00"), CTX)
    assert "expired" not in check_job(job(application_deadline=date(2026, 12, 11)), CTX)


def test_duplicates_keep_one_approved():
    from datetime import UTC, datetime

    def d(i, status, day):
        return job(
            id=i,
            review_status=status,
            employer_name="FEBO",
            city="Amsterdam",
            published_at=datetime(2026, 12, day, tzinfo=UTC),
        )

    jobs = [d("a", "pending", 10), d("b", "approved", 1), d("c", "pending", 5)]
    assert duplicate_ids(jobs) == {"a", "c"}  # zostaje zatwierdzona
    other_city = {**d("e", "pending", 3), "city": "Utrecht"}
    assert "e" not in duplicate_ids([*jobs, other_city])  # inna filia = inna oferta


# --- opis z modelu (kontrola w kodzie, przed niezależnym kontrolerem) ---

SRC = job(
    title="Order Picker (m/w/d)",
    description=(
        "Wir suchen Order Picker für unser Lager in Venlo. Lohn: 16,50 € brutto pro Stunde. "
        "Arbeitszeit 40 Stunden. Unterkunft wird nicht gestellt."
    ),
    salary_min=Decimal("16.50"),
)


def draft(**kw):
    base = {
        "title": "Kompletowanie zamówień w magazynie",
        "summary": "Kompletowanie zamówień w magazynie w Venlo, pełny etat 40 godzin tygodniowo.",
        "sections": [
            {"k": "duties", "items": ["Kompletowanie zamówień w magazynie"]},
            {"k": "offer", "items": ["16,50 € brutto za godzinę", "40 godzin tygodniowo"]},
        ],
    }
    base.update(kw)
    return clean_draft(base)


def test_good_draft_passes():
    assert draft_issues(SRC, draft()) == []


@pytest.mark.parametrize(
    "kw, needle",
    [
        # model „poprawił” stawkę
        ({"sections": [{"k": "offer", "items": ["17 € brutto za godzinę"]}]}, "liczby"),
        # model dopisał zakwaterowanie z kwotą, której nie ma w ogłoszeniu
        ({"sections": [{"k": "offer", "items": ["16,50 €/h", "Zakwaterowanie 80 € tygodniowo"]}]}, "liczby"),
        ({"summary": "Praca w magazynie za 16,50 € na godzinę, od zaraz."}, "summary"),
        ({"title": "Chcesz pracować w magazynie?"}, "title"),
        ({"title": "Order Picker"}, "title"),
        ({"title": "KOMPLETOWANIE ZAMÓWIEŃ VENLO"}, "title"),
        (
            {"sections": [{"k": "duties", "items": ["Wir suchen Order Picker für unser Lager und die Arbeit"]}]},
            "język",
        ),
        ({"sections": [{"k": "duties", "items": ["Praca jako warehouse worker przy picking"]}]}, "obce słowa"),
        ({"sections": [{"k": "details", "items": ["CV na jan.kowalski@firma.de"]}]}, "kontakty"),
        ({"sections": [{"k": "details", "items": ["Super praca 🚀"]}]}, "emoji"),
        ({"sections": []}, "brak sekcji"),
        ({"summary": "Krótko."}, "summary"),
    ],
)
def test_absurd_drafts_are_stopped(kw, needle):
    issues = draft_issues(SRC, draft(**kw))
    assert any(needle in x for x in issues), issues


def test_foreign_term_in_brackets_after_polish_is_allowed():
    assert foreign_words("Obsługa wózka wysokiego składowania (reach truck)", skip_parens=True) == []
    assert foreign_words("Obsługa reach truck", skip_parens=True) == ["reach truck"]


@pytest.mark.parametrize(
    "text", ["2 500 - 3 000 € netto", "1 800 - 2 200 €", "12 000 - 14 000 kr", "40 - 45 godzin", "Start 2026-12-21"]
)
def test_pay_ranges_are_not_phone_numbers(text):
    from app.localize import _CONTACT

    assert _CONTACT.search(text) is None


@pytest.mark.parametrize("text", ["Tel. +31 6 1234 5678", "zadzwoń 06 1234 5678", "0612345678", "jan@firma.de"])
def test_contacts_are_caught(text):
    from app.localize import _CONTACT

    assert _CONTACT.search(text)


def test_polish_we_and_reformatted_date_pass():
    src = job(description=SRC["description"] + " Start 2026-12-21.", title=SRC["title"], salary_min=Decimal("16.50"))
    d = draft(sections=[{"k": "details", "items": ["Start 21.12.2026", "Praca we wtorki i środy"]}])
    assert draft_issues(src, d) == []


# --- brak stawki: tylko z oficjalnym minimum dla kraju i branży ---


def test_no_salary_with_sector_minimum_passes():
    j = job(
        salary_min=None, salary_currency=None, salary_period=None, monthly_pln=None, description="Stawka do uzgodnienia"
    )
    assert check_job(j, CTX) == []


def test_no_salary_without_sector_minimum_blocked():
    for kw in ({"category": "construction"}, {"category": None}, {"country": "SE"}):
        j = job(salary_min=None, salary_currency=None, salary_period=None, monthly_pln=None, **kw)
        assert "no_salary" in check_job(j, CTX)


def test_checker_gets_category_only_without_salary():
    from app.localize import check_batch

    class Fake:
        def __init__(self):
            self.payload = None

    seen = {}

    def fake_call(client, system, payload, schema, **kw):
        seen["system"], seen["payload"] = system, payload
        return [{"id": p["id"], "ok": True, "issues": []} for p in payload]

    import app.localize as loc

    orig = loc.call_items
    loc.call_items = fake_call
    try:
        a = job(id="a", salary_min=None, salary_currency=None, salary_period=None)
        b = job(id="b")
        check_batch(Fake(), [(a, {}), (b, {})], "pl", usage=None)
    finally:
        loc.call_items = orig
    by_id = {p["id"]: p for p in seen["payload"]}
    assert by_id["a"]["category"] == "magazyn" and "category" not in by_id["b"]
    assert "category:" in seen["system"] and "brak stawki w naszym systemie" in seen["system"]


def test_system_issues_are_not_retried():
    from app.localize import system_issue

    no_pay = job(salary_min=None)
    assert system_issue(no_pay, "category: bank to nie budowa")
    assert system_issue(no_pay, "salary: w źródle 26 000 kr, w systemie brak stawki")
    assert not system_issue(job(), "salary: w źródle netto, w drafcie brutto")  # błąd opisu – poprawialny
    assert not system_issue(no_pay, "offer: dopisano zakwaterowanie")
    assert system_issue(job(), "salary: system podaje tylko dolną granicę 949500 NOK, a źródło podaje widełki")


# --- dieta i dodatki to nie stawka (prawdziwe przypadki z bazy, 13.12.2026) ---
@pytest.mark.parametrize(
    ("text", "want"),
    [
        # „Opcja 1 –” to numer punktu, a 25 € to dieta za dzień – stawka to 17,71 €/h brutto
        ("Opcja 1 – 17,71 € brutto/h + 25,00 € diety netto za każdy przepracowany dzień", ("17.71", "hour", "gross")),
        ("Nytilsatte sykepleiere får 20 000 kr i rekrutteringstillegg.", None),
        ("• 25 000 kr på årslønn i tillegg ved førstegangs ansettelse", None),
        ("• godtgjersle etter gjeldande ATB på for tida 46 675 kr og tillegg for turnusteneste", None),
        # stawka przed „+ dodatkowo” zostaje
        ("Wynagrodzenie wynosi 16,10 € brutto/h + dodatkowo 9,00 € netto za godzinę", ("16.10", "hour", "gross")),
        ("Stawka 15,33 € brutto/h + dieta godzinowa 2,50 € NETTO", ("15.33", "hour", "gross")),
        # „kr.” przed kwotą (NO); funkcjonalny dodatek roczny pominięty
        (
            "funksjonstillegg som utgjør kr. 50 000 per år\n• politikonstabel: kr. 550 000 – 600 000 brutto",
            ("550000", "year", "gross"),
        ),
    ],
)
def test_parser_skips_diet_and_bonuses(text, want):
    from app.sources.text import parse_salary

    got = parse_salary(text, "NOK")
    if want is None:
        assert got is None
    else:
        assert (str(got.min), got.period, got.type) == want


def test_salary_that_is_a_diet_is_stopped():
    desc = "Opcja 1 – 17,71 € brutto/h + 25,00 € diety netto za każdy przepracowany dzień."
    bad = job(country="DE", description=desc, salary_min=Decimal("25.00"), salary_raw_text="25,00 €")
    assert "salary_is_benefit" in check_job(bad, CTX)
    good = job(country="DE", description=desc, salary_min=Decimal("17.71"), salary_raw_text="17,71 €")
    assert "salary_is_benefit" not in check_job(good, CTX)
    # ta sama kwota raz jako stawka, raz przy dodatku – stawka wygrywa
    both = job(description="Stawka 15,50 € brutto/h. Dodatek 15,50 € za noc.")
    assert "salary_is_benefit" not in check_job(both, CTX)
    total = job(description="stawka godzinowa: 16,74/h + 13,3% dodatku zmianowego = 15,50€ brutto/h")
    assert "salary_is_benefit" not in check_job(total, CTX)


def test_draft_limits_fixed_in_code_not_by_another_ai_round():
    long = "Praca w magazynie przy kompletowaniu zamówień. " * 3 + "Umowa na pełny etat od zaraz i stałe godziny pracy."
    items = [f"zadanie {i}" for i in range(12)]
    d = clean_draft({"title": "Magazynier", "summary": long, "sections": [{"k": "duties", "items": items}]})
    assert len(d["summary"]) <= 220 and d["summary"].endswith(".")
    assert len(d["sections"][0]["items"]) == 8


def test_checker_gets_category_only_when_minimum_comes_from_it():
    import json
    from types import SimpleNamespace

    from app.localize import check_batch, system_issue

    seen = []

    class Fake:
        def __init__(self):
            self.messages = self

        def create(self, **kw):
            seen.extend(json.loads(kw["messages"][0]["content"]))
            block = SimpleNamespace(type="text", text='{"items": []}')
            return SimpleNamespace(content=[block], stop_reason="end_turn", _request_id="r", usage=None)

    est = job(id="e", country="CH", salary_min=None, category="trades", occupation="52")
    mw = job(id="m", salary_min=None, category="warehouse")
    check_batch(Fake(), [(est, {}), (mw, {})], "pl", usage=None)
    assert "category" not in seen[0] and seen[1]["category"] == "magazyn"
    assert seen[0]["country"] == "CH"
    # przy grupie zawodu uwaga o branży to nie błąd danych (branża nie decyduje o stawce)
    assert not system_issue(est, "category: sprzedawca to nie rzemiosło")
    assert system_issue(mw, "category: bank to nie magazyn")


def test_audit_14_12_commission_stale_and_copies():
    """Audyt wszystkich ofert 14.12.2026: każdy znaleziony błąd = reguła w kontroli."""
    from datetime import date

    from app.review import duplicate_ids
    from app.verify import CheckContext, check_job, commission_pay

    # sprzedaż od drzwi do drzwi za prowizję: kwota to „możliwe zarobki”
    assert commission_pay({"title": "Tjen godt!", "description": "Lønn er provisjonsbasert, dør til dør."})
    assert commission_pay({"title": "Sales", "description": "Vergütung auf Provisionsbasis"})
    # ABMARKETING: „provisjonsmodell med mulighet for garantilønn”, „dørteamet”
    assert commission_pay({"title": "Bygg karriere", "description": "Vi tilbyr en provisjonsmodell med garantilønn."})
    assert not commission_pay({"title": "Lagerarbeiter", "description": "Stundenlohn 18 € plus Zulagen"})
    # ogłoszenie sprzed ponad roku
    ctx = CheckContext(today=date(2026, 12, 14))
    old = {"title": "Magazynier", "published_at": "2022-07-02", "salary_min": None}
    assert "stale" in check_job(old, ctx)
    assert "stale" not in check_job({**old, "published_at": "2026-11-01"}, ctx)
    # ta sama oferta pod kilkoma linkami (inna treść / „Kopier - ” w tytule) – zostaje jedna
    base = {"employer_name": "HANOS", "country": "NL", "city": "Apeldoorn", "review_status": "approved"}
    jobs = [
        {**base, "id": 1, "title": "Orderpicker", "description": "a", "published_at": None},
        {**base, "id": 2, "title": "Orderpicker", "description": "b", "published_at": None},
        {**base, "id": 3, "title": "Kopier - Orderpicker", "description": "c", "published_at": None},
        {**base, "id": 4, "title": "Chauffeur", "description": "d", "published_at": None},
    ]
    assert len(duplicate_ids(jobs)) == 2
