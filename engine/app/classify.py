"""Klasyfikacja ofert: poziom doświadczenia i kategoria (deterministycznie, bez LLM).

experience_level: none (bez doświadczenia) / some (z doświadczeniem – wymagane w ogłoszeniu) / specialist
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
    # audyt 14.12.2026 (polskie tytuły ofert z NO/SE/CH): fachowcy, którzy lądowali w „prostych pracach”
    r"|malarz|brukarz|lutowacz|drukarz|kamieniarz|formierz|odlewnik|szlifierz|wulkanizator|piekarz|cukiernik|rzeźnik"
    r"|masarz|barber|instalator|kranista|matros|tapicer|tapeciar|glazurnik|regipsiarz|blacharz|piaskarz|budowniczy\s+łodzi"
    r"|kierowca\s+(autobusu|taksówki|ciężarówki|ciągnika|kat\.?\s*(c|d))|\bc1\b|\bce\b"
    r"|monter\s+(instalacji|wind|okien|ścian|wentylac|klimatyz|maszyn|silnik|kadłub|szaf|urządzeń\s+chłodn|płytek)"
    r"|operator\s+(koparek|cnc|lasera|robota\s+spawal|pras\w*\s+krawędz|wiertnicy)|stolarz|elektromonter"
    # audyt 20.12.2026: doktoranci, naukowcy i policjanci miały „Bez doświadczenia” (wymagają dyplomu / akademii policyjnej)
    r"|\bph\.?\s?d\b|doktorant|doktorand|doctoral|postdoc|post-doc|\bresearcher|badacz|naukowiec|forsker|śledczy|sledczy|detective"
    r"|direkt[øö]r|\bdirector\b|dyrektor|\brektor\b|professor|professur|profesor|prawnik|\bjurist\b|juridisk\s+\w+r\b|\blawyer|attorney|adwokat"
    r"|policjant|funkcjonariusz\w*\s+(patrolu\s+)?policj|polizist|polizeibeamt|politibetjent|politimester|politi(medarbeider|stasjon|patrulje|distrikt)"
    # audyt CH 20.12.2026 (2): fachowcy z niemieckich/francuskich tytułów (nieprzetłumaczone oferty czekają na stronie)
    r"|schreiner|gipser|maurer|gärtner|gaertner|zimmermann|zimmerin|installateur|monteur|techniker|technicien|technician"
    r"|konditor|bäcker|baecker|\bkoch\b|köchin|lackierer|schlosser|metzger|fleischfach|dachdecker|spengler|plattenleger"
    r"|busfahrer|buschauffeur|chauffeur\s+de\s+bus|lastwagenfahrer|lkw-?fahrer|chauffeur\s+poids|maler(in)?\b"
)
# prace proste po polskim tytule: twarde wymagania (np. prawo jazdy kat. B) nie robią z nich fachowca
SIMPLE_PL = RX(
    r"^(sprzątacz|sprzątając|sprzątaczk|osoba\s+sprzątając|personel\s+sprzątając|pracownik\s+sprzątan|pracownik\s+sprzątając"
    r"|sprzątanie|pokojow|magazynier|pracownik\s+magazyn|zbieracz|kompletowa|kompletator|komisjoner|pracownik\s+produkcji"
    r"|pakowacz|pomoc\s+kuchenna|pomocnik\s+kuchenn|zmywacz|pomywacz|pracownik\s+zmywal|kasjer|pracownik\s+kasy"
    r"|pracownik\s+sklepu|sprzedawca\s+w\s+sklepie|pracownik\s+pomocniczy|pracownik\s+sezonowy|pracownik\s+szklarni"
    r"|zbiór|pracownik\s+rolny|pracownik\s+leśny)"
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
    # audyt 20.12 (2): proste prace w sklepie, gastronomii, turystyce i sezonie, których brakowało na liście
    r"|verkäufer|verkaeufer|butiksbiträd|butikkmedarbeid|selger\b|kassamedarb|kassier|kassamitarb|servitør|servitris|kelner"
    r"|waiter|waitress|barista|bezorger|\bcrew\b|pizza\s*baker|köksbiträd|kjøkkenhjelp|heisvert|skiliftvert|lift\s+operator"
    r"|vaktmester|bakerassistent|sommarjobb|sommerjobb|sommervikar|ferievikar|sommarvikarie|vikar\b|ringevikar"
    r"|service\s+crew|zusteller|paketzusteller|kurier|courier|delivery\s+driver|erntehelfer|saisonarbeit|saisonnier"
    r"|dyrepasser|stallmedarbeid|stalljente|folder\b|assistent\s+(i|på)\s+(butikk|barnehage)|barnehageassistent"
    r"|recepcjonist|receptionist|rezeptionist"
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
            r"zbi[óo]r(?!ow)(?!\w*\s+zam)|zbieranie\s+(owoc|warzyw|trusk|jab|bor)|harvest|plock|bärplock|szklarn|greenhouse|\bfarm(?!ac)|gospodarstw|rolni|ogrod(?!ze)|roślin|roslin|warzyw|owoc|szparag|truskaw|kwiat|winnic|winogr|lantarbet|djursköt|røkter|zwierz|bydł|\bkrow|renifer|husky"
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
    ("transport", RX(r"kierowca|driver|sjåfør|chaufför|transport(?!ow)|c\+e|hgv|lastebil|lastbil")),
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


def styrk_code(payload: dict[str, Any] | None) -> str | None:
    """Pierwszy kod zawodu STYRK-08/ISCO z ogłoszenia (NAV, JobTech) – oficjalny sygnał, czym jest praca."""
    codes = _styrk(payload)
    return codes[0] if codes else None


# Zawody rozpoznawane po tytule PRZED ogólnymi kategoriami (np. "Monter wind towarowych" to nie magazyn).
TRADE_CATEGORIES: list[tuple[str, re.Pattern[str]]] = [
    # audyt 14.12 (runda 3): służby mundurowe, leśnictwo, utrzymanie taboru, wentylacja – nie „transport”
    ("other", RX(r"funkcjonariusz|strażnik\w*\s+więzien|służb\w*\s+więzien|kriminalvård|policj")),
    ("harvest", RX(r"\bleśn|wycink|młodnik|podrost|podszyt|sadzeni\w*\s+(drzew|las|sadzon)|ścinacz")),
    ("production", RX(r"taboru|pakowani\w*\s+przemysłow|karmy\s+dla\s+zwierząt")),
    ("construction", RX(r"wentylac|monter\w*\s+urządzeń\s+wentyl")),
    ("transport", RX(r"płyt\w*\s+lotnisk|bagaż|obsług\w*\s+pasażer")),
    # audyt 14.12: opiekun zwierząt to rolnictwo, nie opieka nad ludźmi; wózek widłowy to magazyn, nie transport
    ("harvest", RX(r"opiekun\w*\s+(zwierz|koni|bydł|krów)|zwierząt\s+gospodarsk|chlewn|dojeni|trzod|fermie\s+drob")),
    (
        "warehouse",
        RX(
            r"w[óo]zk\w*\s+(widłow|wysokiego|magazyn|podno|do\s+transportu)|forklift|truckför|gaffeltruck|reachtruck|heftruck"
        ),
    ),
    ("care", RX(r"demencj|mieszka\w*\s+wspomagan|os[óo]b\s+(starszych|niepełnospraw)")),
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
    # sprzątanie domów to sprzątanie (nie „gospodarstwo” rolne); zmywak to gastronomia (audyt 14.12)
    ("cleaning", RX(r"^sprząt|sprzątacz|gospodarstw\w*\s+domow|housekeep")),
    ("hospitality", RX(r"zmywa|pomywacz|pomoc\w*\s+kuchen|restauracj|gastronom")),
]


RETAIL_TITLE = re.compile(
    r"verkauf|verkäufer|vendeu|vente\b|kasse|kassier|cashier|caissi|detailhandel|retail|shop\s+assistant"
    r"|winkelmedewerker|verkoopmedewerker|butikk|butiks|säljare|selger",
    re.I,
)


RETAIL_PL = re.compile(r"^(sprzedawc|kasjer|pracownik\s+(sklepu|kasy|sprzedaży)|sprzedaż\b)|\bna\s+kasie\b", re.I)


# --- doświadczenie i kwalifikacje z polskich wymagań (opis po dwóch kontrolach AI) – audyt 14.12.2026:
# poziom liczony z obcego opisu dawał „Bez doświadczenia” ofertom z „kilkuletnim doświadczeniem” albo uprawnieniami.
_OPTIONAL = RX(
    r"atut|mile\s+widzian|pożądan|nie\s+((jest|są|było)\s+)?wymag|nie\s+wymóg|preferowan|dodatkow|zaletą|\bplus\b"
    r"|zostaniesz\s+przeszkolon|przeszkolimy|zapewniamy\s+szkoleni|jeśli\s+(ich\s+)?nie\s+masz|nie\s+(jest|są)\s+konieczn"
    r"|niewymagan|niepotrzebn|nie\s+mus(isz|zą|i|imy|icie)\b|bez\s+znajomo[śs]ci|nie\s+potrzeb|bez\s+do[śs]wiadcz|możliwe\s+przeszkoleni|szkolenie\s+zapewnion"
    r"|plusem|nie\s+wymog|nie\s+wyklucza|najlepiej\s+z\s+do[śs]wiadcz|zapewnia\s+szkoleni"
    r"|nie\s+trzeba|nauczymy|nie\s+jest\s+potrzebn|^najlepiej|lub\s+chęć|albo\s+chęć|przydatn|prosi\s+o\s+(wyraźne\s+)?opisani"
)
# „Udokumentowana praktyka w prowadzeniu wózków” to też wymagane doświadczenie (skan 19.12.2026)
_REQ_EXP = RX(r"do[śs]wiadczeni|udokumentowan\w*\s+(\w+\s+){0,3}praktyk|praktyk\w*\s+zawodow")
_MUST = RX(r"wymagan[eya]|wymóg|\bminimum\b|\bmin\.|co\s+najmniej|przynajmniej|konieczn|niezbędn|obowiązkow")
_REQ_QUAL = RX(
    r"uprawnie|certyfikat|licencj|świadectw\w*\s+czeladnicz|dyplom|wykształceni\w*\s+(zawodow|techniczn|kierunkow|wyższ|mbo)"
    r"|prawo\s+jazdy\s+kat\w*\.?\s*(c|d|ce|c\+e|c1|d1)\b|karta\s+wózkow|\bvca\b|\badr\b"
)


def required_skill(requirements: list[str] | None) -> bool:
    """Czy wymagania (po polsku) żądają doświadczenia albo kwalifikacji – nie jako atut, tylko jako warunek."""
    return any((_REQ_EXP.search(r) or _REQ_QUAL.search(r)) and not _OPTIONAL.search(r) for r in (requirements or []))


# Dyplom/świadectwo zawodowe albo studia jako warunek (audyt 24.12.2026: „Odpowiednie wykształcenie zawodowe, np.
# świadectwo instalatora rur”, „Dyplom zawodowy w zawodzie elektromechanicznym” były „Bez doświadczenia”). Bez wózka,
# prawa jazdy i „MBO” (poziom myślenia) – to nie zawód; „albo doświadczenie może go zastąpić” – to nie twardy wymóg.
_TRADE_PAPERS_PL = RX(
    r"wykształceni\w*\s+(zawodow|techniczn|kierunkow|wyższ)|dyplom\w*\s+zawodow|świadectw\w*\s+(czeladnicz|zawodow)"
    r"|certyfikat\w*\s+zawodow|\bbachelor|licencjat"
)
_CAN_REPLACE = RX(r"zastąp|\b(lub|albo)\s+(\w+\s+){0,3}do[śs]wiadczeni")
# etykiety z oryginału (requirements.extract), które potwierdzają, że ogłoszenie też żąda papierów
TRADE_LABELS = frozenset({"papiery zawodowe", "zawód z dyplomem", "studia", "uprawnienia"})


def required_trade_papers(requirements: list[str] | None, labels: list[str] | None) -> bool:
    """Czy sprawdzone polskie wymagania ORAZ etykiety z oryginału zgodnie żądają papierów zawodowych lub studiów."""
    if not TRADE_LABELS.intersection(labels or []):
        return False
    return any(
        _TRADE_PAPERS_PL.search(r) and not _OPTIONAL.search(r) and not _CAN_REPLACE.search(r)
        for r in (requirements or [])
    )


_LABEL_LANG = re.compile(
    r"^(niemiecki|angielski|niderlandzki|norweski|szwedzki|francuski|duński|islandzki) ([ABC][12]|komunikatywny)$"
)


def label_languages(labels: list[str] | None) -> list[dict[str, Any]]:
    """Języki z etykiet wymagań liczonych z oryginału („niemiecki B1”) – żeby filtr „Bez języka” widział też wymóg,
    który polski opis AI pominął (audyt 24.12.2026)."""
    return [{"lang": m.group(1), "level": m.group(2)} for x in labels or [] if (m := _LABEL_LANG.match(x))]


def required_qualification(requirements: list[str] | None) -> bool:
    """Czy wymagania (po polsku) żądają uprawnień, dyplomu albo certyfikatu jako warunku."""
    return any(_REQ_QUAL.search(r) and not _OPTIONAL.search(r) for r in (requirements or []))


def required_experience(requirements: list[str] | None) -> bool:
    """Czy wymagania (po polsku) żądają doświadczenia jako warunku (nie „mile widziane”)."""
    for r in requirements or []:
        if _REQ_EXP.search(r) and not _OPTIONAL.search(r):
            return True
        # „Wymagane doświadczenie w sprzątaniu; prawo jazdy mile widziane” – wymóg w swojej części zdania
        if any(_REQ_EXP.search(p) and _MUST.search(p) and not _OPTIONAL.search(p) for p in r.split(";")):
            return True
    return False


_WORDS = {"dwóch": 2, "dwu": 2, "trzech": 3, "trzy": 3, "czterech": 4, "pięciu": 5, "pięć": 5, "sześciu": 6}
_YEARS = re.compile(
    r"(\d+(?:[.,]\d)?|dwóch|dwu|trzech|trzy|czterech|pięciu|pięć|sześciu)(?:\s*[–-]\s*\d+)?\s*(?:\+\s*)?"
    r"(?:lat|lata|roku|rok)\b",
    re.I,
)


def required_years(requirements: list[str] | None) -> float:
    """Lata doświadczenia wymagane jako warunek (dolna granica zakresu; 0 = brak albo tylko atut)."""
    best = 0.0
    for r in requirements or []:
        if not _REQ_EXP.search(r) or _OPTIONAL.search(r):
            continue
        for m in _YEARS.finditer(r):
            raw = m.group(1).lower()
            n = _WORDS.get(raw) or float(raw.replace(",", "."))
            if n <= 40:
                best = max(best, n)
    return best


_DEGREE_PL = RX(
    r"wykształceni\w*\s+wyższ|studia\s+(wyższe|magister|licencjack|inżynierski)|wyższe\s+(wykształcenie|studia)"
    r"|\bmagister|\blicencjat|tytuł\s+(magistra|inżyniera)|dyplom\w*\s+(ukończenia\s+studiów|uczelni|uniwersytet)|\bmba\b"
)


def required_degree(requirements: list[str] | None) -> bool:
    """Czy sprawdzone polskie wymagania żądają studiów wyższych jako warunku (audyt 20.12 (2))."""
    return any(_DEGREE_PL.search(r) and not _OPTIONAL.search(r) for r in (requirements or []))


# Praca z klientem w kraju z własnym językiem: ogłoszenia urzędów rzadko piszą o języku, bo to oczywiste.
LOCAL_LANG = {
    "NO": "norweski",
    "SE": "szwedzki",
    "DK": "duński",
    "DE": "niemiecki",
    "AT": "niemiecki",
    "NL": "niderlandzki",
    "IS": "islandzki",
}
CLIENT_FACING = re.compile(
    r"kelner|kelnerk|waiter|waitress|servit|servere|servitør|servitris|kasjer|kasserer|kassamedarb|kassier|kassa\b|sprzedawc|sprzedaż"
    r"|selger|butikk|butiks|verkäufer|verkauf|verkoop|recepcj|receptionist|reception|rezeption|obsług\w*\s+klient"
    r"|kundeservice|kundtjänst|kundendienst|klantenservice|kundebehandl|baristą|barista|bartender|barmedarb|bar\b"
    r"|opiekun|opiekunk|pielęgni|helsefag|omsorg|pleie|pflege|vård|undersköterska|zorg|care\s+(worker|assistant)"
    r"|telefon|call\s*center|callcenter|order\s+taker|przyjmowani\w*\s+zamówień|nauczyciel|asystent\s+uczni|barnehage|förskol"
    r"|taxi|taksówk|kurier\w*\s+rowerow|hotel\w*\s+(recepc|pracownik)|gjest|guest|concierge|sjåfør\s+(buss|drosje)|bussjåfør",
    re.I,
)


def implied_language(country: str | None, title: str, title_pl: str | None, langs: list[str]) -> str | None:
    """Język kraju, którego ogłoszenie nie wymienia, a praca z klientem go wymaga (kelner w Oslo, opiekun w Szwecji).

    Wynik to wnioskowanie z rodzaju pracy i kraju, nie cytat z ogłoszenia – na karcie oznaczamy go jako „prawdopodobnie”.
    CH i BE pomijamy: kilka języków urzędowych, region w danych nie wystarcza do pewnego wyboru.
    """
    lang = LOCAL_LANG.get((country or "").upper())
    if not lang or lang in langs:
        return None
    if not CLIENT_FACING.search(f"{title_pl or ''} {title or ''}"):
        return None
    return lang


SENIOR_YEARS = 5  # od tylu lat wymaganego doświadczenia oferta jest dla fachowców (audyt 14.12)


# ogólne nazwy prostych stanowisk – wymagania (prawo jazdy, karta) nie robią z nich fachowca
GENERIC_PL = re.compile(
    r"^(pracownik|osoba|młodszy|wszechstronny|odpowiedzialn\w*\s+za|recepcjonist|agent\s+obsługi|pomocnik|pomoc)\b",
    re.I,
)


MACHINING_PL = re.compile(r"\bcnc\b|frez|tokar|cad/cam|obróbk", re.I)

# silne „bez doświadczenia” (audyt 20.12 (2)): samo „mile widziane”/„Quereinsteiger” nie wystarcza, by oznaczyć ofertę
# jako „Bez doświadczenia”, gdy tytuł nie wygląda na prostą pracę
STRONG_NO_EXP = re.compile(
    r"bez\s+do[śs]wiadczeni|nie\s+wymagamy\s+do[śs]wiadczeni|do[śs]wiadczenie\s+nie\s+jest\s+wymagane"
    r"|brak\s+wymaganego\s+do[śs]wiadczenia|przeszkolimy|przyuczymy|szkolenie\s+na\s+miejscu"
    r"|no\s+experience|experience\s+not\s+required|training\s+provided|ingen\s+erfaring|erfaring\s+er\s+ikke\s+n[øo]dvendig"
    r"|oppl[æa]ring\s+gis|ingen\s+erfarenhet|vi\s+l[äa]r\s+upp|keine\s+erfahrung|geen\s+ervaring|sans\s+exp[ée]rience"
    r"|(keine|ohne)\s+vorkenntnisse|vorkenntnisse\s+(sind\s+)?nicht\s+(erforderlich|n[öo]tig)",  # test modeli 21.12
    re.I,
)


# polskie tytuły agencji prostych prac, których SIMPLE_TITLE (obce słowa) nie zna
SIMPLE_PL_EXTRA = RX(
    r"w[óo]zk\w*\s+(widłow|wysokiego|magazyn)|komisjon|ogrodze|kamienioł|osoba\s+do\s+prac|prac\w*\s+na\s+(chłodni|hali)"
    r"|^pomoc\s+(w|przy)\b|\bhost(essa)?\b|^personel\b|barman|sadzarz|składacz"
    r"|opiekun\w*\s+(zwierz|cieląt|świń|trzody|koni|krów|owiec)"
)


def simple_evidence(title: str, title_pl: str | None, code: str | None) -> bool:
    """Czy jest dodatni dowód, że to prosta praca: słowa w tytule albo kod zawodu 4–9 (biuro, usługi, rolnik,
    robotnik). Bez dowodu oferta nie dostaje etykiety „Bez doświadczenia”."""
    if title_pl and (
        SIMPLE_PL.search(title_pl.strip()) or SIMPLE_TITLE.search(title_pl) or GENERIC_PL.search(title_pl.strip())
    ):
        return True
    if SIMPLE_PL_EXTRA.search(f"{title_pl or ''} {title or ''}") or SIMPLE_PL.search((title or "").strip()):
        return True
    if SIMPLE_TITLE.search(title or ""):
        return True
    return bool(code and code[:1] in "56789")


HELPER_PL = re.compile(r"(^|/|,|\blub)\s*pomoc(nik\w*)?\b", re.I)


HELPER_FOREIGN = re.compile(r"hilfs|helfer|aushilfe|\baide\b|\bohne\s+(erfahrung|ausbildung)", re.I)


def _first(rules: list[tuple[str, re.Pattern[str]]], *texts: str) -> str | None:
    for t in texts:
        if t:
            hit = next((name for name, rx in rules if rx.search(t)), None)
            if hit:
                return hit
    return None


# tytuł sam mówi, że szukają doświadczonej osoby („Erfaren städare”, „Servitør med erfaring”, „Experienced movers”)
EXPERIENCED_TITLE = re.compile(
    r"\b(erfaren|erfahren\w*|experienced|ervaren|exp[ée]riment[ée]\w*|confirm[ée]\w*|doświadczon\w*"
    r"|(med|mit)\s+(erfaring|erfarenhet|erfahrung)|avec\s+exp[ée]rience|met\s+ervaring)\b",
    re.I,
)


def classify_full(
    title: str, description: str | None, payload: dict[str, Any] | None = None, title_pl: str | None = None
) -> tuple[str, str, list[str]]:
    """(poziom, kategoria, twarde wymagania jako krótkie etykiety).

    title_pl: polski tytuł (title_tr) – ma go każda oferta na stronie; słowa w nim są jednolite, więc przy
    branży i poziomie liczy się przed oryginałem (audyt 14.12.2026: obce tytuły trafiały do złych branż).
    """
    req = extract(title, description)
    duties = duties_text(description)
    by_title = (
        _first(TRADE_CATEGORIES, title_pl or "", title)
        # sprzedawca przy ladzie mięsnej to sklep, nie produkcja mięsa
        or ("other" if title_pl and RETAIL_PL.search(title_pl) else None)
        or _first(CATEGORIES, title_pl or "", title)
        # sprzedawca w sklepie: „sprzątanie sklepu” w obowiązkach nie robi z niego sprzątacza
        or ("other" if RETAIL_TITLE.search(title) else None)
    )
    cat = by_title or next((name for name, rx in CATEGORIES if rx.search(duties)), "other")
    codes = _styrk(payload)
    pro_code = bool(codes and codes[0][:1] in "0123")  # kierownicy, specjaliści, technicy, wojsko (audyt 20.12 (2))
    named_trade = bool(SPECIALIST_TITLE.search(title) or (title_pl and SPECIALIST_TITLE.search(title_pl)))
    if HELPER_FOREIGN.search(title):  # „Gärtnerhelfer”, „Hilfsmonteur” – pomocnik, nie fachowiec
        named_trade = False
    if ch_qualified(title) == "specialist":
        named_trade = True
    if title_pl and HELPER_PL.search(title_pl):  # „pomocnik rzeźnika”, „kamieniarz lub pomocnik” – nie fachowiec
        named_trade = False
    simple_pl = bool(title_pl and SIMPLE_PL.search(title_pl.strip()))
    if simple_pl and not named_trade:
        level = "some" if (req.experience or req.hard) else ("none" if req.no_experience else "some")
    elif pro_code or named_trade or (req.hard and not (title_pl and GENERIC_PL.search(title_pl.strip()))):
        level = "specialist"  # „Pracownik płyty lotniska” z prawem jazdy to nadal prosta praca (audyt 14.12)
    elif req.hard:
        level = "some"
    elif req.no_experience and not req.experience:
        level = (
            "none" if (STRONG_NO_EXP.search(description or "") or simple_evidence(title, title_pl, None)) else "some"
        )
    elif codes and any(c.startswith("9") for c in codes):  # ISCO 9: prace proste
        level = "some" if req.experience else "none"
    elif codes and any(c.startswith(("7", "81", "82")) for c in codes):
        level = "specialist"
    elif SIMPLE_TITLE.search(title):
        level = "some" if req.experience else "none"
    else:
        level = "some"
    if level != "specialist":
        # proste prace: tylko „Bez doświadczenia” albo „Z doświadczeniem” (decyzja właściciela 14.12);
        # uprawnienia (prawo jazdy, karta wózkowa) to nie doświadczenie – są w wymaganiach na karcie
        # „Bez doświadczenia” tylko z dodatnim dowodem (audyt 20.12 (2)): brak wzmianki o doświadczeniu w obcym
        # tekście to nie to samo co „nie wymaga”; kod zawodu 5–9, prosty tytuł albo wprost „bez doświadczenia”
        proven = bool(
            STRONG_NO_EXP.search(description or "") or simple_evidence(title, title_pl, codes[0] if codes else None)
        )
        level = "none" if (proven and not req.experience) else "some"
    if level == "none" and EXPERIENCED_TITLE.search(title):
        level = "some"  # „Erfaren hemstädare” to oferta z doświadczeniem, nawet gdy opis mówi o przyuczeniu
    if level == "specialist" and not by_title:
        cat = "other"  # fachowiec: branża z obowiązków bywa przypadkowa („Stolarz” -> opieka); audyt 14.12
    return level, cat, req.labels


def classify(title: str, description: str | None, payload: dict[str, Any] | None = None) -> tuple[str, str]:
    level, cat, _ = classify_full(title, description, payload)
    return level, cat


# ---------------------------------------------------------------------------------------------------------------
# Sekcja „Specjaliści” (IT, inżynieria, biuro, sprzedaż, zdrowie, kierownictwo) – osobna zakładka na stronie.
# Kolejność ma znaczenie: najpierw dziedzina (IT manager -> it), na końcu ogólne kierownictwo.
# ---------------------------------------------------------------------------------------------------------------
_IT = (
    r"informatyk|oprogramowania|wsparci\w*\s+it\b|\bit\s+(support|wsparcie)|systemów\s+(it|cyfrow|informatyczn)"
    r"|architekt\w*\s+rozwiązań|platformy\s+danych|devops|"
    r"developer|entwickler|développeu|ontwikkelaar|utvikler|utvecklare|programmer|programista|programmierer|software"
    r"|devops|linux|\bsre\b|site\s+reliability|cloud|kubernetes|sysadmin|system\s*administrat|systemadministrat|netzwerk"
    r"|network\s+(engineer|admin)|informatik|informaticien|\bict\b|\bit[\s-]+(support|specialist|spezialist|admin|consultant"
    r"|manager|engineer|architect|security|technician|techniker)|helpdesk|help\s+desk|service\s*desk|1st\s+level|2nd\s+level"
    r"|frontend|front-end|backend|back-end|full[\s-]?stack|\bios\b|android|mobile\s+dev|web\s*dev|data\s+(scien|engineer"
    r"|analyst|architect)|datenanaly|machine\s+learning|\bml\b|\bai\b|künstliche\s+intelligenz|cyber|security\s+(analyst"
    r"|engineer)|informationssicherheit|penetration|\bqa\b|tester\b|test\s+(engineer|automation|analyst)|testautomat"
    r"|scrum\s+master|product\s+owner|\bux\b|ui\s+designer|ux/ui|ui/ux|sap\s+|erp\s+|salesforce|database|datenbank"
    r"|programmeur|informatique|administrateur\s+(système|réseau)|systemutvikl|systemutveckl|nettverk|nätverk"
    r"|\bit[\s-]?(tekniker|konsulent|rådgiver|rådgivare|drift|ansvarig|chef|sjef)|drifttekniker"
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
    ("product", r"product\s+(owner|manager)|scrum|\bux\b|ui\s+designer|designer|projekt|project|projet|prosjekt"),
    ("dev", r"."),
]
PRO_CATEGORIES: list[tuple[str, re.Pattern[str]]] = [
    ("it", RX(_IT)),
    (
        "health",
        RX(
            r"\barzt|ärztin|doctor|physician|médecin|\blege\b|läkare|nurse|pflegefach|krankenpfleg|infirmi|sykepleier"
            r"|sjuksköterska|verpleegkundig|therap|apothe|pharmac|physio|zahnarzt|dentist|hebamme|midwife|psycholog"
            r"|lekarz|piel[ęe]gniar|położn|ratownik\s+medyczn|fizjoterapeut|stomatolog|weteryn|podolog|psychiatr|terapeut"
            r"|technik\s+medyczn|farmaceut|\bordynator|overlege|\bsykepleier"
            r"|logoped|logopäd|logopeda|unterassistent|jordmor|tannlege|tandläkare|\blegespesialist|spesialsykepleier"
            r"|fysioterapeut|ergoterapeut|audiograf|radiograf|bioingeniør"
            r"|fachfrau\s+gesundheit|fachmann\s+gesundheit|fachperson\s+gesundheit|\bfage\b|\bassc\b|radiologiefach"
            r"|pflegefachfrau|pflegefachmann|dipl\.?\s+expert|assistante?\s+en\s+soins\s+et\s+sant"
        ),
    ),
    (
        "engineering",
        RX(
            r"ingenieur|ingénieur|engineer|ingeniør|ingenjör|konstrukteur|bauingenieur|statiker|architekt|architect"
            r"|projektingenieur|verfahrenstechn|elektroingenieur|maschinenbau|inżynier|inzynier|kosztorysant|planista"
            r"|geotechni|projektant"
            r"|scientist|wissenschaftl|forscher|research\s+(fellow|associate)|curator|laborant|chemiker|\bbiologe\b|\bbiologin\b|physiker"
        ),
    ),
    (
        "sales",
        RX(
            r"\bsales\b|vertrieb|verkaufsberater|aussendienst|außendienst|key\s+account|account\s+(manager|executive)"
            r"|business\s+develop|marketing|commercial|kundenberater|conseiller\s+de\s+vente|accountmanager|selger\s+b2b"
            r"|strateg|sprzedawca\s+(b2b|ubezpiecze|bezpośredni|usług|komunikacji)|przedstawiciel\s+handlow|agent\s+sprzedaży"
            r"|doradca\s+[\w\s.]{0,20}sprzedaży|konsultant\w*\s+sprzedaży|menedżer\s+kont|kont\s+kluczowych"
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
            r"|konsultant|doradca\s+(ds|administr|ubezpiecz|hr|w\s+dziale)|audytor|referendarz|prawnik|radca|counsel"
            r"|ekonomist|asystent\s+(ds\.|ekonomiczn)|dyspozytor|kontroler\s+(eksploat|pracy)|inspektor"
            r"|consultant|business\s+partner|\bpartner\s+(ds\.|biznesow)|starszy\s+partner"
            r"|dolmetsch|übersetz|translator|interpreter"
        ),
    ),
    (
        "education",
        RX(
            r"nauczyciel|wykładowc|pedagog|lehrer|lärare|lærer|leraar|enseignant|teacher|lecturer|instruktor|trener\b"
            r"|trainer|kursleiter|lehrperson|lehrkraft|lehrerin|pädagog|sozialpäd|sozialarbeit|sosionom|barnevernspedagog"
            r"|førskolelærer|forskolelärare|rektor|studienrat|dozent|heilpädagog"
            r"|\bklp\b|\bflp\b|klassenlehr|professeur|schulleit"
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
            r"|dyrektor|menedżer|kierowniczk|zastępca\s+kierownika|koordynator\s+zespołu|lider\s+zespołu|\blider\b"
            # audyt 20.12 (2): „Vil du lede seksjonen…?”, „Fachverantwortliche Pflege”, „Guest Experience Leader”
            r"|\blede\b|\bleda\b|kierowa[ćc]\s+(zespo|sekcj|dział|oddział|pracą)|zarządza[ćc]|\bleader\b|\bleiten\b"
            r"|fachverantwortlich|fachspezialist|fagdirekt|fagleder|seksjonsleder|\w+direktør|\w+direktor"
            r"|\bvp\b|vice\s+president|\blead\b|principal|group\s+leader|nachwuchsführung"
        ),
    ),
]
# Tego nie pokazujemy wcale: praktyki, nauka zawodu, studenci, freelance (to nie praca za granicą dla dorosłych).
DROP_TITLE = RX(
    r"intern\b|internship|praktik|stagiaire|\bstage\b|apprenti|lehrling|lernende|lehrstelle|\blehre\b|ausbildung|azubi"
    r"|schnupper|berufserkundung|spontanbewerbung|initiativbewerbung|candidature spontan|trainee|werkstudent|student|duales|apprentice|leerling|\bbbl\b|stagiair|freelance|freiberuf|\bmbo[\s-]?stage"
)


# Nie praca dla dorosłego z zagranicy: nauka zawodu, praktyki, praca dyplomowa, służba cywilna (tylko obywatele CH),
# oferta dla osób z rentą IV. Kontrola `not_adult_job` trzyma je poza stroną, a AI ich nie opisuje (audyt CH 20.12.2026).
NOT_ADULT_JOB = RX(
    r"\bintern\b|internship|praktikum|praktikant|stagiaire|\bstage\s+(de|en|d')|stagiair|apprenti\w*|lehrling|lernende"
    r"|lehrstelle|\blehre\b|ausbildungsplatz|ausbildung\s+(zum|zur|als)|azubi|schnupper|berufserkundung|werkstudent"
    r"|apprentice|leerling|\bbbl\b|\bmbo[\s-]?stage|duales\s+studium|apprendistato|apprentissage"
    r"|d[ée]couverte\s+professionnelle|(master|bachelor|diplom)['’]?s?\s*(thesis|arbeit)|masterarbeit|bachelorarbeit"
    r"|zivildienst|zivi\b|civiliste|servizio\s+civile|unterassistent|studierende[/\w]*\s*(hf|fh|pflege)"
    r"|mit\s+iv-rente|avec\s+(une\s+)?rente\s+ai"
)
# kwalifikacje szwajcarskie w tytule: EFZ/CFC/HF/FH = fachowiec; EBA/AFP/CFP (2 lata) albo „Assistent” = z doświadczeniem
_CH_FULL = re.compile(
    r"\b(efz|cfc|hf|fh|hfs|dipl\.?)\b|eidg\.?\s*(dipl|fach)|brevet|fachfrau|fachmann|fachperson|spécialiste", re.I
)
_CH_LIGHT = re.compile(r"\b(eba|afp|cfp)\b|assistent|\bohne\b|hilfs|helfer|aide\b", re.I)


def ch_qualified(title: str) -> str | None:
    """'specialist' – tytuł wymaga szwajcarskiego dyplomu (EFZ/CFC/HF…); 'some' – tylko EBA/AFP albo asystent."""
    t = title or ""
    light = bool(_CH_LIGHT.search(t))
    if not _CH_FULL.search(t):
        return "some" if re.search(r"\b(eba|afp|cfp)\b", t, re.I) else None
    return "some" if light else "specialist"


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
    isco: str | None = None,
) -> tuple[str, str | None, str | None, str | None]:
    """Ostateczna sekcja oferty: (sekcja, poziom, kategoria, podkategoria).

    - specjaliści po tytule (IT, biuro, kierownictwo…; oryginał, potem polski tytuł) -> 'pro' z własną kategorią,
    - grupa zawodu 1–3 (kierownik, specjalista, technik) z app.occupation -> 'pro',
    - fachowcy (poziom 'specialist': spawacz, elektryk, kierowca C+E…) -> 'pro', kategoria 'trades',
      a podkategoria = branża (budowa, produkcja, transport…),
    - reszta (bez doświadczenia, z doświadczeniem) -> 'basic'.
    """
    q = ch_qualified(title)
    if q == "specialist" and level != "specialist":
        level = "specialist"  # EFZ/CFC/HF w tytule = fachowiec (audyt CH 20.12.2026)
    elif q == "some" and level == "none":
        level = "some"
    occupation = occupation or isco  # kod zawodu z ogłoszenia (STYRK-08) zastępuje grupę z AI (audyt 20.12 (2))
    simple = bool(title_pl and SIMPLE_PL.search(title_pl.strip()))
    named = bool(title_pl and SPECIALIST_TITLE.search(title_pl))
    _, pro_cat, sub = (None, None, None) if simple else classify_segment(title)
    if pro_cat == "office" and named:
        pro_cat = None  # „Praca tapeciarz specjalista…”: zawód z nazwy, nie biuro (audyt 14.12)
    if not pro_cat and title_pl and not simple:
        _, pro_cat, sub = classify_segment(title_pl)  # polski tytuł łapie obce nazwy stanowisk („Leiter” -> kierownik)
        if pro_cat == "office" and named:
            pro_cat = None
    if pro_cat == "it" and title_pl and MACHINING_PL.search(title_pl):
        pro_cat, sub, level = None, None, "specialist"  # „Programista CNC”, „Tokarz CNC” to obróbka, nie IT (14.12)
    if pro_cat:
        return "pro", "specialist", pro_cat, sub
    if title_pl and HELPER_PL.search(title_pl) and not occupation_pro(occupation):
        return "basic", "some" if level == "specialist" else level, category, None  # „pomocnik rzeźnika”
    if (
        level != "specialist"
        and title_pl
        and SPECIALIST_TITLE.search(title_pl)
        and not GENERIC_PL.search(title_pl.strip())  # „Pracownik montażu i testów elektrycznych” (audyt 14.12)
    ):
        level = "specialist"  # fachowiec po polskim tytule („Technik…”, „Monter urządzeń chłodniczych”)
    occ_cat = occupation_pro(occupation)
    if occ_cat:
        return "pro", "specialist", occ_cat, "dev" if occ_cat == "it" else None
    if level == "specialist":
        return "pro", "specialist", "trades", category or "other"
    return "basic", level, category, None


# --- Wymagane języki z polskich wymagań (opis po kontroli AI) – skan 19.12.2026: languages_required było puste
# w 624 z 625 ofert od 12 000 zł, bo wypełniały je tylko dwa źródła. Bez AI: słownik języków i poziomów.
_LANG_PL = [
    ("niemiecki", r"niemieck"), ("angielski", r"angielsk"), ("niderlandzki", r"niderlandzk|holendersk"),
    ("norweski", r"norwesk"), ("szwedzki", r"szwedzk"), ("duński", r"duńsk"), ("skandynawski", r"skandynawsk"),
    ("francuski", r"francusk"), ("islandzki", r"islandzk"), ("fiński", r"fińsk"), ("włoski", r"włosk"),
    ("hiszpański", r"hiszpańsk"), ("polski", r"polsk\w*\s+(język|na\s+poziomie)|język\w*\s+polsk"),
]  # fmt: skip
_LANG_RX = [(name, RX(rf"\b({pat})")) for name, pat in _LANG_PL]
# „Umiejętność wyrażania się po szwedzku”, „instrukcje po norwesku lub angielsku” – forma przysłówkowa bez słowa
# „język” (audyt 24.12.2026: 36 ofert „Bez doświadczenia” na stronie bez wymaganego języka); „wystarczy angielski”
_LANG_CTX = RX(
    r"język|znajomoś|mówi|porozumiew|posługi|w\s+mowie|piśmie|\b[abc][12]\b|komunikatywn|biegł|płynn"
    r"|\bpo\s+(niemieck|angielsk|niderlandzk|holendersk|norwesk|szwedzk|duńsk|francusk|islandzk|fińsk|włosk|hiszpańsk)u\b"
    r"|wystarcz"
)
_CEFR = re.compile(r"\b([ABC][12])\b")
_LEVELS = [
    ("biegły", RX(r"bardzo\s+dobr|biegł|płynn|ojczyst|native")),
    ("dobry", RX(r"\bdobr\w*")),
    ("komunikatywny", RX(r"komunikatywn|swobodn\w*\s+porozumiew")),
    ("podstawowy", RX(r"podstawow|\bbasic")),
]


def required_languages(requirements: list[str] | None) -> list[dict[str, Any]]:
    """Języki wymagane (nie „mile widziane”) z poziomem: CEFR z tekstu albo biegły/dobry/komunikatywny/podstawowy.

    „Angielski lub niemiecki” -> oba z alt=True (wystarczy jeden z nich).
    """
    out: dict[str, dict[str, Any]] = {}
    for r in requirements or []:
        for part in re.split(r";|\.\s", r):
            if not _LANG_CTX.search(part):
                continue
            alt = bool(re.search(r"\b(lub|albo)\b|/", part, re.I))
            found: list[str] = []
            for piece in re.split(r",(?![^(]*\))|\boraz\b", part):  # przecinek w nawiasie nie dzieli
                piece = piece.strip()
                if _OPTIONAL.search(piece):
                    continue
                cefr = _CEFR.search(piece) or _CEFR.search(part)
                level = (
                    cefr.group(1)
                    if cefr
                    else next((lv for lv, rx in _LEVELS if rx.search(piece)), None)
                    or next((lv for lv, rx in _LEVELS if rx.search(part)), "wymagany")
                )
                for name, rx in _LANG_RX:
                    if rx.search(piece) and name not in out:
                        out[name] = {"lang": name, "level": level}
                        found.append(name)
            if alt and len(found) > 1:
                for name in found:
                    out[name]["alt"] = True
    return list(out.values())
