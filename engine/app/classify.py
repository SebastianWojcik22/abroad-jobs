"""Klasyfikacja ofert: poziom doświadczenia i kategoria (deterministycznie, bez LLM).

experience_level: none (proste, bez doświadczenia) / some (przyuczenie, uprawnienia, lekkie doświadczenie) / specialist
category: warehouse / production / harvest / fish / hospitality / cleaning / construction / transport / care / other
"""

from __future__ import annotations

import re
from typing import Any

RX = lambda p: re.compile(p, re.I)  # noqa: E731

NO_EXPERIENCE = RX(
    r"bez\s+do[śs]wiadczeni|nie\s+wymagamy\s+do[śs]wiadczeni|do[śs]wiadczenie\s+nie\s+jest\s+wymagane|brak\s+wymaganego\s+do[śs]wiadczenia"
    r"|przeszkolimy|przyuczymy|szkolenie\s+na\s+miejscu|no\s+experience|experience\s+not\s+required|training\s+provided"
    r"|ingen\s+erfaring|erfaring\s+er\s+ikke\s+nødvendig|opplæring\s+gis|ingen\s+erfarenhet|vi\s+lär\s+upp|keine\s+erfahrung"
    r"|bez\s+j[ęe]zyka|praca\s+od\s+zaraz\s+bez"
)
SPECIALIST_TITLE = RX(
    r"spawacz|welder|sveiser|svetsare|schwei[ßs]er|mechani[kc]|mekaniker|mechatroni|elektry[kc]|electrician|elektriker"
    r"|hydraulik|plumber|rørlegger|cnc|frezer|tokarz|ślusarz|slusarz|cie[śs]la|carpenter|tømrer|snickare|stolarz"
    r"|murarz|bricklayer|dekarz|blacharz|lakiernik|tynkarz|płytkarz|plytkarz|zbrojarz|betoniarz|monter\s+(rur|konstrukcj|instalacj|rusztowa)"
    r"|pipefitter|kierowca\s+(c\+e|ce|kat\.?\s*c)|c\+e|hgv|lastebil|lastbil|truck\s+driver|operator\s+(koparki|dźwigu|dzwigu|żurawia|zurawia|suwnicy)"
    r"|crane\s+operator|kucharz|\bchef\b|\bkokk\b|\bkock\b|souschef|brygadzist|foreman|kierownik|manager|koordynator|lider"
    r"|in[żz]ynier|engineer|piel[ęe]gniar|nurse|sykepleier|fryzjer|hairdresser|nauczyciel|teacher|technik|automatyk|programista"
)
SOME_TITLE = RX(
    r"w[óo]zk|forklift|truck(?!\s+driver)|reachtruck|\bept\b|operator\s+maszyn|operator\s+linii|kierowca\s+kat\.?\s*b|kurier|courier"
    r"|kelner|waiter|servit|barista|bartender|recepcj|receptionist|opiekun|caregiver|helsefag|kassa|cashier|sales"
)
SIMPLE_TITLE = RX(
    r"magazyn|warehouse|lager(?!arbetare\s+med)|order\s*picker|kompleta|pakowa|packing|pakk|produkcj|production\s+worker"
    r"|pracownik\s+produkcji|sortow|sorting|zbi[óo]r|zbiera|harvest|picker|plock|bärplock|szklarn|greenhouse|farm|gospodarstw"
    r"|rolni|pomocnik|pomoc\s+kuchenna|kitchen\s+(porter|helper|assistant)|diskare|oppvask|zmywak|sprz[ąa]ta|cleaner|renhold"
    r"|städ|lokalvård|housekeep|pokojow|pralni|laundry|przetw[óo]rstw|fiskberedare|filet|fish\s+processing|rzeźni|rzezni"
    r"|mi[ęe]s|drob|drób|kurcz|wieszacz|jaj|kwiat|ogrod(?!ze)|roślin|roslin|warzyw|owoc|szparag|truskaw|pracownik\s+fizyczny"
    r"|general\s+(worker|operative|labourer)|labourer|helper|hjelpearbeider|produktionsarbetare|lantarbetare|djurskötare|røkter"
)
EXP_REQUIRED = RX(
    r"(wymagane|min\.?|minimum)\s+\d+\s*(lat|rok|miesi)\w*\s+do[śs]wiadczeni|\d+\+?\s*years?\s+(of\s+)?experience"
    r"|do[śs]wiadczenie\s+(na\s+podobnym\s+stanowisku\s+)?(jest\s+)?wymagane|fagbrev|yrkesbevis|uprawnienia\s+(sep|udt)"
)

