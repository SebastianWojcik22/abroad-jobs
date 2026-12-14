"""Strony kariery pracodawców z mapą ofert (sitemap.xml) i danymi JobPosting (schema.org JSON-LD).

Pracodawcy publikują te dane właśnie po to, żeby oferty trafiały do wyszukiwarek ofert (Google for Jobs).
Bierzemy tylko adresy z sitemapy, na które pozwala robots.txt (PoliteClient); praktyki i naukę zawodu odrzucamy
(EXCLUDE_TITLE sprawdzamy już na adresie URL, zanim pobierzemy stronę oferty).

Opis = opis z JSON-LD + (opcjonalnie) wycinek strony od `body_start` do `body_end` – bez sekcji z benefitami
(kwoty typu „bonus CHF 500” nie mogą udawać stawki) i bez danych kontaktowych rekruterów (RODO).
Stawka tylko z baseSalary (gdy podana kwota) albo z opisu oferty – nic nie dopisujemy.

config: {"adapter": "jsonld_sitemap", "company": "migros", "sitemap": "https://…/jobs-sitemap.xml",
         "url_include": "/job/", "country": "CH", "countries": ["CH"], "employer": "(opcjonalnie)",
         "body_start": ["Was Sie bewegen"], "body_end": ["Was wir Ihnen bieten"], "max_jobs": 300, "delay_s": 1}

Dodatkowo (opcjonalnie):
- "sitemap" może być listą adresów; indeks map (<sitemapindex>) rozwijamy o jeden poziom
  ("sitemap_include": regex, które mapy z indeksu brać);
- "sitemaps_from_robots": "https://…/robots.txt" – mapy z linii „Sitemap:” w robots.txt (np. refline:
  jedna wspólna platforma wielu pracodawców);
- "job_key": regex z jedną grupą = ta sama oferta pod kilkoma adresami (wersje językowe); zostaje jeden adres,
  najlepiej pasujący do pierwszego elementu "prefer" (np. ["/pub/de/", "/pub/1/"]); numer z grupy staje się
  identyfikatorem oferty;
- "only_basic": true – pomijamy tytuły specjalistów (classify_segment), gdy źródło to głównie specjaliści.
- "listing": {"url": "https://…/careercenter/123/?lang=de&offset={offset}", "link": "<regex z grupą = adres oferty>",
  "step": 7, "max_pages": 200} – gdy pracodawca nie ma mapy ofert, a lista ofert jest stronicowana na serwerze
  (np. Prospective). Strony listy pobieramy po kolei, aż przestaną zwracać nowe adresy.
"""

from __future__ import annotations

import html
import json
import logging
import re
from decimal import Decimal
from typing import Any
from urllib.parse import unquote, urljoin, urlparse

from app.classify import classify_segment
from app.sources.ats import AtsSource, _dec
from app.sources.base import NormalizedJob, RawJob
from app.sources.registry import register
from app.sources.text import html_to_text, trim_text

log = logging.getLogger(__name__)

