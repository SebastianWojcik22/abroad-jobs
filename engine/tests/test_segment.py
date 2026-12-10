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
