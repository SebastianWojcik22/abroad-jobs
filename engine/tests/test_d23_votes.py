"""D23: etykieta prostej oferty = większość z 3 głosów (regex na oryginale, polski opis, AI z cytatem)."""

from __future__ import annotations

from app.scoring import reclassify, vote_level

PL_MILE = {"pl": {"check": {"ok": True}, "sections": [
    {"k": "requirements", "items": ["Doświadczenie w magazynie mile widziane"]}]}}  # fmt: skip
PL_REQ = {"pl": {"check": {"ok": True}, "sections": [
    {"k": "requirements", "items": ["Wymagane doświadczenie na podobnym stanowisku"]}]}}  # fmt: skip
REQ_SV = "Lagerarbetare sökes. Krav: Du har tidigare erfarenhet av lagerarbete. Truckkort. Lön 160 kr/h. " * 3
NONE_SV = "Lagerarbetare sökes. Ingen erfarenhet krävs, vi lär upp dig. Lön 160 kr/h. " * 3


def job(desc, content=None, ai=None, quote_ok=False, title="Lagerarbetare"):
    return {"title": title, "description": desc, "content_tr": content, "ai_experience": ai, "ai_quote_ok": quote_ok,
            "country": "SE", "styrk": [], "experience_level": "none"}  # fmt: skip


def test_without_ai_verdict_nothing_changes():
    assert vote_level(job(REQ_SV, PL_MILE)) == (None, {})


def test_reverse_error_mile_widziane_fixed_by_pl_and_ai():
    """Regex widzi wymóg, polski opis i AI mówią „mile widziane” -> bez doświadczenia (błąd z PR 121)."""
    level, votes = vote_level(job(REQ_SV, PL_MILE, ai="preferred"))
    assert votes["regex"] == "some" and level == "none"


def test_ai_with_verified_quote_and_regex_beat_polish_description():
    level, _ = vote_level(job(REQ_SV, PL_MILE, ai="required", quote_ok=True))
    assert level == "some"


def test_ai_required_without_valid_quote_has_no_vote():
    level, votes = vote_level(job(NONE_SV, PL_MILE, ai="required", quote_ok=False))
    assert votes["ai"] is None and level == "none"


def test_no_majority_is_cautious_some():
    level, votes = vote_level(job(NONE_SV, None, ai="required", quote_ok=True))
    assert level == "some" and votes.get("disputed")


def test_reclassify_changes_label_only_with_apply_votes():
    j = job(REQ_SV, PL_MILE, ai="preferred")
    before, _, _ = reclassify(dict(j))
    after, _, _ = reclassify(dict(j), apply_votes=True)
    assert before == "some" and after == "none"


def test_ai_none_agrees_with_rules_keeps_none():
    level, _ = vote_level(job(NONE_SV, PL_MILE, ai="none"))
    assert level == "none"


def test_ai_required_qualification_counts_as_requirement():
    """Próba 22.12: „Pflegehelfer/in SRK” – AI: experience none, ale kwalifikacja wymagana -> nie „bez dośw.”."""
    j = job(NONE_SV, None, ai="none", quote_ok=True)
    j["ai_qualification"] = "required"
    j["_rule_level"] = "some"
    level, votes = vote_level(j)
    assert votes["ai"] == "some" and level == "some"


def test_rule_level_from_title_counts_as_regex_vote():
    j = job(NONE_SV, None, ai="none", title="Senior Product Designer")
    j["_rule_level"] = "some"
    level, _ = vote_level(j)
    assert level == "some"  # 1:1 bez polskiego opisu -> ostrożnie „some”


def test_driving_licence_b_and_mbo_level_are_not_qualification():
    """Raport 22.12: „Har førerkort klasse B”, „mbo werk- en denkniveau” nie robią z oferty „z doświadczeniem”."""
    for quote in ("Har førerkort klasse B", "Je hebt minimaal mbo werk- en denkniveau.", "B-körkort",
                  "Guide Certification (or willingness to obtain one)."):  # fmt: skip
        j = job(NONE_SV, None, ai="none", quote_ok=True)
        j.update(ai_qualification="required", ai_quote=quote)
        assert vote_level(j)[1]["ai"] == "none", quote


def test_real_qualification_still_counts():
    j = job(NONE_SV, None, ai="none", quote_ok=True)
    j.update(ai_qualification="required", ai_quote="Abgeschlossener SRK-Pflegekurs mit absolviertem Praktikum")
    assert vote_level(j)[1]["ai"] == "some"
