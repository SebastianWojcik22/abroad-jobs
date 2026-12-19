"""Norwegia: NAV Job Vacancy Feed (pam-stilling-feed). Oficjalne, bezpłatne API NAV.

Dokumentacja: https://github.com/navikt/pam-stilling-feed/blob/main/docs/index.markdown
Warunki:      https://arbeidsplassen.nav.no/vilkar-api
- Token: NAV_API_TOKEN (prywatny, na wniosek mailem) albo publiczny token z /api/publicToken
  (rotowany; wg NAV "do eksperymentów").
- Feed to dziennik zmian: idziemy od If-Modified-Since do końca, bierzemy OSTATNI wpis dla każdego ogłoszenia.
- Nieaktywne ogłoszenia trzeba usuwać -> inactive_external_ids (pipeline oznacza je jako wygasłe).
- Bez Finn.no. Nie zapisujemy contactList (dane osobowe), tylko dane pracodawcy.
- Proste prace wybieramy po kodzie STYRK08 (ISCO-08): 51, 6, 7, 8, 9.

config: {"adapter": "nav", "days_back": 3, "max_pages": 30, "max_details": 3000, "delay_s": 0.2}
"""

from __future__ import annotations

import logging
import re
import time
from datetime import UTC, date, datetime
from email.utils import formatdate
from typing import Any

from app.config import Settings
from app.countries import nav_country
from app.sources.base import NormalizedJob, RawJob, Source, SourceNotConfigured, make_dedup_hash
from app.sources.http import PoliteClient
from app.sources.registry import register
from app.sources.text import detect_accommodation, html_to_text, parse_salary

log = logging.getLogger(__name__)

BASE = "https://pam-stilling-feed.nav.no"
SIMPLE_STYRK_PREFIXES = ("51", "6", "7", "8", "9")
KR_CURRENCY = {"NO": "NOK", "SE": "SEK", "DK": "DKK", "FO": "DKK"}  # „kr” w ogłoszeniu = waluta kraju pracy


def styrk_codes(ad: dict[str, Any]) -> list[str]:
    return [
        str(c.get("code")) for c in ad.get("categoryList") or [] if c.get("categoryType") == "STYRK08" and c.get("code")
    ]


def is_simple_job(ad: dict[str, Any], pro_prefixes: tuple[str, ...] = ()) -> bool:
    """Proste prace (STYRK 51, 6–9) oraz – gdy podane w konfiguracji – zawody specjalistów (np. 25 = IT)."""
    codes = styrk_codes(ad)
    return bool(codes) and any(c.startswith(SIMPLE_STYRK_PREFIXES + pro_prefixes) for c in codes)


def _contract(ad: dict[str, Any]) -> str | None:
    e = f"{ad.get('engagementtype') or ''} {ad.get('extent') or ''}".lower()
    if "sesong" in e:
        return "seasonal"
    if "vikariat" in e or "engasjement" in e or "prosjekt" in e:
        return "temporary"
    if "deltid" in e:
        return "part_time"
    if "fast" in e or "heltid" in e:
        return "full_time"
    return None


