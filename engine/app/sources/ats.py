"""Publiczne API systemów rekrutacyjnych (ATS) pracodawców: Recruitee, Greenhouse, Personio.

To oficjalne, publiczne interfejsy, które firmy udostępniają do publikacji ofert na stronach kariery i w portalach:
- Recruitee Careers Site API:   https://docs.recruitee.com/reference/offers  (bez klucza, /api/offers)
- Greenhouse Job Board API:     https://developers.greenhouse.io/job-board.html  (bez klucza)
- Personio XML feed:            https://developer.personio.de/docs/retrieving-open-job-positions  (bez klucza)

Jedno źródło = jeden pracodawca (config.company). Bierzemy tylko kraje z config.countries i tylko proste prace:
tytuł nie może pasować do EXCLUDE_TITLE (biuro, kadra, staże, nauka zawodu). Stawki tylko z ogłoszenia
(pole salary w Recruitee albo kwota w opisie) – nic nie dopisujemy.

SmartRecruiters NIE: robots.txt api.smartrecruiters.com zabrania wszystkim poza LinkedInBot (sprawdzone 2026-12-10).

config: {"adapter": "recruitee"|"greenhouse"|"personio", "company": "<slug>",
         "countries": ["CH", "DE", ...], "employer": "Nazwa (opcjonalnie)", "country": "CH" (Personio/Greenhouse:
         kraj domyślny), "max_jobs": 400, "delay_s": 0.5, "title_exclude": "regex (opcjonalnie, dodatkowy)"}
"""

from __future__ import annotations

import html
import logging
import re
import xml.etree.ElementTree as ET
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.config import Settings
from app.sources.base import NormalizedJob, RawJob, Source, make_dedup_hash
from app.sources.http import PoliteClient
from app.sources.registry import register
from app.sources.text import detect_accommodation, html_to_text, parse_salary

log = logging.getLogger(__name__)

# Stanowiska, których nie pokazujemy (nie są „prostą pracą za granicą”): biuro, kadra, IT, staże, nauka zawodu.
EXCLUDE_TITLE = re.compile(
    r"manager|managerin|director|directeur|direktor|head\s+of|\bhead\b|leiter|leitung|responsable|lead\b|teamlead"
    r"|supervisor|superviseur|coordinator|koordinator|coordinat|engineer|ingenieur|ingénieur|developer|entwickler"
    r"|analyst|account|controller|buchhalt|comptab|finance|finanz|marketing|sales|vertrieb|verkaufsberater|vente"
    r"|commercial|recruit|talent|\bhr\b|human\s+resources|personal(?:referent|berater|leiter)|consultant|berater"
    r"|specialist|spezialist|spécialiste|expert|architect|designer|legal|jurist|(?-i:\bIT\b)|software|data\b"
    r"|product\s+owner|project|projekt|projet|assistant\s+manager|assistent(?:in)?\s+der|executive|officer|chef\b"
    r"|souschef|sous-chef|chef\s+de|küchenchef|chef\s+de\s+partie|demi\s+chef|commis\s+de\s+rang\s+senior"
    r"|intern\b|internship|praktik|stagiaire|\bstage\b|apprenti|lehrling|lernende|ausbildung|azubi|trainee|werkstudent"
    r"|student|duales|apprentice|freelance|freiberuf|\bceo\b|\bcfo\b|\bcoo\b|revenue|reservation|reservierung"
    r"|réception|reception|rezeption|front\s+office|guest\s+relation|concierge|night\s+audit|sommelier|barkeeper"
    r"|bartender|einkäufer|buyer|purchas|quality|qualität|qhse|hse\b|safety|sicherheitsfachkraft|teacher|lehrer"
    r"|arzt|ärzt|doctor|nurse|pflegefach|therap|apothe|pharma|elektriker|electricien|mechatroni|techniker|technicien"
    r"|(?<!haus)meister|polier|filialleit|hoofd\b|teamleider|leidinggevend|co[öo]rdinat|inkoper|tender|strateeg|forwarder|administrat|leerling|\bbbl\b|stagiair|adviseur|planner|werkvoorbereid|calculat|klantenservice|customer\s+service|store\s+manager|shop\s+manager|area|regional|district|national|global|corporate",
    re.I,
)

