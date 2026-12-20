from app.exp_audit import quote_ok, verdict_mismatch

JOB = {"experience_level": "none", "segment": "basic"}


def ai(exp="none", kw="none", simple=True, quote="", ok=True):
    return {"experience": exp, "qualification": kw, "simple_job": simple, "quote": quote, "quote_ok": ok}


def test_quote_must_stand_in_text():
    assert quote_ok("Sie haben   Erfahrung", "Wir suchen: sie haben erfahrung in der Pflege.")
    assert not quote_ok("Sie haben Erfahrung", "Wir bilden Sie ein.")
    assert not quote_ok("", "tekst")


def test_none_but_ai_says_required():
    assert verdict_mismatch(JOB, ai("required", quote="x")) == "bez_doswiadczenia_a_AI_wymagane"
    assert verdict_mismatch(JOB, ai(kw="required", quote="x")) == "bez_doswiadczenia_a_AI_wymagane"


def test_invented_quote_is_ignored():
    assert verdict_mismatch(JOB, ai("required", quote="wymyślone", ok=False)) is None


def test_preferred_is_not_a_mismatch():
    assert verdict_mismatch(JOB, ai("preferred", quote="von Vorteil")) is None


def test_specialist_but_simple():
    job = {"experience_level": "specialist", "segment": "pro"}
    assert verdict_mismatch(job, ai()) == "specjalista_a_AI_prosta_praca"
    assert verdict_mismatch(job, ai(simple=False)) is None
