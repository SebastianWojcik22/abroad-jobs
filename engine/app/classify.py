"""Klasyfikacja ofert: poziom doświadczenia i kategoria (deterministycznie, bez LLM).

experience_level: none (proste, bez doświadczenia) / some (przyuczenie, uprawnienia, lekkie doświadczenie) / specialist
category: warehouse / production / harvest / fish / hospitality / cleaning / construction / transport / care / other
"""

from __future__ import annotations

import re
from typing import Any

from app.requirements import duties_text, extract

RX = lambda p: re.compile(p, re.I)  # noqa: E731

SPECIALIST_TITLE = RX(
    r"spawacz|welder|sveiser|svetsare|schwei[ßs]er|mechani[kc]|mekaniker|mechatroni|elektry[kc]|electrician|elektriker"
    r"|hydraulik|plumber|rørlegger|cnc|frezer|tokarz|ślusarz|slusarz|cie[śs]la|carpenter|tømrer|snickare|stolarz"
    r"|murarz|bricklayer|dekarz|blacharz|lakiernik|tynkarz|płytkarz|plytkarz|zbrojarz|betoniarz|monter\s+(rur|konstrukcj|instalacj|rusztowa)"
    r"|pipefitter|kierowca\s+(c\+e|ce|kat\.?\s*c)|c\+e|hgv|lastebil|lastbil|truck\s+driver|operator\s+(koparki|dźwigu|dzwigu|żurawia|zurawia|suwnicy)"
    r"|crane\s+operator|kucharz|\bchef\b|\bkokk\b|\bkock\b|souschef|brygadzist|foreman|kierownik|manager|koordynator|lider"
    r"|in[żz]ynier|engineer|piel[ęe]gniar|nurse|sykepleier|fryzjer|hairdresser|nauczyciel|teacher|technik|automatyk|programista"
)
SIMPLE_TITLE = RX(
    r"magazyn|warehouse|lager(?!arbetare\s+med)|order\s*picker|kompleta|pakowa|packing|pakk|produkcj|production\s+worker"
    r"|pracownik\s+produkcji|sortow|sorting|zbi[óo]r|zbiera|harvest|picker|plock|bärplock|szklarn|greenhouse|farm|gospodarstw"
    r"|rolni|pomocnik|pomoc\s+kuchenna|kitchen\s+(porter|helper|assistant)|diskare|oppvask|zmywak|sprz[ąa]ta|cleaner|renhold"
    r"|städ|lokalvård|housekeep|pokojow|pralni|laundry|przetw[óo]rstw|fiskberedare|filet|fish\s+processing|rzeźni|rzezni"
    r"|mi[ęe]s|drob|drób|kurcz|wieszacz|jaj|kwiat|ogrod(?!ze)|roślin|roslin|warzyw|owoc|szparag|truskaw|pracownik\s+fizyczny"
    r"|general\s+(worker|operative|labourer)|labourer|helper|hjelpearbeider|produktionsarbetare|lantarbetare|djurskötare|røkter"
    r"|wyk[łl]adani|uzupe[łl]nian\w*\s+towar"
    # DE / FR / NL / EN (pracodawcy z CH, DE, AT, NL, BE)
    r"|küchenhilfe|kuechenhilfe|küchenmitarbeit|spüler|spülkraft|abwasch|plongeu|\bsteward(?!ess)|zimmermädchen|zimmerfrau"
    r"|room\s+attendant|femme\s+de\s+chambre|valet\s+de\s+chambre|etagen|housekeeping|reinigung|nettoyage|nettoyeu"
    r"|schoonmaak|lagermitarbeit|lagerhelfer|lagerist|kommissionier|préparat\w*\s+de\s+commande|magasinier|orderpicker"
    r"|productiemedewerker|produktionsmitarbeit|produktionshelfer|\w*helfer\b|aushilfe|hilfskraft|hilfsarbeit"
    r"|aide[\s-]+(de\s+)?cuisine|servicemitarbeit|mitarbeiter\w*\s+(im\s+)?(service|küche|reinigung|lager|logistik|produktion)"
    r"|food\s+runner|dishwasher|kitchen\s+porter|frühstück|breakfast|verpackung|emballage|logistiekmedewerker"
    r"|magazijnmedewerker|inpakker|heftruck"
)

