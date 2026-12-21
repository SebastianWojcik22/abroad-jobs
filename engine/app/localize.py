"""Opis oferty w języku strony + kontrola przed publikacją (python -m app localize).

Dla każdej oferty, która poza opisem przechodzi kontrolę (app.verify), albo jest już zatwierdzona:
1. Przygotowanie (Claude): tytuł, „W skrócie” (1–2 zdania) i sekcje w punktach według szablonu
   (zadania, wymagania, co oferuje pracodawca, ważne informacje). Tylko treść ogłoszenia, bez opisu firmy
   i ogólników, bez danych osób i kontaktów.
2. Kontrola w kodzie: szablon (sekcje, liczba i długość punktów), język strony, brak kontaktów,
   każda liczba z opisu musi stać w ogłoszeniu (model nie może „poprawić” kwoty ani godzin).
3. Kontrola niezależnym zapytaniem (Claude jako kontroler): opis ze źródłem punkt po punkcie
   + stawka odczytana przez nasz system (kwota, waluta, okres, brutto/netto).
4. Błędy z 2. i 3. wracają do kroku 1 jako uwagi; najwyżej MAX_ROUNDS podejść.
Wynik w `jobs.content_tr` = {"src", "<język>": {"title", "summary", "sections", "check"}}; `check.ok` = przeszło.
Kontrola ofert (app.review) zatwierdza tylko oferty z opisem, który przeszedł; klient widzi wyłącznie taki opis.
Zmiana tytułu, opisu albo pola stawki u źródła czyści opis (import), a `src` pilnuje reszty.
Bez klucza ANTHROPIC_API_KEY polecenie tylko liczy, ile ofert czeka.
"""

from __future__ import annotations

import hashlib
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.classify import NOT_ADULT_JOB
from app.lang import TITLE_MAX, foreign_words, pl_title, title_issues, untranslated_head, word_counts
from app.llm import MODEL, call_items

log = logging.getLogger(__name__)

# języki strony (web/locales/<locale>/) -> jak poprosić model o ten język; nowa wersja językowa = nowy wpis
LANGS: dict[str, dict[str, str]] = {"pl": {"write": "po polsku", "name": "polska"}}
SECTIONS = ("duties", "requirements", "offer", "details")  # kolejność na karcie; nagłówki: web/locales content.*
MAX_ITEMS = 8
ITEM_MAX = 200
SUMMARY_MAX = 220
TOTAL_MAX = 2600
TEXT_CHARS = 6000
BATCH = 4
MAX_ROUNDS = 2
MAX_ATTEMPTS = 2  # opis, który nie przeszedł, próbujemy jeszcze raz (z uwagami) w kolejnym przebiegu – łącznie 2 razy
# te kontrole oferty (app.verify) dotyczą samego opisu – nie blokują przygotowania opisu
# (tytuł też: opis przygotowuje nową nazwę stanowiska, która przechodzi kontrolę tytułu)
CONTENT_FAILS = {"no_pl_title", "no_pl_content", "pl_content_failed", "title_not_job", "title_foreign", "title_style"}
TITLE_MSG = {
    "title_not_job": "title: to hasło, pytanie albo zachęta – podaj samą nazwę stanowiska z treści ogłoszenia",
    "title_foreign": "title: obce słowa w tytule – przetłumacz na polski",
    "title_style": f"title: bez stawki, miejscowości, oznaczeń płci i WIELKICH LITER, najwyżej {TITLE_MAX} znaków",
}
NO_ANSWER = "kontroler nie odpowiedział"
# D19 (17.12.2026, właściciel): na razie pełny opis tylko przy prostych pracach (segment basic).
# Przy pracach specjalistycznych (pro) AI wypisuje tylko tytuł i wymagania pracodawcy – reszta (stawka,
# zakwaterowanie, miejsce) jest na karcie z naszych pól. Ta sama kontrola w kodzie i dwie kontrole AI.
REQ_ONLY = "requirements"
REQ_ONLY_SEGMENTS = {"pro"}
REQ_ONLY_DROP = ("offer", "duties", "details", "summary")  # uwagi do sekcji, których w tym trybie nie ma


# 20.12.2026 (właściciel): pieniądze na AI tylko dla ofert, które spełniają cel strony – prosta praca dla osoby
# bez doświadczenia. Pełny opis: prosta praca bez doświadczenia. Same wymagania: prosta praca z doświadczeniem
# oraz specjalista w fachu (kategoria trades) albo z sygnałem prostej pracy w treści (siatka bezpieczeństwa –
# lepiej wydać grosze niż zgubić dobrą ofertę). Specjalista bez takiego sygnału: bez opisu i bez szacunku
# płacy (karta: tytuł, stawka, link).
# Nic nie jest usuwane. AI_SCOPE = False przywraca zasady D19 sprzed tej zmiany.
AI_SCOPE = True
FULL, NO_AI = "full", "none"
TRADE_CATEGORIES = {"trades"}
SIMPLE_SIGNS = re.compile(
    r"(?<!\w)(?:"
    r"bez\s+do[sś]wiadczenia|no\s+(?:prior\s+|previous\s+)?experience|experience\s+(?:is\s+)?not\s+required"
    r"|keine\s+(?:berufs)?erfahrung|ohne\s+(?:berufs)?erfahrung|quereinsteiger\w*|aucune\s+exp[ée]rience"
    r"|sans\s+exp[ée]rience|geen\s+(?:werk)?ervaring|zonder\s+ervaring|ingen\s+(?:krav\s+(?:til|om)\s+)?erfar\w*"
    r"|ingen\s+erfarenhet|uden\s+erfaring|sesong\w*|s[äa]song\w*|saison\w*|seasonal|season\s+\d{4}"
    r"|helfer\w*|hilfskraft|aushilfe|medhjelper|hjelpearbeider|assistent\s+kj[øo]kken|kitchen\s+hand"
    r"|pomocnik\w*|picker|packer|packhouse|order\s*picker|orderpicker|productiemedewerker|magazijnmedewerker"
    r")(?!\w)",
    re.I,
)


