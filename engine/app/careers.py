"""Skan stron pracodawców z katalogu: czy firma ma zakładkę z ofertami pracy.

- Strona główna + 1 podstrona „Jobs / Karriere / Emplois…”, z poszanowaniem robots.txt.
- Zapisujemy tylko adres zakładki, liczbę widocznych nazw stanowisk i znaleziony system rekrutacyjny.
- Bez AI i bez treści ofert: to lista firm do kontaktu i kandydaci na nowe źródła.
"""

from __future__ import annotations

import logging
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from urllib.parse import urljoin, urlsplit

import psycopg

from app.config import Settings
from app.sources.http import PoliteClient, RobotsDisallowed

log = logging.getLogger(__name__)

ATS = {
    "greenhouse": r"boards\.greenhouse\.io|job-boards\.greenhouse",
    "recruitee": r"\.recruitee\.com",
    "personio": r"\.jobs\.personio\.(?:de|com)",
    "softgarden": r"softgarden\.io|\.softgarden\.de",
    "smartrecruiters": r"smartrecruiters\.com",
    "workday": r"myworkdayjobs\.com",
    "successfactors": r"successfactors|jobs\.sap\.com",
    "umantis": r"umantis\.com",
    "refline": r"refline\.ch",
    "dualoo": r"dualoo\.com",
    "prescreen": r"prescreen\.io|onlyfy\.jobs",
    "cvmanager": r"cvmanager\.ch",
    "hotelcareer": r"hotelcareer\.(?:ch|de|com)",
    "jobs.ch": r"jobs\.ch/(?:de|fr|en)/(?:firmen|entreprises)",
}
_ATS = {k: re.compile(v, re.I) for k, v in ATS.items()}
_WORD = r"jobs?\b|karriere|stellen|emplois?|carri[eè]res?|lavor[oa]|careers?|arbeiten bei|werde teil|offerte di lavoro"
_LINK_TEXT = re.compile(
    r"""href=["']([^"'#]+)["'][^>]*>\s*(?:<[^>]+>\s*)*([^<]{0,60}(?:""" + _WORD + r""")[^<]{0,40})""", re.I
)
_LINK_HREF = re.compile(
    r"""href=["']([^"'#]*(?:/jobs?\b|karriere|stellen|emploi|career|carriere|lavora)[^"']*)["']""", re.I
)
_URL_OK = re.compile(r"job|karriere|stellen|emploi|career|carriere|lavor|werde-teil|arbeiten", re.I)
_URL_BAD = re.compile(r"gutschein|voucher|bestellen|shop|payrexx|e-guma|grill|reserv|\.(?:pdf|jpe?g|png)$", re.I)
_ROLES = re.compile(
    r"\b(?:koch|köchin|kellner\w*|servicemitarbeiter\w*|servicefach\w*|réceptionnist\w*|rezeptionist\w*|"
    r"zimmerm[äa]dchen|zimmerfrau|housekeeping|hauswirtschaft\w*|cuisinier\w*|serveur|serveuse|cameriere|"
    r"cameriera|cuoco|cuoca|commis|chef de partie|abwasch\w*|plongeur|allrounder\w*|hilfskoch|barkeeper|"
    r"barmitarbeiter\w*|küchenhilfe|casserolier|lingère|portier)\b",
    re.I,
)
_JSONLD_JOB = re.compile(r'"@type"\s*:\s*"JobPosting"')


def domain(url: str) -> str:
    host = urlsplit(url if "://" in url else f"https://{url}").netloc.lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


def career_links(html: str, base_url: str) -> list[str]:
    """Linki do zakładki z ofertami (po tekście lub adresie), bez sklepów, voucherów i plików."""
    found = [m.group(1) for m in _LINK_TEXT.finditer(html)] + [m.group(1) for m in _LINK_HREF.finditer(html)]
    out: list[str] = []
    for href in found:
        url = urljoin(base_url, href.replace("&amp;", "&"))
        if not url.startswith("http") or url in out or _URL_BAD.search(url) or not _URL_OK.search(url):
            continue
        out.append(url)
    # najpierw linki z tej samej domeny
    return sorted(out, key=lambda u: domain(u) != domain(base_url))


