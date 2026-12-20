"""Audyt ofert CH 20.12.2026 (2): praktyki, prace dyplomowe, Zivildienst, fachowcy z dyplomem EFZ/CFC, naukowcy."""

import pytest

from app.classify import NOT_ADULT_JOB, ch_qualified, classify_full, place


@pytest.mark.parametrize(
    "title",
    [
        "Apprendistato nel commercio al dettaglio CFP o AFC",
        "Découverte professionnelle Région Vaud dans la succursale Crissier",
        "Master’s thesis on bacterial and archaeal diversity in Swiss lakes",
        "Zivildienstleistende für unsere Schule",
        "Mitarbeiter/in mit IV-Rente im Bereich Gastro",
        "Unterassistentinnen / Unterassistenten",
        "Studierende/r HF Pflege (Beginn September 2027)",
    ],
)
def test_not_adult_job(title):
    assert NOT_ADULT_JOB.search(title)


@pytest.mark.parametrize(
    "title",
    [
        "Verkäufer / Verkäuferin (m/w/d) 60%",
        "Fachperson IV-Rente 100 %",
        "Crew",
        "Prosjektleder for RISE – innovasjon og studententreprenørskap",
        "Sykepleiere, helsefagarbeidere og studenter søkes til ekstravakter",
        "Gmina Ullensvang szuka trainee: gospodarka odpadami",
        "Ausbildungsverantwortliche/r Pflege",
    ],
)
def test_adult_job_untouched(title):
    assert not NOT_ADULT_JOB.search(title)


@pytest.mark.parametrize(
    "title,expected",
    [
        ("Köchin/Koch EFZ", "specialist"),
        ("Fachfrau / Fachmann Gesundheit EFZ 50 - 100%", "specialist"),
        ("Assistant.e en soins et santé communautaire CFC à 100%", "specialist"),
        ("Assistentin / Assistent Gesundheit und Soziales EBA", "some"),
        ("Hilfsarbeiter / Hilfsarbeiterin Flachdach (Abdichter/in EBA)", "some"),
        ("Crew", None),
    ],
)
def test_ch_qualified(title, expected):
    assert ch_qualified(title) == expected


@pytest.mark.parametrize(
    "title,segment",
    [
        ("Maurer / Maurerin", "pro"),
        ("Zimmermann / Zimmerin", "pro"),
        ("Landschaftsgärtner / Landschaftsgärtnerin", "pro"),
        ("Elektro-Servicemonteur:in", "pro"),
        ("Schulbusfahrer (a) – Region Bern", "pro"),
        ("Scientist (Tenure Track)", "pro"),
        ("Product Security Lead", "pro"),
        ("Fachfrau/Fachmann Gesundheit EFZ 40 - 60 %", "pro"),
        ("Fachperson Gesundheit", "pro"),
        ("Technicien SAV (f/m) 80 – 100% région", "pro"),
        ("Vikariat KLP 5. Klasse mit 18 WL", "pro"),
    ],
)
def test_ch_qualified_roles_leave_basic(title, segment):
    level, cat, _ = classify_full(title, "Wir suchen Verstärkung.")
    seg, lvl, _, _ = place(title, level, cat)
    assert seg == segment and lvl == "specialist"


@pytest.mark.parametrize(
    "title",
    [
        "Verkäufer / Verkäuferin (m/w/d) 20-40%",
        "Mitarbeiter / Mitarbeiterin Reinigung (m/w/d) 20-40%",
        "Küchenhilfe 50%",
        "Gärtnerhelfer (m/w)",
        "Hilfsmonteur Montage",
        "Pflegehelferin / Pflegehelfer SRK 60-80%",
        "Abpacker (m/w/d) 40-60%",
    ],
)
def test_simple_jobs_stay_basic(title):
    level, cat, _ = classify_full(title, "Keine Erfahrung nötig, wir bilden Sie ein.")
    seg, _, _, _ = place(title, level, cat)
    assert seg == "basic"


