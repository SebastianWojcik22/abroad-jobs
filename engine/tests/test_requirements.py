import pytest

from app.classify import classify_full
from app.requirements import extract, requirements_text

# Fragmenty prawdziwych ogłoszeń z bazy (skrócone).
BUS = """Oferujemy:
atrakcyjne wynagrodzenie 19,00 EUR brutto / godzinę
zakwaterowanie zorganizowane i opłacone przez Pracodawcę
Do głównych zadań osoby zatrudnionej należy:
przewozy autobusami liniowymi
Wymagania:
komunikatywna / dobra znajomość języka niemieckiego (pozwalająca na porozumiewanie się w miejscu pracy)
doświadczenie na ww. stanowisku
prawo jazdy kat. D i kod 95"""

PHYSIO = """Szwajcarska firma Physiomed Arbon GmbH poszukuje pracowników na stanowisko Fizjoterapeuta
Wymagania:
doświadczenie
znajomość j. niemieckiego B2
punktualność
Oferujemy:
umowę o pracę z szwajcarskim pracodawcą"""

ISLAND = """Oferujemy:
zakwaterowanie w hotelu pracowniczym, transport do pracy
pomoc w załatwieniu formalności, farmy i winnice w okolicy
Zakres obowiązków:
serwis i naprawa autobusów miejskich
Wymagania:
min. 3 lata doświadczenia jako mechanik
prawo jazdy kat. B"""

NAV_CLEAN = """Vi har ledig fast stilling som renholder.
Arbeidsoppgaver:
Daglig renhold av kontorer
Kvalifikasjoner:
Fagbrev i renholdsoperatørfaget
Gode norskkunnskaper, muntlig og skriftlig
Vi tilbyr:
Gode betingelser"""

SIMPLE = """Zakres obowiązków:
kompletowanie zamówień skanerem
Wymagania:
chęć do pracy, doświadczenie nie jest wymagane – przeszkolimy
Oferujemy:
zakwaterowanie, transport do pracy, 2 lata umowy"""


def test_requirements_section_only():
    sec = requirements_text(BUS)
    assert "prawo jazdy" in sec and "zakwaterowanie" not in sec


def test_bus_driver_is_specialist_transport():
    level, cat, labels = classify_full("Kierowca autobusu (Niemcy) (m / k / n)", BUS)
    assert (level, cat) == ("specialist", "transport")
    assert "prawo jazdy C/CE/D" in labels and "doświadczenie" in labels and "niemiecki komunikatywny" in labels


def test_physio_is_regulated_with_language():
    level, cat, labels = classify_full("Fizjoterapeuta/Fizjoterapeutka, Arbon, Szwajcaria", PHYSIO)
    assert (level, cat) == ("specialist", "care")
    assert "zawód z dyplomem" in labels and "niemiecki B2" in labels


def test_benefits_do_not_drive_category():
    level, cat, labels = classify_full("Mechanik autobusów (Islandia) (m / k / n)", ISLAND)
    assert cat == "production" and level == "specialist"  # nie "harvest" przez "farmy i winnice"
    assert "3 lata doświadczenia" in labels and "prawo jazdy C/CE/D" not in labels


def test_norwegian_trade_certificate_blocks_simple_job():
    level, cat, labels = classify_full(
        "Renholder", NAV_CLEAN, {"categoryList": [{"categoryType": "STYRK08", "code": "9112"}]}
    )
    assert (level, cat) == ("specialist", "cleaning")
    assert "papiery zawodowe" in labels and "norweski komunikatywny" in labels


def test_simple_job_stays_simple():
    level, cat, labels = classify_full("ORDER PICKER – ARVATO", SIMPLE)
    assert (level, cat) == ("none", "warehouse")
    assert labels == []  # "2 lata umowy" w ofercie to nie doświadczenie


@pytest.mark.parametrize(
    "title,label",
    [
        ("Specjalista QA / QC na budowie (K/M), Drezno, Niemcy", "zawód z dyplomem"),
        ("Kosztorysant Budowlany (K/M), 70,000€-80,000€ brutto rocznie", "zawód z dyplomem"),
        ("Planista na budowie (K/M), Primavera P6", "zawód z dyplomem"),
        ("Serviceleder renhold", "stanowisko kierownicze"),
        ("Avdelingsleiar kjøkken og service", "stanowisko kierownicze"),
    ],
)
def test_white_collar_titles(title, label):
    level, _, labels = classify_full(title, "")
    assert level == "specialist" and label in labels


@pytest.mark.parametrize(
    "text,label",
    [
        ("Wymagania:\nwykształcenie wyższe techniczne", "studia"),
        ("Anforderungen:\nAbgeschlossene Ausbildung als Elektriker", "papiery zawodowe"),
        ("Kvalifikationer:\nAvslutad eftergymnasial utbildning", "studia"),
        ("Wymagania:\nuprawnienia SEP do 1 kV", "uprawnienia"),
        ("Wymagania:\nminimum 2 lata doświadczenia na podobnym stanowisku", "2 lata doświadczenia"),
        ("Requirements:\n5+ years of experience in welding", "5 lat doświadczenia"),
        ("Wymagania:\nuprawnienia UDT na wózki widłowe", "uprawnienia na wózek"),
        ("Wat vragen wij:\nGoede beheersing van de Nederlandse taal", "niderlandzki komunikatywny"),
    ],
)
def test_labels(text, label):
    assert label in extract("Pracownik", text).labels


def test_language_nice_to_have_is_not_a_requirement():
    assert extract("Pracownik", "Wymagania:\nznajomość języka niemieckiego B1 mile widziana").labels == []


@pytest.mark.parametrize(
    "text",
    [
        "Wymagania:\nważny certyfikat VCA – atut;\nprawo jazdy kategorii B",
        "Wymagania:\nniewielkie doświadczenie w manewrowaniu (prawo jazdy kat. C/CE nie jest wymagane)",
        "Kvalifikasjoner:\nDu må ha fylt minst 18 år",
        "Wymagania:\ndoświadczenie w pracy na magazynie mile widziane",
    ],
)
def test_not_hard_requirements(text):
    r = extract("Pracownik", text)
    assert not r.hard and not any(lb[0].isdigit() for lb in r.labels), r.labels


def test_hausmeister_is_not_a_manager():
    assert "stanowisko kierownicze" not in extract("Hausmeister, Korb, Niemcy", "").labels


def test_experience_on_listed_position_makes_simple_job_some():
    desc = "Wymagania:\nznajomość języka polskiego\ndoświadczenie na ww. stanowisku"
    level, cat, labels = classify_full("Pracownik produkcji (Niemcy) (m / k / n)", desc)
    assert (level, cat) == ("some", "production") and labels == ["doświadczenie"]
