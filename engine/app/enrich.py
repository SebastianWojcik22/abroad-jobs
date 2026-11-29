"""Wzbogacanie katalogu pracodawców o FIRMOWE dane kontaktowe ze strony www.

- Tylko strona główna + 1-2 podstrony kontaktowe, z poszanowaniem robots.txt i odstępem między zapytaniami.
- E-mail: wyłącznie adresy ogólne (info@, post@, jobb@, kontakt@, hr@...) z domeny firmy.
  Adresy imienne pomijamy (RODO).
- Telefon: tylko z linków tel: na stronie firmy.
"""

from __future__ import annotations

import logging
import re
from typing import Any
from urllib.parse import urljoin, urlsplit

import psycopg

from app.config import Settings
from app.sources.http import PoliteClient, RobotsDisallowed

log = logging.getLogger(__name__)

GENERIC_LOCALPARTS = {
    "info", "post", "postmaster", "kontakt", "contact", "office", "biuro", "mail", "hello", "hei", "hej",
    "jobb", "job", "jobs", "jobs.no", "karriere", "career", "careers", "rekruttering", "recruitment", "rekrutacja",
    "hr", "personal", "personell", "ansatt", "work", "arbeid", "praca", "admin", "firmapost", "service",
    "kundeservice", "booking", "resepsjon", "reception", "sales", "salg", "kontor", "lager", "drift",
    "apply", "soknad", "søknad", "ansok", "ansökan", "rekrytering", "jobba", "personalavdelingen",
    "postmottak", "servicetorget", "kundesenter", "registrator", "kundtjanst", "kundtjänst", "växel", "vaxel", "epost",
}  # fmt: skip
JOB_LOCALPARTS = {"jobb", "jobs", "job", "karriere", "rekruttering", "hr", "career", "careers", "rekrutacja"}
EMAIL_RX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
TEL_RX = re.compile(r'href=["\']tel:([+\d][\d\s().-]{6,20})["\']', re.I)
CONTACT_LINK_RX = re.compile(
    r'href=["\']([^"\'#]+)["\'][^>]*>\s*(?:<[^>]+>\s*)*(kontakt\w*|contact\w*|om\s+oss|about|o\s+nas|jobb|karriere|career)',
    re.I,
)
SKIP_DOMAINS = ("example.", "sentry", "wixpress", "domain.", "email.com", "yourdomain", "godaddy")


def _domain(url: str) -> str:
    host = urlsplit(url if "://" in url else f"https://{url}").netloc.lower()
    return host[4:] if host.startswith("www.") else host


def pick_generic_email(html: str, site_domain: str) -> str | None:
    """Pierwszy ogólny adres z domeny firmy (albo jej subdomeny). Imienne i obce pomijamy."""
    base = site_domain.split(":")[0]
    root = ".".join(base.split(".")[-2:])
    candidates = []
    for m in EMAIL_RX.finditer(html):
        email = m.group(0).strip(".").lower()
        local, _, dom = email.partition("@")
        if any(s in dom for s in SKIP_DOMAINS) or dom.endswith((".png", ".jpg", ".webp", ".svg")):
            continue
        if not (dom == root or dom.endswith("." + root)):
            continue
        if local in GENERIC_LOCALPARTS:
            candidates.append(
                (
                    0 if local in {"jobb", "jobs", "job", "karriere", "rekruttering", "hr", "career", "careers"} else 1,
                    email,
                )
            )
    return sorted(candidates)[0][1] if candidates else None


def pick_phone(html: str) -> str | None:
    m = TEL_RX.search(html)
    if not m:
        return None
    phone = re.sub(r"[^\d+]", "", m.group(1))
    return phone if 8 <= len(phone.lstrip("+")) <= 15 else None


def contact_pages(html: str, base_url: str, limit: int = 2) -> list[str]:
    out: list[str] = []
    base_dom = _domain(base_url)
    for m in CONTACT_LINK_RX.finditer(html):
        url = urljoin(base_url, m.group(1))
        if _domain(url) == base_dom and url not in out and url.startswith("http"):
            out.append(url)
        if len(out) >= limit:
            break
    return out


def find_contacts(http: PoliteClient, website: str) -> dict[str, Any]:
    url = website if "://" in website else f"https://{website}"
    url = re.sub(r"^http://", "https://", url)  # najpierw HTTPS
    dom = _domain(url)
    email = phone = source = None
    home = None
    for candidate in (url, url.replace("https://", "http://", 1)):
        try:
            home = http.get(candidate).text
            url = candidate
            break
        except RobotsDisallowed:
            return {"error": "robots"}
        except Exception as e:  # strona nie działa – to też informacja
            err = type(e).__name__
    if home is None:
        return {"error": err}
    email, phone = pick_generic_email(home, dom), pick_phone(home)
    source = url if (email or phone) else None
    if not email:
        for page in contact_pages(home, url):
            try:
                html = http.get(page).text
            except Exception:
                continue
            email = email or pick_generic_email(html, dom)
            phone = phone or pick_phone(html)
            if email:
                source = page
                break
    return {"email": email, "phone": phone, "source": source}


def enrich_employers(conn: psycopg.Connection, settings: Settings, limit: int = 150) -> dict[str, int]:
    http = PoliteClient(settings, delay_s=1.0)
    http.client.timeout = 12
    with conn.cursor() as cur:
        cur.execute(
            """select id, website_url from public.employers
               where website_url is not null
                 and (contact_checked_at is null or contact_checked_at < now() - interval '60 days')
               order by contact_checked_at nulls first, last_seen_at desc limit %s""",
            (limit,),
        )
        rows = cur.fetchall()
    stats = {"checked": 0, "email": 0, "phone": 0}
    for emp_id, website in rows:
        res = find_contacts(http, website)
        stats["checked"] += 1
        stats["email"] += bool(res.get("email"))
        stats["phone"] += bool(res.get("phone"))
        with conn.cursor() as cur:
            cur.execute(
                """update public.employers set contact_checked_at = now(),
                     contact_email = coalesce(%s, contact_email), contact_phone = coalesce(%s, contact_phone),
                     contact_source_url = coalesce(%s, contact_source_url)
                   where id = %s""",
                (res.get("email"), res.get("phone"), res.get("source"), emp_id),
            )
        conn.commit()
    http.close()
    return stats
