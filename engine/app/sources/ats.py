"""Publiczne API systemów rekrutacyjnych (ATS) pracodawców: Recruitee, Greenhouse, Personio.

To oficjalne, publiczne interfejsy, które firmy udostępniają do publikacji ofert na stronach kariery i w portalach:
- Recruitee Careers Site API:   https://docs.recruitee.com/reference/offers  (bez klucza, /api/offers)
- Greenhouse Job Board API:     https://developers.greenhouse.io/job-board.html  (bez klucza)
- Personio XML feed:            https://developer.personio.de/docs/retrieving-open-job-positions  (bez klucza)

Jedno źródło = jeden pracodawca (config.company). Bierzemy tylko kraje z config.countries; tytuł nie może pasować
do EXCLUDE_TITLE (praktyki, nauka zawodu, studenci). Specjalistów (IT, biuro, kierownictwo) oznacza silnik.
Stawki tylko z ogłoszenia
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

from app.classify import DROP_TITLE, classify_segment
from app.config import Settings
from app.sources.base import NormalizedJob, RawJob, Source, make_dedup_hash
from app.sources.http import PoliteClient
from app.sources.registry import register
from app.sources.text import detect_accommodation, html_to_text, parse_salary, plausible_salary

log = logging.getLogger(__name__)

# Odrzucamy tylko praktyki, naukę zawodu, studentów i freelance. IT, biuro i kierownictwo zostają – silnik oznacza je
# jako sekcję „Specjaliści” (classify_segment), a proste prace jako sekcję podstawową.
EXCLUDE_TITLE = DROP_TITLE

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
    # poza Europą (20.12.2026: zakres = cały świat)
    "AU": r"australia|sydney|melbourne|brisbane|adelaide|perth|queensland|new\s+south\s+wales|tasmania",
    "NZ": r"new\s+zealand|aotearoa|auckland|christchurch|queenstown|hawke'?s\s+bay|whakatu",
    "CA": r"canada|toronto|vancouver|montreal|montréal|calgary|edmonton|ottawa|winnipeg|banff|whistler",
}
_COUNTRY_RX = {k: re.compile(rf"(?<!\w)(?:{v})(?!\w)", re.I) for k, v in COUNTRY_NAMES.items()}
# Miejsca spoza naszych krajów – tylko po to, żeby rozpoznać stawkę albo ofertę dla innego kraju (np. „Paris: €51k”).
# Bez Polski: polskie agencje stale piszą o wyjeździe „z Polski”, a stawki i tak dotyczą pracy za granicą.
FOREIGN_NAMES = {
    "ES": r"spain|españa|espana|barcelona|madrid|valencia|málaga|malaga|sevilla",
    "PT": r"portugal|lisbon|lisboa|porto",
    "IT": r"italy|italia|milan|milano|rome|roma|turin|torino",
    "UK": r"united\s+kingdom|\buk\b|england|scotland|london|manchester|edinburgh",
    "US": r"united\s+states|\busa\b|\bu\.s\.|new\s+york|san\s+francisco|seattle|boston|austin|chicago|los\s+angeles",
    "IN": r"india|bangalore|bengaluru|hyderabad|pune",
    "CZ": r"czech|czechia|prague|praha|brno",
    "EE": r"estonia|tallinn",
    "LT": r"lithuania|vilnius",
    "RO": r"romania|bucharest",
    "GR": r"greece|athens",
    "IL": r"israel|tel\s+aviv",
    "AU": r"australia|sydney|melbourne",
    "SG": r"singapore",
    "JP": r"japan|tokyo",
}
_ANY_PLACE_RX = [(k, re.compile(rf"(?<!\w)(?:{v})(?!\w)", re.I)) for k, v in {**COUNTRY_NAMES, **FOREIGN_NAMES}.items()]


def places_in(text: str | None) -> list[tuple[int, str]]:
    """Wszystkie wzmianki o krajach/miastach: [(pozycja, kod kraju)], posortowane wg pozycji."""
    if not text:
        return []
    return sorted((m.start(), code) for code, rx in _ANY_PLACE_RX for m in rx.finditer(text))


def salary_for_country(desc: str, country: str, kr_currency: str | None = None):
    """Stawka z opisu, ale tylko jeśli dotyczy kraju oferty.

    Firmy z wieloma biurami piszą „Barcelona: €49k–80k, Geneva: …” – bierzemy kwotę tylko wtedy, gdy najbliższa
    wzmianka o miejscu PRZED kwotą to kraj oferty (albo żadnego miejsca nie ma). Inaczej szukamy fragmentu po nazwie
    kraju oferty; jeśli i tam nic, stawki nie ma (lepiej brak niż cudza kwota).
    """
    if not desc:
        return None

    def check(text: str):
        sal = parse_salary(text, kr_currency=kr_currency)
        if not sal:
            return None
        pos = text.find(sal.raw)
        before = places_in(text[max(0, pos - 200) : pos]) if pos >= 0 else []
        return sal if (not before or before[-1][1] == country) else False

    first = check(desc)
    if first:
        return first
    if first is None:
        return None
    for pos, code in places_in(desc):
        if code == country and (sal := check(desc[pos : pos + 400])):
            return sal
    return None


CURRENCY = {"CH": "CHF", "NO": "NOK", "SE": "SEK", "DK": "DKK", "IS": "ISK"}  # reszta: EUR


def country_from_text(text: str | None) -> str | None:
    if not text:
        return None
    for code, rx in _COUNTRY_RX.items():
        if rx.search(text):
            return code
    return None


def title_fits_country(title: str, country: str) -> bool:
    """Tytuł typu „Analyst | Spain” przy ofercie oznaczonej jako DE: kraj z tytułu wygrywa -> to nie nasza oferta."""
    found = {code for _, code in places_in(title)}
    return not found or country in found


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
        if self.config.get("only_basic") and classify_segment(title)[0] == "pro":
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
        if not title_fits_country(title, country):
            return None
        if smin is None:
            sal = salary_for_country(desc, country, kr_currency=CURRENCY.get(country))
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
            salary=salary
            if (salary[0] and salary[2] and salary[3] and plausible_salary(salary[0], salary[2], salary[3]))
            else None,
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


TT_NS = "{https://teamtailor.com/locations}"


@register
class TeamtailorSource(AtsSource):
    """Teamtailor (popularny w Skandynawii i Beneluksie): publiczny kanał RSS strony kariery `/jobs.rss`.

    robots.txt stron Teamtailor zakazuje tylko `/app/` (sprawdzone 2026-12-20). Kraj z `tt:country`.
    """

    kind = "teamtailor"

    def fetch(self) -> list[RawJob]:
        host = self.config.get("host") or f"{self.company}.teamtailor.com"
        root = ET.fromstring(self._http().get(f"https://{host}/jobs.rss").text)
        out = []
        for it in root.iter("item"):
            locs = [
                {"city": (loc.findtext(f"{TT_NS}city") or "").strip(), "country": loc.findtext(f"{TT_NS}country") or ""}
                for loc in it.iter(f"{TT_NS}location")
            ]
            country = next((c for loc in locs if (c := country_from_text(loc["country"]))), None)
            country = country or (self.config.get("country") or "").upper() or None
            title = (it.findtext("title") or "").strip()
            if not self.wanted(title, country):
                continue
            d = {
                "guid": it.findtext("guid"),
                "title": title,
                "description": it.findtext("description") or "",
                "link": it.findtext("link"),
                "pubDate": it.findtext("pubDate"),
                "city": next((loc["city"] for loc in locs if loc["city"]), None),
                "_country": country,
            }
            out.append(RawJob(source_slug=self.slug, external_id=d["guid"] or d["link"], url=d["link"], payload=d,
                              hash_fields=["guid", "title", "description"]))  # fmt: skip
        out = out[: int(self.config.get("max_jobs", 400))]
        log.info("Teamtailor %s: %d ofert", self.company, len(out))
        return out

    def normalize(self, raw: RawJob) -> NormalizedJob | None:
        d = raw.payload
        pub = None
        try:
            from email.utils import parsedate_to_datetime

            pub = parsedate_to_datetime(d["pubDate"]).isoformat() if d.get("pubDate") else None
        except (TypeError, ValueError):
            pub = None
        return self.build(
            raw,
            title=d.get("title") or "",
            description_html=d.get("description"),
            employer=self.config.get("employer"),
            country=d.get("_country") or "",
            city=d.get("city"),
            url=d.get("link") or "",
            published=pub,
            deadline=None,
        )