def ai_scope(job: dict[str, Any]) -> str:
    """'full' – pełny opis; 'requirements' – tytuł i wymagania; 'none' – bez AI (opis i szacunek płacy)."""
    if NOT_ADULT_JOB.search(job.get("title") or ""):
        return NO_AI  # praktyka, nauka zawodu, praca dyplomowa – nie opisujemy, oferta i tak nie wchodzi na stronę
    if not AI_SCOPE:
        return REQ_ONLY if job.get("segment") in REQ_ONLY_SEGMENTS else FULL
    if job.get("segment") not in REQ_ONLY_SEGMENTS:
        return REQ_ONLY if job.get("experience_level") == "some" else FULL
    if job.get("category") in TRADE_CATEGORIES:
        return REQ_ONLY  # fach (sprzedawca, kierowca, kucharz, elektryk) – dobre dla wyjeżdżających, zostaje jak dotąd
    text = f"{job.get('title') or ''}\n{(job.get('description') or '')[:4000]}"
    return REQ_ONLY if SIMPLE_SIGNS.search(text) else NO_AI


def scope_for(job: dict[str, Any]) -> str | None:
    """'requirements' – oferta dostaje tylko tytuł i wymagania; None – pełny opis."""
    return REQ_ONLY if ai_scope(job) != FULL else None


DRAFT_SYSTEM = (
    "Przygotowujesz ogłoszenia o pracę za granicą dla portalu z ofertami pracy. Odbiorca: osoba z Polski "
    "szukająca pracy za granicą. Pisz {write}.\n"
    "Dla każdej oferty z wejścia zwróć:\n"
    "- title: nazwa stanowiska (kim się pracuje), ustalona z treści ogłoszenia, np. „Kompletowanie zamówień "
    "w magazynie”, „Kierowca kat. C+E”, „Doradca klienta”. Nigdy hasło, pytanie ani cytat z nagłówka "
    "(„Chcesz budować relacje z klientami?” -> „Doradca klienta”). Bez stawki, miejscowości, nazwy agencji, "
    "oznaczeń płci (m/k), wykrzykników i WIELKICH LITER; najwyżej 70 znaków.\n"
    "- summary: 1–2 zdania, najwyżej 180 znaków: na czym polega praca i gdzie + 1–2 najważniejsze warunki. "
    "Bez kwot.\n"
    "- sections: tylko sekcje, które mają treść w ogłoszeniu, w tej kolejności:\n"
    "  duties – zadania na stanowisku;\n"
    "  requirements – wymagania pracodawcy;\n"
    "  offer – co oferuje pracodawca: wynagrodzenie i dodatki dokładnie jak w ogłoszeniu (kwota, waluta, "
    "za godzinę/tydzień/miesiąc, brutto/netto), zakwaterowanie, dojazd, umowa, benefity;\n"
    "  details – ważne informacje praktyczne: miejsce pracy, godziny i zmiany, start, czas trwania, "
    "przebieg rekrutacji.\n"
    "  Każda sekcja to krótkie punkty (do 150 znaków, najwyżej 8 punktów).\n"
    "Zasady:\n"
    "- Tłumacz wiernie. Niczego nie dopisuj, nie zgaduj i nie uogólniaj; czego nie ma w ogłoszeniu – pomiń.\n"
    "- Kwoty, liczby i daty przepisuj dokładnie jak w ogłoszeniu (wolno zmienić tylko zapis, np. przecinek "
    "dziesiętny). Nie przeliczaj walut i nie licz niczego sam.\n"
    "- Pomiń opis firmy (kim jesteśmy, misja, historia), ogólniki, klauzule o danych osobowych, zachęty "
    "i formułki rekrutacyjne. Zostaw samo sedno oferty.\n"
    "- Bez imion i nazwisk, telefonów, e-maili i linków. Zamiast „wyślij CV do Anny” napisz "
    "„Zgłoszenia przez stronę ogłoszenia”.\n"
    "- Bez ocen i słów reklamowych, bez wykrzykników i emoji.\n"
    "- Wszystko w języku strony, także nazwy stanowisk i terminy branżowe (order picker -> kompletowanie "
    "zamówień, reach truck -> wózek wysokiego składowania). Obcy termin wolno dodać tylko w nawiasie po "
    "polskim. Bez zmian zostają tylko nazwy firm, miejscowości, produktów i technologii, uprawnienia (VCA, C+E) "
    "oraz skróty wielkimi literami ze źródła.\n"
    "- Limity są twarde: summary najwyżej 180 znaków, najwyżej 8 punktów w sekcji, punkt najwyżej 150 znaków.\n"
    "- Jeśli oferta ma pole feedback, poprzednia wersja miała te błędy – popraw je wszystkie.\n"
    "- Jeśli oferta ma pole scope = „requirements”: zwróć tylko title, summary jako pusty tekst i jedną sekcję "
    "requirements – wymagania pracodawcy (doświadczenie, wykształcenie, uprawnienia, języki, prawo jazdy, "
    "umiejętności). Innych sekcji nie przygotowuj.\n"
    "Zwróć wynik dla każdego id z wejścia."
)