CATEGORIES: list[tuple[str, re.Pattern[str]]] = [
    ("fish", RX(r"\bryb|łoso|loso|\bfisk|fish|filet|\blaks|salmon|sjømat|seafood")),
    (
        "warehouse",
        RX(
            r"magazyn|warehouse|lager|order\s*picker|kompleta|zbieracz\s+zam|komisjon|zam[óo]wie|logisty|w[óo]zk|forklift|reachtruck|\bept\b|kurier|courier|sortown|\btowar(?!owych)|wykładani|wykladani|reg[ałl]|kommission|magasin|préparat|logistique|logistik|entrepôt|magazijn|orderpick|lagerist|lagerhelfer|heftruck"
        ),
    ),
    (
        "harvest",
        RX(
            r"zbi[óo]r(?!\w*\s+zam)|zbieranie\s+(owoc|warzyw|trusk|jab|bor)|harvest|plock|bärplock|szklarn|greenhouse|\bfarm(?!ac)|gospodarstw|rolni|ogrod(?!ze)|roślin|roslin|warzyw|owoc|szparag|truskaw|kwiat|winnic|winogr|lantarbet|djursköt|røkter|zwierz|bydł|\bkrow|renifer|husky"
        ),
    ),
    (
        "cleaning",
        RX(
            r"sprz[ąa]ta|cleaner|renhold|städ|lokalvård|pralni|laundry|\bmyj|zmywa|housekeep|pokojow|reinigung|nettoyage|nettoyeu|schoonmaak|zimmermädchen|zimmerfrau|room\s+attendant|femme\s+de\s+chambre|etagen|wäscherei|blanchisserie"
        ),
    ),
    (
        "hospitality",
        RX(
            r"hotel|restaur|kuchni|kitchen|kelner|waiter|servit|barista|bartender|recepcj|kucharz|\bchef\b|kokk|kock|diskare|oppvask|zmywak|gastronom|housekeep|pokojow|küche|kuche|cuisine|keuken|plonge|spül|steward|frühstück|breakfast|runner|commis|bediening|serveu|servicemitarbeit|servicekraft|service\s*mitarbeit|mitarbeiter\w*\s+(im\s+)?service|restauration|gastgewerbe|catering|\bbar\b|\bhost\b"
        ),
    ),
    (
        "construction",
        RX(
            r"budow|construction|bygg|murarz|cie[śs]la|carpenter|tømrer|snickare|dekarz|tynkarz|płytkarz|plytkarz|zbrojarz|betoniarz|rusztowa|malarz|painter|wykończ|wykoncz|fotowolt|photovolt|solar|kamienioło|kamieniolo|ogrodze|hydraulik|elektroinstal|instalac\w*\s+(sanit|grzew|elektr)|\bshk\b"
        ),
    ),
    ("transport", RX(r"kierowca|driver|sjåfør|chaufför|transport|c\+e|hgv|lastebil|lastbil")),
    ("care", RX(r"opiek|care|helsefag|piel[ęe]gn|nurse|sykepleier|undersköterska|assistent\s+i\s+hjem")),
    (
        "production",
        RX(
            r"produkcj|production|produktion|pakowa|packing|pakk|sortow|montaż|montaz|assembly|operator|mi[ęe]s|drób|drob|kurcz|wieszacz|jaj|spawacz|welder|cnc|frezer|lakiernik|ślusarz|slusarz|productie|fabrication|verpackung|emballage|inpak|bäckerei|backstube|boulangerie"
        ),
    ),
]


def _styrk(payload: dict[str, Any] | None) -> list[str]:
    cats = (payload or {}).get("categoryList") or []
    return [
        str(c.get("code")) for c in cats if isinstance(c, dict) and c.get("categoryType") == "STYRK08" and c.get("code")
    ]


