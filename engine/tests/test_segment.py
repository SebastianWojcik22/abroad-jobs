from app.classify import DROP_TITLE, classify_segment


def test_pro_categories():
    assert classify_segment("Senior Backend Developer (Python)") == ("pro", "it", "dev")
    assert classify_segment("DevOps Engineer") == ("pro", "it", "devops")
    assert classify_segment("Data Analyst") == ("pro", "it", "data")
    assert classify_segment("IT Support Specialist") == ("pro", "it", "support")
    assert classify_segment("Projektingenieur Bau")[1] == "engineering"
    assert classify_segment("Buchhalter/in 80%")[1] == "office"
    assert classify_segment("Key Account Manager")[1] == "sales"
    assert classify_segment("Store Manager")[1] == "management"


def test_simple_and_trades_stay_basic():
    for t in ["Mitarbeiter Lager", "Reinigungskraft", "Chef de partie", "Elektriker EFZ", "Assistant Housekeeper",
              "Küchenassistent", "Receptionist", "Kitchen Porter"]:  # fmt: skip
        assert classify_segment(t) == ("basic", None, None), t


def test_trainees_dropped():
    assert DROP_TITLE.search("Werkstudent IT")
    assert not DROP_TITLE.search("Software Developer")


def test_nordic_and_french_specialists():
    from app.classify import classify_segment

    assert classify_segment("Technicien informatique") == ("pro", "it", "support")
    assert classify_segment("Administrateur système") == ("pro", "it", "devops")
    assert classify_segment("Systemutvikler") == ("pro", "it", "dev")
    assert classify_segment("Prosjektleder") == ("pro", "management", None)
    assert classify_segment("Ekonomiassistent") == ("pro", "office", None)
    for basic in ("Städare till kontor och hem", "Kundeveileder 100 %", "Chef de partie", "Lagerarbetare", "Kokk"):
        assert classify_segment(basic)[0] == "basic", basic


def test_place_moves_trades_and_specialists_to_pro():
    from app.classify import place

    assert place("Spawacz MAG", "specialist", "production") == ("pro", "specialist", "trades", "production")
    assert place("Magazynier", "none", "warehouse") == ("basic", "none", "warehouse", None)
    assert place("Inżynier Elektryk na budowie", "specialist", "construction")[2] == "engineering"
    assert place("Operations Specialist", "some", "warehouse")[:3] == ("pro", "specialist", "office")
