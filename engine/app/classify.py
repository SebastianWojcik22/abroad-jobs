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


# ---------------------------------------------------------------------------------------------------------------
# Sekcja „Specjaliści” (IT, inżynieria, biuro, sprzedaż, zdrowie, kierownictwo) – osobna zakładka na stronie.
# Kolejność ma znaczenie: najpierw dziedzina (IT manager -> it), na końcu ogólne kierownictwo.
# ---------------------------------------------------------------------------------------------------------------
_IT = (
    r"developer|entwickler|développeu|ontwikkelaar|utvikler|utvecklare|programmer|programista|programmierer|software"
    r"|devops|\bsre\b|site\s+reliability|cloud|kubernetes|sysadmin|system\s*administrat|systemadministrat|netzwerk"
    r"|network\s+(engineer|admin)|informatik|informaticien|\bict\b|it[\s-]+(support|specialist|spezialist|admin|consultant"
    r"|manager|engineer|architect|security|technician|techniker)|helpdesk|help\s+desk|service\s*desk|1st\s+level|2nd\s+level"
    r"|frontend|front-end|backend|back-end|full[\s-]?stack|\bios\b|android|mobile\s+dev|web\s*dev|data\s+(scien|engineer"
    r"|analyst|architect)|datenanaly|machine\s+learning|\bml\b|\bai\b|künstliche\s+intelligenz|cyber|security\s+(analyst"
    r"|engineer)|informationssicherheit|penetration|\bqa\b|tester\b|test\s+(engineer|automation|analyst)|testautomat"
    r"|scrum\s+master|product\s+owner|ux\b|ui\s+designer|ux/ui|ui/ux|sap\s+|erp\s+|salesforce|database|datenbank"
    r"|programmeur|informatique|administrateur\s+(système|réseau)|systemutvikl|systemutveckl|nettverk|nätverk"
    r"|it[\s-]?(tekniker|konsulent|rådgiver|rådgivare|drift|ansvarig|chef|sjef)|drifttekniker"
    r"|(?-i:\bIT\b)"
)
_IT_SUB: list[tuple[str, str]] = [
    ("security", r"cyber|security|sicherheit|penetration|soc\b"),
    ("data", r"data|daten|machine\s+learning|\bml\b|\bai\b|künstliche|analytics|\bbi\b|business\s+intelligence"),
    (
        "devops",
        r"devops|\bsre\b|reliability|cloud|kubernetes|sysadmin|system\s*admin|systemadmin|netzwerk|network|infra"
        r"|administrateur\s+(système|réseau)|nettverk|nätverk|drift",
    ),
    ("qa", r"\bqa\b|tester\b|test\s+(engineer|automation|analyst)|testautomat|quality\s+assurance"),
    (
        "support",
        r"support|helpdesk|help\s+desk|service\s*desk|1st\s+level|2nd\s+level|technician|techniker|tekniker|technicien",
    ),
    ("product", r"product\s+(owner|manager)|scrum|ux|ui\s+designer|designer|projekt|project|projet|prosjekt"),
    ("dev", r"."),
]
PRO_CATEGORIES: list[tuple[str, re.Pattern[str]]] = [
    ("it", RX(_IT)),
    (
        "health",
        RX(
            r"\barzt|ärztin|doctor|physician|médecin|\blege\b|läkare|nurse|pflegefach|krankenpfleg|infirmi|sykepleier"
            r"|sjuksköterska|verpleegkundig|therap|apothe|pharmac|physio|zahnarzt|dentist|hebamme|midwife|psycholog"
        ),
    ),
    (
        "engineering",
        RX(
            r"ingenieur|ingénieur|engineer|ingeniør|ingenjör|konstrukteur|bauingenieur|statiker|architekt|architect"
            r"|projektingenieur|verfahrenstechn|elektroingenieur|maschinenbau|inżynier|inzynier|kosztorysant|planista"
        ),
    ),
    (
        "sales",
        RX(
            r"\bsales\b|vertrieb|verkaufsberater|aussendienst|außendienst|key\s+account|account\s+(manager|executive)"
            r"|business\s+develop|marketing|commercial|kundenberater|conseiller\s+de\s+vente|accountmanager|selger\s+b2b"
        ),
    ),
    (
        "office",
        RX(
            r"buchhalt|accountant|accounting|comptab|finance|finanz|controller|controlling|treasury|payroll|lohnbuchh"
            r"|\bhr\b|human\s+resources|recruit|talent|personalreferent|personalsachbearbeit|admin|assistenz"
            r"|(office|executive|administrative|management|personal|team|sales|marketing|hr|project)\s+assistant"
            r"|assistant\s+to\b|assistent\w*\s+(der|des)\s+(geschäfts|direktion|leitung)|direktionsassist"
            r"|sekretär|secretary|office|kaufm|sachbearbeit|customer\s+service|kundendienst|klantenservice|kundenservice"
            r"|legal|jurist|lawyer|anwalt|einkäufer|einkauf|buyer|purchas|disponent|planner|planer\b|logistics\s+coord"
            r"|administrat|backoffice|back\s+office|receptionist\s+office|inkoper|adviseur|calculat|werkvoorbereid"
            r"|økonomi|ekonomi|regnskap|redovisning|kontormedarbeid|kontorsmedarbet|kontorist|kontorsassist|saksbehandler"
            r"|handläggare|rådgiver|rådgivare|konsulent\b|kundtjänstmedarbet|kundeservicemedarbeid|kundesenter|comptable"
            r"|secrétaire|assistant\s+administratif|\banalyst\b|analityk|\bspecialist\b|specjalista|\bspezialist|księgow"
            r"|operations\s+(manager|coordinator|lead)"
        ),
    ),
    (
        "management",
        RX(
            r"manager|managerin|director|directeur|direktor|head\s+of|\bhead\b|leiter|leitung|responsable|teamlead"
            r"|team\s+lead|supervisor|superviseur|coordinator|koordinator|kierownik|hoofd\b|teamleider|leidinggevend"
            r"|\bceo\b|\bcfo\b|\bcoo\b|\bcto\b|geschäftsführ|filialleit|store\s+manager|shop\s+manager|daglig\s+leder"
            r"|avdelingsleder|chef\s+de\s+service|chef\s+d'équipe|gérant|prosjektleder|projektledare|projektleiter"
            r"|\w+(?<!vei)leder\b|\w*sjef\b|butikschef|enhetschef|avdelningschef|verksamhetschef|platschef|gruppchef"
        ),
    ),
]
# Tego nie pokazujemy wcale: praktyki, nauka zawodu, studenci, freelance (to nie praca za granicą dla dorosłych).
DROP_TITLE = RX(
    r"intern\b|internship|praktik|stagiaire|\bstage\b|apprenti|lehrling|lernende|lehrstelle|\blehre\b|ausbildung|azubi"
    r"|trainee|werkstudent|student|duales|apprentice|leerling|\bbbl\b|stagiair|freelance|freiberuf|\bmbo[\s-]?stage"
)


