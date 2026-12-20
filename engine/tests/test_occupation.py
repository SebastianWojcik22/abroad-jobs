import json
from decimal import Decimal
from types import SimpleNamespace

from app.occupation import NONE, classify, decide
from app.verify import CheckContext, check_job, estimate_for

GROUPS = {"91": "Reinigungspersonal und Hilfskräfte", "93": "Hilfsarbeiter im Bau", "25": "Spezialisten in der IKT"}


class FakeClaude:
    """Pierwsza klasyfikacja: a->93, b->91; druga (z dopiskiem „niezależna”): a->93, b->25, c: kod spoza listy."""

    def __init__(self):
        self.messages = self
        self.systems = []

    def create(self, **kw):
        self.systems.append(kw["system"])
        second = "niezależna" in kw["system"]
        ids = [p["id"] for p in json.loads(kw["messages"][0]["content"])]
        codes = {"a": "93", "b": "25" if second else "91", "c": "99" if second else NONE}
        items = [{"id": i, "code": codes[i]} for i in ids]
        block = SimpleNamespace(type="text", text=json.dumps({"items": items}))
        return SimpleNamespace(content=[block], stop_reason="end_turn", _request_id="r", usage=None)


def test_decide_needs_agreement():
    assert decide("93", "93") == "93"
    assert decide("93", "91") is None
    assert decide(NONE, NONE) is None
    assert decide(None, "93") is None


def test_classify_two_independent_passes():
    client = FakeClaude()
    jobs = [{"id": x, "title": "t", "description": "d"} for x in "abc"]
    first = classify(client, jobs, GROUPS, {}, second=False)
    second = classify(client, jobs, GROUPS, {}, second=True)
    assert first == {"a": "93", "b": "91", "c": NONE}
    assert second == {"a": "93", "b": "25"}  # kod spoza listy odrzucony
    assert "niezależna" not in client.systems[0] and "niezależna" in client.systems[1]
    assert decide(first["a"], second["a"]) == "93"
    assert decide(first["b"], second["b"]) is None


CTX = CheckContext(
    wage_estimates={
        ("CH", "", "93"): (Decimal("4821"), Decimal("5541"), "CHF", "month"),
        ("CH", "ZH", "93"): (Decimal("4929"), Decimal("5700"), "CHF", "month"),
    }
)


def test_estimate_region_then_country():
    assert estimate_for({"country": "CH", "region": "ZH", "occupation": "93"}, CTX)[0] == Decimal("4929")
    assert estimate_for({"country": "CH", "region": "TI", "occupation": "93"}, CTX)[0] == Decimal("4821")
    assert estimate_for({"country": "CH", "region": "ZH", "occupation": None}, CTX) is None


def test_no_salary_passes_with_estimate_only_with_occupation():
    job = {"title": "Bauarbeiter", "country": "CH", "category": "other", "region": "ZH", "city": "Zürich"}
    assert "no_salary" in check_job(job, CTX)
    assert "no_salary" not in check_job({**job, "occupation": "93"}, CTX)


def test_three_digit_codes_and_country_list_only():
    """SE: kody SSYK 3-cyfrowe; Claude dostaje tylko listę kraju oferty, kod innego kraju odpada."""

    class Fake(FakeClaude):
        def create(self, **kw):
            self.systems.append(kw["system"])
            ids = [p["id"] for p in json.loads(kw["messages"][0]["content"])]
            items = [{"id": i, "code": {"a": "911", "b": "91"}[i]} for i in ids]
            block = SimpleNamespace(type="text", text=json.dumps({"items": items}))
            return SimpleNamespace(content=[block], stop_reason="end_turn", _request_id="r", usage=None)

    se = {"911": "Städare och hemservicepersonal m.fl.", "941": "Snabbmatspersonal, köks- och restaurangbiträden m.fl."}
    client = Fake()
    out = classify(client, [{"id": x, "title": "Städare", "description": ""} for x in "ab"], se, {}, second=False)
    assert out == {"a": "911"}
    assert "911: Städare" in client.systems[0] and "Reinigungspersonal" not in client.systems[0]
    assert "CH-ISCO" not in client.systems[0]


