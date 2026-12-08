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
        ("Operator/ operatorka wózka widłowego (M/K)", "", None, ("some", "warehouse")),
        ("Renholder hotell", "", {"categoryList": [{"categoryType": "STYRK08", "code": "9112"}]}, ("none", "cleaning")),
        ("Tømrer", "", {"categoryList": [{"categoryType": "STYRK08", "code": "7115"}]}, ("specialist", "construction")),
        ("Pracownik przetwórstwa rybnego", "Przeszkolimy na miejscu", None, ("none", "fish")),
        ("Kelner/kelnerka – hotel w Alpach", "", None, ("some", "hospitality")),
        ("ZBIERACZ ZAMÓWIEŃ Z EPT (M/K) – DZIAŁ AGF – LIDL", "", None, ("none", "warehouse")),
        ("Zbieracz zamówień (M/K) – Centrum dystrybucji znanych marek", "", None, ("none", "warehouse")),
        ("Filetowanie ryb – przetwórnia w Norwegii", "", None, ("none", "fish")),
        ("Praca komisjoner na chłodni Neu Wulmstorf Niemcy", "", None, ("some", "warehouse")),
        ("Praca hydraulik Monachium Niemcy od zaraz", "", None, ("specialist", "construction")),
        ("Monter ogrodzeń (K/M), od 2.900 € brutto/msc, Traunreut, Niemcy", "", None, ("some", "construction")),
        ("WYKŁADANIE TOWARU (PRACA BEZ JĘZYKA) (M/K)", "", None, ("none", "warehouse")),
        ("Osoba do prac w kamieniołomach", "", None, ("some", "construction")),
        ("Monter instalacji fotowoltaicznych, Neuenkirchen", "", None, ("specialist", "construction")),
    ],
)
def test_classify(title, desc, payload, expected):
    assert classify(title, desc, payload) == expected
