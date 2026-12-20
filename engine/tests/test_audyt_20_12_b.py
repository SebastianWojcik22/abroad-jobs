"""Audyt 20.12.2026 (2): oferty kierownicze, nauczyciele i terapeuci z etykietą „Bez doświadczenia”,
brak języka kraju przy pracy z klientem. Każdy przypadek to prawdziwa oferta z produkcji."""

import pytest

from app.classify import (
    classify_full,
    classify_segment,
    implied_language,
    place,
    required_degree,
    simple_evidence,
    styrk_code,
)
from app.scoring import reclassify

DIGDIR = {"categoryList": [{"categoryType": "STYRK08", "code": "1330", "name": "Ledere av IKT-enheter"}]}


def test_kod_zawodu_kierownika_to_fachowiec_i_sekcja_pro():
    """Digdir „Vil du lede seksjonen…?” miał „Bez doświadczenia”: kod STYRK 1330 był ignorowany."""
    title, pl = "Vil du lede seksjonen for brukeropplevelse og design i Digdir?", "Chcesz kierować sekcją doświadczeń"
    level, cat, _ = classify_full(title, "Vi søker en seksjonsleder", DIGDIR, title_pl=pl)
    assert level == "specialist"
    seg, lvl, _, _ = place(title, level, cat, None, pl, styrk_code(DIGDIR))
    assert (seg, lvl) == ("pro", "specialist")


def test_kod_prostej_pracy_nie_robi_fachowca():
    payload = {"categoryList": [{"categoryType": "STYRK08", "code": "9112"}]}
    assert classify_full("Renholder", "", payload)[0] == "none"


@pytest.mark.parametrize(
    "title,cat",
    [
        ("Mittelschullehrperson mbA Biologie 50 –100 %", "education"),
        ("Logoped", "health"),
        ("Unterassistentinnen / Unterassistenten", "health"),
        ("Fachverantwortliche/n Pflege - Spitex", "management"),
        ("Guest Experience Leader", "management"),
        ("Sozialpädagog*in oder Fachfrau*mann Betreuung", "education"),
        ("Jensen & Co - Kategoridirektør", "management"),
    ],
)
def test_nauczyciele_terapeuci_kierownicy_to_specjalisci(title, cat):
    assert classify_segment(title)[:2] == ("pro", cat)


@pytest.mark.parametrize(
    "title", ["Verkäufer / Verkäuferin (m/w/d) 20-80%", "Köksbiträde sökes till Habibi Food", "Bezorger", "Crew"]
)
def test_proste_prace_zostaja_w_basic(title):
    assert classify_segment(title)[0] == "basic"


def test_bez_doswiadczenia_wymaga_dowodu():
    """„Quereinsteiger” w ogłoszeniu o nieprostym tytule nie daje etykiety „Bez doświadczenia”."""
    level, _, _ = classify_full("Projektmitarbeiter Bereich Umformung", "Quereinsteiger willkommen", None)
    assert level == "some"
    level, _, _ = classify_full("Lagermitarbeiter", "Quereinsteiger willkommen", None)
    assert level == "none"  # tytuł prostej pracy to dowód
    level, _, _ = classify_full("Projektmitarbeiter", "Keine Erfahrung nötig", None)
    assert level == "none"  # wprost „bez doświadczenia”


def test_dowod_prostej_pracy():
    assert simple_evidence("Lagerhelfer", None, None)
    assert simple_evidence("Foo", None, "9112")
    assert not simple_evidence("Foo", None, "2511")


def test_wymagane_studia_w_sprawdzonych_wymaganiach():
    assert required_degree(["Wykształcenie wyższe na poziomie magisterskim", "Udokumentowane doświadczenie"])
    assert not required_degree(["Wykształcenie wyższe mile widziane"])
    assert not required_degree(["Prawo jazdy kat. B"])


def _job(**kw):
    base = {
        "title": "Projektmitarbeiter",
        "description": "",
        "title_tr": {"src": "Projektmitarbeiter", "pl": "Pracownik projektu"},
        "content_tr": {
            "pl": {
                "check": {"ok": True},
                "sections": [{"k": "requirements", "items": ["Wykształcenie wyższe na poziomie magisterskim"]}],
            }
        },
    }
    return {**base, **kw}


def test_reclassify_studia_to_fachowiec():
    assert reclassify(_job())[0] == "specialist"


def test_jezyk_kraju_przy_pracy_z_klientem():
    """Kelner w Oslo bez języka norweskiego w wymaganiach: urzędy tego nie piszą, bo to oczywiste."""
    assert implied_language("NO", "Servitør", "Kelner", []) == "norweski"
    assert implied_language("NO", "Servitør", "Kelner", ["norweski"]) is None
    assert implied_language("SE", "Butiksbiträde", None, []) == "szwedzki"
    assert implied_language("NO", "Lagerarbeider", "Magazynier", []) is None  # bez klienta – bez wnioskowania
    assert implied_language("CH", "Verkäufer", None, []) is None  # kilka języków urzędowych


class _Cur:
    def __init__(self, rows):
        self.rows = rows

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, *a):
        pass

    def fetchall(self):
        return self.rows


class _Conn:
    def __init__(self, rows):
        self.rows = rows

    def cursor(self, **kw):
        return _Cur(self.rows)


def test_codzienny_test_sensu_lapie_kierownika_z_etykieta_bez_doswiadczenia():
    from app.audit import suspect_none

    rows = [
        {"id": "a" * 8, "title": "Seksjonsleder", "review_status": "approved", "country": "NO", "content_tr": None,
         "title_tr": None, "styrk": DIGDIR["categoryList"]},
        {"id": "b" * 8, "title": "Lagerarbeider", "review_status": "approved", "country": "NO", "content_tr": None,
         "title_tr": None, "styrk": []},
    ]  # fmt: skip
    res = suspect_none(_Conn(rows))
    assert res["none_total"] == 2 and res["suspects"] == 1 and res["suspects_approved"] == 1
    assert "kod_zawodu_0-3" in res["by_signal"]


def test_polskie_proste_prace_agencji_maja_dowod():
    for t in ["Pomoc w restauracji", "Host / Hostessa w McDonald's", "Opiekun świń", "Barman", "Personel obsługi sali"]:
        assert simple_evidence(t, t, None), t


def test_test_sensu_nie_oznacza_prostych_prac_po_polskim_tytule():
    from app.audit import suspect_none

    rows = [
        {"id": "c" * 8, "title": "Schoonmaker gemeente", "review_status": "approved", "country": "NL",
         "content_tr": None, "title_tr": {"src": "Schoonmaker gemeente", "pl": "Sprzątacz w administracji gminy"},
         "styrk": []},
        {"id": "d" * 8, "title": "Produktionsmitarbeiter", "review_status": "approved", "country": "DE",
         "content_tr": None, "title_tr": {"src": "Produktionsmitarbeiter", "pl": "Pracownik produkcji"},
         "styrk": DIGDIR["categoryList"]},
    ]  # fmt: skip
    assert suspect_none(_Conn(rows))["suspects"] == 0
