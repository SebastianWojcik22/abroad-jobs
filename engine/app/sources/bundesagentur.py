"""Niemcy: Bundesagentur für Arbeit, Jobsuche-API (jobboerse). Publiczne API urzędu, klucz publiczny w dokumentacji.

Dokumentacja: https://jobsuche.api.bund.dev (OpenAPI), strona ofert https://www.arbeitsagentur.de/jobsuche
robots.txt www.arbeitsagentur.de: `Allow: /` (sprawdzone 2026-12-20). Klient i tak sprawdza robots hosta API.
Uwaga: sesja, w której powstał adapter, nie miała dostępu do rest.arbeitsagentur.de, więc kształt odpowiedzi
oparty jest na dokumentacji OpenAPI i NIE był sprawdzony na żywo. Pierwszy przebieg w Actions to test.

Szukamy po liście zapytań `queries` (zawody proste i dobrze płatne), tylko oferty pracy (angebotsart=1),
opublikowane w ostatnich `days_back` dniach. Opis pobieramy osobno (jobdetails), do `max_details` ofert.
Stawki tylko z ogłoszenia (parse_salary), nic nie dopisujemy.

config: {"adapter": "bundesagentur", "queries": ["Lagerhelfer", ...], "days_back": 7, "page_size": 100,
         "max_pages": 3, "max_details": 1500, "only_basic": false, "delay_s": 0.3}
"""

from __future__ import annotations

import base64
import logging
from datetime import UTC, date, datetime
from typing import Any

from app.classify import classify_segment
from app.config import Settings
from app.sources.ats import EXCLUDE_TITLE
from app.sources.base import NormalizedJob, RawJob, Source, make_dedup_hash
from app.sources.http import PoliteClient
from app.sources.registry import register
from app.sources.text import detect_accommodation, html_to_text, parse_salary

log = logging.getLogger(__name__)

API = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v4"
API_KEY = "jobboerse-jobsuche"  # publiczny klucz z dokumentacji API
SITE = "https://www.arbeitsagentur.de/jobsuche/jobdetail/"
DEFAULT_QUERIES = [
    "Lagerhelfer", "Produktionshelfer", "Maurer", "Elektriker", "Schweißer", "Monteur", "Dachdecker",
    "Fliesenleger", "Maler Lackierer", "Gerüstbauer", "Kraftfahrer", "Staplerfahrer", "Koch", "Küchenhilfe",
    "Reinigungskraft", "Hotelfachmann", "Servicekraft", "Pflegehelfer", "Erntehelfer", "Fleischer",
]  # fmt: skip


def refnr_id(refnr: str) -> str:
    """Szczegóły ogłoszenia pobiera się po refnr zakodowanym w base64."""
    return base64.b64encode(refnr.encode()).decode()


