"""Odkrywanie pracodawców w publicznych ATS (Recruitee, Greenhouse, Personio) i dodawanie ich jako źródeł.

Kandydaci na slug: domeny i nazwy firm z katalogu (employers) oraz lista z `data/ats_seed_names.txt`.
Sondujemy tylko oficjalne publiczne API (bez klucza). 404 = firma nie używa tego ATS. Bez AI, koszt 0.
"""

from __future__ import annotations

import logging
import re
import unicodedata
import urllib.robotparser
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
import psycopg
from psycopg.types.json import Jsonb

from app.config import Settings
from app.sources.ats import country_from_text

log = logging.getLogger(__name__)
SEED = Path(__file__).parent / "data" / "ats_seed_names.txt"
ATS_ORDER = ("recruitee", "greenhouse", "personio", "teamtailor")
TARGET = ["CH", "DE", "AT", "NL", "BE", "NO", "SE", "DK", "FI", "IS", "IE", "LU", "AU", "NZ", "CA"]
LEGAL = re.compile(
    r"\b(gmbh|ag|sa|sarl|ltd|bv|b\.v\.|as|ab|aps|oy|ehf|inc|co|kg|ug|se|nv|srl|sagl|group|gruppe)\b", re.I
)
LICENSE = {
    "recruitee": (
        "Publiczne ogłoszenia pracodawcy (Recruitee Careers API)",
        "https://docs.recruitee.com/reference/offers",
    ),
    "greenhouse": (
        "Publiczne ogłoszenia pracodawcy (Greenhouse Job Board API)",
        "https://developers.greenhouse.io/job-board.html",
    ),
    "personio": (
        "Publiczne ogłoszenia pracodawcy (Personio XML)",
        "https://developer.personio.de/docs/retrieving-open-job-positions",
    ),
    "teamtailor": (
        "Publiczne ogłoszenia pracodawcy (Teamtailor RSS stron kariery)",
        "https://www.teamtailor.com",
    ),
}


