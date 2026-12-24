# ruff: noqa: E501  (tabele wzorców – czytelniej w jednej linii)
"""Twarde wymagania z ogłoszenia (deterministycznie, bez LLM): studia, papiery zawodowe, uprawnienia, prawo jazdy,
lata doświadczenia, język. Wynik: krótkie polskie etykiety do panelu + informacja, czy to blokery "specjalisty".

Czytamy przede wszystkim sekcję wymagań (Wymagania / Krav / Anforderungen / Profiel...), bez sekcji "Oferujemy",
bo agencje opisują tam benefity (hotel, transport), które myliły klasyfikację.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

RX = lambda p: re.compile(p, re.I)  # noqa: E731

REQ_START = RX(
    r"^\W*(wymagania|wymagamy|oczekujemy|oczekiwania|czego oczekujemy|od kandydat|profil kandydata|szukamy os[óo]b"
    r"|kvalifikasjoner|kvalifikationer|krav\b|vi s[øö]ker deg som|vi s[öo]ker dig som|vi ser g[äa]rna att|[öo]nskv[äa]rd"
    r"|anforderungen|ihr profil|dein profil|das bringst du mit|was du mitbringst|wir erwarten"
    r"|wat vragen wij|wat wij vragen|profiel|functie-eisen|requirements|qualifications|your profile|who you are"
    r"|profil recherch|votre profil|exigences"
    # test modeli 21.12.2026: „Vi ser etter deg som”, „What makes you the perfect candidate”, „Hva vi ser etter”
    r"|vi ser etter deg som|vi ser efter dig som|hva vi ser etter|vad vi s[öo]ker|what makes you|perfect candidate"
    r"|what we.re looking for|what we are looking for)"
)
SECTION_END = RX(
    r"^\W*(oferujemy|co oferujemy|zapewniamy|benefity|vi tilbyr|vi erbjuder|wir bieten|unser angebot|das bieten wir"
    r"|wat bieden wij|wij bieden|we offer|what we offer|nous offrons|zakres obowi[ąa]zk|obowi[ąa]zki|arbeidsoppgaver"
    r"|arbetsuppgifter|deine aufgaben|ihre aufgaben|taken|werkzaamheden|responsibilities)"
)
OFFER_START = RX(
    r"^\W*(oferujemy|co oferujemy|zapewniamy|benefity|vi tilbyr|vi erbjuder|wir bieten|unser angebot|wat bieden wij|we offer)"
)
DUTIES_START = RX(
    r"^\W*(zakres obowi[ąa]zk|obowi[ąa]zki|do g[łl][óo]wnych zada|twoje zadania|arbeidsoppgaver|arbetsuppgifter"
    r"|deine aufgaben|ihre aufgaben|aufgaben|taken|werkzaamheden|wat ga je doen|responsibilities|your tasks|missions?)"
)


def _section(text: str, start: re.Pattern[str], limit: int = 2500) -> str | None:
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        # nagłówek sekcji to krótka linia; „Vi ser etter deg som trives på kjøkkenet, men …” we wstępie to zdanie
        # (test modeli 21.12.2026: sekcja wymagań brana ze wstępu, prawdziwa lista niżej była pomijana)
        if start.search(ln) and len(ln.strip()) <= 90:
            out = []
            for nxt in lines[i + 1 :]:
                if SECTION_END.search(nxt) and not start.search(nxt):
                    break
                out.append(nxt)
            body = "\n".join([ln, *out])
            return body[:limit]
    return None


def requirements_text(text: str | None) -> str:
    """Sekcja wymagań; bez niej – cały tekst bez sekcji "Oferujemy"."""
    text = text or ""
    if sec := _section(text, REQ_START):
        return sec
    keep, skip = [], False
    for ln in text.splitlines():
        if OFFER_START.search(ln):
            skip = True
        elif SECTION_END.search(ln) or REQ_START.search(ln):
            skip = False
        if not skip:
            keep.append(ln)
    return "\n".join(keep)[:4000]


def duties_text(text: str | None) -> str:
    """Zakres obowiązków (do kategorii); bez niego – pierwsze linie bez benefitów."""
    text = text or ""
    if sec := _section(text, DUTIES_START, 1500):
        return sec
    lines = [ln for ln in requirements_text(text).splitlines() if not BENEFIT_LINE.search(ln)]
    return "\n".join(lines)[:800]


BENEFIT_LINE = RX(
    r"zakwaterowan|transport\w* (do|z) pracy|dojazd|hotel|mieszkani|ubezpiecz|losji|bolig|boende|unterkunft|huisvesting"
)

# Zawody regulowane / wymagające dyplomu (tytuł sam w sobie jest blokerem).
DEGREE_TITLE = RX(
    r"fizjoterapeut|physiotherap|fysioterapeut|piel[ęe]gniar|nurse\b|sykepleier|sjuksk[öo]terska|krankenpfleg|lekarz|doctor"
    r"|\blege\b|l[äa]kare|arzt|in[żz]ynier|engineer|ingeni[øoe]r|kosztorys|planista|planner|\bqa\b|qa/qc|bhp\b|hse\b"
    r"|programist|developer|architekt|ksi[ęe]gow|accountant|nauczyciel|teacher|l[æa]rer|pedagog|farmaceut|weterynar"
    r"|vernepleier|helsefagarbeider|undersk[öo]terska|barnsk[öo]tare|fagarbeider|erzieher|apotek"
)
MANAGER_TITLE = RX(
    r"kierownik|brygadzist|koordynator|manager|supervisor|foreman|lider\b|team ?lead|leder\b|leiar\b|sjef\b|ansvarlig"
    r"|avdelingsleder|teamleder|skiftleder|formann|\bchef\b|ansvarig|arbetsledare|f[öo]rman|samordnare|(?<!haus)leiter\b|(?<!haus)meister\b"
    r"|vorarbeiter|polier|ploegleider|teamleider|chef d'[ée]quipe|responsable"
)

DEGREE = RX(
    r"wykszta[łl]ceni\w* wy[żz]sz|studi\w* (wy[żz]sz|in[żz]ynier|techniczn|kierunkow|magistersk)|dyplom\w* (in[żz]ynier|uko[ńn]czenia stud)"
    r"|tytu[łl] (in[żz]yniera|magistra)|bachelor|master'?s? degree|university degree|degree in"
    r"|abgeschlossene\w* (fach)?hochschul|abgeschlossene\w* studium|studium der|hochschulabschluss|bachelor of"
    r"|h[øo]yere utdanning|h[øo]gskole|universitet|h[öo]gskola|eftergymnasial|yrkesh[öo]gskol"
    r"|\bhbo\b|\bwo[- ]niveau|\bhbo[- ]niveau|bac ?\+ ?[2-5]|dipl[ôo]me d'ing[ée]nieur"
)
TRADE_PAPERS = RX(
    r"fagbrev|svennebrev|yrkesbevis|abgeschlossene\w* (berufs)?ausbildung|ausbildung als|gesellenbrief|meisterbrief"
    r"|dyplom czeladnik|[śs]wiadectw\w* czeladnicz|tytu[łl] czeladnika|wykszta[łl]ceni\w* (kierunkow|zawodow\w* (w|na) kierunku)"
    r"|uko[ńn]czon\w* szko[łl]\w* zawodow\w* (o profilu|w zawodzie|kierunkow)|vakdiploma|\bmbo[- ]?(niveau )?[234]\b"
    r"|cap\b.{0,20}(exig|requis)|autorisasjon som|legitimation som"
)
CERTS = RX(
    r"uprawnieni\w* (sep|elektryczn|gazow|spawalnicz|na koparkę|na koparke|na [żz]uraw|do obs[łl]ugi (koparki|d[źz]wigu|[żz]urawia|suwnicy))"
    r"|\bsep\b|\bdsb\b|certyfikat\w* spawalnicz|en ?iso ?9606|\bsvetsl?icens|sveisesertifikat|schwei[ßs]zertifikat|schwei[ßs]schein"
    r"|kranf[øo]rerbevis|maskinf[øo]rerbevis|f[øo]rerkort for (kran|maskin)|bevis for (kran|maskin)"
)
FORKLIFT_CERT = RX(
    r"\budt\b|uprawnieni\w* (na )?w[óo]zk|truckkort|truckbevis|staplerschein|heftruckcertificaat|reachtruckcertificaat|uprawnieni\w* operatora w[óo]zk"
)
VCA = RX(r"\bvca\b")
HEAVY_LICENCE = RX(
    r"prawo jazdy kat\w*\.? ?(c\b|c ?\+ ?e|ce\b|d\b)|kat\.? ?(c\+e|ce|c|d)\b(?!\w)|\bc ?\+ ?e\b|kod 95|karta kierowcy"
    r"|f[øo]rerkort klasse (c|ce|d)\b|k[öo]rkort (c|ce|d)\b|f[üu]hrerschein (klasse )?(c|ce|d)\b|rijbewijs (c|ce|d)\b"
    r"|yrkessj[åa]f[øo]rkompetanse|ykb\b|code 95|\bhgv\b|\bcpc\b"
)
YEARS = RX(
    r"(min\.?|minimum|co najmniej|przynajmniej|od)\s*(\d+)(?:[.,]\d)?\s*(\+\s*)?(lat|lata|rok|roku|rocznego|letni)\w*\s*(do[śs]wiadcz|pracy|sta[żz])"
    r"|do[śs]wiadczeni\w*[^.\n]{0,40}?(min\.?|minimum|co najmniej|przynajmniej|od)\s*(\d+)\s*(lat|lata|rok)"
    r"|(\d+)\s*\+?\s*(lat|lata)\s*do[śs]wiadcz"
    r"|(\d+)\+?\s*(years?|jahre?|[åa]rs?|jaar)\w*\s*(of\s*)?(relevant\w* |einschl[äa]gig\w* |relevant |werk)?(experience|berufserfahrung|erfahrung|erfaring|erfarenhet|ervaring)"
    r"|(mindestens|minimum|minst|minimaal)\s*(\d+)\s*(jahre?|[åa]rs?|years?|jaar)\w*\s*(\w+\s+){0,3}?(berufs)?(erfahrung|erfaring|erfarenhet|ervaring|experience|praxis)"
)
EXPERIENCE = RX(
    r"do[śs]wiadczeni\w* (na (podobnym|tym|ww\.?|w/w)|w (zawodzie|bran[żz]y|pracy jako|spawaniu|budownictwie)|jako|zawodow)"
    r"|wymagane do[śs]wiadczenie|do[śs]wiadczenie wymagane|relevant erfaring|erfaring (som|fra|frå|med|innen)"
    # test modeli 21.12.2026: „Wymagane ogólne doświadczenie wykończeniowe”, „Wymagamy doświadczenia…”,
    # „Minimum 1,5 roku doświadczenia w obsłudze wózka – warunek konieczny”, „You are an experienced professional”
    r"|wymaga\w*\s+(\w+\s+){0,2}do[śs]wiadcz|do[śs]wiadczeni\w*[^.\n]{0,60}warunek konieczny"
    r"|(you are|you.re|du [äe]r|du er|je bent|sie sind)\s+(an?|en|ein\w*|een)?\s*(\w+\s+)?(experienced|erfaren|erfarn|ervaren|erfahren)\b"
    r"|erfarenhet (av|som|fr[åa]n|inom)|berufserfahrung|erfahrung (als|im|in der)|werkervaring|ervaring (als|in|met)"
    r"|proven experience|experience (as|in) a|exp[ée]rience (exig|requise|confirm)"
)
# jawne „masz doświadczenie” poza sekcją wymagań (np. we wstępie „Vem söker vi?”) – próba AI 20.12.2026
EXPERIENCE_HAVE = RX(
    r"\b(du har|har du|ha|sie haben|sie bringen|you have|you.ve|je hebt|heb je|vous avez|vous disposez|posiadasz|masz|bringst du)\b"
    r"[^.\n]{0,40}(erfarenhet|erfaring|erfahrung|ervaring|experience|exp[ée]rience|do[śs]wiadczeni)"
)
# „Vi søker to dyktige frisører med erfaring” – szukają osoby z doświadczeniem (test modeli 21.12.2026)
EXPERIENCE_SEEK = RX(
    r"\b(vi )?(s[øö]ker|suchen|we are looking for|looking for|seeking|zoeken)\b[^.\n]{0,60}"
    r"\b(med|mit|with|met)\s+(erfaring|erfarenhet|erfahrung|experience|ervaring)\b"
    # „söker rutinerad och engagerad bartender”, „søker nå etter en dreven selger” (test modeli 21.12, Qwen)
    r"|\bs[øö]ker\s+(n[åa]\s+)?(etter\s+|efter\s+)?(en\s+|ett\s+|to\s+|tv[åa]\s+)?(\w+\s+(og|och)\s+)?"
    r"(rutinerad\w*|rutinert\w*|dreven|drevne|erfaren|erfarne|erfarende)\b"
)
# „Du har arbetat i produktionsmiljö”, „je hebt gewerkt in”: doświadczenie opisane czasownikiem (próba AI 20.12, noc)
EXPERIENCE_WORKED = RX(
    r"\b(du har|har du|ha)\s+(tidigare\s+|redan\s+)?(arbetat|jobbat|arbeidet|jobbet)\b"
    r"|\b(du hast|sie haben)\b[^.\n]{0,30}\b(gearbeitet|erfahrung)"
    r"|\bje hebt\b[^.\n]{0,30}\bgewerkt\b|\byou('ve| have)\s+(previously\s+)?worked\b|\bvous avez\s+(d[ée]j[àa]\s+)?travaill[ée]"
)
# wymóg lat doświadczenia poza sekcją wymagań musi mieć znacznik wymogu („je”, „you”, „vereist”, „min.”)
YEARS_REQ_MARK = RX(
    r"\b(je|u|jij|you|du|sie|vous|dein|ihre?|vereist|gevraagd|required|kr[äa]vs|kreves|krav|wymagan\w*|minimum|min\.|mindestens"
    r"|minst|minimaal|minimum van)\b"
)
# łagodzące dopiski w tej samej linii: „det viktigaste är att du är arbetsvillig”, „vi lär dig”, „opplæring”
EXPERIENCE_SOFT = RX(
    r"det(\s+\w+)?\s+viktigaste|viktigaste\s+(är|för\s+oss)|viktigste\s+(er|for\s+oss)|b[åa]de\s+(dig\s+som|med\s+o)|vi l[äa]r|l[äa]rovillig|l[æa]revillig|oppl[æa]ring|utbildning ges|inl[äa]rning|hjelper|hj[äa]lper"
    r"|motivatie|belangrijker|inwerk|einarbeit|nicht n[öo]tig|behöver inte|beh[øo]ver ikke|det viktigste|\?"
)
NO_EXPERIENCE = RX(
    r"bez\s+do[śs]wiadczeni|nie\s+wymagamy\s+do[śs]wiadczeni|do[śs]wiadczenie\s+nie\s+jest\s+wymagane|brak\s+wymaganego\s+do[śs]wiadczenia"
    r"|do[śs]wiadczenie\s+(mile\s+widziane|b[ęe]dzie\s+atutem)|przeszkolimy|przyuczymy|szkolenie\s+na\s+miejscu"
    r"|no\s+experience|experience\s+not\s+required|training\s+provided|ingen\s+erfaring|erfaring\s+er\s+ikke\s+n[øo]dvendig"
    r"|oppl[æa]ring\s+gis|ingen\s+erfarenhet|vi\s+l[äa]r\s+upp|keine\s+erfahrung|quereinsteiger|geen\s+ervaring|sans\s+exp[ée]rience"
    r"|(keine|ohne)\s+vorkenntnisse|vorkenntnisse\s+(sind\s+)?nicht\s+(erforderlich|n[öo]tig)"
)
LANGS = [
    ("niemiecki", r"niemieck|deutsch|german|tysk"),
    ("angielski", r"angielsk|english|engelsk|englisch"),
    ("niderlandzki", r"niderlandzk|holendersk|nederlands|dutch"),
    ("norweski", r"norwesk|norsk|norwegian|skandinavisk"),
    ("szwedzki", r"szwedzk|svenska|swedish"),
    ("francuski", r"francusk|fran[çc]ais|french"),
    ("duński", r"du[ńn]sk|dansk|danish"),
    ("islandzki", r"islandzk|[íi]slensk|icelandic"),
]
LANG_LEVEL = RX(
    r"\b([abc][12])\b|gode?\s+\w*kunn?skap|goda\s+\w*kunskap|muntlig\w* (og|och) skriftlig|in wort und schrift|komunikatywn|dobr\w* znajomo|biegł|bardzo dobr|flytende|godt muntlig|god (muntlig|skriftlig)|flytande|fließend|gute\w* (deutsch|sprach)|goede beheersing|vloeiend|fluent|good command|courant"
)


@dataclass
class Requirements:
    labels: list[str] = field(default_factory=list)
    hard: bool = False  # blokery "specjalisty": studia, papiery, uprawnienia, prawo jazdy C/D, 2+ lata, kierownicze
    experience: bool = False  # wymagane doświadczenie (bez liczby lat albo poniżej 2 lat)
    no_experience: bool = False  # ogłoszenie wprost mówi, że doświadczenie niepotrzebne / przyuczą


def _years(m: re.Match[str]) -> int | None:
    nums = [int(g) for g in m.groups() if g and g.isdigit()]
    return nums[0] if nums else None


# Na tej samej linii: "mile widziane / atut" albo "nie jest wymagane" – to nie wymóg.
NICE_OR_NOT = RX(
    r"mile widzian|atut|\bplus\b|dodatkow\w* (atut|plus)|nie jest wymagan|niewymagan|nie wymagamy|bez (potrzeby|konieczno)"
    r"|fordel|[øo]nskelig|ikke (et )?krav|meriterande|[äa]r ett plus|inget krav|von vorteil|w[üu]nschenswert|nicht (erforderlich|notwendig)"
    r"|pr[ée]\b|pr[ée]f[ée]r|is een pr|niet vereist|nice to have|is a plus|not required|an advantage|advantageous"
    # audyt 20.12 (3): inne sformułowania „nie jest warunkiem” w językach źródeł
    r"|\bgerne?\b|idealerweise|\bideally\b|\bhelst\b|g[äa]rna|bij voorkeur|souhait|id[ée]alement|appr[ée]ci"
    r"|\basset\b|beneficial|desirable|\bpreferred\b|positivt|vorteilhaft|hilfreich|nicht zwingend"
    r"|kein muss|ikke n[øo]dvendig|ikke p[åa]krevd|ingen krav|inte n[öo]dv[äa]ndig|beh[öo]vs inte|not necessary"
    r"|is niet nodig|niet noodzakelijk|pas n[ée]cessaire|pas exig|pluspunkt"
    # audyt 24.12: „Du trenger verken fagbrev eller …” dawało etykietę „papiery zawodowe” ofercie bez wymogu
    r"|trenger\s+(ikke|verken)|kreves\s+ikke|beh[öo]ver\s+(inte|ej)|\bbrauchst\s+(du\s+)?kein"
)
# Nagłówek bloku „to nie wymóg”: wszystkie linie pod nim są opcjonalne (audyt 20.12 (3): „Meriterande:” + lista)
OPTIONAL_HEAD = RX(
    r"^\W*(meriterande|[øo]nskelig|[øo]nsket|dine fordeler|fordel|von vorteil|w[üu]nschenswert|nice to have|bonus"
    r"|pluspunkte|idealerweise|gerne gesehen|mile widziane|atuty|pr[ée]f[ée]r|souhait|bij voorkeur"
    r"|is a plus|a plus|preferred|desirable|beneficial|it is an advantage|ett plus|f[öo]rdel|[öo]nskv[äa]rt)"
)


def mark_optional_blocks(text: str) -> str:
    """Linie pod nagłówkiem typu „Meriterande:” / „Von Vorteil:” dostają znacznik „mile widziane”,
    żeby nie liczyły się jako wymóg."""
    out: list[str] = []
    optional = False
    for ln in text.splitlines():
        stripped = ln.strip()
        is_head = bool(stripped) and len(stripped) <= 70 and (stripped.endswith(":") or not stripped.endswith("."))
        if is_head and OPTIONAL_HEAD.search(stripped) and len(stripped.split()) <= 8:
            optional = True
            out.append(ln)
            continue
        if not stripped or REQ_START.search(ln) or SECTION_END.search(ln):
            optional = False
        out.append(f"{ln} (mile widziane)" if optional and stripped else ln)
    return "\n".join(out)


AGE = RX(
    r"(alder|[åa]lder|alter|wiek|age|fylt|fyllt|ukończon)\w*[^\n]{0,25}$|\b(år gammel|år och|jahre alt|lat\b.{0,10}wiek)"
)


def _line(text: str, m: re.Match[str]) -> str:
    start = text.rfind("\n", 0, m.start()) + 1
    end = text.find("\n", m.end())
    return text[start : end if end != -1 else len(text)]


# „Har tidigare erfarenhet av lokalvård, gärna kontorsstädning” – „gärna” dotyczy dopisku po przecinku,
# „(har du fagbrev som kokk er det positivt)” – atut w nawiasie; sam wymóg zostaje (test modeli 21.12.2026)
_ASIDE = re.compile(
    # tylko dopisek warunkowy w nawiasie („(har du fagbrev … er det positivt)”); „(meriterande men inget krav)”
    # zostaje – to on mówi, że całe zdanie jest atutem
    r"\((?:har du|om du|if you|wenn du|hast du|dersom|heb je|als je|jeśli|je[żz]eli)[^()]*\)"
    r"|,\s*(g[äa]rna|gerne|helst|idealerweise|ideally|preferably|bij voorkeur)\b"
    r"(?![^;\n]*(erfar|erfahr|experien|ervaring|do[śs]wiadcz))[^,;(]*",
    re.I,
)


def _core(ln: str) -> str:
    """Linia bez dopisków w nawiasie i bez „, gärna …” – do sprawdzania, czy wymóg jest tylko atutem."""
    return _ASIDE.sub("", ln)


def _required(rx: re.Pattern[str], text: str) -> bool:
    """Czy wzorzec występuje jako wymóg (nie "mile widziane", nie zaprzeczony)."""
    return any(not NICE_OR_NOT.search(_line(text, m)) for m in rx.finditer(text))


def _without_offer(text: str) -> str:
    """Cały tekst bez sekcji „Oferujemy” (benefity)."""
    keep, skip = [], False
    for ln in text.splitlines():
        if OFFER_START.search(ln):
            skip = True
        elif SECTION_END.search(ln) or REQ_START.search(ln):
            skip = False
        if not skip:
            keep.append(ln)
    return "\n".join(keep)


def _have_experience(description: str) -> bool:
    """Jawne „masz doświadczenie” poza sekcją wymagań, bez „mile widziane”, pytań i łagodzących dopisków."""
    text = mark_optional_blocks(_without_offer(description))
    return any(
        not NICE_OR_NOT.search(ln := _core(_line(text, m))) and not EXPERIENCE_SOFT.search(ln) and rx.search(ln)
        for rx in (EXPERIENCE_HAVE, EXPERIENCE_WORKED, EXPERIENCE_SEEK)
        for m in rx.finditer(text)
    )


def extract(title: str, description: str | None) -> Requirements:
    req = mark_optional_blocks(requirements_text(description))
    full = f"{title}\n{req}"
    r = Requirements(no_experience=bool(NO_EXPERIENCE.search(f"{title}\n{description or ''}")))

    def add(label: str, hard: bool = False) -> None:
        if label not in r.labels:
            r.labels.append(label)
        r.hard = r.hard or hard

    if DEGREE_TITLE.search(title):
        add("zawód z dyplomem", True)
    if MANAGER_TITLE.search(title):
        add("stanowisko kierownicze", True)
    if _required(DEGREE, req):
        add("studia", True)
    if _required(TRADE_PAPERS, req):
        add("papiery zawodowe", True)
    if _required(CERTS, full):
        add("uprawnienia", True)
    if _required(HEAVY_LICENCE, full):
        add("prawo jazdy C/CE/D", True)
    if _required(FORKLIFT_CERT, full):
        add("uprawnienia na wózek")
    if _required(VCA, full):
        add("kurs VCA")
    years = [
        y
        for m in YEARS.finditer(req)
        if (y := _years(m)) and 0 < y <= 15 and not NICE_OR_NOT.search(ln := _line(req, m)) and not AGE.search(ln)
    ]
    if not years:  # „1 tot 3 jaar werkervaring” poza sekcją wymagań
        body = _without_offer(description or "")
        years = [
            y
            for m in YEARS.finditer(body)
            if (y := _years(m)) and 0 < y <= 10
            and not NICE_OR_NOT.search(ln := _line(body, m))
            and not AGE.search(ln)
            and YEARS_REQ_MARK.search(ln)
        ]  # fmt: skip
    if years:
        y = max(years)
        add(f"{y} {'rok' if y == 1 else 'lata' if y < 5 else 'lat'} doświadczenia", y >= 2)
        r.experience = True
    elif any(
        not NICE_OR_NOT.search(ln := _core(_line(req, m))) and not EXPERIENCE_SOFT.search(ln)
        for m in EXPERIENCE.finditer(req)
        if EXPERIENCE.search(_core(_line(req, m)))  # wymóg nie tylko w nawiasie / dopisku
    ) and not NO_EXPERIENCE.search(req):
        add("doświadczenie")
        r.experience = True
    elif _have_experience(description or "") and not NO_EXPERIENCE.search(req):
        add("doświadczenie")
        r.experience = True
    for name, pat in LANGS:
        for m in re.finditer(pat, req, re.I):
            window = req[max(0, m.start() - 60) : m.end() + 60]
            if LANG_LEVEL.search(window) and not NICE_OR_NOT.search(_line(req, m)):
                lvl = re.search(r"\b([abc][12])\b", window, re.I)
                add(f"{name} {lvl.group(1).upper()}" if lvl else f"{name} komunikatywny")
                break
    return r