def test_part_time_gets_no_full_time_estimate():
    job = {"country": "CH", "region": "ZH", "occupation": "93", "facts": {"schedule": [{"k": "part"}]}}
    assert estimate_for(job, CTX) is None
    job["facts"] = {"schedule": [{"k": "full"}]}
    assert estimate_for(job, CTX)[0] == Decimal("4929")


def test_occupation_group_decides_specialist_section():
    from app.classify import place

    # niemiecki tytuł bez słów z listy, ale grupa 23 (nauczyciele) -> Specjaliści
    assert place("Gebärdensprachlehrer/in", "some", "other", "23")[:3] == ("pro", "specialist", "education")
    assert place("Teamleiter Blumen", "some", "other", "14")[0] == "pro"
    assert place("Städare", "none", "cleaning", "911")[0] == "basic"
    assert place("Städare", "none", "cleaning", None)[0] == "basic"
    # polski tytuł łapie fachowca, gdy oryginał nie pasuje
    seg, level, cat, _ = place("[DACH MAG] Reliability Schicht", "some", "production", None, "Technik niezawodności")
    assert (seg, level, cat) == ("pro", "specialist", "trades")


def test_audit_14_12_placement_from_polish_title():
    """Audyt wszystkich ofert 14.12.2026: obce tytuły w złych sekcjach/branżach – decyduje polski tytuł."""
    from app.classify import classify_full, place

    def put(pl: str) -> tuple:
        lvl, cat, _ = classify_full("x", "", None, title_pl=pl)
        return place("x", lvl, cat, None, pl)[:3]

    assert put("Nauczyciel języka migowego") == ("pro", "specialist", "education")
    assert put("Lekarz instytucjonalny") == ("pro", "specialist", "health")
    assert put("Konsultant wsparcia IT (First Line)") == ("pro", "specialist", "it")
    assert put("Kierownik restauracji") == ("pro", "specialist", "management")
    assert put("Malarz budowlany")[0] == "pro"
    assert put("Kierowca autobusu")[0] == "pro"
    assert put("Sprzątacz domów")[:2] == ("basic", "none")
    assert put("Magazynier")[0] == "basic"
    assert put("Sprzedawca przy ladzie mięsa") == ("basic", "none", "other")
    assert put("Asystent kuchni w przedszkolu (20%)")[2] == "hospitality"


def test_audit_14_12_second_pass_categories():
    """Druga runda audytu 14.12: przegląd wszystkich 292 przesunięć – błędy złapane i naprawione regułą."""
    from app.classify import classify_full, place

    cases = {
        "Pomoc w gospodarstwie domowym": "cleaning",
        "Sprzątanie w gospodarstwie wynajmowanym na nocleg": "cleaning",
        "Opiekun zwierząt w chlewni hodowlanej": "harvest",
        "Opiekun koni": "harvest",
        "Zmywacz w kuchni zbiorowego żywienia": "hospitality",
        "Pracownik działu sprzątania (housekeeping)": "cleaning",
        "Pracownik działu technicznego magazynu": "warehouse",
        "Osoba odpowiedzialna za dział kwiatów i pracę na kasie": "other",
        "Zastępstwo w mieszkaniach wspomaganych dla osób z demencją": "care",
        "Kierowca wózka widłowego": "warehouse",
    }
    for t, cat in cases.items():
        assert classify_full(t, None, None, title_pl=t)[1] == cat, t
    for t in ("Masarz / pomocnik rzeźnika", "Kamieniarz lub pomocnik kamieniarza", "Pomocnik kuchenny, piekarz pizzy"):
        lv, cat, _ = classify_full(t, None, None, title_pl=t)
        assert place(t, lv, cat, None, t)[0] == "basic", t
    t = "Koordynator zespołu sprzątającego"
    lv, cat, _ = classify_full(t, None, None, title_pl=t)
    assert place(t, lv, cat, None, t)[2] == "management"


