"""Szwecja: Arbetsförmedlingen JobSearch API (Platsbanken), bez klucza.

Dokumentacja: https://jobsearch.api.jobtechdev.se (OpenAPI v1.37.0),
https://gitlab.com/arbetsformedlingen/job-ads/jobsearch-apis/-/blob/main/docs/GettingStartedJobSearchEN.md

Bierzemy tylko proste zawody (lista zapytań w config "queries"), stronicowanie offset/limit (max 100).
config:
{
  "adapter": "jobtech",
  "queries": ["städare", "köksbiträde", "lagerarbetare", ...],
  "per_query": 100,      # max ofert na zapytanie
  "delay_s": 1
}
"""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime
from typing import Any

from app.config import Settings
from app.sources.base import NormalizedJob, RawJob, Source, make_dedup_hash
from app.sources.http import PoliteClient
from app.sources.registry import register
from app.sources.text import detect_accommodation, parse_salary

log = logging.getLogger(__name__)

API = "https://jobsearch.api.jobtechdev.se/search"
SWEDEN_COUNTRY_CODE = "199"

DEFAULT_QUERIES = [
    "städare", "lokalvårdare", "hotellstädare", "diskare", "köksbiträde", "restaurangbiträde", "kock säsong",
    "lagerarbetare", "truckförare", "plockare", "produktionsarbetare", "montör", "säsongsarbete",
    "bärplockare", "lantarbetare", "djurskötare", "skogsarbetare", "fiskberedare", "hotell",
]  # fmt: skip


def _label(v: Any) -> str | None:
    return v.get("label") if isinstance(v, dict) else None


def _contract(ad: dict[str, Any]) -> str | None:
    et = (_label(ad.get("employment_type")) or "").lower()
    wh = (_label(ad.get("working_hours_type")) or "").lower()
    if "säsong" in et:
        return "seasonal"
    if "behov" in et or "visstid" in et or "vikariat" in et:
        return "temporary"
    if "deltid" in wh:
        return "part_time"
    if et:
        return "full_time" if "heltid" in wh or not wh else "other"
    return None


@register
class JobTechSource(Source):
    kind = "jobtech"

    def __init__(self, slug: str, config: dict[str, Any] | None = None, client: PoliteClient | None = None):
        super().__init__(slug, config)
        self._client = client

    def _http(self) -> PoliteClient:
        if self._client is None:
            self._client = PoliteClient(Settings.from_env(), delay_s=float(self.config.get("delay_s", 1)))
        return self._client

    def fetch(self) -> list[RawJob]:
        http = self._http()
        per_query = int(self.config.get("per_query", 100))
        seen: dict[str, RawJob] = {}
        for q in self.config.get("queries") or DEFAULT_QUERIES:
            offset = 0
            while offset < per_query:
                limit = min(100, per_query - offset)
                resp = http.get(
                    API, params={"q": q, "limit": limit, "offset": offset}, headers={"accept": "application/json"}
                )
                hits = resp.json().get("hits") or []
                for ad in hits:
                    if str(ad.get("id")) in seen or ad.get("removed"):
                        continue
                    addr = ad.get("workplace_address") or {}
                    if addr.get("country_code") not in (None, SWEDEN_COUNTRY_CODE):
                        continue  # oferty spoza Szwecji pomijamy
                    seen[str(ad["id"])] = RawJob(
                        source_slug=self.slug,
                        external_id=str(ad["id"]),
                        url=ad.get("webpage_url"),
                        payload={**ad, "_query": q},
                        hash_fields=["id", "headline", "description", "application_deadline", "salary_description"],
                    )
                if len(hits) < limit:
                    break
                offset += limit
        return list(seen.values())

    def normalize(self, raw: RawJob) -> NormalizedJob | None:
        ad = raw.payload
        title = (ad.get("headline") or "").strip()
        url = ad.get("webpage_url")
        if not title or not url:
            return None
        desc = ((ad.get("description") or {}).get("text") or "").strip()
        addr = ad.get("workplace_address") or {}
        sal_text = ad.get("salary_description")
        sal = parse_salary(sal_text, kr_currency="SEK") or parse_salary(desc, kr_currency="SEK")
        acc = detect_accommodation(desc)
        langs = [
            {"lang": lbl, "level": "required"}
            for lbl in (_label(x) for x in ((ad.get("must_have") or {}).get("languages") or []))
            if lbl
        ]
        licences = [lbl for lbl in (_label(x) for x in (ad.get("driving_license") or [])) if lbl]
        app = ad.get("application_details") or {}
        season_text = f"{title} {_label(ad.get('employment_type')) or ''}".lower()
        return NormalizedJob(
            dedup_hash=make_dedup_hash(self.slug, raw.external_id or str(ad.get("id"))),
            title=title,
            description=desc[:20000] or None,
            employer_name=((ad.get("employer") or {}).get("name") or "Pracodawca (Szwecja)").strip(),
            country="SE",
            region=addr.get("region"),
            city=(addr.get("municipality") or addr.get("city") or "").title() or None,
            industry=_label(ad.get("occupation_field")),
            contract_type=_contract(ad),
            seasonality="summer" if "sommar" in season_text else "winter" if "vinter" in season_text else None,
            application_deadline=_date(ad.get("application_deadline")),
            published_at=_dt(ad.get("publication_date")),
            salary_min=sal.min if sal else None,
            salary_max=sal.max if sal else None,
            salary_currency=sal.currency if sal else None,
            salary_period=sal.period if sal else None,
            salary_type=sal.type if sal else None,
            salary_raw_text=(sal.raw if sal else sal_text),
            accommodation=acc.status,
            accommodation_cost=acc.cost,
            accommodation_currency=acc.currency,
            accommodation_cost_period=acc.period,
            languages_required=langs or None,
            drivers_license=licences or None if ad.get("driving_license_required") else None,
            job_url=url,
            apply_url=app.get("url") or url,
        )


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