_LOC = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>")
_SITEMAP_LINE = re.compile(r"^\s*sitemap:\s*(\S+)", re.I | re.M)
_LD = re.compile(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", re.S | re.I)
_BODY = re.compile(r"<body[^>]*>(.*)</body>", re.S | re.I)
_PERIOD = {"HOUR": "hour", "DAY": "day", "WEEK": "week", "MONTH": "month", "YEAR": "year"}


def find_job_posting(page: str) -> dict[str, Any] | None:
    """Pierwszy obiekt @type=JobPosting z bloków JSON-LD (także w @graph albo w liście)."""
    for m in _LD.finditer(page):
        try:
            data = json.loads(m.group(1).strip())
        except ValueError:
            continue
        stack = [data]
        while stack:
            d = stack.pop()
            if isinstance(d, list):
                stack.extend(d)
            elif isinstance(d, dict):
                t = d.get("@type")
                if t == "JobPosting" or (isinstance(t, list) and "JobPosting" in t):
                    return d
                if "@graph" in d:
                    stack.append(d["@graph"])
    return None


def slug_text(url: str) -> str:
    """Tekst z adresu oferty do wstępnego filtra: '/job/x/verkauferin-fleisch/uuid' -> 'verkauferin fleisch'."""
    parts = [p for p in unquote(urlparse(url).path).split("/") if p]
    words = [p for p in parts if not re.fullmatch(r"[0-9a-f-]{16,}|\d+", p)]
    return " ".join(words[-1:]).replace("-", " ").replace("_", " ")


def salary_from_ld(base: Any) -> tuple[Decimal | None, Decimal | None, str | None, str | None] | None:
    if not isinstance(base, dict):
        return None
    val = base.get("value")
    cur = (base.get("currency") or "").upper() or None
    if isinstance(val, dict):
        lo, hi = _dec(val.get("minValue")), _dec(val.get("maxValue"))
        single = _dec(val.get("value"))
        per = _PERIOD.get(str(val.get("unitText") or "").upper())
    else:
        lo = hi = None
        single = _dec(val)
        per = None
    lo = lo or single
    if lo is None or not cur or not per:
        return None
    return lo, hi if hi and hi != lo else None, cur, per


def clean_title(title: str) -> str:
    """Tytuł bywa z HTML („Verkauf (w/m/d)<BR />TopShop Winznau”) – zostaje czysty tekst w jednej linii."""
    t = re.sub(r"<[^>]+>", " ", html.unescape(title))
    return re.sub(r"\s+", " ", t).strip()


def dedupe_urls(urls: list[str], job_key: str | None, prefer: list[str] | None) -> list[str]:
    """Jedna oferta = jeden adres. Bez job_key nic nie zmieniamy; adresy bez dopasowania zostają osobno."""
    if not job_key:
        return urls
    rx = re.compile(job_key)
    prefer = prefer or []

    def rank(u: str) -> int:
        return next((i for i, p in enumerate(prefer) if p in u), len(prefer))

    best: dict[str, str] = {}
    for u in urls:
        m = rx.search(u)
        key = m.group(1) if m else u
        if key not in best or rank(u) < rank(best[key]):
            best[key] = u
    return list(best.values())


@register
class JsonLdSitemapSource(AtsSource):
    kind = "jsonld_sitemap"

    def fetch(self) -> list[RawJob]:
        cfg = self.config
        include = re.compile(cfg.get("url_include") or ".")
        urls = [u for u in self._sitemap_urls() if include.search(u)]
        urls = dedupe_urls(list(dict.fromkeys(urls)), cfg.get("job_key"), cfg.get("prefer"))
        country = (cfg.get("country") or "").upper() or None
        key_rx = re.compile(cfg["job_key"]) if cfg.get("job_key") else None
        cand = [u for u in urls if self.wanted(slug_text(u) or "x", country)]
        cand = cand[: int(cfg.get("max_jobs", 300))]
        out = []
        for u in cand:
            try:
                page = self._http().get(u).text
            except Exception as e:  # pojedyncza oferta nie może zatrzymać całego źródła
                log.warning("%s: %s – %s", self.slug, u, e)
                continue
            jp = find_job_posting(page)
            if not jp or not self.wanted(jp.get("title") or "", self._country(jp) or country):
                continue
            if cfg.get("only_basic") and classify_segment(jp.get("title") or "")[0] == "pro":
                continue  # źródło z przewagą specjalistów: bierzemy tylko proste prace
            body = ""
            if cfg.get("body_start") or cfg.get("body_end"):
                m = _BODY.search(page)
                text = html_to_text(m.group(1) if m else page)
                if cfg.get("body_start") and not any(s in text for s in cfg["body_start"]):
                    text = ""
                body = trim_text(text, cfg.get("body_start"), cfg.get("body_end")) if text else ""
            ident = jp.get("identifier")
            ext = (ident.get("value") if isinstance(ident, dict) else ident) or u
            if key_rx and (km := key_rx.search(u)):  # numer oferty bywa unikalny tylko w obrębie firmy
                ext = km.group(1)
            out.append(RawJob(source_slug=self.slug, external_id=str(ext), url=u,
                              payload={"ld": jp, "body": body[:15000], "url": u},
                              hash_fields=["ld", "body"]))  # fmt: skip
        log.info("JSON-LD %s: %d adresów, %d kandydatów, %d ofert", self.company, len(urls), len(cand), len(out))
        return out

    def _sitemap_urls(self) -> list[str]:
        cfg = self.config
        if cfg.get("listing"):
            return self._listing_urls(cfg["listing"])
        maps = cfg.get("sitemap") or []
        maps = [maps] if isinstance(maps, str) else list(maps)
        if cfg.get("sitemaps_from_robots"):
            maps += _SITEMAP_LINE.findall(self._http().get(cfg["sitemaps_from_robots"]).text)
        if not maps:
            raise ValueError(f"{self.slug}: brak config.sitemap ani config.sitemaps_from_robots")
        child_rx = re.compile(cfg.get("sitemap_include") or ".")
        out: list[str] = []
        for sm in dict.fromkeys(maps):
            try:
                xml = self._http().get(sm).text
            except Exception as e:  # jedna mapa nie może zatrzymać całego źródła
                log.warning("%s: mapa %s – %s", self.slug, sm, e)
                continue
            locs = [urljoin(sm, u) for u in _LOC.findall(xml)]
            if "<sitemapindex" not in xml:
                out += locs
                continue
            for child in (u for u in locs if child_rx.search(u)):
                try:
                    out += [urljoin(child, u) for u in _LOC.findall(self._http().get(child).text)]
                except Exception as e:
                    log.warning("%s: mapa %s – %s", self.slug, child, e)
        return out

    def _listing_urls(self, lst: dict[str, Any]) -> list[str]:
        link = re.compile(lst["link"])
        step, out = int(lst.get("step", 10)), []
        for page in range(int(lst.get("max_pages", 200))):
            url = lst["url"].format(offset=page * step, page=page + 1)
            try:
                page_html = self._http().get(url).text
            except Exception as e:
                log.warning("%s: lista %s – %s", self.slug, url, e)
                break
            found = [urljoin(url, m) for m in link.findall(page_html)]
            new = [u for u in found if u not in out]
            if not new:
                break
            out += new
        return out

    def _country(self, jp: dict[str, Any]) -> str | None:
        locs = jp.get("jobLocation") or []
        for loc in locs if isinstance(locs, list) else [locs]:
            addr = (loc or {}).get("address") or {}
            c = addr.get("addressCountry") if isinstance(addr, dict) else None
            if isinstance(c, dict):
                c = c.get("name")
            if isinstance(c, str) and len(c.strip()) == 2:
                return c.strip().upper()
        return None

    def normalize(self, raw: RawJob) -> NormalizedJob | None:
        jp, body = raw.payload.get("ld") or {}, raw.payload.get("body") or ""
        locs = jp.get("jobLocation") or []
        loc = (locs[0] if isinstance(locs, list) and locs else locs) or {}
        addr = loc.get("address") if isinstance(loc, dict) else {}
        addr = addr if isinstance(addr, dict) else {}
        org = jp.get("hiringOrganization")
        employer = org.get("name") if isinstance(org, dict) else org
        desc = f"{jp.get('description') or ''}\n\n{body}".strip()
        city = (addr.get("addressLocality") or "").strip() or None
        if city and city.isupper():  # „ZUERICH” -> „Zuerich”
            city = city.title()
        return self.build(
            raw,
            title=clean_title(jp.get("title") or ""),
            description_html=desc.replace("\n", "<br>"),
            employer=employer,
            country=self._country(jp) or (self.config.get("country") or "").upper(),
            city=city,
            region=(addr.get("addressRegion") or "").strip() or None,
            url=raw.payload.get("url") or raw.url or "",
            published=jp.get("datePosted"),
            deadline=None,
            contract=f"{jp.get('employmentType') or ''} {jp.get('workHours') or ''}",
            salary=salary_from_ld(jp.get("baseSalary")),
        )