COUNTRY_NAMES = {
    "CH": r"switzerland|schweiz|suisse|svizzera|zürich|zurich|genève|geneva|genf|basel|bern|lausanne|luzern|lucerne"
    r"|lugano|st\.?\s*gallen|winterthur|zug|interlaken|zermatt|davos|st\.?\s*moritz|gstaad|verbier",
    "DE": r"germany|deutschland|berlin|munich|münchen|hamburg|frankfurt|cologne|köln|düsseldorf|dusseldorf"
    r"|stuttgart|leipzig|dresden|nuremberg|nürnberg|hannover|bremen|dortmund|essen",
    "AT": r"austria|österreich|vienna|wien|salzburg|innsbruck|graz|linz",
    "NL": r"netherlands|nederland|amsterdam|rotterdam|utrecht|eindhoven|den\s+haag|the\s+hague|venlo|tilburg",
    "BE": r"belgium|belgië|belgique|brussels|bruxelles|brussel|antwerp|antwerpen|ghent|gent|liège|charleroi",
    "NO": r"norway|norge|oslo|bergen|stavanger|trondheim",
    "SE": r"sweden|sverige|stockholm|göteborg|gothenburg|malmö",
    "DK": r"denmark|danmark|copenhagen|københavn|aarhus",
    "FI": r"finland|suomi|helsinki",
    "IS": r"iceland|ísland|reykjavik|reykjavík",
    "IE": r"ireland|dublin|cork|galway",
    "FR": r"france|paris|lyon|marseille|nice|bordeaux|toulouse",
    "LU": r"luxembourg|luxemburg",
}
_COUNTRY_RX = {k: re.compile(rf"(?<!\w)(?:{v})(?!\w)", re.I) for k, v in COUNTRY_NAMES.items()}
CURRENCY = {"CH": "CHF", "NO": "NOK", "SE": "SEK", "DK": "DKK", "IS": "ISK"}  # reszta: EUR


def country_from_text(text: str | None) -> str | None:
    if not text:
        return None
    for code, rx in _COUNTRY_RX.items():
        if rx.search(text):
            return code
    return None


def _dt(v: Any) -> datetime | None:
    if not v:
        return None
    s = str(v).strip().replace(" UTC", "+00:00").replace("Z", "+00:00")
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def _date(v: Any) -> date | None:
    d = _dt(v)
    return d.date() if d else None


def _dec(v: Any) -> Decimal | None:
    try:
        return Decimal(str(v)) if v not in (None, "", 0, "0") else None
    except (InvalidOperation, ValueError):
        return None


