"""Test modeli 21.12.2026: błędy reguł znalezione przez porównanie z Haiku i Gemmą (zestaw 400 ofert).

Każdy przypadek to prawdziwe ogłoszenie (skrócone), które reguły źle oznaczyły.
"""

import pytest

from app.classify import classify_full

REACH = """OPERATOR WÓZKA WYSOKIEGO SKŁADOWANIA
Pracując na tym stanowisku będziesz odpowiedzialny/a za przemieszanie palet.
Oferujemy
– Wynagrodzenie od 18,48 euro brutto/h + dodatki
Oczekujemy
– Minimum 1,5 roku doświadczenia w obsłudze wózka typu Reach Truck – warunek konieczny
– Znajomości języka angielskiego na poziomie komunikatywnym"""

MALARZ = (
    "Praca w okolicach Döbeln | Zarobki ok. 2 300 € netto | Wymagane ogólne doświadczenie wykończeniowe,"
    " komunikatywny niemiecki oraz własne auto\nDo zadań należą sucha zabudowa G-K, szpachlowanie, malowanie."
    " Wymagamy doświadczenia wykończeniowego, komunikatywnej znajomości języka niemieckiego."
)

LOKALVARD = """Lokalvårdare sökes till kontorsstädning i Göteborg
Vi söker dig som
Kan arbeta självständigt och ta eget ansvar.
Är noggrann, punktlig och pålitlig.
Har goda kunskaper i svenska i tal och skrift
Har tidigare erfarenhet av lokalvård, gärna kontorsstädning.
Ansökan
Skicka ditt CV."""

KOKK = """Vi søker en engasjert kollega til barnehagens kjøkken.
Vi ser etter deg som trives på kjøkkenet, men som også ønsker å være en synlig og positiv voksen i barnehagen.
Arbeidsoppgaver
• Planlegging og tilberedning av måltider for 76 barn
Vi ser etter deg som
• Har erfaring fra kjøkken, kantine, storhusholdning eller lignende (har du fagbrev som kokk er det positivt).
• Er strukturert og arbeider selvstendig
Hos oss får du
• En meningsfull rolle"""

FRISOR = """ARINA FRISØR SØRUMSAND SØKER FRISØR!
Hva vi ser etter
Vi søker to dyktige og hyggelige frisører med erfaring. Du må være serviceinnstilt.
Arbeidsoppgaver
Vanlige frisøroppgaver."""

BARTENDER = """Every guest deserves a special experience. You start your shift by checking the bar.
WHAT MAKES YOU THE PERFECT CANDIDATE
You are an experienced professional in making cocktails and other drinks.
You are precise, detail-oriented.
WHAT'S IN IT FOR YOU?
Extensive opportunities to attend training courses."""

CREW = """Als Crew-Mitglied bist du das Herzstück unseres Restaurants.
Anforderungen
• Teamgeist und Zuverlässigkeit
• Keine Vorkenntnisse erforderlich – Motivation zählt!
Vorteile
• Flexible Arbeitszeiten"""


@pytest.mark.parametrize(
    ("title", "desc", "title_pl"),
    [
        ("OPERATOR WÓZKA WYSOKIEGO SKŁADOWANIA (M/K)", REACH, "Operator wózka wysokiego składowania"),
        ("Praca wykończeniowe malarz Dobeln", MALARZ, "Pracownik wykończeniowy (malarz)"),
        ("Lokalvårdare kontorsstäd", LOKALVARD, "Sprzątacz biurowy"),
        ("Kombiner fagbrev i kokkefaget, matglede og arbeid med barn", KOKK, None),
        ("ARINA FRISØR SØRUMSAND SØKER 2 FRISØRER", FRISOR, None),
        ("BARTENDER", BARTENDER, "Barman"),
    ],
)
def test_required_experience_is_not_no_experience(title, desc, title_pl):
    level, _, _ = classify_full(title, desc, title_pl=title_pl)
    assert level != "none"


def test_keine_vorkenntnisse_is_no_experience():
    level, _, _ = classify_full("Crew", CREW, title_pl="Pracownik zespołu restauracji")
    assert level == "none"


@pytest.mark.parametrize(
    "line",
    [
        "Erfarenhet av lokalvård är meriterande men inget krav",
        "Har du erfarenhet av lokalvård, gärna med kontorsstädning, är det ett plus",
        "Je hebt, bij voorkeur, al enige ervaring met magazijnwerk",
        "Erfaring fra kjøkken er en fordel (men ikke et krav)",
        # fałszywe trafienia po pierwszej wersji poprawki (21.12): atut w nawiasie musi zostać atutem
        "Har tidigare erfarenhet av städning, gärna flyttstädning (meriterande men inget krav).",
        "Har erfarenhet av städning (meriterande men inget krav)",
        "Erfarenhet från arbete i kök eller restaurang (meriterande men inget krav).",
        "ha erfaring fra renhold (en fordel, men ikke et krav)",
    ],
)
def test_optional_experience_still_optional(line):
    desc = f"Vi söker dig som\n{line}\nKan arbeta självständigt"
    level, _, _ = classify_full("Lagerarbetare", desc, title_pl="Magazynier")
    assert level == "none"


@pytest.mark.parametrize(
    "line",
    [
        "Nie są wymagane wcześniejsze doświadczenie; liczy się motywacja",  # Crew 141955e2 (21.12)
        "Nie są wymagane doświadczenie ani kwalifikacje",
        "Doświadczenie nie jest wymagane",
    ],
)
def test_polish_not_required_is_not_requirement(line):
    from app.classify import required_experience

    assert not required_experience([line])


def test_polish_required_still_required():
    from app.classify import required_experience

    assert required_experience(["Wymagane doświadczenie na podobnym stanowisku"])


@pytest.mark.parametrize(
    "line",
    [
        "Vi söker rutinerad och engagerad bartender för spännande uppdrag under säsongen.",
        "Life søker nå etter en dreven og resultatorientert selger klar til å ta på seg vår viktigste rolle.",
        "Vi söker erfaren lokalvårdare till våra kunder.",
        "Vi søker kvalifisert og erfarende greenkeepers for 2027 season.",
    ],
)
def test_seeking_experienced_adjective_is_experience(line):
    desc = f"Om jobbet\n{line}\nArbetstid dag och kväll."
    level, _, _ = classify_full("Bartender", desc, title_pl="Barman")
    assert level != "none"


@pytest.mark.parametrize(
    "line",
    [
        "Vi söker dig både med och utan erfarenhet.",
        "Vi söker både dig som har tidigare erfarenhet av lokalvård och dig som är nyfiken på att lära dig.",
    ],
)
def test_seeking_with_or_without_experience_stays_none(line):
    desc = f"Om jobbet\n{line}\nArbetstid dag och kväll."
    level, _, _ = classify_full("Städare", desc, title_pl="Sprzątacz")
    assert level == "none"
