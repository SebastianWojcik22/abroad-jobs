import json
from datetime import date
from pathlib import Path

import httpx
import pytest
import respx

from app.config import Settings
from app.sources import opendatasoft, registry
from app.sources.http import PoliteClient
from app.sources.opendatasoft import (
    ATTRIBUTION,
    DEFAULT_CODE_PREFIXES,
    OpenDataSoftSource,
    company_name,
    is_simple_offer,
)

# Prawdziwe rekordy z eksportu ODWB (offres-d-emploi-forem, 2026-12-09) + jeden wygasły z 2025.
ROWS = json.loads((Path(__file__).parent / "fixtures" / "forem_export_sample.json").read_text())
BY_ID = {r["numerooffreforem"]: r for r in ROWS}
EXPORT = "https://www.odwb.be/api/explore/v2.1/catalog/datasets/offres-d-emploi-forem/exports/json"


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    monkeypatch.setattr(opendatasoft, "_today", lambda: date(2026, 12, 9))


def src(cfg=None):
    return OpenDataSoftSource(
        "forem_be", {"profile": "forem", **(cfg or {})}, client=PoliteClient(Settings.from_env(), delay_s=0)
    )


def mock_export():
    respx.get("https://www.odwb.be/robots.txt").mock(return_value=httpx.Response(404))
    return respx.get(url__startswith=EXPORT).mock(return_value=httpx.Response(200, json=ROWS))


def test_registered():
    assert isinstance(registry.build("opendatasoft", "forem_be", {}), OpenDataSoftSource)


@respx.mock
def test_fetch_one_call_filters_simple_current_jobs():
    route = mock_export()
    s = src()
    raws = s.fetch()
    assert route.call_count == 1  # jedno wywołanie dziennie (eksport)
    ids = {r.external_id for r in raws}
    # magazynier, sprzątanie, elektryk, kierowca CE, kucharz, pakowanie
    assert ids == {"2177809", "2177729", "2178430", "2178463", "2178407", "2178275"}
    assert "2178020" not in ids  # student
    assert "2178562" not in ids  # praca biurowa (M)
    assert "2178110" not in ids  # niepełny etat
    assert "2178546" not in ids  # wyższe wykształcenie
    assert "1622435" not in ids  # wygasła (datefindiffusion 2025)
    assert s.full_listing is True and s.listed_external_ids == ids
    q = route.calls[0].request.url.params
    assert "datefindiffusion >= date'" in q["where"] and 'startswith(metiercodedimeco, "N11")' in q["where"]


@respx.mock
def test_max_jobs_cap_keeps_full_id_list():
    mock_export()
    s = src({"max_jobs": 2})
    raws = s.fetch()
    assert len(raws) == 2
    assert raws[0].external_id == "2177729"  # najpierw oferta bezpośrednio od pracodawcy, potem agencje
    assert len(s.listed_external_ids) == 6  # do wygaszania liczy się pełna lista, nie tylko zapisane 2


@respx.mock
def test_normalize_agency_offer_without_salary():
    mock_export()
    s = src()
    raw = next(r for r in s.fetch() if r.external_id == "2178463")
    job = s.normalize(raw)
    assert job.country == "BE" and job.title == "Chauffeur CE"
    assert job.employer_name == "ACCENT Jobs For People"
    assert job.salary_min is None and job.salary_currency is None  # zbiór nie ma stawek – nie zgadujemy
    assert job.application_deadline == date(2027, 1, 6)
    assert job.job_url == "https://www.leforem.be/recherche-offres/offre-detail/2178463"
    assert job.category == "transport" and job.experience_level == "specialist"
    assert job.drivers_license and ATTRIBUTION in job.description
    assert "lieuxtravailgeo" not in raw.payload


@respx.mock
def test_normalize_direct_employer_and_person_name_removed():
    mock_export()
    s = src()
    raw = next(r for r in s.fetch() if r.external_id == "2177729")
    job = s.normalize(raw)
    assert job.employer_name == "NetOp"  # bez imienia i nazwiska właściciela (RODO)
    assert "Bossuyt" not in job.description and "Bossuyt" not in json.dumps(raw.payload)
    assert job.category == "cleaning" and job.experience_level == "none"
    assert job.contract_type == "full_time"
    info = s.employer_info(raw)
    assert info["name"] == "NetOp" and info["country"] == "BE"


def test_normalize_skips_expired():
    s = src()
    from app.sources.base import RawJob

    old = BY_ID["1622435"]
    assert s.normalize(RawJob(source_slug="forem_be", external_id="1622435", payload=old)) is None


def test_simple_offer_rules():
    p = tuple(DEFAULT_CODE_PREFIXES)
    assert is_simple_offer(BY_ID["2177809"], p)
    assert not is_simple_offer(BY_ID["2178020"], p)
    assert not is_simple_offer(BY_ID["2178110"], p)
    assert is_simple_offer(BY_ID["2178110"], p, full_time_only=False)


def test_company_name():
    assert company_name("Bossuyt, Hugo - NetOp") == "NetOp"
    assert company_name("Themont, Christophe - THEMONT CHRISTOPHE") == "Pracodawca (Belgia)"
    assert company_name("Dangbenon, Adiel") == "Pracodawca (Belgia)"
    assert company_name("GARDESIGN - Gardesign Kortrijk – Tuinontwerp") == "GARDESIGN"
    assert company_name("CITE DE L ESPOIR, A.S.B.L. - CITE DE L ESPOIR ASBL") == "CITE DE L ESPOIR, A.S.B.L."
    assert company_name("DELAERE ENGINEERING") == "DELAERE ENGINEERING"
    assert company_name(None) == "Pracodawca (Belgia)"


def test_pro_prefixes_allow_higher_education():
    p = tuple(DEFAULT_CODE_PREFIXES)
    r = {
        "metiercodedimeco": "M1805",
        "regimetravail": "Temps plein",
        "typecontrat": "CDI",
        "niveauxetudes": ["Enseignement supérieur"],
    }
    assert not is_simple_offer(r, p)
    assert is_simple_offer(r, p, pro_prefixes=("M18",))
    assert not is_simple_offer({**r, "typecontrat": "Étudiant"}, p, pro_prefixes=("M18",))
