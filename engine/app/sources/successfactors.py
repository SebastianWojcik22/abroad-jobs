"""Strony kariery SAP SuccessFactors (Career Site Builder): mapa ofert + strona oferty renderowana na serwerze.

Takie strony nie mają JSON-LD (tylko mikrodane bez pól), więc bierzemy:
- adresy ofert z sitemap.xml (robots.txt na tych stronach zakazuje tylko /services/, /talentcommunity/ itp.),
- tytuł z og:title albo <title> („Tytuł Stellendetails | Firma”),
- treść strony od `body_start` do `body_end` (bez benefitów i kontaktów rekruterów),
- miejsce z linii „Adresse: ulica, 8152 Opfikon” albo z adresu oferty („/job/Schlieren-…-8952/123/”).
Kraj: 4-cyfrowy kod pocztowy = CH, 5-cyfrowy = DE (SV Group publikuje też oferty z Niemiec).
Stawka tylko, gdy jest w treści ogłoszenia – nic nie dopisujemy.

config: {"adapter": "successfactors", "company": "sv-group", "employer": "SV Group",
         "sitemap": "https://jobs.sv-group.com/sitemap.xml", "url_include": "/job/", "country": "CH",
         "countries": ["CH"], "body_start": ["Stellenbeschreibung"], "body_end": ["Das bieten wir dir"],
         "only_basic": false, "assume_country": false, "max_jobs": 400, "delay_s": 1}
"assume_country": true – gdy nie da się ustalić miejsca, przyjmij "country" (pracodawca działa tylko w CH).
"""

from __future__ import annotations

import html
import logging
import re
from urllib.parse import unquote, urlparse

from app.classify import classify_segment
from app.sources.ats import AtsSource
from app.sources.base import NormalizedJob, RawJob
from app.sources.jsonld import _LOC
from app.sources.registry import register
from app.sources.text import html_to_text, trim_text

log = logging.getLogger(__name__)

_OG_TITLE = re.compile(r'<meta[^>]+property="og:title"[^>]+content="([^"]*)"', re.I)
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)
_TITLE_TAIL = re.compile(
    r"\s*(?:Stellendetails|Job Details|Détails du poste|Détails de l'offre|Dettagli lavoro)?\s*\|.*$", re.I | re.S
)
_SCRIPTS = re.compile(r"<(script|style|noscript)[^>]*>.*?</\1>", re.S | re.I)
_BODY = re.compile(r"<body[^>]*>(.*)</body>", re.S | re.I)
_ADDRESS = re.compile(r"^(?:Adresse|Address|Arbeitsort|Lieu de travail|Ort)\s*:?\s*(.*)$", re.I | re.M)
_ZIP_CITY = re.compile(r"\b(\d{4,5})\s+([A-ZÄÖÜÉÈ][^\n,;|]{1,40})")
_URL_ZIP = re.compile(r"-(\d{4,5})$")
_JOB_ID = re.compile(r"/(\d{6,})/?$")


def page_title(page: str) -> str:
    m = _OG_TITLE.search(page) or _TITLE.search(page)
    t = html.unescape(m.group(1)) if m else ""
    return re.sub(r"\s+", " ", _TITLE_TAIL.sub("", t)).strip()


def zip_country(zip_code: str) -> str | None:
    return {4: "CH", 5: "DE"}.get(len(zip_code))


def location(text: str, url: str) -> tuple[str | None, str | None]:
    """(kraj, miasto) z linii adresu, a gdy jej brak – z adresu oferty."""
    for m in _ADDRESS.finditer(text):
        line = m.group(1).strip()
        if not line:  # wartość bywa w następnej linii
            rest = text[m.end() :].lstrip("\n").split("\n", 1)[0]
            line = rest.strip()
        z = _ZIP_CITY.search(line)
        if z:
            return zip_country(z.group(1)), z.group(2).strip()
    parts = [p for p in unquote(urlparse(url).path).split("/") if p]
    slug = parts[-2] if len(parts) >= 2 and _JOB_ID.search(url) else (parts[-1] if parts else "")
    z = _URL_ZIP.search(slug)
    if z:
        return zip_country(z.group(1)), slug.split("-")[0] or None
    return None, None


@register
class SuccessFactorsSource(AtsSource):
    kind = "successfactors"

    def fetch(self) -> list[RawJob]:
        cfg = self.config
        if not cfg.get("sitemap"):
            raise ValueError(f"{self.slug}: brak config.sitemap")
        include = re.compile(cfg.get("url_include") or "/job/")
        urls = list(dict.fromkeys(u for u in _LOC.findall(self._http().get(cfg["sitemap"]).text) if include.search(u)))
        country = (cfg.get("country") or "").upper() or None
        out: list[RawJob] = []
        for u in urls[: int(cfg.get("max_jobs", 400))]:
            try:
                page = self._http().get(u).text
            except Exception as e:  # pojedyncza oferta nie może zatrzymać całego źródła
                log.warning("%s: %s – %s", self.slug, u, e)
                continue
            title = page_title(page)
            m = _BODY.search(page)
            text = html_to_text(_SCRIPTS.sub("", m.group(1) if m else page))
            c, city = location(text, u)
            if not self.wanted(title, c or (country if cfg.get("assume_country") else None)):
                continue
            if cfg.get("only_basic") and classify_segment(title)[0] == "pro":
                continue
            body = trim_text(text, cfg.get("body_start"), cfg.get("body_end"))
            idm = _JOB_ID.search(u)
            out.append(RawJob(source_slug=self.slug, external_id=idm.group(1) if idm else u, url=u,
                              payload={"title": title, "body": body[:15000], "city": city,
                                       "country": c or country, "url": u},
                              hash_fields=["title", "body"]))  # fmt: skip
        log.info("SuccessFactors %s: %d adresów, %d ofert", self.company, len(urls), len(out))
        return out

    def normalize(self, raw: RawJob) -> NormalizedJob | None:
        p = raw.payload
        return self.build(
            raw,
            title=p.get("title") or "",
            description_html=(p.get("body") or "").replace("\n", "<br>"),
            employer=None,
            country=(p.get("country") or self.config.get("country") or "").upper(),
            city=p.get("city"),
            url=p.get("url") or raw.url or "",
            contract=p.get("title"),
        )