CHECK_SYSTEM = (
    "Jesteś niezależnym kontrolerem jakości portalu z ofertami pracy. Dla każdej oferty dostajesz ogłoszenie "
    "źródłowe (source), stawkę odczytaną przez nasz system (salary) i przygotowaną wersję {name} (draft). "
    "Porównaj draft ze źródłem punkt po punkcie.\n"
    "Zgłoś problem, gdy:\n"
    "1. draft zawiera coś, czego nie ma w źródle, albo coś, co przeczy źródłu (kwota, waluta, okres, "
    "brutto/netto, zakwaterowanie, umowa, godziny, wymagania, miejsce);\n"
    "2. tytuł nie jest nazwą stanowiska (hasło, pytanie, zachęta, cytat) albo nie oddaje stanowiska ze źródła;\n"
    "3. pominięto ważny fakt ze źródła: wynagrodzenie, zakwaterowanie, dojazd, wymagany język, prawo jazdy "
    "lub uprawnienia, godziny pracy;\n"
    "4. salary nie zgadza się ze źródłem (inna kwota, waluta, okres albo brutto/netto) – napisz to z prefiksem "
    "„salary:”;\n"
    "5. tekst nie jest w języku: {name}, albo zawiera opis firmy, ogólniki, imiona i nazwiska, telefony, "
    "e-maile lub linki, albo zostawia nieprzetłumaczone obce słowa (poza nazwami firm i miejscowości, "
    "uprawnieniami i obcym terminem w nawiasie po polskim).\n"
    "6. salary = „brak stawki w naszym systemie”, a źródło podaje kwotę wynagrodzenia – zgłoś to z prefiksem "
    "„salary:”;\n"
    "7. podano category (branża, według której pokazujemy minimum płacy zamiast stawki), a stanowisko ze źródła "
    "do niej nie należy – zgłoś to z prefiksem „category:”.\n"
    "8. podano occupation (grupa zawodów, według której pokazujemy szacunek płac z urzędu statystycznego zamiast "
    "stawki), a stanowisko ze źródła do niej nie należy – zgłoś to z prefiksem „occupation:”.\n"
    "Nie zgłaszaj różnic stylu ani skrótów, które nie zmieniają sensu. Nie zgłaszaj: nazwy kraju pracy "
    "(country, z naszych danych), skrótów pisanych wielkimi literami ze źródła (np. SWE, RSU, VCA, AWS) "
    "ani nazw firm, produktów i technologii – to nie są obce słowa do tłumaczenia.\n"
    "Każdy problem opisz jednym krótkim zdaniem po polsku, z nazwą pola na początku, np. "
    "„offer: w źródle 15,90 €/h brutto, w drafcie netto”.\n"
    "Jeśli oferta ma pole scope = „requirements”, draft celowo zawiera tylko tytuł i wymagania pracodawcy "
    "(bez podsumowania i innych sekcji): nie zgłaszaj braku zadań, wynagrodzenia, zakwaterowania, warunków ani "
    "podsumowania. Zgłoś za to pominięte ważne wymaganie ze źródła (doświadczenie, wykształcenie, uprawnienia, "
    "język, prawo jazdy) z prefiksem „requirements:”. Pozostałe punkty obowiązują jak zwykle.\n"
    "ok = true tylko wtedy, gdy nie ma żadnego problemu. Zwróć wynik dla każdego id z wejścia."
)

