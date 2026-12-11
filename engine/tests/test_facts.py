from datetime import date

from app.facts import deadline_from_text, extract_facts, merge_source_fields

TODAY = date(2026, 12, 11)


def f(text):
    return extract_facts(text, TODAY)


def test_agency_offer_section():
    r = f(
        "Oferujemy: zatrudnienie na warunkach niemieckich – niemiecki Pracodawca (nie w delegacji)\n"
        "atrakcyjne wynagrodzenie 15,50 EUR brutto / godzinę + 7,50 EUR diety / godzinę\n"
        "zakwaterowanie zorganizowane przez Pracodawcę, koszt pokrywa Pracownik\n"
        "możliwość regularnych zjazdów do Polski"
    )
    assert r["benefits"][0] == {"k": "diet", "v": "7,50 €/h"}
    assert {"k": "trips_home"} in r["benefits"]
    assert r["contract"] == {"k": "employment", "c": "DE"}


def test_shifts_weekend_meals_start():
    r = f(
        "– Dodatek za pracę zmianową jak i w niedziele\n– Dodatek wakacyjny i urlopowy\n"
        "– Darmowy ciepły posiłek na popołudniowej zmianie\nPraca w systemie trzyzmianowym, również w weekendy.\n"
        "Start od zaraz."
    )
    keys = [b["k"] for b in r["benefits"]]
    assert keys[:3] == ["shift", "holiday", "meals"]
    assert {"k": "shifts", "v": "3"} in r["schedule"] and {"k": "weekend"} in r["schedule"]
    assert r["start"] == {"k": "asap"}


def test_diet_period_and_overtime_percent():
    assert f("14 EUR dieta dzienna • 25% nadgodziny")["benefits"] == [
        {"k": "diet", "v": "14 €/day"},
        {"k": "overtime", "v": "25%"},
    ]
    assert f("+ 3,50 EUR diety godzinowej")["benefits"] == [{"k": "diet", "v": "3,50 €/h"}]


def test_paid_by_worker_is_not_a_benefit():
    r = f("koszt biletu lotniczego oraz transferu z lotniska pokrywa Pracownik\ntransport do pracy we własnym zakresie")
    assert r["benefits"] == []


def test_norwegian_hours_contract_deadline():
    text = "Vi tilbyr fast stilling, heltid, 37,5 timer per uke. Søknadsfrist: 20.12.2026. Tiltredelse snarest."
    r = f(text)
    assert r["schedule"] == [{"k": "hours", "v": "37.5"}, {"k": "full"}]
    assert r["contract"] == {"k": "permanent"} and r["start"] == {"k": "asap"}
    assert deadline_from_text(text, TODAY) == date(2026, 12, 20)


def test_past_or_far_deadline_ignored():
    assert deadline_from_text("Søknadsfrist: 01.12.2026", TODAY) is None
    assert deadline_from_text("Søknadsfrist: 01.12.2029", TODAY) is None


def test_start_month_and_source_fields():
    r = f("Praca od stycznia 2027. Zgłoszenia przyjmujemy do 15.01.2027")
    assert r["start"] == {"k": "month", "v": 1, "y": 2027}
    m = merge_source_fields(f("Pakowanie paczek."), {"contract_type": "full_time", "start_date": date(2027, 2, 1)})
    assert m["schedule"] == [{"k": "full"}] and m["start"] == {"k": "date", "v": "2027-02-01"}


def test_nothing_invented():
    assert f("Praca na magazynie, pakowanie towaru.") == {
        "benefits": [],
        "schedule": [],
        "contract": None,
        "start": None,
    }
