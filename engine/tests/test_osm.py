import pytest

from app.osm import clean_phone, extract_file, generic_email, parse_elements, wanted


def test_wanted_filters_tourism_with_contact():
    assert wanted({"tourism": "hotel", "name": "A", "phone": "+41 1"})
    assert not wanted({"tourism": "hotel", "name": "A"})  # bez kontaktu
    assert not wanted({"amenity": "restaurant", "name": "B", "phone": "+41 1"})  # restauracja: tylko www/e-mail
    assert wanted({"amenity": "restaurant", "name": "B", "website": "b.ch"})
    assert not wanted({"amenity": "restaurant", "name": "B", "website": "b.ch"}, restaurants=False)
    assert not wanted({"shop": "bakery", "name": "C", "website": "c.ch"})


def test_extract_file(tmp_path):
    pytest.importorskip("osmium")
    f = tmp_path / "t.osm"
    f.write_text(
        '<?xml version="1.0" encoding="UTF-8"?><osm version="0.6">'
        '<node id="1" lat="46.0" lon="7.7" version="1"><tag k="tourism" v="hotel"/><tag k="name" v="Hotel Krone"/>'
        '<tag k="email" v="info@krone.ch"/></node>'
        '<node id="2" lat="46.0" lon="7.7" version="1"><tag k="shop" v="bakery"/><tag k="name" v="X"/></node>'
        "</osm>",
        encoding="utf-8",
    )
    els = extract_file(f)
    assert [e["id"] for e in els] == [1] and els[0]["tags"]["email"] == "info@krone.ch"


def test_generic_email_only():
    assert generic_email("info@hotel-alpina.ch") == "info@hotel-alpina.ch"
    assert generic_email("Reception@Hotel.ch") == "reception@hotel.ch"
    assert generic_email("hans.muster@hotel.ch") is None  # imienny -> RODO
    assert generic_email("brak") is None


def test_clean_phone():
    assert clean_phone("+41 27 966 76 76") == "+41279667676"
    assert clean_phone("123") is None


def test_parse_elements_dedup_and_contacts():
    data = {
        "elements": [
            {"type": "node", "id": 1, "tags": {"tourism": "hotel", "name": "Hotel Krone", "addr:city": "Zermatt",
                                              "website": "hotelkrone.ch/?utm=x", "email": "info@hotelkrone.ch"}},
            {"type": "node", "id": 2, "tags": {"tourism": "hotel", "name": "Hotel Krone", "addr:city": "Davos",
                                              "phone": "+41 81 000 00 00"}},
            {"type": "way", "id": 3, "tags": {"tourism": "alpine_hut", "name": "Monte Rosa Hütte",
                                             "contact:email": "max.muster@sac.ch"}},
            {"type": "node", "id": 4, "tags": {"amenity": "restaurant", "name": "Bez kontaktu"}},
        ]
    }  # fmt: skip
    rows = {r["name"]: r for r in parse_elements(data, "ch")}
    assert set(rows) == {"Hotel Krone, Zermatt", "Hotel Krone, Davos"}  # hut: tylko imienny e-mail -> brak kontaktu
    z = rows["Hotel Krone, Zermatt"]
    assert z["website_url"] == "https://hotelkrone.ch" and z["contact_email"] == "info@hotelkrone.ch"
    assert z["industry"] == "hotel" and z["country"] == "CH" and z["osm_url"].endswith("/node/1")