def page_facts(html: str) -> dict[str, Any]:
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return {
        "ats": sorted(k for k, rx in _ATS.items() if rx.search(html)),
        "jsonld": bool(_JSONLD_JOB.search(html)),
        "roles": len(_ROLES.findall(text)),
    }


def scan_site(http: PoliteClient, website: str) -> dict[str, Any]:
    url = website if "://" in website else f"https://{website}"
    home = None
    err = "error"
    for candidate in (re.sub(r"^http://", "https://", url), re.sub(r"^https://", "http://", url)):
        try:
            resp = http.get(candidate)
            home, url = resp.text[:800_000], str(resp.url)
            break
        except RobotsDisallowed:
            return {"error": "robots"}
        except Exception as e:  # strona nie działa – to też informacja
            err = type(e).__name__
    if home is None:
        return {"error": err}
    facts = page_facts(home)
    links = career_links(home, url)
    res: dict[str, Any] = {"careers_url": links[0] if links else None, **facts}
    if links:
        try:
            sub = page_facts(http.get(links[0]).text[:800_000])
            res["ats"] = sorted(set(res["ats"]) | set(sub["ats"]))
            res["jsonld"] = res["jsonld"] or sub["jsonld"]
            res["roles"] = max(res["roles"], sub["roles"])
        except Exception:
            pass
    return res


def scan_careers(
    conn: psycopg.Connection, settings: Settings, limit: int = 3000, country: str | None = None, workers: int = 8
) -> dict[str, int]:
    """Skanuje strony firm z katalogu (jedna wizyta na domenę) i zapisuje wynik przy wszystkich firmach tej domeny."""
    with conn.cursor() as cur:
        cur.execute(
            """select id, website_url from public.employers
               where website_url is not null and careers_checked_at is null
                 and (%s::text is null or country = %s)
               order by last_seen_at desc nulls last""",
            (country, country),
        )
        by_dom: dict[str, list[str]] = defaultdict(list)
        sites: dict[str, str] = {}
        for emp_id, website in cur.fetchall():
            d = domain(website)
            if not d or "." not in d:
                continue
            by_dom[d].append(str(emp_id))
            sites.setdefault(d, website)
    doms = list(sites)[:limit]

    def work(d: str) -> tuple[str, dict[str, Any]]:
        http = PoliteClient(settings, delay_s=0.5)
        http.client.timeout = 12
        try:
            return d, scan_site(http, sites[d])
        finally:
            http.close()

    stats = {"domains": 0, "careers": 0, "roles": 0, "ats": 0, "jsonld": 0, "errors": 0}
    with ThreadPoolExecutor(workers) as ex:
        for d, res in ex.map(work, doms):
            stats["domains"] += 1
            stats["errors"] += "error" in res
            stats["careers"] += bool(res.get("careers_url"))
            stats["roles"] += bool(res.get("roles"))
            stats["ats"] += bool(res.get("ats"))
            stats["jsonld"] += bool(res.get("jsonld"))
            with conn.cursor() as cur:
                cur.execute(
                    """update public.employers set careers_checked_at = now(),
                         careers_url = coalesce(%s, careers_url), careers_roles = %s, ats_type = coalesce(%s, ats_type),
                         careers_jsonld = %s
                       where id = any(%s::uuid[])""",
                    (
                        res.get("careers_url"),
                        res.get("roles"),
                        ",".join(res.get("ats") or []) or None,
                        res.get("jsonld"),
                        by_dom[d],
                    ),
                )
            conn.commit()
            if stats["domains"] % 250 == 0:
                log.info("Skan stron: %s", stats)
    return stats