def test_audit_14_12_requirements_titles_sections():
    """Audyt 14.12 (stawki, doświadczenie, wymagania): poziom z polskich wymagań, nieprzetłumaczone tytuły."""
    from app.classify import classify_full, place, required_skill
    from app.lang import untranslated_head

    assert required_skill(["Kilkuletnie doświadczenie jako operator wózka wysokiego składowania"])
    assert required_skill(["Ważne uprawnienia na wózek widłowy (heftruck)"])
    assert required_skill(["doświadczenie"])
    assert not required_skill(["Doświadczenie w sprzątaniu jest atutem, ale nie wymogiem"])
    assert not required_skill(["Nie wymagane doświadczenie ani uprawnienia na wózki magazynowe"])
    assert not required_skill(["Uprawnienia na wózki EPT/OPT (jeśli ich nie masz, zostaniesz przeszkolony)."])
    assert not required_skill(["Prawo jazdy kat. B"])

    assert untranslated_head("Butikschef", "Butikschef") == "Butikschef"
    assert untranslated_head("Sykepleier w omsorgsboligach", "Sykepleier")
    assert untranslated_head("Overlege w onkologii", "Overlege i Onkologi - bli med")
    assert untranslated_head("Pielęgniarka", "Sykepleier") is None
    assert untranslated_head("Operator CNC", "CNC Operator") is None
    assert untranslated_head("Barista", "Barista") is None
    assert untranslated_head("Pracownik produkcji", "Pracownik produkcji") is None

    for t, pl, seg, cat in [
        (
            "ORDER PICKER K/M Z OBSŁUGĄ WÓZKA EPT – LIDL HR & KOEL",
            "Zbieracz zamówień z obsługą wózka EPT",
            "basic",
            None,
        ),
        ("Praca tapeciarz specjalista okładzin ściennych Emstek Niemcy", "Tapeciarz", "pro", "trades"),
    ]:
        lv, c, _ = classify_full(t, None, None, title_pl=pl)
        got = place(t, lv, c, None, pl)
        assert got[0] == seg, (t, got)
        if cat:
            assert got[2] == cat, (t, got)


def test_audit_14_12_round3_categories_and_open_applications():
    """Audyt 14.12, runda 3: kategorie z polskiego tytułu, specjaliści po angielsku, zgłoszenia „na zapas”."""
    from app.classify import classify_full, place
    from app.lang import title_issues

    cases = {
        "Strażnik więzienny w areszcie w Göteborgu": ("basic", "other"),
        "Monter urządzeń wentylacyjnych": ("basic", "construction"),
        "Robotnik leśny do czyszczenia młodników 2027": ("basic", "harvest"),
        "Pracownik utrzymania taboru kolejowego": ("basic", "production"),
        "Pracownik pakowania przemysłowego – skrzynie transportowe": ("basic", "production"),
        "Lead Solution Consultant – Chemia i energetyka": ("pro", "office"),
        "Starszy partner ds. usług regionalnych": ("pro", "office"),
        "Kierowca dostawczy kat. B": ("basic", "transport"),
    }
    for t, (seg, cat) in cases.items():
        lv, c, _ = classify_full(t, None, None, title_pl=t)
        assert place(t, lv, c, None, t)[0::2] == (seg, cat), t
    assert "title_not_job" in title_issues("Otwarta aplikacja")
    assert "title_not_job" in title_issues("Doświadczony inżynier (spontaniczna aplikacja)")


def test_audit_14_12_generic_titles_are_not_specialists():
    """„Pracownik płyty lotniska” z wymaganym prawem jazdy to prosta praca, nie fachowiec (audyt 14.12)."""
    from app.classify import classify_full, place

    desc = "Wymagania: prawo jazdy kat. B, certyfikat bezpieczeństwa. Praca na lotnisku przy bagażu."
    for t in ("Pracownik płyty lotniska", "Młodszy agent obsługi pasażerów", "Odpowiedzialny za sprzątanie"):
        lv, c, _ = classify_full(t, desc, None, title_pl=t)
        assert place(t, lv, c, None, t)[0] == "basic", t
    lv, c, _ = classify_full("Pracownik płyty lotniska", desc, None, title_pl="Pracownik płyty lotniska")
    assert c == "transport"
    lv, c, _ = classify_full("Stolarz – obsługa piły", "Opieka nad klientami.", None, title_pl="Stolarz – obsługa piły")
    assert place("Stolarz", lv, c, None, "Stolarz – obsługa piły")[2:] == ("trades", "other")