CATEGORIES: list[tuple[str, re.Pattern[str]]] = [
    ("fish", RX(r"\bryb|łoso|loso|\bfisk|fish|filet|\blaks|salmon|sjømat|seafood")),
    (
        "warehouse",
        RX(
            r"magazyn|warehouse|lager|order\s*picker|kompleta|zbieracz\s+zam|komisjon|zam[óo]wie|logisty|w[óo]zk|forklift|reachtruck|\bept\b|kurier|courier|sortown|towar|wykładani|wykladani|reg[ałl]"
        ),
    ),
    (
        "harvest",
        RX(
            r"zbi[óo]r(?!\w*\s+zam)|zbieranie\s+(owoc|warzyw|trusk|jab|bor)|harvest|plock|bärplock|szklarn|greenhouse|farm|gospodarstw|rolni|ogrod(?!ze)|roślin|roslin|warzyw|owoc|szparag|truskaw|kwiat|winn|lantarbet|djursköt|røkter|zwierz|bydł|krow|renifer|husky"
        ),
    ),
    ("cleaning", RX(r"sprz[ąa]ta|cleaner|renhold|städ|lokalvård|pralni|laundry|\bmyj|zmywa|housekeep|pokojow")),
    (
        "hospitality",
        RX(
            r"hotel|restaur|kuchni|kitchen|kelner|waiter|servit|barista|bartender|recepcj|kucharz|\bchef\b|kokk|kock|diskare|oppvask|zmywak|gastronom|housekeep|pokojow"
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
            r"produkcj|production|produktion|pakowa|packing|pakk|sortow|montaż|montaz|assembly|operator|mi[ęe]s|drób|drob|kurcz|wieszacz|jaj|spawacz|welder|cnc|frezer|lakiernik|ślusarz|slusarz"
        ),
    ),
]


def _styrk(payload: dict[str, Any] | None) -> list[str]:
    cats = (payload or {}).get("categoryList") or []
    return [
        str(c.get("code")) for c in cats if isinstance(c, dict) and c.get("categoryType") == "STYRK08" and c.get("code")
    ]


def classify(title: str, description: str | None, payload: dict[str, Any] | None = None) -> tuple[str, str]:
    text = f"{title}\n{(description or '')[:3000]}"
    cat = next((name for name, rx in CATEGORIES if rx.search(title)), None) or next(
        (name for name, rx in CATEGORIES if rx.search(text[:1500])), "other"
    )
    codes = _styrk(payload)
    if SPECIALIST_TITLE.search(title):
        level = "specialist"
    elif NO_EXPERIENCE.search(text):
        level = "none"
    elif codes and any(c.startswith("9") for c in codes):  # ISCO 9: prace proste
        level = "none"
    elif codes and any(c.startswith(("7", "81", "82")) for c in codes):
        level = "specialist"
    elif SIMPLE_TITLE.search(title):
        level = "some" if EXP_REQUIRED.search(text) else "none"
    elif SOME_TITLE.search(title) or (codes and any(c.startswith(("5", "6", "83")) for c in codes)):
        level = "some"
    else:
        level = "some" if not EXP_REQUIRED.search(text) else "specialist"
    return level, cat
