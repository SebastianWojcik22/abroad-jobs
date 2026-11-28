"""Uniwersalny adapter dla stron agencji na WordPressie (REST API /wp-json/wp/v2/<typ>).

Nowa agencja = wiersz w `sources` z config, bez kodu:
{
  "adapter": "wp_rest",
  "base_url": "https://abpraca.pl",
  "post_type": "oferta-pracy",
  "country": "NL",                       # domyślny kraj ofert (agencja wysyła do jednego kraju)
  "max_pages": 5, "per_page": 50,
  "detail": true,                        # pobierz stronę oferty (gdy REST nie ma treści)
  "labels": {"city": "Lokalizacja", "start_date": "Start pracy", "salary": "Stawka", "pairs": "Dla par"},
  "delay_s": 2,
  "content_end": ["Oferta Pracy Tymczasowej", "Udostępnij:"]   # gdzie kończy się treść oferty na stronie
}
"""

from __future__ import annotations

import html as html_lib
import logging
from datetime import UTC, date, datetime
from typing import Any

from app.config import Settings
from app.sources.base import NormalizedJob, RawJob, Source, make_dedup_hash
from app.sources.http import PoliteClient, RobotsDisallowed
from app.sources.registry import register
from app.sources.text import (
    detect_accommodation,
    extract_labeled,
    html_to_text,
    parse_salary,
    salary_type_from_text,
    trim_text,
)

log = logging.getLogger(__name__)


@register
class WordPressSource(Source):
    kind = "wp_rest"

    def __init__(self, slug: str, config: dict[str, Any] | None = None, client: PoliteClient | None = None):
        super().__init__(slug, config)
        self._client = client

    def _http(self) -> PoliteClient:
        if self._client is None:
            self._client = PoliteClient(Settings.from_env(), delay_s=float(self.config.get("delay_s", 2)))
        return self._client

    def list_url(self, page: int) -> str:
        c = self.config
        per_page = int(c.get("per_page", 50))
        return (
            f"{c['base_url'].rstrip('/')}/wp-json/wp/v2/{c['post_type']}"
            f"?per_page={per_page}&page={page}&_fields=id,date_gmt,modified_gmt,link,title,content"
        )

    def fetch(self) -> list[RawJob]:
        http = self._http()
        out: list[RawJob] = []
        max_pages = int(self.config.get("max_pages", 5))
        for page in range(1, max_pages + 1):
            resp = http.get(self.list_url(page))
            items = resp.json()
            for item in items:
                out.append(self._to_raw(item))
            total_pages = int(resp.headers.get("X-WP-TotalPages", page))
            if page >= total_pages or not items:
                break
        return out

    def _to_raw(self, item: dict[str, Any]) -> RawJob:
        content_text = html_to_text(item.get("content", {}).get("rendered", ""))
        text, fields = content_text, {}
        if self.config.get("detail") and item.get("link"):
            try:
                text = html_to_text(self._http().get(item["link"]).text)
            except RobotsDisallowed:
                log.warning("%s: robots.txt zabrania strony oferty %s", self.slug, item["link"])
            except Exception as e:  # jedna oferta nie może zatrzymać reszty
                log.warning("%s: nie pobrano szczegółów %s: %s", self.slug, item["link"], e)
        if labels := self.config.get("labels"):
            fields = extract_labeled(text, labels)
        text = trim_text(text, self.config.get("content_start"), self.config.get("content_end"))
        return RawJob(
            hash_fields=["id", "title", "modified_gmt", "fields"],
            source_slug=self.slug,
            external_id=str(item["id"]),
            url=item.get("link"),
            payload={
                "id": item["id"],
                "title": html_lib.unescape(item.get("title", {}).get("rendered", "")),
                "link": item.get("link"),
                "date_gmt": item.get("date_gmt"),
                "modified_gmt": item.get("modified_gmt"),
                "text": text,
                "fields": fields,
            },
        )

    def normalize(self, raw: RawJob) -> NormalizedJob | None:
        p, c = raw.payload, self.config
        title = (p.get("title") or "").strip()
        if not title or not p.get("link"):
            return None
        fields: dict[str, str] = p.get("fields") or {}
        salary_src = fields.get("salary")
        sal = parse_salary(salary_src) or (None if salary_src else parse_salary(p.get("text")))
        sal_type = sal.type if sal else None
        if sal and sal_type == "unknown":
            sal_type = salary_type_from_text(sal.min, p.get("text"))
        acc = detect_accommodation(p.get("text"))
        return NormalizedJob(
            accommodation=acc.status,
            accommodation_cost=acc.cost,
            accommodation_currency=acc.currency,
            accommodation_cost_period=acc.period,
            dedup_hash=make_dedup_hash(self.slug, str(p["id"])),
            title=title,
            description=(p.get("text") or "")[:20000] or None,
            employer_name=c.get("employer_name") or "Klient agencji (nazwa nieujawniona)",
            country=fields.get("country") or c["country"],
            city=fields.get("city"),
            start_date=_iso_date(fields.get("start_date")),
            published_at=_iso_dt(p.get("date_gmt")),
            salary_min=sal.min if sal else None,
            salary_max=sal.max if sal else None,
            salary_currency=sal.currency if sal else None,
            salary_period=sal.period if sal else None,
            salary_type=sal_type,
            salary_raw_text=(sal.raw if sal else salary_src),
            job_url=p["link"],
            apply_url=p["link"],
        )


def _iso_date(v: str | None) -> date | None:
    try:
        return date.fromisoformat(v.strip()[:10]) if v else None
    except ValueError:
        return None


def _iso_dt(v: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(v).replace(tzinfo=UTC) if v else None
    except ValueError:
        return None
