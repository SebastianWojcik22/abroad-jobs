"""Audyt 24.12.2026: filtr „Bez języka” i błędy w „Bez doświadczenia” (przypadki z bazy produkcyjnej)."""

from app.classify import label_languages, required_languages, required_trade_papers
from app.requirements import extract


def test_jezyk_w_formie_po_szwedzku():
    # Hemstädare Västerås, Köksbiträde Landskrona – wymóg był, a languages_required puste
    assert required_languages(["Umiejętność wyrażania się po szwedzku."]) == [{"lang": "szwedzki", "level": "wymagany"}]
    assert required_languages(["Umiejętność komunikowania się po szwedzku"])[0]["lang"] == "szwedzki"
    got = required_languages(["Dobre umiejętności ustnego i pisemnego wyrażania się po norwesku"])
    assert got == [{"lang": "norweski", "level": "dobry"}]


def test_jezyk_alternatywa_po_norwesku_lub_angielsku():
    got = {x["lang"]: x for x in required_languages(["Zrozumienie instrukcji pracy po norwesku lub angielsku"])}
    assert set(got) == {"norweski", "angielski"}
    assert all(x.get("alt") for x in got.values())


def test_jezyk_mile_widziany_nadal_nie_wymagany():
    assert required_languages(["Praca po angielsku mile widziana"]) == []
    assert required_languages(["Szkolenie po polsku"]) == []
    # norweski mile widziany, ale angielski musi być
    assert required_languages(["Mile widziana znajomość języka norweskiego; wystarczy angielski"]) == [
        {"lang": "angielski", "level": "wymagany"}
    ]


def test_jezyk_z_etykiet_oryginalu():
    labels = [
        "uprawnienia na wózek",
        "niemiecki B1",
        "angielski komunikatywny",
        "szwedzki (prawdopodobnie wymagany – praca z klientem)",
    ]
    assert label_languages(labels) == [
        {"lang": "niemiecki", "level": "B1"},
        {"lang": "angielski", "level": "komunikatywny"},
    ]


def test_papiery_zawodowe_zaprzeczone_po_norwesku():
    # Nortura Rudshøgda: „Du trenger verken fagbrev eller tidligere fabrikkerfaring”
    r = extract(
        "Produksjonsmedarbeider",
        "Hvem ser vi etter?\n\nDu trenger verken fagbrev eller tidligere fabrikkerfaring – full opplæring gis.",
    )
    assert "papiery zawodowe" not in r.labels


def test_papiery_zawodowe_wymagane_to_fachowiec():
    labels = ["papiery zawodowe"]
    assert required_trade_papers(["Odpowiednie wykształcenie zawodowe, np. świadectwo instalatora rur"], labels)
    assert required_trade_papers(
        ["Dyplom zawodowy w zawodzie elektromechanicznym, np. mechanik przemysłowy"], ["zawód z dyplomem"]
    )
    assert required_trade_papers(["Poziom wykształcenia bachelor (zgodnie z ogłoszeniem)"], ["studia"])


def test_papiery_zawodowe_bez_falszywych_trafien():
    labels = ["papiery zawodowe"]
    # wózek i prawo jazdy to nie zawód (D18)
    assert not required_trade_papers(["Prawo jazdy kat. B oraz uprawnienia na wózek widłowy"], labels)
    # zaprzeczone / mile widziane / do zastąpienia doświadczeniem
    assert not required_trade_papers(["Nie jest wymagany dyplom zawodowy ani doświadczenie"], labels)
    assert not required_trade_papers(["Mile widziany certyfikat zawodowy w logistyce"], labels)
    assert not required_trade_papers(
        ["Certyfikat zawodowy operatora usług czystości; doświadczenie w sprzątaniu może zastąpić wymóg wykształcenia"],
        labels,
    )
    # sama polska treść bez potwierdzenia w oryginale nie wystarcza
    assert not required_trade_papers(["Wykształcenie zawodowe jako hydraulik"], ["norweski komunikatywny"])
    # MBO to poziom myślenia, nie zawód (decyzja 22.12)
    assert not required_trade_papers(["Minimum wykształcenie MBO-3 (poziom pracy i myślenia)."], labels)