def test_audit_14_12_machining_is_not_it_and_nordic_titles_are_foreign():
    """„Programista CNC” to obróbka (fachowcy/produkcja), nie IT; „Servitor”, „Tekniker” to nieprzetłumaczone tytuły."""
    from app.classify import classify_full, place
    from app.lang import title_issues

    for t in ("Frezer / programista CNC", "Tokarz CNC – programista", "Programista CAD/CAM, obróbka 5-osiowa CNC"):
        lv, c, _ = classify_full(t, None, None, title_pl=t)
        assert place(t, lv, c, None, t)[:3] == ("pro", "specialist", "trades"), t
    lv, c, _ = classify_full("Programista Java", None, None, title_pl="Programista Java")
    assert place("Programista Java", lv, c, None, "Programista Java")[2] == "it"
    assert "title_foreign" in title_issues("Servitor w restauracji włoskiej")
    assert "title_foreign" in title_issues("Tekniker IT (junior)")
    assert "title_foreign" not in title_issues("Technik IT")


def test_audit_14_12_required_years_make_specialist():
    """„Co najmniej 8 lat doświadczenia” to nie „Z przyuczeniem”; „mile widziane 2–3 lata” to tylko atut."""
    from app.classify import SENIOR_YEARS, required_years
    from app.scoring import reclassify

    assert required_years(["Co najmniej 8 lat doświadczenia w usługach profesjonalnych"]) == 8
    assert required_years(["Mile widziane: 2–3 lata doświadczenia w sprzątaniu"]) == 0
    assert required_years(["Wymagane wcześniejsze doświadczenie: 2-3 lata"]) == 2
    assert required_years(["Prawo jazdy kat. B od 3 lat"]) == 0
    assert SENIOR_YEARS == 5
    req = {"k": "requirements", "items": ["Co najmniej 7 lat doświadczenia w prowadzeniu projektów"]}
    j = {
        "title": "Pracownik biura",
        "description": "Praca w biurze.",
        "content_tr": {"pl": {"check": {"ok": True}, "sections": [req]}},
    }
    assert reclassify(j)[0] == "specialist"
    j["content_tr"]["pl"]["check"]["ok"] = False
    assert reclassify(j)[0] != "specialist"


def test_owner_14_12_basic_levels_are_with_or_without_experience():
    """Proste prace: „Bez doświadczenia” albo „Z doświadczeniem” (2–3 lata = z doświadczeniem, decyzja właściciela)."""
    from app.classify import classify_full, place

    t = "Sprzątacz domów"
    lv, c, _ = classify_full(t, "Wymagania:\n- minimum 2 lata doświadczenia w sprzątaniu domów", None, title_pl=t)
    assert place(t, lv, c, None, t)[:2] == ("basic", "some")
    lv, c, _ = classify_full(t, "Wymagania:\n- doświadczenie mile widziane", None, title_pl=t)
    assert place(t, lv, c, None, t)[:2] == ("basic", "none")
    t = "Pracownik płyty lotniska"
    lv, c, _ = classify_full(t, "Wymagania:\n- prawo jazdy kat. B", None, title_pl=t)
    assert lv == "none"  # uprawnienia to nie doświadczenie


