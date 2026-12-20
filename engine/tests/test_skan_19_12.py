"""Skan wszystkich ofert ze strony 19.12.2026 – błędy znalezione na produkcji i reguły, które je łapią."""

from types import SimpleNamespace

from app.classify import required_experience
from app.lang import untranslated_head


def test_untranslated_head_compounds_and_acronyms():
    # część obcego złożenia przepisana do „polskiego” tytułu
    assert untranslated_head("Mekaniker samochodowy", "Bilmekaniker Toyota - Nordvik AS, Narvik")
    assert untranslated_head(
        "Sykepleier w kommunalnej opiece zdrowotnej", "Sykepleierstillinger i Nordland med en fleksibel vei"
    )
    assert untranslated_head("Lege w legevakcie", "Legevaktslege - Fredrikstad og Hvaler legevakt/KAD")
    assert untranslated_head("Chef de Service (szef obsługi) w pociągach", "Chef de Service auf Nachtzügen")
    # słowo po skrócie („HMS-”, „IT-”, „HR”)
    assert untranslated_head("HMS-ansvarlig na budowie", "HMS-ansvarlig - Byggeplass - Oslo")
    assert untranslated_head("IT-samordnare (koordynator IT)", "IT-samordnare")
    assert untranslated_head("HR Business Partner", "HR Business Partner")
    # dobre tłumaczenia zostają
    assert untranslated_head("Mechanik samochodowy", "Bilmekaniker Toyota") is None
    assert untranslated_head("Pielęgniarka", "Sykepleierstillinger i Nordland") is None
    assert untranslated_head("Host hotelowy", "Hotel Host (m/w/d)") is None
    assert untranslated_head("Koordynator IT", "IT-samordnare") is None
    assert untranslated_head("Elektronik", "Elektroniker (m/w/d)") is None
    assert untranslated_head("Operator wózka widłowego", "Truckförare") is None


def test_untranslated_head_skips_polish_originals():
    # polskie ogłoszenie agencji: tytuł bez polskich liter, ale opis po polsku – to nie jest obcy tytuł
    desc = (
        "Oferujemy pracę dla osoby z doświadczeniem w blacharstwie samochodowym. Wymagania: znajomość "
        "języka angielskiego, prawo jazdy. Zakwaterowanie zapewnia pracodawca, wynagrodzenie brutto "
        "za godzinę pracy. Umowa o pracę na pełny etat, praca od poniedziałku do piątku."
    )
    assert untranslated_head("Blacharz samochodowy", "Blacharz samochodowy – od stycznia 2027r.", desc) is None


def test_required_experience_documented_practice():
    assert required_experience(["Udokumentowana bardzo dobra praktyka w prowadzeniu wózków"])
    assert required_experience(["Doświadczenie w załadunku i rozładunku z EPT w mroźni"])
    assert not required_experience(["Doświadczenie w branży hotelarskiej (pożądane)"])
    assert not required_experience(["Praktyka w magazynie mile widziana"])


def test_review_reclassifies_before_publishing(monkeypatch):
    """Kontrola przelicza klasyfikację przed publikacją: opis i grupa zawodu powstają po ingest (score)."""
    import contextlib

    import app.db
    import app.review
    import app.scoring
    from app.__main__ import cmd_review

    calls: list[str] = []
    monkeypatch.setattr(app.db, "connect", lambda s: contextlib.nullcontext(object()))
    monkeypatch.setattr(app.scoring, "score_jobs", lambda conn: calls.append("score") or 0)

    class Res:
        items: list = []

        def stats(self):
            return {}

    monkeypatch.setattr(app.review, "review_jobs", lambda conn, apply: calls.append(f"review:{apply}") or Res())
    import app.audit

    monkeypatch.setattr(app.audit, "suspect_none", lambda conn: {"suspects": 0, "suspects_approved": 0})
    cmd_review(SimpleNamespace(dry_run=False), None)
    assert calls == ["score", "review:True"]
    calls.clear()
    cmd_review(SimpleNamespace(dry_run=True), None)  # próba niczego nie zapisuje
    assert calls == ["review:False"]


def test_it_section_needs_whole_word():
    """„Lux Städ”, „Benelux” (ux) i „Audit Manager” (it manager) to nie IT."""
    from app.classify import classify_segment

    assert classify_segment("Erfaren flyttstädare till Lux Städ snabb, noggrann och pålitlig")[0] == "basic"
    assert classify_segment("Lakebase Sales Specialist, Benelux")[1] == "sales"
    assert classify_segment("Business Audit Manager")[1] == "management"
    assert classify_segment("UX Designer")[1] == "it"
    assert classify_segment("Linux tekniker")[1] == "it"
    assert classify_segment("IT-chef")[1] == "it"


def test_audit_reads_checked_polish_description():
    """Audyt liczy poziom ze sprawdzonego polskiego opisu – tak jak score; bez niego pokazywał fałszywe różnice."""
    import inspect

    from app import audit

    assert "content_tr" in inspect.getsource(audit.audit_jobs)


