import json
from types import SimpleNamespace

from app.lang import needs_translation, pl_title, title_is_polish
from app.translate import translate_batch

PL_DESC = (
    "Oferujemy: zatrudnienie na warunkach niemieckich, atrakcyjne wynagrodzenie 15 € brutto za godzinę, "
    "zakwaterowanie opłacone przez pracodawcę. Wymagania: doświadczenie na podobnym stanowisku, "
    "mile widziana znajomość języka niemieckiego. Praca w systemie zmianowym dla osób i par."
)
NO_DESC = (
    "XL Bemanning søker erfarne betongarbeidere. Har du erfaring med betongarbeid og ønsker jobb i Norge? "
    "Vi ser etter dyktige og pålitelige betongarbeidere til våre kunder. Arbeidsoppgaver er forskaling og "
    "armering, støping og etterbehandling av betong, og arbeid etter tegninger."
)
NL_DESC = (
    "Een groot team met gezellige collega's en goed contact met vaste klanten op bekende routes. Een goede "
    "werk- privébalans waarbij je op tijd thuis bent. Jij verdient € 18,00 tot € 19,50 inclusief bonus en "
    "een onkostenvergoeding van € 5,04 netto per gewerkte dag voor de beste vrachtauto's."
)
EN_DESC = (
    "About Wolt. At Wolt, we create technology that brings joy, simplicity and earnings to the neighborhoods "
    "of the world. In 2014 we started with delivery of restaurant food. Now we are building the delivery of "
    "almost everything and you will find us in over 500 cities in 30 countries around the world."
)


def test_polish_titles():
    assert title_is_polish("Szlifierz (Niemcy) (m / k / n)", PL_DESC)
    assert title_is_polish("Mechatronik (Niemcy) (m / k / n)", PL_DESC)
    assert title_is_polish("Operator/ operatorka wózka widłowego (M/K)", PL_DESC)
    assert title_is_polish("Pracownik magazynu", "")
    # polski tytuł z obcym terminem w nawiasie
    assert title_is_polish("Pracownik/Pracowniczka magazynu (Reachtruck) - Holandia", PL_DESC)
    assert title_is_polish("Operator wózka przedniego (heftruck)", PL_DESC)
    assert title_is_polish("Kierowca kat. C", "")


def test_foreign_titles():
    assert not title_is_polish("Betongarbeider i Bergen", NO_DESC)
    assert not title_is_polish("Chauffeur", NL_DESC)
    assert not title_is_polish("Software Engineer", EN_DESC)
    # polska agencja, obca nazwa stanowiska w tytule
    assert not title_is_polish("ORDER PICKER – JUMBO", PL_DESC)
    assert not title_is_polish("KFZ Mechatronik, Birstein, Niemcy", PL_DESC)
    assert not title_is_polish("Hausmeister, Korb, Niemcy", PL_DESC)
    assert not title_is_polish("Reachtruck operator", NL_DESC)


def test_translation_must_match_current_title():
    job = {"title": "Chauffeur", "description": NL_DESC, "title_tr": {"pl": "Kierowca", "src": "Chauffeur"}}
    assert pl_title(job) == "Kierowca" and not needs_translation(job)
    job["title"] = "Chauffeur CE"  # tytuł zmienił się u źródła
    assert pl_title(job) is None and needs_translation(job)


class FakeMessages:
    def __init__(self, reply, stop="end_turn"):
        self.reply, self.stop, self.calls = reply, stop, []

    def create(self, **kw):
        self.calls.append(kw)
        block = SimpleNamespace(type="text", text=json.dumps(self.reply, ensure_ascii=False))
        return SimpleNamespace(content=[block], stop_reason=self.stop, _request_id="req_test")


def fake_client(reply, stop="end_turn"):
    return SimpleNamespace(beta=SimpleNamespace(messages=FakeMessages(reply, stop)))


def test_translate_batch_keeps_only_known_ids_and_sane_titles():
    jobs = [
        {"id": "a", "title": "Chauffeur", "country": "NL", "description": NL_DESC},
        {"id": "b", "title": "Betongarbeider i Bergen", "country": "NO", "description": NO_DESC},
    ]
    client = fake_client({"items": [
        {"id": "a", "pl": "  Kierowca  "}, {"id": "b", "pl": "x"}, {"id": "zzz", "pl": "Obcy"},
    ]})  # fmt: skip
    assert translate_batch(client, jobs) == {"a": "Kierowca"}
    call = client.beta.messages.calls[0]
    assert call["output_config"]["format"]["type"] == "json_schema"
    assert "Chauffeur" in call["messages"][0]["content"]


def test_translate_batch_refusal_returns_nothing():
    client = fake_client({"items": [{"id": "a", "pl": "Kierowca"}]}, stop="refusal")
    assert translate_batch(client, [{"id": "a", "title": "Chauffeur", "country": "NL", "description": ""}]) == {}