def test_audit_14_12_verified_polish_requirements_decide_experience():
    """Sprawdzony polski opis rozstrzyga poziom: „mile widziane” = bez doświadczenia, „na ww. stanowisku” = z."""
    from app.classify import required_experience
    from app.scoring import reclassify

    assert not required_experience(["Mile widziane doświadczenie w sprzątaniu"])
    assert not required_experience(["Niepotrzebne doświadczenie, firma zapewnia szkolenie"])
    assert not required_experience(["Doświadczenie w obróbce blach – atut; możliwe przeszkolenie."])
    assert required_experience(["Wymagane doświadczenie w sprzątaniu; prawo jazdy mile widziane"])
    assert required_experience(["Doświadczenie na ww. stanowisku"])
    assert not required_experience(["Doświadczenie w mopowaniu jest dużym plusem"])
    assert not required_experience(["Pierwsze doświadczenie w kuchni jest plusem, ale nie wymogiem"])
    assert not required_experience(["Brak doświadczenia nie wyklucza – pracodawca zapewnia szkolenie"])
    assert not required_experience(["Pracownicy środowiskowi (bez wykształcenia), najlepiej z doświadczeniem"])
    for soft in (
        "Nie trzeba doświadczenia, wszystkiego nauczymy",
        "Doświadczenie nie jest potrzebne",
        "Najlepiej doświadczenie w kuchni, obsłudze lub cateringu",
        "Doświadczenie z rybami lub chęć nauki tego fachu",
        "Doświadczenie i fachowa wiedza przydatne w doradztwie",
        "Pracodawca prosi o wyraźne opisanie dotychczasowego doświadczenia zawodowego",
    ):
        assert not required_experience([soft]), soft
    assert required_experience(["Doświadczenie jako kelner, najlepiej w restauracjach wysokiej klasy"])

    def job(items: list[str], ok: bool = True) -> dict:
        req = {"k": "requirements", "items": items}
        return {
            "title": "Lokalvårdare",
            "description": "Krav: erfarenhet av städning. Meriterande: körkort.",
            "content_tr": {"pl": {"check": {"ok": ok}, "sections": [req]}},
        }

    assert reclassify(job(["Mile widziane doświadczenie w sprzątaniu"]))[0] == "none"
    assert reclassify(job(["Minimum 3 lata doświadczenia w sprzątaniu"]))[0] == "some"


def test_audit_14_12_generic_title_with_trade_sounding_original_is_basic():
    """„Pracownik montażu i testów elektrycznych” bez uprawnień i bez 5+ lat to prosta praca, nie fachowiec."""
    from app.classify import place
    from app.scoring import reclassify

    def job(title: str, title_pl: str, items: list[str]) -> dict:
        req = {"k": "requirements", "items": items}
        return {
            "title": title,
            "title_tr": {"src": title, "pl": title_pl},
            "description": "Elektromonteur gesucht.",
            "content_tr": {"pl": {"check": {"ok": True}, "sections": [req]}},
        }

    j = job("Elektromonteur Montage und Prüfung", "Pracownik montażu i testów elektrycznych", ["Niemiecki B1"])
    lv, cat, _ = reclassify(j)
    assert lv == "none"
    assert place(j["title"], lv, cat, None, j["title_tr"]["pl"])[0] == "basic"
    j = job("Betongarbeider", "Pracownik betoniarni", ["Doświadczenie na podobnym stanowisku"])
    assert reclassify(j)[0] == "some"
    j = job("Elektromonteur Montage und Prüfung", "Pracownik montażu i testów elektrycznych", ["Uprawnienia SEP"])
    assert reclassify(j)[0] == "specialist"


def test_classify_accepts_german_group_level_codes():
    """Lista DE (Entgeltatlas BA): kody „grupa-poziom” KldB 2010, np. 513-1 = Lagerwirtschaft, Helfer."""

    class DeClaude(FakeClaude):
        def create(self, **kw):
            ids = [p["id"] for p in json.loads(kw["messages"][0]["content"])]
            items = [{"id": i, "code": {"a": "513-1", "b": "513-9", "c": "434-4"}[i]} for i in ids]
            block = SimpleNamespace(type="text", text=json.dumps({"items": items}))
            return SimpleNamespace(content=[block], stop_reason="end_turn", _request_id="r", usage=None)

    groups = {"513-1": "Lagerwirtschaft – Helfer", "434-4": "Softwareentwicklung – Experte"}
    jobs = [{"id": x, "title": "t", "description": "d"} for x in "abc"]
    out = classify(DeClaude(), jobs, groups, {}, second=False)
    assert out == {"a": "513-1", "c": "434-4"}  # 513-9 spoza listy odrzucony