# Zawody rozpoznawane po tytule PRZED ogólnymi kategoriami (np. "Monter wind towarowych" to nie magazyn).
TRADE_CATEGORIES: list[tuple[str, re.Pattern[str]]] = [
    ("care", RX(r"fizjoterapeut|physiotherap|opiekun|piel[ęe]gniar|caregiver|helsefag|sykepleier|undersköterska")),
    ("transport", RX(r"kierowca|driver|sjåfør|chaufför|bussjåfør|busschauffeur|berufskraftfahrer|\blkw-fahrer")),
    (
        "production",
        RX(
            r"spawacz|welder|sveiser|svetsare|schwei[ßs]er|mechani[kc]|mekaniker|mechatroni|lakiernik|blacharz|tokarz|frezer"
            r"|ślusarz|slusarz|\bcnc\b|operator maszyn|operator linii|lutowacz|piaskarz|szlifierz|elektryk (przemysłow|okrętow|stoczniow|utrzymania|samochod)"
            r"|elektromechanik|automatyk|monter (kadłub|kadlub|maszyn|transformator|szaf)|odlewnik|formierz|rzeźni|rzezni|masarz"
            r"|pracownik\w* produkcji|operator\w* produkcji|produktionsmedarbet|produktionsarbet|production worker|drukarz"
        ),
    ),
    (
        "construction",
        RX(
            r"elektryk|electrician|elektriker|elektroinstal|hydraulik|plumber|rørlegger|monter (konstrukcji|rur|instalacji|wind|dźwig|dzwig|zraszacz|ogrodze|okien|drzwi)"
            r"|murarz|cie[śs]la|zbrojarz|tynkarz|płytkarz|plytkarz|dekarz|malarz|operator (koparki|koparek|koparko|ładowarki|dźwigu|żurawia)"
            r"|robót drogowych|budownictw|tiefbau|tømrer|snickare|maler\b|betoniarz|rusztowa"
            r"|parkie[ct]|posadzk|wykończeni|wykonczeni|suchej zabudow|sucha zabudow"
        ),
    ),
]


RETAIL_TITLE = re.compile(
    r"verkauf|verkäufer|vendeu|vente\b|kasse|kassier|cashier|caissi|detailhandel|retail|shop\s+assistant"
    r"|winkelmedewerker|verkoopmedewerker|butikk|butiks|säljare|selger",
    re.I,
)


def classify_full(
    title: str, description: str | None, payload: dict[str, Any] | None = None
) -> tuple[str, str, list[str]]:
    """(poziom, kategoria, twarde wymagania jako krótkie etykiety)."""
    req = extract(title, description)
    duties = duties_text(description)
    cat = (
        next((name for name, rx in TRADE_CATEGORIES if rx.search(title)), None)
        or next((name for name, rx in CATEGORIES if rx.search(title)), None)
        # sprzedawca w sklepie: „sprzątanie sklepu” w obowiązkach nie robi z niego sprzątacza
        or ("other" if RETAIL_TITLE.search(title) else None)
        or next((name for name, rx in CATEGORIES if rx.search(duties)), "other")
    )
    codes = _styrk(payload)
    if SPECIALIST_TITLE.search(title) or req.hard:
        level = "specialist"
    elif req.no_experience and not req.experience:
        level = "none"
    elif codes and any(c.startswith("9") for c in codes):  # ISCO 9: prace proste
        level = "some" if req.experience else "none"
    elif codes and any(c.startswith(("7", "81", "82")) for c in codes):
        level = "specialist"
    elif SIMPLE_TITLE.search(title):
        level = "some" if req.experience else "none"
    else:
        level = "some"
    return level, cat, req.labels


def classify(title: str, description: str | None, payload: dict[str, Any] | None = None) -> tuple[str, str]:
    level, cat, _ = classify_full(title, description, payload)
    return level, cat