DRAFT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "title": {"type": "string"},
                    "summary": {"type": "string"},
                    "sections": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "k": {"type": "string", "enum": list(SECTIONS)},
                                "items": {"type": "array", "items": {"type": "string"}},
                            },
                            "required": ["k", "items"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["id", "title", "summary", "sections"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}

CHECK_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "ok": {"type": "boolean"},
                    "issues": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["id", "ok", "issues"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}

_WS = re.compile(r"\s+")
_CUR = r"€|£|\$|zł|eur|pln|kr|nok|sek|dkk|chf|gbp|usd"
_MONEY = re.compile(
    rf"\d[\d\s.,]*\s?(?:{_CUR})(?![a-ząćęłńóśźż])|(?:€|£|\$|eur|pln|nok|sek|dkk|chf)\s?\d", re.IGNORECASE
)
# telefon: +48 600 100 200, 06 1234 5678, 0612345678 – ale nie widełki „2 500 - 3 000 €” ani daty
_CONTACT = re.compile(
    r"[\w.+-]+@[\w-]+\.[\w.]+|https?://|www\.|\+\d{1,3}[\s-]?\(?\d[\d\s()-]{6,}\d"
    r"|(?<![\d,.])(?!\d{4}-\d{2}-\d{2}(?!\d))\d{2,4}(?:[ -]\d{2,4}){2,4}(?![\d,.])"
    r"(?!\s?(?:€|zł|eur|pln|kr|nok|sek|dkk|chf))|\b\d{9,}\b",
    re.IGNORECASE,
)
_NUM = re.compile(r"\d+(?:[.,\u0020\u00a0\u202f']\d+)*")
_EMOJI = re.compile("[\U0001f000-\U0001faff☀-➿]")
PER = {"hour": "godz.", "day": "dzień", "week": "tydz.", "month": "mies.", "year": "rok"}


def src_hash(job: dict[str, Any]) -> str:
    raw = f"{job.get('title') or ''}\n{job.get('description') or ''}\n{job.get('salary_raw_text') or ''}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def content_for(job: dict[str, Any], lang: str = "pl") -> dict[str, Any] | None:
    """Opis w danym języku dla obecnej wersji ogłoszenia (także ten, który nie przeszedł kontroli)."""
    tr = job.get("content_tr") or {}
    loc = tr.get(lang)
    return loc if isinstance(loc, dict) and tr.get("src") == src_hash(job) else None


def content_status(job: dict[str, Any], lang: str = "pl") -> str:
    """'ok' – opis przeszedł kontrolę; 'failed' – nie przeszedł; 'missing' – brak albo nieaktualny."""
    loc = content_for(job, lang)
    if loc is None:
        return "missing"
    want = scope_for(job) if "segment" in job else loc.get("scope")
    if loc.get("scope") == REQ_ONLY and want != REQ_ONLY:
        return "missing"  # prosta praca z samymi wymaganiami (zmiana segmentu) – potrzebny pełny opis
    chk = loc.get("check") or {}
    if not chk.get("ok"):
        # pełny opis pracy specjalistycznej, który nie przeszedł: nowe podejście od zera, już tylko z wymaganiami
        return "missing" if want == REQ_ONLY and loc.get("scope") != REQ_ONLY else "failed"
    # do publikacji: kod + dwie niezależne kontrole AI (przy opisie albo pierwsza + ponowna kontrola)
    return "ok" if (chk.get("checks") or 1) >= 2 or (chk.get("rechecks") or 0) >= 1 else "missing"


def _num_forms(tok: str) -> set[str]:
    """Możliwe odczyty liczby: 15,90 / 15.90 -> 15.9; 1,500 -> 1.5 albo 1500; 06 -> 6."""
    out: set[str] = set()
    plain = re.sub(r"[\s\u00a0\u202f']", "", tok)
    for cand in (plain.replace(",", "."), plain.replace(",", "").replace(".", "")):
        if cand.count(".") > 1:
            continue
        try:
            out.add(format(Decimal(cand).normalize(), "f"))
        except InvalidOperation:
            continue
    return out


def _numbers(text: str) -> list[tuple[str, set[str]]]:
    return [(m.group(0), _num_forms(m.group(0))) for m in _NUM.finditer(text or "")]


def _known_numbers(text: str) -> set[str]:
    """Liczby z ogłoszenia: całe zapisy i ich części (01.03.2027 -> też 1, 3, 2027; 06:00 -> 6, 0)."""
    known: set[str] = set()
    for tok, forms in _numbers(text):
        known |= forms
        for part in re.split(r"[.,\s\u00a0\u202f']", tok):
            if part:
                known |= _num_forms(part)
    return known


def _texts(draft: dict[str, Any]) -> list[str]:
    return [draft.get("title") or "", draft.get("summary") or ""] + [
        it for sec in draft.get("sections") or [] for it in sec.get("items") or []
    ]


def clean_draft(raw: dict[str, Any], scope: str | None = None) -> dict[str, Any]:
    """Porządek po modelu: białe znaki, cudzysłowy, puste punkty, sekcje w kolejności szablonu.
    scope='requirements': tylko tytuł i wymagania (nadmiar od modelu obcinamy w kodzie, bez kolejnej rundy)."""

    def c(s: Any) -> str:
        return _WS.sub(" ", str(s or "")).strip().strip("\"'„”").strip()

    secs: dict[str, list[str]] = {}
    for sec in raw.get("sections") or []:
        k = sec.get("k")
        if k in SECTIONS and k not in secs:
            secs[k] = [c(x).lstrip("•-–* ").strip() for x in sec.get("items") or [] if c(x)]
    keep = ("requirements",) if scope == REQ_ONLY else SECTIONS
    out = {
        "title": c(raw.get("title")),
        "summary": "" if scope == REQ_ONLY else _fit_summary(c(raw.get("summary"))),
        # nadmiarowe punkty (model bywa gadatliwy) obcinamy w kodzie zamiast płacić za kolejną rundę;
        # brak punktu nie wprowadza w błąd, a pominięcie stawki i tak wyłapie kontrola
        "sections": [{"k": k, "items": secs[k][:MAX_ITEMS]} for k in keep if secs.get(k)],
    }
    return out | ({"scope": REQ_ONLY} if scope == REQ_ONLY else {})


def _fit_summary(text: str) -> str:
    """„W skrócie” dłuższe niż limit: do końca ostatniego pełnego zdania w limicie (bez ucinania w pół zdania)."""
    if len(text) <= SUMMARY_MAX:
        return text
    cut = max((m.end() for m in re.finditer(r"[.!?](?=\s|$)", text[: SUMMARY_MAX + 1])), default=0)
    return text[:cut].strip() if cut >= 20 else text


def draft_issues(job: dict[str, Any], draft: dict[str, Any], lang: str = "pl") -> list[str]:
    """Kontrola w kodzie: szablon, język, kontakty, liczby spoza ogłoszenia. Pusta lista = OK."""
    issues: list[str] = []
    title, summary, secs = draft["title"], draft["summary"], draft["sections"]
    short = draft.get("scope") == REQ_ONLY  # praca specjalistyczna: tylko tytuł i wymagania (D19)
    if len(title) < 3:
        issues.append("title: tytuł pusty")
    issues += [TITLE_MSG[c] for c in title_issues(title)]
    if "title_foreign" not in title_issues(title) and untranslated_head(
        title, job.get("title") or "", job.get("description")
    ):
        issues.append(TITLE_MSG["title_foreign"])
    if short:
        if summary:
            issues.append("summary: przy pracy specjalistycznej bez „W skrócie” – tylko wymagania")
        if any(sec["k"] != "requirements" for sec in secs):
            issues.append("sections: przy pracy specjalistycznej tylko wymagania pracodawcy")
    elif not 20 <= len(summary) <= SUMMARY_MAX:
        issues.append(f"summary: „W skrócie” musi mieć 20–{SUMMARY_MAX} znaków")
    elif m := _MONEY.search(summary):
        issues.append(f"summary: bez kwot („{m.group(0).strip()}”) – stawka jest na karcie osobno")
    if not secs and not short:  # ogłoszenie bez wymagań: sam tytuł, kontroler sprawdza, czy niczego nie pominięto
        issues.append("sections: brak sekcji z treścią ogłoszenia")
    for sec in secs:
        if len(sec["items"]) > MAX_ITEMS:
            issues.append(f"{sec['k']}: najwyżej {MAX_ITEMS} punktów")
        if any(len(x) > ITEM_MAX for x in sec["items"]):
            issues.append(f"{sec['k']}: punkt dłuższy niż {ITEM_MAX} znaków – skróć")
    texts = _texts(draft)
    if sum(len(t) for t in texts) > TOTAL_MAX:
        issues.append("sections: opis za długi – zostaw samo sedno")
    joined = "\n".join(texts)
    if m := _CONTACT.search(joined):
        issues.append(f"kontakty: usuń e-maile, telefony i linki („{m.group(0).strip()}”)")
    if _EMOJI.search(joined):
        issues.append("styl: bez emoji")
    if lang == "pl":
        pl, other = word_counts(joined)
        if other >= 3 and other >= pl:
            issues.append("język: tekst nie jest po polsku")
        else:
            body = "\n".join(texts[1:])
            bad = foreign_words(body, skip_parens=True)
            if bad:
                issues.append(
                    "język: obce słowa " + ", ".join(f"„{w}”" for w in bad[:6]) + " – przetłumacz na polski "
                    "(obcy termin wolno zostawić w nawiasie po polskim)"
                )
    source = f"{job.get('title') or ''}\n{job.get('description') or ''}\n{job.get('salary_raw_text') or ''}"
    known = _known_numbers(source)

    def parts_known(tok: str) -> bool:  # 21.12.2026 przy „2026-12-21” w źródle: każda część jest w ogłoszeniu
        parts = [p for p in re.split(r"[.,\s\u00a0\u202f']", tok) if p]
        return len(parts) > 1 and all(_num_forms(p) & known for p in parts)

    missing = sorted({tok for tok, forms in _numbers(joined) if forms and not forms & known and not parts_known(tok)})
    if missing:
        issues.append(
            "liczby: " + ", ".join(missing[:6]) + " – nie ma ich w ogłoszeniu; przepisz dokładnie jak w źródle "
            "albo usuń"
        )
    return issues


def system_issue(job: dict[str, Any], issue: str) -> bool:
    """Uwaga kontrolera, której nie poprawi nowy opis: zła branża, grupa zawodu albo nasz odczyt stawki.
    Taki opis nie jest pisany ponownie (to błąd danych, nie tekstu) – oferta czeka w panelu."""
    low = issue.strip().lower()
    if low.startswith("occupation:") or (low.startswith("category:") and not job.get("occupation")):
        return True
    # „system podaje tylko dolną granicę…”, „w systemie brak stawki” – błąd odczytu stawki, nie opisu
    return low.startswith("salary:") and (job.get("salary_min") is None or "system" in low)


def salary_text(job: dict[str, Any]) -> str:
    """Stawka z naszego systemu w czytelnej postaci – do porównania przez kontrolera."""
    smin, smax, cur = job.get("salary_min"), job.get("salary_max"), job.get("salary_currency")
    if smin is None or not cur:
        return "brak stawki w naszym systemie"
    amount = f"{smin}" if smax in (None, smin) else f"{smin}–{smax}"
    kind = {"gross": "brutto", "net": "netto"}.get(job.get("salary_type") or "", "brutto/netto nieznane")
    return f"{amount} {cur} za {PER.get(job.get('salary_period') or '', job.get('salary_period') or '?')}, {kind}"


def draft_batch(client, jobs: list[dict[str, Any]], feedback: dict[str, list[str]], lang: str, usage) -> dict:
    payload = []
    scopes: dict[str, str | None] = {}
    for j in jobs:
        jid, scope = str(j["id"]), scope_for(j)
        scopes[jid] = scope
        item: dict[str, Any] = {
            "id": jid,
            "title": j["title"],
            "country": j.get("country"),
            "text": (j.get("description") or "")[:TEXT_CHARS],
        }
        if scope:
            item["scope"] = scope
        if j.get("salary_raw_text"):
            item["salary_field"] = j["salary_raw_text"]
        fb = feedback.get(jid) or []
        if scope == REQ_ONLY:  # uwagi do sekcji, których w tym trybie nie piszemy, tylko by myliły
            fb = [x for x in fb if not x.strip().lower().startswith(REQ_ONLY_DROP)]
        if fb:
            item["feedback"] = fb
        payload.append(item)
    system = DRAFT_SYSTEM.format(**LANGS[lang])
    items = call_items(
        client, system, payload, DRAFT_SCHEMA, max_tokens=8000, what="Opisy ofert", usage=usage, thinking=False
    )
    ids = {p["id"] for p in payload}
    return {it["id"]: clean_draft(it, scopes[it["id"]]) for it in items if it.get("id") in ids}


# branże z app.classify – nazwy dla kontrolera (minimum płacy dla ofert bez stawki zależy od branży)
CATEGORY_NAMES = {
    "warehouse": "magazyn",
    "production": "produkcja",
    "harvest": "zbiory i farmy",
    "fish": "przetwórstwo ryb",
    "hospitality": "hotele i gastronomia",
    "cleaning": "sprzątanie",
    "construction": "budowa",
    "transport": "transport",
    "care": "opieka",
    "other": "dowolna branża (ustawowe minimum w kraju)",
}

SECOND_CHECK = (
    "\nTo druga, niezależna kontrola tej samej wersji. Nie ufaj poprzedniej. Sprawdź szczególnie: każdą kwotę, "
    "walutę, okres i brutto/netto; czy tytuł jest nazwą stanowiska; czy nie ma obcych słów i niczego dopisanego."
)


def check_batch(
    client, pairs: list[tuple[dict[str, Any], dict[str, Any]]], lang: str, usage, second: bool = False
) -> dict:
    payload = [
        {
            "id": str(j["id"]),
            "source": {
                "title": j["title"],
                "text": (j.get("description") or "")[:TEXT_CHARS],
                "salary_field": j.get("salary_raw_text"),
            },
            "salary": salary_text(j),
            "country": j.get("country"),
            "draft": {k: v for k, v in d.items() if k != "scope"},
        }
        | ({"scope": REQ_ONLY} if d.get("scope") == REQ_ONLY else {})
        | (
            {"category": CATEGORY_NAMES.get(j.get("category") or "", j.get("category"))}
            if j.get("salary_min") is None and j.get("category") and not j.get("occupation")
            else {}
        )
        | (
            {"occupation": (j.get("occupation_check") or {}).get("label") or j["occupation"]}
            if j.get("salary_min") is None and j.get("occupation")
            else {}
        )
        for j, d in pairs
    ]
    system = CHECK_SYSTEM.format(**LANGS[lang]) + (SECOND_CHECK if second else "")
    items = call_items(client, system, payload, CHECK_SCHEMA, max_tokens=6000, what="Kontrola opisów", usage=usage)
    ids = {p["id"] for p in payload}
    out: dict[str, list[str]] = {}
    for it in items:
        if it.get("id") not in ids:
            continue
        issues = [_WS.sub(" ", str(x)).strip() for x in it.get("issues") or [] if str(x).strip()]
        if not it.get("ok") and not issues:
            issues = ["kontroler odrzucił opis bez podania powodu"]
        out[it["id"]] = [] if it.get("ok") and not issues else issues
    return out


@dataclass
class LocalizeResult:
    waiting: int = 0  # ile ofert czeka na opis (przed limitem)
    passed: int = 0
    failed: int = 0  # nie przeszły kontroli po MAX_ROUNDS podejściach (widać w panelu)
    skipped: int = 0  # brak odpowiedzi API – spróbujemy następnym razem
    rounds: int = 0
    usage: dict[str, int] = field(default_factory=dict)
    items: list[dict[str, Any]] = field(default_factory=list)  # podgląd: oferty z błędami
    titles_synced: int = 0  # tytuły przepisane z opisów, które już przeszły kontrolę (bez API)

    def stats(self) -> dict[str, Any]:
        return {
            "waiting": self.waiting,
            "passed": self.passed,
            "failed": self.failed,
            "skipped": self.skipped,
            "rounds": self.rounds,
            "usage": self.usage,
            "titles_synced": self.titles_synced,
        }


def _candidates(cur, lang: str, country: str | None = None) -> list[dict[str, Any]]:
    """Najpierw nowe oferty, które poza opisem są gotowe do publikacji, potem zatwierdzone bez opisu."""
    from app.review import JOB_COLS, duplicate_ids, load_context
    from app.verify import check_job

    ctx = load_context(cur)
    cur.execute(
        f"select {JOB_COLS} from public.jobs where review_status in ('pending', 'approved')"
        " and (%s::text is null or country = %s) order by published_at desc nulls last",
        (country, country),
    )
    rows = cur.fetchall()
    dups = duplicate_ids(rows)
    new, old, retry = [], [], []
    for j in rows:
        st = content_status(j, lang)
        if st == "ok" or str(j["id"]) in dups or ai_scope(j) == NO_AI:
            continue
        chk = (content_for(j, lang) or {}).get("check", {})
        if st == "failed" and (
            chk.get("attempts", 1) >= MAX_ATTEMPTS or any(system_issue(j, x) for x in chk.get("issues") or [])
        ):
            continue  # trzy próby nie wyszły – zostaje do ręcznej oceny w panelu
        if j["review_status"] == "pending":
            prev = (j.get("check_result") or {}).get("fails") or []
            other = [f for f in check_job(j, ctx) if f not in CONTENT_FAILS]
            if j["review_manual"] or other or "spot_salary_missing" in prev:
                continue
        (retry if st == "failed" else new if j["review_status"] == "pending" else old).append(j)
    skipped = sum(1 for j in rows if ai_scope(j) == NO_AI and content_status(j, lang) != "ok")
    log.info("opisy: %d specjalistów bez opisu AI (zasada 20.12.2026: AI tylko dla prostych prac)", skipped)
    for group in (new, old, retry):  # proste prace przed specjalistycznymi (D19), dalej od najnowszych
        group.sort(key=lambda j: j.get("segment") in REQ_ONLY_SEGMENTS)
    return new + old + retry


def sync_titles(cur) -> int:
    """Tytuł na stronie = tytuł z opisu, który przeszedł kontrolę (bez API; także dla opisów sprzed tej zasady)."""
    from psycopg.types.json import Jsonb

    cur.execute(
        "select id, title, description, salary_raw_text, title_tr, content_tr from public.jobs"
        " where review_status in ('pending', 'approved') and content_tr is not null"
    )
    n = 0
    for j in cur.fetchall():
        loc = content_for(j, "pl")
        if not loc or not (loc.get("check") or {}).get("ok"):
            continue
        t = loc.get("title") or ""
        if len(t) < 3 or title_issues(t) or untranslated_head(t, j["title"]) or t == pl_title(j):
            continue
        at = (loc.get("check") or {}).get("at")
        tr = {"pl": t, "src": j["title"], "by": f"{MODEL}+check", "at": at}
        cur.execute("update public.jobs set title_tr = %s where id = %s", (Jsonb(tr), j["id"]))
        n += 1
    return n


@dataclass
class RecheckResult:
    checked: int = 0
    still_ok: int = 0
    failed: int = 0  # kontroler znalazł błąd w opisie, który już był na stronie -> oferta wraca do przejrzenia
    skipped: int = 0
    usage: dict[str, int] = field(default_factory=dict)
    items: list[dict[str, Any]] = field(default_factory=list)

    def stats(self) -> dict[str, Any]:
        return {
            "checked": self.checked,
            "still_ok": self.still_ok,
            "failed": self.failed,
            "skipped": self.skipped,
            "usage": self.usage,
        }


def recheck_jobs(conn, client=None, limit: int = 100, apply: bool = True, lang: str = "pl") -> RecheckResult:
    """Ponowna kontrola opisów, które już przeszły: kod + niezależny kontroler jeszcze raz, od najdawniej sprawdzonych.

    Przy ~100 ofertach na przebieg każdy opis na stronie jest sprawdzany ponownie co kilkanaście dni.
    Błąd -> check.ok = false (oferta wraca do przejrzenia przy kontroli ofert, opis powstaje od nowa z uwagami).
    """
    import psycopg
    from psycopg.types.json import Jsonb

    res = RecheckResult()
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(
            "select id, title, description, country, category, segment, salary_min, salary_max, salary_currency,"
            " salary_period, salary_type, salary_raw_text, content_tr from public.jobs"
            " where review_status = 'approved' and content_tr is not null"
        )
        rows = [j for j in cur.fetchall() if content_status(j, lang) == "ok"]
        conn.commit()  # bez otwartej transakcji w czasie zapytań do Claude/stron (blokowałaby migracje bazy)

        def last(j: dict[str, Any]) -> str:
            chk = content_for(j, lang)["check"]  # type: ignore[index]
            return chk.get("rechecked_at") or chk.get("at") or ""

        rows.sort(key=last)
        rows = rows[:limit]
        res.checked = len(rows)
        if client is None or not apply:
            conn.rollback()
            return res
        found: dict[str, list[str]] = {}
        to_ai = []
        for j in rows:
            loc = content_for(j, lang) or {}
            code = draft_issues(j, loc, lang)
            if code:
                found[str(j["id"])] = code
            else:
                to_ai.append((j, {k: loc[k] for k in ("title", "summary", "sections", "scope") if k in loc}))
        got, _down = _parallel(lambda b, u: check_batch(client, b, lang, u), _batches(to_ai, BATCH), res, client)
        found.update(got)
        at = datetime.now(UTC).isoformat(timespec="seconds")
        for j in rows:
            jid = str(j["id"])
            if jid not in found:
                res.skipped += 1
                continue
            tr = dict(j["content_tr"])
            loc = dict(tr[lang])
            chk = dict(loc.get("check") or {})
            chk["rechecked_at"] = at
            chk["rechecks"] = int(chk.get("rechecks", 0)) + 1
            if found[jid]:
                chk.update(ok=False, issues=found[jid], failed_on="recheck")
                res.failed += 1
                if len(res.items) < 40:
                    res.items.append({"id": jid, "title": (j["title"] or "")[:120], "issues": found[jid]})
            else:
                res.still_ok += 1
            loc["check"] = chk
            tr[lang] = loc
            cur.execute("update public.jobs set content_tr = %s where id = %s", (Jsonb(tr), j["id"]))
        conn.commit()
    return res


WORKERS = 4  # równoległe zapytania do API
CHUNK = 100  # ofert na partię opisów; po każdej partii zapis do bazy


def _parallel(fn, batches, res, client=None) -> tuple[dict, bool]:
    """fn(batch, usage) dla paczek równolegle; zwraca (połączone wyniki, czy API przestało odpowiadać).

    W trybie Batch (D23) wszystkie paczki kroku idą naraz, więc trafiają do jednej paczki Batch API.
    """
    import anthropic

    from app.llm import workers

    out: dict = {}
    down = False

    def one(b):
        u: dict[str, int] = {}
        try:
            return fn(b, u), u, False
        except (anthropic.APIStatusError, anthropic.APIConnectionError) as e:
            log.error("Claude: błąd API: %s", e)
            return {}, u, True

    with ThreadPoolExecutor(max_workers=workers(client, len(batches), WORKERS)) as ex:
        for got, u, err in ex.map(one, batches):
            out.update(got)
            down = down or err
            for k, v in u.items():
                res.usage[k] = res.usage.get(k, 0) + v
    return out, down


def _batches(xs: list[Any], n: int) -> list[list[Any]]:
    return [xs[i : i + n] for i in range(0, len(xs), n)]


def localize_jobs(
    conn, client=None, limit: int = 300, apply: bool = True, lang: str = "pl", country: str | None = None
) -> LocalizeResult:
    import psycopg

    res = LocalizeResult()
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        if apply and lang == "pl":
            res.titles_synced = sync_titles(cur)
        todo = _candidates(cur, lang, country)
        res.waiting = len(todo)
        todo = todo[:limit]
        if client is None or not apply:
            res.items = [{"id": str(j["id"]), "title": j["title"], "status": j["review_status"]} for j in todo[:20]]
            conn.rollback()
            return res
        conn.commit()  # bez otwartej transakcji w czasie zapytań do Claude/stron (blokowałaby migracje bazy)

        # partiami z zapisem po każdej: przerwany przebieg (limit czasu GitHuba 6 h) nie traci gotowych opisów
        # Batch: cała porcja naraz (każda runda to jedna paczka Batch, czekanie kilka minut na rundę)
        parts = _batches(todo, len(todo) if getattr(client, "batch", False) else CHUNK)
        for i, part in enumerate(parts):
            if _localize_part(conn, cur, client, part, lang, res):
                res.skipped += sum(len(x) for x in parts[i + 1 :])  # API nie odpowiada – reszta w następnym przebiegu
                break
    return res


def _localize_part(conn, cur, client, todo: list[dict[str, Any]], lang: str, res: LocalizeResult) -> bool:
    """Opisy i kontrola jednej partii ofert z zapisem na końcu; zwraca True, gdy API przestało odpowiadać."""
    from psycopg.types.json import Jsonb

    drafts: dict[str, dict[str, Any]] = {}
    issues: dict[str, list[str]] = {}
    rounds: dict[str, int] = {}
    attempts: dict[str, int] = {}
    for j in todo:  # ponowna próba: zaczynamy od uwag z poprzedniej
        loc = content_for(j, lang) or {}
        # poprzedni opis w innym trybie (pełny opis pracy specjalistycznej) – nowy tryb liczy próby od zera
        prev = (loc.get("check") or {}) if loc.get("scope") == scope_for(j) else {}
        attempts[str(j["id"])] = int(prev.get("attempts", 1 if prev else 0)) + 1
        if prev.get("issues"):
            issues[str(j["id"])] = list(prev["issues"])
    left = list(todo)
    api_down = False
    for rnd in range(1, MAX_ROUNDS + 1):
        if not left or api_down:
            break
        res.rounds = max(res.rounds, rnd)
        feedback = {str(j["id"]): [x for x in issues.get(str(j["id"]), []) if x != NO_ANSWER] for j in left}
        got, down = _parallel(
            lambda b, u, fb=feedback: draft_batch(client, b, fb, lang, u), _batches(left, BATCH), res, client
        )
        api_down = api_down or down
        to_check = []
        for j in left:
            jid = str(j["id"])
            if jid not in got:
                continue
            rounds[jid] = rnd
            drafts[jid] = got[jid]
            issues[jid] = draft_issues(j, got[jid], lang)
            if not issues[jid]:
                to_check.append((j, got[jid]))
        # dwie niezależne kontrole AI: druga tylko dla opisów, które przeszły pierwszą
        for second in (False, True):
            if api_down or not to_check:
                break
            checked, down = _parallel(
                lambda b, u, second=second: check_batch(client, b, lang, u, second=second),
                _batches(to_check, BATCH),
                res,
                client,
            )
            api_down = api_down or down
            for j, _ in to_check:
                issues[str(j["id"])] = checked.get(str(j["id"]), [NO_ANSWER])
            to_check = [(j, d) for j, d in to_check if not issues[str(j["id"])]]
        left = [j for j in left if str(j["id"]) in drafts and issues.get(str(j["id"]))]

    at = datetime.now(UTC).isoformat(timespec="seconds")
    for j in todo:
        jid = str(j["id"])
        if jid not in drafts or issues.get(jid) == [NO_ANSWER]:
            res.skipped += 1  # brak odpowiedzi – bez zapisu, następny przebieg spróbuje znowu
            continue
        ok = not issues.get(jid)
        # błąd po naszej stronie (zła branża, stawka w ogłoszeniu, której system nie odczytał) –
        # nowy opis tego nie naprawi, więc bez kolejnych prób (wraca, gdy zmieni się ogłoszenie)
        system = not ok and any(system_issue(j, x) for x in issues.get(jid, []))
        check = {
            "ok": ok,
            "issues": issues.get(jid, []),
            "rounds": rounds[jid],
            "attempts": MAX_ATTEMPTS if system else attempts[jid],
            "checks": 2 if ok else None,
            "by": MODEL,
            "at": at,
        }
        loc = {**drafts[jid], "check": check}
        h = src_hash(j)
        old = j.get("content_tr") or {}
        tr = {**(old if old.get("src") == h else {}), "src": h, lang: loc}
        cur.execute("update public.jobs set content_tr = %s where id = %s", (Jsonb(tr), j["id"]))
        if ok and lang == "pl" and loc["title"] != pl_title(j):
            # tytuł na stronie = nazwa stanowiska z opisu, który przeszedł kontrolę (też dla polskich ogłoszeń)
            title_tr = {"pl": loc["title"], "src": j["title"], "by": f"{MODEL}+check", "at": at}
            cur.execute("update public.jobs set title_tr = %s where id = %s", (Jsonb(title_tr), j["id"]))
        if ok:
            res.passed += 1
        else:
            res.failed += 1
            if len(res.items) < 40:
                res.items.append({"id": jid, "title": (j["title"] or "")[:120], "issues": check["issues"]})
    conn.commit()
    return api_down
