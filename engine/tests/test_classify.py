import pytest

from app.classify import classify


@pytest.mark.parametrize(
    "title,desc,payload,expected",
    [
        ("ORDER PICKER – ARVATO", "Kompletowanie zamówień. Brak wymaganego doświadczenia", None, ("none", "warehouse")),
        ("Pracownik / Pracowniczka produkcji naleśników (M/K)", "", None, ("none", "production")),
        ("Osoba do prac przy zbiorze szparagów", "", None, ("none", "harvest")),
        ("Spawacz TIG (Holandia) (m / k / n)", "Doświadczenie wymagane", None, ("specialist", "production")),
        ("Kierowca cysterny C+E, Husum, Niemcy", "", None, ("specialist", "transport")),
        ("Operator/ operatorka wózka widłowego (M/K)", "", None, ("none", "warehouse")),
        ("Renholder hotell", "", {"categoryList": [{"categoryType": "STYRK08", "code": "9112"}]}, ("none", "cleaning")),
        ("Tømrer", "", {"categoryList": [{"categoryType": "STYRK08", "code": "7115"}]}, ("specialist", "construction")),
        ("Pracownik przetwórstwa rybnego", "Przeszkolimy na miejscu", None, ("none", "fish")),
        # audyt 20.12: doktorant i policjant nie są „Bez doświadczenia”
        ("PhD Candidate Distributed Value-stacking Flexibility", "", None, ("specialist", "other")),
        ("Doktorand/-in Bodenchemie (w/m/d)", "", None, ("specialist", "other")),
        ("Postdoc position in Polymer Chemistry", "", None, ("specialist", "other")),
        ("Regiondirektør | Bedriftsmarked Kristiansand", "", None, ("specialist", "other")),
        ("Rektor Ramsund skole", "", None, ("specialist", "other")),
        ("Etterforsker - spesialisert etterforskning", "", None, ("specialist", "other")),
        ("Ledig stilling som sjømatforsker", "", None, ("specialist", "fish")),
        ("Assisterende rektor - Vefsn kommune", "", None, ("specialist", "other")),
        ("Utvecklingsdirektör till Stockholms läns sjukvårdsområde", "", None, ("specialist", "other")),
        ("Professor:in Didaktik Mathematik 80 – 100%", "", None, ("specialist", "other")),
        ("Grunnstillinger patruljeseksjonen Bodø politistasjon", "", None, ("specialist", "other")),
        ("Kelner/kelnerka – hotel w Alpach", "", None, ("none", "hospitality")),
        ("ZBIERACZ ZAMÓWIEŃ Z EPT (M/K) – DZIAŁ AGF – LIDL", "", None, ("none", "warehouse")),
        ("Zbieracz zamówień (M/K) – Centrum dystrybucji znanych marek", "", None, ("none", "warehouse")),
        ("Filetowanie ryb – przetwórnia w Norwegii", "", None, ("none", "fish")),
        ("Praca komisjoner na chłodni Neu Wulmstorf Niemcy", "", None, ("none", "warehouse")),
        ("Praca hydraulik Monachium Niemcy od zaraz", "", None, ("specialist", "construction")),
        ("Monter ogrodzeń (K/M), od 2.900 € brutto/msc, Traunreut, Niemcy", "", None, ("none", "construction")),
        ("WYKŁADANIE TOWARU (PRACA BEZ JĘZYKA) (M/K)", "", None, ("none", "warehouse")),
        ("Osoba do prac w kamieniołomach", "", None, ("none", "construction")),
        ("Monter instalacji fotowoltaicznych, Neuenkirchen", "", None, ("specialist", "construction")),
    ],
)
def test_classify(title, desc, payload, expected):
    assert classify(title, desc, payload) == expected
