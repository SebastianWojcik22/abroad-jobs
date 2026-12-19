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
