"""22.12.2026: „nie muszą znać języka niemieckiego” to nie wymóg języka (Worms, giętacz stali)."""

from app.classify import required_experience, required_languages


def test_nie_musza_znac_jezyka_is_not_required():
    reqs = ["Gotowość do pracy fizycznej.", "Kandydaci z Polski nie muszą znać języka niemieckiego."]
    assert required_languages(reqs) == []


def test_bez_znajomosci_jezyka():
    assert required_languages(["Praca bez znajomości języka niemieckiego."]) == []


def test_required_language_still_detected():
    assert required_languages(["Wymagana znajomość języka niemieckiego na poziomie B1."])[0]["lang"] == "niemiecki"


def test_nie_musi_miec_doswiadczenia():
    assert not required_experience(["Kandydat nie musi mieć doświadczenia."])