@register
class BundesagenturSource(Source):
    kind = "bundesagentur"

    def __init__(self, slug: str, config: dict[str, Any] | None = None, client: PoliteClient | None = None):
        super().__init__(slug, config)
        self._client = client

    def _http(self) -> PoliteClient:
        if self._client is None:
            self._client = PoliteClient(Settings.from_env(), delay_s=float(self.config.get("delay_s", 0.3)))
        return self._client

    def fetch(self) -> list[RawJob]:
        http = self._http()
        hdr = {"X-API-Key": API_KEY, "Accept": "application/json"}
        found: dict[str, dict[str, Any]] = {}
        for q in self.config.get("queries") or DEFAULT_QUERIES:
            for page in range(1, int(self.config.get("max_pages", 3)) + 1):
                params = {
                    "was": q,
                    "angebotsart": 1,
                    "veroeffentlichtseit": int(self.config.get("days_back", 7)),
                    "size": int(self.config.get("page_size", 100)),
                    "page": page,
                }
                try:
                    data = http.get(f"{API}/jobs", params=params, headers=hdr).json()
                except Exception as e:  # jedno zapytanie nie może zatrzymać reszty
                    log.warning("BA: zapytanie %r strona %d: %s", q, page, e)
                    break
                items = data.get("stellenangebote") or []
                for it in items:
                    if it.get("refnr") and self._wanted(it.get("titel") or it.get("beruf") or ""):
                        found.setdefault(it["refnr"], it)
                if len(items) < int(self.config.get("page_size", 100)):
                    break
        out: list[RawJob] = []
        for refnr, it in list(found.items())[: int(self.config.get("max_details", 1500))]:
            try:
                det = http.get(f"{API}/jobdetails/{refnr_id(refnr)}", headers=hdr).json()
            except Exception as e:
                log.warning("BA: szczegóły %s: %s", refnr, e)
                continue
            payload = {**it, **{k: v for k, v in det.items() if k not in ("kontakt", "kontaktdaten")}}  # bez kontaktów
            out.append(
                RawJob(
                    source_slug=self.slug,
                    external_id=refnr,
                    url=SITE + refnr,
                    payload=payload,
                    hash_fields=["refnr", "titel", "stellenbeschreibung", "modifikationsTimestamp"],
                )
            )
        log.info("BA: %d ofert po zapytaniach, %d ze szczegółami", len(found), len(out))
        return out

    def _wanted(self, title: str) -> bool:
        if not title or EXCLUDE_TITLE.search(title):
            return False
        return not (self.config.get("only_basic") and classify_segment(title)[0] == "pro")

    def normalize(self, raw: RawJob) -> NormalizedJob | None:
        p = raw.payload
        title = (p.get("titel") or p.get("beruf") or "").strip()
        refnr = p.get("refnr") or raw.external_id
        if not title or not refnr:
            return None
        desc = html_to_text(p.get("stellenbeschreibung") or "")
        loc = p.get("arbeitsort") or (p.get("arbeitsorte") or [{}])[0] or {}
        land = (loc.get("land") or "Deutschland").lower()
        if land not in ("deutschland", "germany", "de"):
            return None  # oferta z pracą poza Niemcami
        sal = parse_salary(f"{p.get('verguetungsangabe') or ''} {desc}")
        acc = detect_accommodation(desc)
        ext = p.get("externeUrl") or p.get("allianzpartnerUrl")
        url = SITE + refnr
        return NormalizedJob(
            dedup_hash=make_dedup_hash(self.slug, refnr),
            title=title,
            description=desc[:20000] or None,
            employer_name=(p.get("arbeitgeber") or "Arbeitgeber (Deutschland)").strip(),
            country="DE",
            region=loc.get("region"),
            city=loc.get("ort"),
            contract_type=_contract(p),
            application_deadline=None,
            start_date=_date(p.get("eintrittsdatum")),
            published_at=_dt(p.get("aktuelleVeroeffentlichungsdatum") or p.get("veroeffentlichungsdatum")),
            salary_min=sal.min if sal else None,
            salary_max=sal.max if sal else None,
            salary_currency=sal.currency if sal else None,
            salary_period=sal.period if sal else None,
            salary_type=sal.type if sal else None,
            salary_raw_text=sal.raw if sal else None,
            accommodation=acc.status,
            accommodation_cost=acc.cost,
            accommodation_currency=acc.currency,
            accommodation_cost_period=acc.period,
            job_url=url,
            apply_url=ext or url,
        )

    def employer_info(self, raw: RawJob) -> dict[str, Any] | None:
        name = raw.payload.get("arbeitgeber")
        return {"name": name.strip(), "country": "DE"} if name else None


def _contract(p: dict[str, Any]) -> str | None:
    models = (
        " ".join(p.get("arbeitszeitmodelle") or []).lower() if isinstance(p.get("arbeitszeitmodelle"), list) else ""
    )
    if "teilzeit" in models and "vollzeit" not in models:
        return "part_time"
    if str(p.get("befristung") or "").lower().startswith("befrist"):
        return "temporary"
    return "full_time" if "vollzeit" in models else None


def _date(v: str | None) -> date | None:
    try:
        return date.fromisoformat(v[:10]) if v else None
    except ValueError:
        return None


def _dt(v: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(v).replace(tzinfo=UTC) if v else None
    except ValueError:
        return None