def classify_segment(title: str) -> tuple[str, str | None, str | None]:
    """(sekcja, kategoria specjalisty, specjalizacja IT). Sekcja 'basic' = proste i fachowe prace, 'pro' = specjaliści."""
    t = title or ""
    for name, rx in PRO_CATEGORIES:
        if rx.search(t):
            sub = next(s for s, p in _IT_SUB if re.search(p, t, re.I)) if name == "it" else None
            return "pro", name, sub
    return "basic", None, None


# Grupa zawodu z oficjalnej statystyki płac (app.occupation; CH-ISCO-19, STYRK-08, SSYK 2012 – pierwsza cyfra = wielka
# grupa ISCO): 1 kierownicy, 2 specjaliści, 3 technicy -> sekcja „Specjaliści”, nawet gdy tytuł w obcym języku
# nie pasuje do słów z PRO_CATEGORIES (np. „Gebärdensprachlehrer/in”).
_OCC_PRO = {
    "1": "management",
    "21": "engineering",
    "31": "engineering",
    "22": "health",
    "32": "health",
    "25": "it",
    "35": "it",
    "23": "education",
    "26": "education",
    "34": "education",
    "24": "office",
    "33": "office",
}


def occupation_pro(occupation: str | None) -> str | None:
    """Kategoria specjalisty z grupy zawodu (kierownik, specjalista, technik); None dla grup 4–9."""
    occ = (occupation or "").strip()
    if not occ or occ[0] not in "123":
        return None
    return _OCC_PRO.get(occ[:2]) or _OCC_PRO.get(occ[0]) or "office"


def place(
    title: str,
    level: str | None,
    category: str | None,
    occupation: str | None = None,
    title_pl: str | None = None,
) -> tuple[str, str | None, str | None, str | None]:
    """Ostateczna sekcja oferty: (sekcja, poziom, kategoria, podkategoria).

    - specjaliści po tytule (IT, biuro, kierownictwo…; oryginał, potem polski tytuł) -> 'pro' z własną kategorią,
    - grupa zawodu 1–3 (kierownik, specjalista, technik) z app.occupation -> 'pro',
    - fachowcy (poziom 'specialist': spawacz, elektryk, kierowca C+E…) -> 'pro', kategoria 'trades',
      a podkategoria = branża (budowa, produkcja, transport…),
    - reszta (bez doświadczenia, z przyuczeniem) -> 'basic'.
    """
    _, pro_cat, sub = classify_segment(title)
    if not pro_cat and title_pl:
        _, pro_cat, sub = classify_segment(title_pl)  # polski tytuł łapie obce nazwy stanowisk („Leiter” -> kierownik)
    if pro_cat:
        return "pro", "specialist", pro_cat, sub
    if level != "specialist" and title_pl and SPECIALIST_TITLE.search(title_pl):
        level = "specialist"  # fachowiec po polskim tytule („Technik…”, „Monter urządzeń chłodniczych”)
    occ_cat = occupation_pro(occupation)
    if occ_cat:
        return "pro", "specialist", occ_cat, "dev" if occ_cat == "it" else None
    if level == "specialist":
        return "pro", "specialist", "trades", category or "other"
    return "basic", level, category, None