def test_city_from_agency_title_or_postcode():
    """Oferty polskich agencji nie miały miasta (267 na stronie), np. pomocnik opiekuna ze Stadtilm."""
    from app.regions import city_from_text as city

    desc = "Pilna oferta w placówce w miejscowości 99326 Stadtilm (koło Erfurtu, Turyngia, Niemcy)."
    assert city("Praca pomoc opiekuna opiekun pomocniczy Stadtilm Erfurt Niemcy", desc, "DE") == "Stadtilm"
    assert city("Frezer CNC (K/M), 2800 € netto/msc, Soltau, Niemcy", None, "DE") == "Soltau"
    assert city("Order Picker (K/M), od 352,50 € netto/tydz., Gent, Belgia", None, "BE") == "Gent"
    assert city("Spawacz MAG  (K/M), 3.000–3.200 € netto/msc, Eslohe Niemcy", None, "DE") == "Eslohe"
    assert city("Monter okien (K/M), 2.900 € netto/msc, Zell, Niemcy, bez niemieckiego", None, "DE") == "Zell"
    assert city("Kierownik (K/M), 17-18 € brutto/h,  Sint-Niklaas, Belgia, EU/NON EU", None, "BE") == "Sint-Niklaas"
    assert city("Pracownik (K/M) 15,69 € brutto/h, Weißenfels, Sachsen-Anhalt, Niemcy", None, "DE") == "Weißenfels"
    assert city("Praca lakiernik Augsburg Niemcy", None, "DE") == "Augsburg"
    assert city("Praca elektryk dyplom Metten Bawaria Niemcy", None, "DE") == "Metten"
    assert city("Praca lakiernik przemysłowy okolice Dortmundu Niemcy", None, "DE") == "okolice Dortmundu"
    # bez pewności nie zgadujemy: dwa miasta, sam region, brak miasta
    assert city("Praca operator wózka widłowego Neuenhaus Rathenow Niemcy", None, "DE") is None
    assert city("Praca piaskarz Badenia Wirtembergia Niemcy", None, "DE") is None
    assert city("Tokarz CNC (K/M), 580–630 € netto/tydz., Brabancja Północna, Holandia", None, "NL") is None
    assert city("Blacharz samochodowy (K/M), 17–20 € brutto/h, Belgia  EU oraz Non-eu", None, "BE") is None
    assert city("Praca lakiernik przemysłowy Niemcy od zaraz", "ok. 2 450 – 2 620 € NETTO", "DE") is None
    assert city("Lokalvårdare Hotell", None, "SE") is None


def test_required_languages_from_polish_requirements():
    """languages_required było puste w 624 z 625 ofert od 12 000 zł – język i poziom z polskich wymagań, bez AI."""
    from app.classify import required_languages as langs

    assert langs(["Komunikatywna znajomość języka niemieckiego"]) == [{"lang": "niemiecki", "level": "komunikatywny"}]
    assert langs(["Znajomość norweskiego co najmniej na poziomie B1 w mowie i piśmie"]) == [
        {"lang": "norweski", "level": "B1"}
    ]
    assert langs(["Płynny szwedzki w mowie i piśmie"]) == [{"lang": "szwedzki", "level": "biegły"}]
    assert langs(
        ["Bardzo dobre umiejętności pisania i mówienia po norwesku oraz dobre umiejętności w języku angielskim"]
    ) == [
        {"lang": "norweski", "level": "biegły"},
        {"lang": "angielski", "level": "dobry"},
    ]
    # „lub” – wystarczy jeden
    assert all(x.get("alt") for x in langs(["Komunikatywna znajomość niemieckiego lub angielskiego"]))
    # mile widziane / atut / najlepiej – to nie wymóg
    assert langs(["Znajomość języka angielskiego (mile widziana)"]) == []
    assert langs(["Dobra znajomość angielskiego; znajomość języka skandynawskiego mile widziana"]) == [
        {"lang": "angielski", "level": "dobry"}
    ]
    assert langs(["Znajomość języka niderlandzkiego na poziomie co najmniej A2 oraz najlepiej angielskiego"]) == [
        {"lang": "niderlandzki", "level": "A2"}
    ]
    # „Norweska autoryzacja pielęgniarki” to nie język
    assert langs(["Zatwierdzona norweska autoryzacja pielęgniarki."]) == []


def test_experience_container_repair_nl():
    """Naprawa kontenerów (NL, 9c149737): „Doświadczenie w spawaniu…” to wymóg – „Z doświadczeniem” (D18)."""
    assert required_experience(["Doświadczenie w spawaniu, obróbce metalu i cięciu za pomocą palnika"])


def test_d18_agency_sections_from_content_thread():
    """Zgłoszenia z wątku contentu (19.12): oferty AB Praca opisane dziś po porannym score – teraz wymóg."""
    for item in [
        "Doświadczenie i ważny certyfikat na wózek widłowy i wózek wysokiego składowania (reachtruck)",
        "Doświadczenie w pracy przy wieszaniu kur",
        "Doświadczenie w załadunku i rozładunku z EPT w mroźni",
        "Doświadczenie w obsłudze prowadzonego wózka EPT oraz w rozładunku i załadunku ciężarówek",
    ]:
        assert required_experience([item]), item
    # stolarz z Heiden / Merkendorf: polski opis mówi „dodatkowy atut” – zostaje „Bez doświadczenia”
    assert not required_experience(["Doświadczenie jako stolarz, cieśla (dodatkowy atut)"])