class AtsSource(Source):
    """Wspólna logika: klient HTTP, filtr kraju i tytułu, wspólne mapowanie na NormalizedJob."""

    def __init__(self, slug: str, config: dict[str, Any] | None = None, client: PoliteClient | None = None):
        super().__init__(slug, config)
        self._client = client
        extra = self.config.get("title_exclude")
        self._extra_exclude = re.compile(extra, re.I) if extra else None
        self.countries = {c.upper() for c in self.config.get("countries") or []}

    def _http(self) -> PoliteClient:
        if self._client is None:
            self._client = PoliteClient(Settings.from_env(), delay_s=float(self.config.get("delay_s", 0.5)))
        return self._client

    @property
    def company(self) -> str:
        c = self.config.get("company")
        if not c:
            raise ValueError(f"{self.slug}: brak config.company")
        return c

    def wanted(self, title: str, country: str | None) -> bool:
        if not title or not country:
            return False
        if self.countries and country not in self.countries:
            return False
        if EXCLUDE_TITLE.search(title):
            return False
        return not (self._extra_exclude and self._extra_exclude.search(title))

    def build(
        self,
        raw: RawJob,
        *,
        title: str,
        description_html: str | None,
        employer: str | None,
        country: str,
        city: str | None,
        region: str | None = None,
        url: str,
        apply_url: str | None = None,
        published: Any = None,
        deadline: Any = None,
        contract: str | None = None,
        salary: tuple[Decimal | None, Decimal | None, str | None, str | None] | None = None,
    ) -> NormalizedJob | None:
        if not title or not url:
            return None
        desc = html_to_text(html.unescape(description_html or "")) if description_html else ""
        smin, smax, scur, sper = salary or (None, None, None, None)
        sraw = styp = None
        if smin is None:
            sal = parse_salary(desc, kr_currency=CURRENCY.get(country))
            if sal:
                smin, smax, scur, sper, sraw, styp = sal.min, sal.max, sal.currency, sal.period, sal.raw, sal.type
        acc = detect_accommodation(desc)
        low = f"{title} {contract or ''}".lower()
        return NormalizedJob(
            dedup_hash=make_dedup_hash(self.slug, str(raw.external_id)),
            title=title.strip(),
            description=desc[:20000] or None,
            employer_name=(self.config.get("employer") or employer or self.company).strip(),
            country=country,
            region=region,
            city=city,
            contract_type=_contract(low),
            seasonality=_season(low),
            application_deadline=_date(deadline),
            published_at=_dt(published),
            salary_min=smin,
            salary_max=smax,
            salary_currency=scur,
            salary_period=sper,
            salary_type=styp or ("unknown" if smin is not None else None),
            salary_raw_text=sraw,
            accommodation=acc.status,
            accommodation_cost=acc.cost,
            accommodation_currency=acc.currency,
            accommodation_cost_period=acc.period,
            job_url=url,
            apply_url=apply_url or url,
        )

    def employer_info(self, raw: RawJob) -> dict[str, Any] | None:
        job = self.normalize(raw)
        if not job:
            return None
        return {"name": job.employer_name, "country": job.country, "city": job.city}


def _contract(low: str) -> str | None:
    if re.search(r"saison|season|sesong|säsong", low):
        return "seasonal"
    if re.search(r"(?<!un)befrist|tempor|aushilf|temp\b|interim|zeitarbeit|cdd\b|tijdelijk", low):
        return "temporary"
    if re.search(r"teilzeit|part[\s-]?time|deltid|temps\s+partiel|parttime|\b[1-7]\d\s?%", low):
        return "part_time"
    if re.search(r"vollzeit|full[\s-]?time|heltid|temps\s+plein|fulltime|100\s?%|cdi\b|unbefrist", low):
        return "full_time"
    return None


def _season(low: str) -> str | None:
    if re.search(r"winter|hiver|vinter", low):
        return "winter"
    if re.search(r"sommer|summer|été|zomer", low):
        return "summer"
    return None


@register
class RecruiteeSource(AtsSource):
    kind = "recruitee"

    def fetch(self) -> list[RawJob]:
        data = self._http().get(f"https://{self.company}.recruitee.com/api/offers/").json()
        out = []
        for o in data.get("offers") or []:
            if o.get("status") not in (None, "published"):
                continue
            if not self.wanted(o.get("title") or "", (o.get("country_code") or "").upper() or None):
                continue
            o = {k: v for k, v in o.items() if k not in ("mailbox_email", "translations", "open_questions")}
            out.append(RawJob(source_slug=self.slug, external_id=str(o["id"]), url=o.get("careers_url"), payload=o,
                              hash_fields=["id", "title", "description", "requirements", "salary"]))  # fmt: skip
        out = out[: int(self.config.get("max_jobs", 400))]
        log.info("Recruitee %s: %d ofert", self.company, len(out))
        return out

    def normalize(self, raw: RawJob) -> NormalizedJob | None:
        o = raw.payload
        s = o.get("salary") or {}
        per = {"hour": "hour", "day": "day", "week": "week", "month": "month", "year": "year"}.get(
            s.get("period") or ""
        )
        smin, smax = _dec(s.get("min")), _dec(s.get("max"))
        salary = (smin or smax, smax if smin else None, (s.get("currency") or "").upper() or None, per)
        return self.build(
            raw,
            title=o.get("title") or "",
            description_html=f"{o.get('description') or ''} {o.get('requirements') or ''}",
            employer=o.get("company_name"),
            country=(o.get("country_code") or "").upper(),
            city=o.get("city"),
            region=o.get("state_name"),
            url=o.get("careers_url") or "",
            apply_url=o.get("careers_apply_url"),
            published=o.get("published_at"),
            deadline=o.get("close_at"),
            contract=o.get("employment_type_code"),
            salary=salary if (salary[0] and salary[2] and salary[3]) else None,
        )


