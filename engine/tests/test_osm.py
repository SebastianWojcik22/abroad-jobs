from app.osm import build_queries, clean_phone, generic_email, parse_elements


def test_query_targets_country_and_tourism():
    q = "\n".join(build_queries("ch"))
    assert '"ISO3166-1"="CH"' in q and "map_to_area" in q and "alpine_hut" in q and '"amenity"="restaurant"' in q
    assert len(build_queries("CH", restaurants=False)) == 2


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
