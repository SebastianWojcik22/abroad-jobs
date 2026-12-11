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
  "listing_marker": "Zobacz ofertę"   # 3+ razy na stronie = lista ofert (oferta zdjęta), pomijamy
}
"""

from __future__ import annotations

import html as html_lib
import logging
import re
from datetime import UTC, date, datetime
from typing import Any

from app.config import Settings
from app.sources.base import NormalizedJob, RawJob, Source, make_dedup_hash
from app.sources.http import PoliteClient, RobotsDisallowed
from app.sources.registry import register
from app.sources.text import (
    accommodation_from_label,
    detect_accommodation,
    detect_country,
    extract_labeled,
    html_to_text,
    parse_salary,
    resolve_country,
    salary_type_from_text,
    trim_text,
)

log = logging.getLogger(__name__)


EURO_COUNTRIES = {"DE", "NL", "AT", "BE", "FR", "FI", "IE", "LU"}


@register
class WordPressSource(Source):
    kind = "wp_rest"
    full_listing = True  # pobieramy pełną listę ofert agencji -> brakujące = zdjęte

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
        fields = "id,date_gmt,modified_gmt,link,title,content" + (",acf" if c.get("acf_map") else "")
        extra = "".join(f"&{k}={v}" for k, v in (c.get("query") or {}).items())
        return (
            f"{c['base_url'].rstrip('/')}/wp-json/wp/v2/{c['post_type']}"
            f"?per_page={per_page}&page={page}&_fields={fields}{extra}"
        )

    def fetch(self) -> list[RawJob]:
        http = self._http()
        out: list[RawJob] = []
        max_pages = int(self.config.get("max_pages", 5))
        for page in range(1, max_pages + 1):
            resp = http.get(self.list_url(page))
            items = resp.json()
            for item in items:
                if self._too_old(item):
                    continue
                raw = self._to_raw(item)
                if raw is not None:
                    out.append(raw)
            total_pages = int(resp.headers.get("X-WP-TotalPages", page))
            if page >= total_pages or not items:
                break
        return out

    def _too_old(self, item: dict[str, Any]) -> bool:
        """config max_age_days: pomijamy stare wpisy (np. blogi agencji z ofertami sprzed lat)."""
        days = self.config.get("max_age_days")
        ts = _iso_dt(item.get("modified_gmt") or item.get("date_gmt"))
        return bool(days and ts and (datetime.now(UTC) - ts).days > int(days))

    def _acf_fields(self, item: dict[str, Any]) -> tuple[dict[str, str], bool]:
        """Pola z ACF wg config acf_map (tylko te, które mapujemy: bez danych rekruterów - RODO)."""
        acf = item.get("acf") or {}
        out: dict[str, str] = {}
        for field, key in (self.config.get("acf_map") or {}).items():
            v = acf.get(key)
            if isinstance(v, (str, int, float)) and str(v).strip() and field != "active":
                out[field] = str(v).strip()
        active_key = (self.config.get("acf_map") or {}).get("active")
        active = bool(acf.get(active_key, True)) if active_key else True
        return out, active

    def _to_raw(self, item: dict[str, Any]) -> RawJob | None:
        content_text = html_to_text(item.get("content", {}).get("rendered", ""))
        text, fields = content_text, {}
        acf_fields, active = self._acf_fields(item)
        if not active:
            return None
        if self.config.get("detail") and item.get("link"):
            try:
                text = html_to_text(self._http().get(item["link"]).text)
            except RobotsDisallowed:
                log.warning("%s: robots.txt zabrania strony oferty %s", self.slug, item["link"])
            except Exception as e:  # jedna oferta nie może zatrzymać reszty
                log.warning("%s: nie pobrano szczegółów %s: %s", self.slug, item["link"], e)
        # Strona oferty pokazuje listę wielu ofert (oferta zdjęta, przekierowanie na listę) -> pomijamy.
        if (mark := self.config.get("listing_marker")) and text.count(mark) >= 3:
            log.info("%s: %s to lista ofert, nie oferta – pomijam", self.slug, item.get("link"))
            return None
        if labels := self.config.get("labels"):
            fields = extract_labeled(text, labels)
        fields = {**fields, **acf_fields}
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
        if (ex := c.get("exclude_title")) and re.search(ex, title, re.I):
            return None  # zawody spoza grupy docelowej (np. IT, marketing)
        fields: dict[str, str] = p.get("fields") or {}
        salary_src = fields.get("salary")
        country_hint = resolve_country(fields.get("country")) or detect_country(title, p.get("text"))
        sal = parse_salary(salary_src) if salary_src else None
        if not sal and salary_src and country_hint in EURO_COUNTRIES:
            # pole stawki bez waluty ("16,00 brutto / godzinę") w kraju strefy euro -> EUR
            sal = parse_salary(re.sub(r"(\d)(\s*(brutto|netto|/))", r"\1 EUR\2", salary_src, count=2))
        if not sal:  # pole bez okresu/waluty -> szukamy stawki w tytule i treści
            sal = parse_salary(f"{title}\n{p.get('text') or ''}")
        sal_type = sal.type if sal else None
        if sal and sal_type == "unknown":
            sal_type = salary_type_from_text(sal.min, p.get("text"))
        acc = accommodation_from_label(fields.get("accommodation")) or detect_accommodation(p.get("text"))
        country = resolve_country(fields.get("country"))
        if not country:
            country = detect_country(title, p.get("text")) if c.get("country", "auto") == "auto" else c["country"]
        country = country or c.get("default_country")
        if not country or country == "PL":
            return None  # interesują nas tylko oferty za granicą
        return NormalizedJob(
            accommodation=acc.status,
            accommodation_cost=acc.cost,
            accommodation_currency=acc.currency,
            accommodation_cost_period=acc.period,
            dedup_hash=make_dedup_hash(self.slug, str(p["id"])),
            title=title,
            description=(p.get("text") or "")[:20000] or None,
            employer_name=fields.get("employer")
            or self._employer_from_text(p.get("text"), title)
            or c.get("employer_name")
            or "Klient agencji (nazwa nieujawniona)",
            country=country,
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

    def _employer_from_text(self, text: str | None, title: str | None = None) -> str | None:
        """config employer_regex (treść) / employer_title_regex (tytuł): nazwa pracodawcy w grupie 1."""
        for key, src in (("employer_title_regex", title), ("employer_regex", text)):
            rx = self.config.get(key)
            if rx and src and (m := re.search(rx, src)):
                name = m.group(1).strip(" ,.-–")
                if 2 <= len(name) <= 80:
                    return name
        return None

    def employer_info(self, raw: RawJob) -> dict[str, Any] | None:
        f = raw.payload.get("fields") or {}
        name = f.get("employer") or self._employer_from_text(raw.payload.get("text"), raw.payload.get("title"))
        if not name:
            return None  # agencja nie podała pracodawcy
        job = self.normalize(raw)
        return {"name": name, "country": job.country if job else None, "city": f.get("city")}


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