def _ascii(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def slug_guesses(name: str | None = None, website: str | None = None) -> list[str]:
    out: list[str] = []
    if website:
        host = re.sub(r"^https?://(www\.)?", "", website.lower()).split("/")[0]
        parts = host.split(".")
        if len(parts) >= 2 and parts[-2] not in ("co", "com"):
            out.append(re.sub(r"[^a-z0-9-]", "", parts[-2]))
    if name:
        n = LEGAL.sub(" ", _ascii(name).lower())
        n = re.sub(r"[^a-z0-9 -]", " ", n).split()
        if n:
            out += ["".join(n), "-".join(n)]
    return [s for i, s in enumerate(out) if 3 <= len(s) <= 40 and s not in out[:i]]


def _robots_ok(client: httpx.Client, url: str) -> bool:
    """robots.txt hosta pozwala pobrać url (21.12.2026: 12 firm z Teamtailor zabrania /jobs.rss)."""
    parts = urlsplit(url)
    rp = urllib.robotparser.RobotFileParser()
    try:
        r = client.get(f"{parts.scheme}://{parts.netloc}/robots.txt")
        rp.parse(r.text.splitlines() if r.status_code == 200 else [])
    except httpx.HTTPError:
        rp.parse([])
    return rp.can_fetch(client.headers.get("User-Agent", "*"), url)


PROBE_URL = {
    "recruitee": "https://{slug}.recruitee.com/api/offers/",
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs",
    "teamtailor": "https://{slug}.teamtailor.com/jobs.rss",
    "personio": "https://{slug}.jobs.personio.de/xml",
}


def _probe(client: httpx.Client, ats: str, slug: str) -> dict[str, Any] | None:
    """Jak `_probe_raw`, ale firma z ofertami, której robots.txt zabrania pobierania, daje None
    (takiej firmy nie dodajemy jako źródła). robots.txt sprawdzamy tylko po trafieniu – mniej zapytań."""
    p = _probe_raw(client, ats, slug)
    if p and p["count"] and not _robots_ok(client, PROBE_URL[ats].format(slug=slug)):
        log.info("Pomijam %s/%s: robots.txt zabrania", ats, slug)
        return None
    return p


def _probe_raw(client: httpx.Client, ats: str, slug: str) -> dict[str, Any] | None:
    """Zwraca {'count': n, 'countries': {...}, 'titles': [...]} albo None, gdy firma nie ma tej zakładki."""
    try:
        if ats == "recruitee":
            r = client.get(f"https://{slug}.recruitee.com/api/offers/")
            if r.status_code != 200:
                return None
            offers = [o for o in r.json().get("offers") or [] if o.get("status") in (None, "published")]
            cs = {(o.get("country_code") or "").upper() for o in offers} - {""}
            names = {o.get("company_name") or "" for o in offers}
            titles = [o.get("title") or "" for o in offers]
            return {"count": len(offers), "countries": cs, "titles": titles, "names": names}
        if ats == "greenhouse":
            r = client.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs")
            if r.status_code != 200:
                return None
            jobs = r.json().get("jobs") or []
            cs = {c for j in jobs if (c := country_from_text((j.get("location") or {}).get("name")))}
            names = {j.get("company_name") or "" for j in jobs}
            return {"count": len(jobs), "countries": cs, "titles": [j.get("title") or "" for j in jobs], "names": names}
        if ats == "teamtailor":
            r = client.get(f"https://{slug}.teamtailor.com/jobs.rss")
            if r.status_code != 200 or not r.text.lstrip().startswith("<"):
                return None
            root = ET.fromstring(r.text)
            items = list(root.iter("item"))
            ns = "{https://teamtailor.com/locations}"
            cs = {c for i in items for loc in i.iter(f"{ns}country") if (c := country_from_text(loc.text))}
            title = root.findtext("channel/title") or ""
            return {"count": len(items), "countries": cs, "titles": [i.findtext("title") or "" for i in items],
                    "names": {title}}  # fmt: skip
        r = client.get(f"https://{slug}.jobs.personio.de/xml")
        if r.status_code != 200 or not r.text.lstrip().startswith("<"):
            return None
        pos = list(ET.fromstring(r.text).iter("position"))
        cs = {c for p in pos if (c := country_from_text(p.findtext("office")))}
        names = {p.findtext("subcompany") or "" for p in pos}
        return {"count": len(pos), "countries": cs, "titles": [p.findtext("name") or "" for p in pos], "names": names}
    except (httpx.HTTPError, ValueError, ET.ParseError):
        return None


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", LEGAL.sub(" ", _ascii(s).lower()))


def same_company(wanted: str, names: set[str]) -> bool:
    """Slug z zgadywania może należeć do innej firmy (np. „kiwi”, „tulip”): bierzemy tylko, gdy nazwa pasuje."""
    w = _norm(wanted)
    if len(w) < 3:
        return False
    return any(w in _norm(n) or (len(_norm(n)) >= 3 and _norm(n) in w) for n in names if n)


def candidate_names(conn: psycopg.Connection, limit: int) -> list[tuple[str | None, str | None]]:
    out: list[tuple[str | None, str | None]] = []
    if SEED.exists():
        out += [(ln.strip(), None) for ln in SEED.read_text().splitlines() if ln.strip() and not ln.startswith("#")]
    with conn.cursor() as cur:
        cur.execute(
            # najpierw firmy z wykrytą zakładką kariery, potem świeżo dodane do katalogu (23.12.2026: bez kolejności
            # limit 5000 brał firmy alfabetycznie po domenie i pomijał nowe katalogi NL/BE/DK/IS/LU)
            "select name, website_url from (select distinct on (website_url) name, website_url, careers_url,"
            " created_at from public.employers where website_url is not null and ats_slug is null"
            " order by website_url, careers_url nulls last) e"
            " order by (careers_url is null), created_at desc limit %s",
            (limit,),
        )
        out += list(cur.fetchall())
        # slugi z linków w ofertach, które już mamy (np. NAV/JobTech kierują na strony kariery w Teamtailor)
        cur.execute(
            r"""select distinct ats || ':' || slug from (
                  select 'teamtailor' ats, (regexp_matches(t, '([a-z0-9-]+)\.teamtailor\.com', 'g'))[1] slug from j
                  union all select 'recruitee', (regexp_matches(t, '([a-z0-9-]+)\.recruitee\.com', 'g'))[1] from j
                  union all select 'personio', (regexp_matches(t, '([a-z0-9-]+)\.jobs\.personio\.de', 'g'))[1] from j
                  union all select 'greenhouse', (regexp_matches(t, 'greenhouse\.io/([a-z0-9-]+)', 'g'))[1] from j
               ) x where slug not in ('www', 'app', 'career', 'boards', 'job-boards', 'embed')""".replace(
                "from j",
                "from (select coalesce(apply_url,'')||' '||coalesce(job_url,'')||' '||coalesce(description,'') t"
                " from public.jobs) j",
            )
        )
        out += [(r[0], None) for r in cur.fetchall()]
    return out


def discover(conn: psycopg.Connection, settings: Settings, limit: int = 5000, workers: int = 8) -> list[dict[str, Any]]:
    seen: set[str] = set()
    cands: list[tuple[str, str]] = []
    explicit: list[tuple[str, str]] = []
    names = candidate_names(conn, limit)
    # 23.12.2026: otwarta transakcja z odczytu trzymała blokadę na jobs przez całe sondowanie (ponad godzinę)
    # i blokowała migrację bazy. Zamykamy ją przed zapytaniami do ATS.
    conn.commit()
    for name, site in names:
        if name and re.fullmatch(r"(recruitee|greenhouse|personio|teamtailor):[a-z0-9-]+", name):
            explicit.append(tuple(name.split(":", 1)))  # type: ignore[arg-type]
            continue
        for g in slug_guesses(name, site):
            if g not in seen:
                seen.add(g)
                cands.append((g, name or g))

    def work(item: tuple[str, str]) -> list[dict[str, Any]]:
        slug, name = item
        res = []
        with httpx.Client(timeout=12, headers={"User-Agent": settings.user_agent}, follow_redirects=True) as c:
            for ats in ATS_ORDER:
                p = _probe(c, ats, slug)
                if p and p["count"] and same_company(name, p.pop("names", set())):
                    res.append({"ats": ats, "slug": slug, "name": name, **p})
        return res

    found: list[dict[str, Any]] = []
    with httpx.Client(timeout=12, headers={"User-Agent": settings.user_agent}, follow_redirects=True) as c:
        for ats, slug in explicit:  # slug podany wprost (np. z linków w ofertach) – bez sprawdzania nazwy
            p = _probe(c, ats, slug)
            if p and p["count"]:
                p.pop("names", None)
                found.append({"ats": ats, "slug": slug, "name": slug, **p})
    with ThreadPoolExecutor(workers) as ex:
        for i, res in enumerate(ex.map(work, cands), 1):
            found += res
            if i % 500 == 0:
                log.info("Sondowanie: %d/%d, trafień %d", i, len(cands), len(found))
    return found


# Stanowiska biurowe/specjalistyczne. Firma, której WSZYSTKIE oferty tak wyglądają, nie ma prostych prac
# (przegląd 20.12: Cresta, Teneo, Tide, Verve… – same „Manager”, „Engineer”, „Analyst”).
OFFICE_TITLE = re.compile(
    r"(?<![a-z])(?:senior|sr\.?|junior|lead|head|chief|director|direktor|manager|managerin|engineer|ingeni\w*|"
    r"developer|entwickler\w*|utvikler|utvecklare|udvikler|architect|analyst|scientist|consultant|berater\w*|"
    r"konsult\w*|counsel|lawyer|advokat|jurist|account\s+executive|designer|product|marketing|controller|"
    r"accountant|recruiter|business\s+development|data|software|devops|cloud|security|finance|legal|"
    r"researcher|forsker|professor|phd|doktorand|praktik\w*|stag\w*|internship|intern|werkstudent\w*|trainee|"
    r"specialist|spezialist\w*|spesialist|rådgiver|r[aå]dgivare|officer|partner|coordinator|koordinator\w*)(?![a-z])",
    re.I,
)
# Proste prace (magazyn, kuchnia, sprzątanie, kierowca, sezon…). Firmę dodajemy tylko, gdy ma choć jedną
# taką ofertę, która nie jest zarazem biurowa – reszta trafiłaby i tak do „specjalistycznych” (D21).
SIMPLE_TITLE = re.compile(
    r"(?<![a-zäöüåæø])(?:\w*helfer\w*|\w*hilfe|aushilfe|\w*mitarbeiter\w*|\w*medarbe[ij]der\w*|\w*medarbetare|"
    r"\w*arbeider\w*|\w*arbetare|\w*fahrer\w*|\w*sjåfør|chauffeur\w*|driver|courier|rider|koch|köchin|kokk|kock|"
    r"cook|chef\s+de\s+partie|kitchen|küche\w*|kjøkken\w*|kök\w*|cleaner\w*|cleaning|reinigung\w*|renholder\w*|"
    r"städ\w*|rengøring\w*|schoonma\w*|housekeep\w*|zimmer\w*|picker|packer|pack\w*|kommissionier\w*|lager\w*|"
    r"warehouse|magazijn\w*|operator\w*|bediener\w*|maschinenf\w*|produktion\w*|production|produksjon\w*|"
    r"forklift|stapler\w*|truck|montage\w*|monteur\w*|montør\w*|hausmeister|vaktmester|servicekraft|service|"
    r"servi[cs]e\w*|kellner\w*|waiter|waitress|barista|bartender|server|rezeption\w*|reception\w*|"
    r"verkäufer\w*|kassierer\w*|butikk\w*|butik\w*|retail|store|crew|team\s*member|assistant|assistent\w*|"
    r"pfleger\w*|betreuer\w*|omsorg\w*|assistanse|personlig|season\w*|saison\w*|sesong\w*|säsong\w*|student|"
    r"vikar\w*|ferie\w*|sommer\w*|sommar\w*|summer|bau\w*|tømrer|snickare|elektriker|schweißer|welder|sveiser|"
    r"maler|painter|gärtner\w*|gartner|landwirt\w*|farm\w*|harvest\w*|ernte\w*|fisk\w*|fish\w*|slakt\w*|"
    r"restaurant\w*|hotel\w*|camp\w*|hostel\w*|handwerker\w*|technician|mechani\w*|mekaniker|tekniker)(?![a-zäöüåæø])",
    re.I,
)
# Personio (jobs.personio.de) podaje biura bez kraju (np. „Sachsen”): zamiast całej listy – kraje DACH.
PERSONIO_DEFAULT = ["DE", "AT", "CH"]


def has_simple_jobs(titles: list[str]) -> bool:
    """True, gdy choć jedna oferta wygląda na prostą pracę (i nie jest biurowa)."""
    return any(SIMPLE_TITLE.search(t) and not OFFICE_TITLE.search(t) for t in titles)


def promote(conn: psycopg.Connection, found: list[dict[str, Any]], min_offers: int = 1) -> int:
    """Dodaje znalezione firmy jako źródła. Pomija istniejące, firmy bez ofert w naszych krajach,
    firmy z samymi ofertami biurowymi i nieznane ATS (zamiast przerywać cały zapis)."""
    n = 0
    for f in found:
        cs = sorted(set(f["countries"]) & set(TARGET))
        if not cs and f["ats"] != "personio":
            continue
        if f["ats"] not in LICENSE:
            log.warning("Pomijam %s: brak licencji dla ATS %s", f["slug"], f["ats"])
            continue
        if not has_simple_jobs(f.get("titles") or []):
            log.info("Pomijam %s (%s): same oferty biurowe/specjalistyczne", f["slug"], f["ats"])
            continue
        slug = f"{f['ats']}_{re.sub(r'[^a-z0-9]', '', f['slug'])}"
        lic, url = LICENSE[f["ats"]]
        cfg = {"adapter": f["ats"], "company": f["slug"], "employer": f["name"], "countries": cs or PERSONIO_DEFAULT,
               "max_jobs": 200, "delay_s": 1, "only_basic": True}  # fmt: skip
        if f["ats"] == "personio" and len(cs) == 1:
            cfg["country"] = cs[0]
        with conn.cursor() as cur:
            cur.execute(
                """insert into public.sources (slug, name, type, country, is_enabled, config, license, license_url,
                       attribution, robots_ok, robots_checked_at)
                   values (%s,%s,'api',%s,true,%s,%s,%s,%s,true,now()) on conflict (slug) do nothing""",
                (slug, f"{f['name']} – {f['ats'].title()}", cs[0] if len(cs) == 1 else None, Jsonb(cfg), lic, url,
                 f"Oferta pracodawcy: {f['name']}"),
            )  # fmt: skip
            n += cur.rowcount
    conn.commit()
    return n