@register
class NavSource(Source):
    kind = "nav"

    def __init__(self, slug: str, config: dict[str, Any] | None = None, client: PoliteClient | None = None):
        super().__init__(slug, config)
        self._client = client
        self.inactive_external_ids: set[str] = set()

    def _http(self) -> PoliteClient:
        if self._client is None:
            self._client = PoliteClient(Settings.from_env(), delay_s=float(self.config.get("delay_s", 0.2)))
        return self._client

    def _token(self) -> str:
        tok = Settings.from_env().nav_api_token
        if tok:
            return tok
        m = re.search(r"eyJ[\w.-]+", self._http().get(f"{BASE}/api/publicToken").text)
        if not m:
            raise SourceNotConfigured("Brak NAV_API_TOKEN i nie udało się pobrać publicznego tokenu NAV.")
        return m.group(0)

    def fetch(self) -> list[RawJob]:
        http = self._http()
        auth = {"Authorization": f"Bearer {self._token()}", "Accept": "application/json"}
        since = formatdate(time.time() - float(self.config.get("days_back", 2)) * 86400, usegmt=True)
        latest: dict[str, dict[str, Any]] = {}
        resp = http.get(f"{BASE}/api/v1/feed", headers={**auth, "If-Modified-Since": since})
        for _ in range(int(self.config.get("max_pages", 20))):
            page = resp.json()
            for it in page.get("items") or []:
                latest[it["_feed_entry"]["uuid"]] = it
            if not page.get("next_url"):
                break
            resp = http.get(BASE + page["next_url"], headers=auth)

        self.inactive_external_ids = {u for u, it in latest.items() if it["_feed_entry"]["status"] != "ACTIVE"}
        active = [it for it in latest.values() if it["_feed_entry"]["status"] == "ACTIVE"]
        pro = tuple(str(p) for p in self.config.get("pro_styrk_prefixes") or ())
        out: list[RawJob] = []
        for it in active[: int(self.config.get("max_details", 1500))]:
            try:
                entry = http.get(BASE + it["url"], headers=auth).json()
            except Exception as e:  # jedna oferta nie może zatrzymać reszty
                log.warning("NAV: szczegóły %s: %s", it.get("url"), e)
                continue
            ad = entry.get("ad_content")
            if not ad or entry.get("status") != "ACTIVE":
                self.inactive_external_ids.add(entry.get("uuid") or it["_feed_entry"]["uuid"])
                continue
            if not is_simple_job(ad, pro):
                continue
            ad = {k: v for k, v in ad.items() if k != "contactList"}  # RODO: bez danych osób kontaktowych
            out.append(
                RawJob(
                    source_slug=self.slug,
                    external_id=ad["uuid"],
                    url=ad.get("link") or ad.get("sourceurl"),
                    payload=ad,
                    hash_fields=["uuid", "updated", "title", "description", "expires"],
                )
            )
        log.info("NAV: %d ogłoszeń w oknie, %d aktywnych, %d prostych prac", len(latest), len(active), len(out))
        return out

    def normalize(self, raw: RawJob) -> NormalizedJob | None:
        ad = raw.payload
        title = (ad.get("title") or "").strip()
        url = ad.get("link") or ad.get("sourceurl") or ad.get("applicationUrl")
        if not title or not url:
            return None
        desc = html_to_text(ad.get("description") or "")
        loc = (ad.get("workLocations") or [{}])[0]
        emp = ad.get("employer") or {}
        # kraj pracy z ogłoszenia: NAV ma też oferty z pracą na Cyprze, w Hiszpanii, w CERN (19.12.2026)
        country = nav_country(loc.get("country"))
        sal = parse_salary(desc, kr_currency=KR_CURRENCY.get(country))
        acc = detect_accommodation(desc)
        text = f"{title} {ad.get('engagementtype') or ''}".lower()
        return NormalizedJob(
            dedup_hash=make_dedup_hash(self.slug, raw.external_id or ad["uuid"]),
            title=title,
            description=desc[:20000] or None,
            employer_name=(emp.get("name") or "Pracodawca (Norwegia)").strip(),
            country=country,
            region=(loc.get("county") or "").title() or None,
            city=(loc.get("city") or loc.get("municipal") or "").title() or None,
            industry=((ad.get("occupationCategories") or [{}])[0] or {}).get("level1"),
            contract_type=_contract(ad),
            seasonality="summer" if "sommer" in text else "winter" if "vinter" in text else None,
            application_deadline=_date(ad.get("applicationDue")),
            published_at=_dt(ad.get("published")),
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
            apply_url=ad.get("applicationUrl") or url,
        )

    def employer_info(self, raw: RawJob) -> dict[str, Any] | None:
        emp = raw.payload.get("employer") or {}
        if not emp.get("name"):
            return None
        return {
            "name": emp["name"].strip(),
            "country": nav_country(((raw.payload.get("workLocations") or [{}])[0] or {}).get("country")),
            "org_number": emp.get("orgnr"),
            "website_url": emp.get("homepage"),
        }


def _date(v: str | None) -> date | None:
    try:
        return date.fromisoformat(v[:10]) if v and re.match(r"\d{4}-\d{2}-\d{2}", v) else None
    except ValueError:
        return None


def _dt(v: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(v).astimezone(UTC) if v else None
    except ValueError:
        return None