def test_optional_block_headings_are_not_requirements():
    from app.requirements import extract

    desc = (
        "Krav:\n- Du er over 18 år\n\nMeriterande:\n- Erfarenhet av städning\n- Truckkort\n\nVi erbjuder:\n- Fast lön"
    )
    assert not extract("Städare", desc).experience
    assert extract("Städare", "Krav:\n- Erfarenhet av städning\n").experience


@pytest.mark.parametrize(
    "line",
    [
        "Erfahrung in der Gastronomie ist gerne gesehen",
        "Idealerweise Erfahrung als Kassierer",
        "Helst erfaring fra renhold",
        "Bij voorkeur ervaring in de horeca",
        "Ervaring als schoonmaker is niet nodig",
    ],
)
def test_other_optional_phrasings(line):
    from app.requirements import extract

    assert not extract("Mitarbeiter", f"Anforderungen:\n{line}\n").experience


@pytest.mark.parametrize("title", ["Erfaren hemstädare", "Servitør med erfaring", "Experienced movers wanted!"])
def test_experienced_title_is_not_none(title):
    level, _, _ = classify_full(title, "Ingen tidigare erfarenhet krävs, vi lär upp dig.")
    assert level != "none"


def _job(desc, pl_requirements):
    return {
        "title": "Truckförare | Heltid",
        "description": desc,
        "styrk": [],
        "title_tr": {"pl": "Kierowca wózka widłowego", "src": "Truckförare | Heltid"},
        "content_tr": {"pl": {"check": {"ok": True}, "sections": [{"k": "requirements", "items": pl_requirements}]}},
    }


def test_foreign_required_experience_beats_polish_summary_that_dropped_it():
    from app.scoring import reclassify

    desc = "Vem söker vi?\nDu har tidigare erfarenhet av truckkörning och känner dig trygg.\nKrav:\nTruckkort A1-A4\n"
    assert reclassify(_job(desc, ["Uprawnienia na wózek A1-A4"]))[0] == "some"


def test_foreign_optional_experience_stays_none():
    from app.scoring import reclassify

    desc = "Krav:\nTruckkort A1-A4\nMeriterande:\n- Erfarenhet av truckkörning\n"
    assert reclassify(_job(desc, ["Uprawnienia na wózek A1-A4"]))[0] == "none"


@pytest.mark.parametrize(
    "line",
    [
        "Je hebt, bij voorkeur, al enige ervaring met SAP-processen",
        "Du behöver inte ha tidigare erfarenhet, det viktigaste är att du är arbetsvillig",
        "Har du tidigare erfarenhet av hemstädning? Har du passion?",
        "Har du erfaring innen renhold eller er lærevillig ta kontakt",
    ],
)
def test_have_experience_false_positives(line):
    from app.requirements import extract

    assert not extract("Städare", f"Vem söker vi?\n{line}\n").experience


@pytest.mark.parametrize("title", ["Städare vikariat", "Vikariat lokalvård deltid", "Lagerarbetare vikarie"])
def test_replacement_jobs_are_not_education(title):
    from app.classify import classify_segment

    assert classify_segment(title)[0] == "basic"


@pytest.mark.parametrize(
    "desc",
    [
        "Wat verwachten we?\nJe hebt 1 tot 3 jaar werkervaring binnen een logistieke omgeving.\n",
        "Vem söker vi?\nDu har tidigare arbetat i produktionsmiljö och trivs med tempo.\n",
        "Vem söker vi?\nDu har arbetat med lager tidigare.\n",
    ],
)
def test_more_experience_phrasings_are_required(desc):
    from app.requirements import extract

    assert extract("Medewerker", desc).experience


@pytest.mark.parametrize(
    "desc",
    [
        "Vem söker vi?\nDu har arbetat? Spelar ingen roll, vi lär dig.\n",
    ],
)
def test_company_history_and_soft_lines_are_not_requirements(desc):
    from app.requirements import extract

    assert not extract("Medewerker", desc).experience
