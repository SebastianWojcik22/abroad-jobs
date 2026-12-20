"""Odkrywanie pracodawców w publicznych ATS (Recruitee, Greenhouse, Personio) i dodawanie ich jako źródeł.

Kandydaci na slug: domeny i nazwy firm z katalogu (employers) oraz lista z `data/ats_seed_names.txt`.
Sondujemy tylko oficjalne publiczne API (bez klucza). 404 = firma nie używa tego ATS. Bez AI, koszt 0.
"""

from __future__ import annotations

import logging
import re
import unicodedata
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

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


def _probe(client: httpx.Client, ats: str, slug: str) -> dict[str, Any] | None:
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
            "select distinct on (website_url) name, website_url from public.employers"
            " where website_url is not null and ats_slug is null limit %s",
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
    for name, site in candidate_names(conn, limit):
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


def promote(conn: psycopg.Connection, found: list[dict[str, Any]], min_offers: int = 1) -> int:
    """Dodaje znalezione firmy jako źródła. Pomija istniejące i firmy bez ofert w naszych krajach."""
    n = 0
    for f in found:
        cs = sorted(set(f["countries"]) & set(TARGET))
        if not cs and f["ats"] != "personio":
            continue
        slug = f"{f['ats']}_{re.sub(r'[^a-z0-9]', '', f['slug'])}"
        lic, url = LICENSE[f["ats"]]
        cfg = {"adapter": f["ats"], "company": f["slug"], "employer": f["name"], "countries": cs or TARGET,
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