@register
class GreenhouseSource(AtsSource):
    kind = "greenhouse"

    def _country(self, job: dict[str, Any]) -> str | None:
        names = [(job.get("location") or {}).get("name") or ""]
        names += [o.get("name") or "" for o in job.get("offices") or []]
        names += [(o.get("location") or "") for o in job.get("offices") or [] if isinstance(o.get("location"), str)]
        for n in names:
            if c := country_from_text(n):
                return c
        return (self.config.get("country") or "").upper() or None

    def fetch(self) -> list[RawJob]:
        data = self._http().get(f"https://boards-api.greenhouse.io/v1/boards/{self.company}/jobs?content=true").json()
        out = []
        for j in data.get("jobs") or []:
            country = self._country(j)
            if not self.wanted(j.get("title") or "", country):
                continue
            j = {k: v for k, v in j.items() if k not in ("data_compliance", "metadata")} | {"_country": country}
            out.append(RawJob(source_slug=self.slug, external_id=str(j["id"]), url=j.get("absolute_url"), payload=j,
                              hash_fields=["id", "title", "updated_at", "content"]))  # fmt: skip
        out = out[: int(self.config.get("max_jobs", 400))]
        log.info("Greenhouse %s: %d ofert", self.company, len(out))
        return out

    def normalize(self, raw: RawJob) -> NormalizedJob | None:
        j = raw.payload
        city = ((j.get("location") or {}).get("name") or "").split(",")[0].strip() or None
        return self.build(
            raw,
            title=j.get("title") or "",
            description_html=j.get("content"),
            employer=j.get("company_name"),
            country=j.get("_country") or "",
            city=city,
            url=j.get("absolute_url") or "",
            published=j.get("first_published") or j.get("updated_at"),
            deadline=j.get("application_deadline"),
        )


@register
class PersonioSource(AtsSource):
    kind = "personio"

    def fetch(self) -> list[RawJob]:
        domain = self.config.get("domain") or "jobs.personio.de"
        text = self._http().get(f"https://{self.company}.{domain}/xml").text
        root = ET.fromstring(text)
        out = []
        for pos in root.iter("position"):
            d: dict[str, Any] = {c.tag: (c.text or "").strip() for c in pos if len(c) == 0}
            d["descriptions"] = [
                {"name": (jd.findtext("name") or "").strip(), "value": (jd.findtext("value") or "").strip()}
                for jd in pos.iter("jobDescription")
            ]
            d["_domain"] = domain
            office = d.get("office") or ""
            country = country_from_text(office) or (self.config.get("country") or "").upper() or None
            d["_country"] = country
            if not self.wanted(d.get("name") or "", country):
                continue
            out.append(RawJob(source_slug=self.slug, external_id=d.get("id"), payload=d,
                              url=f"https://{self.company}.{domain}/job/{d.get('id')}"))  # fmt: skip
        out = out[: int(self.config.get("max_jobs", 400))]
        log.info("Personio %s: %d ofert", self.company, len(out))
        return out

    def normalize(self, raw: RawJob) -> NormalizedJob | None:
        d = raw.payload
        body = " ".join(f"<h3>{x['name']}</h3>{x['value']}" for x in d.get("descriptions") or [])
        url = f"https://{self.company}.{d.get('_domain') or 'jobs.personio.de'}/job/{d.get('id')}"
        return self.build(
            raw,
            title=d.get("name") or "",
            description_html=body,
            employer=d.get("subcompany"),
            country=d.get("_country") or "",
            city=d.get("office") or None,
            url=url,
            published=d.get("createdAt"),
            contract=f"{d.get('employmentType') or ''} {d.get('schedule') or ''}",
        )
