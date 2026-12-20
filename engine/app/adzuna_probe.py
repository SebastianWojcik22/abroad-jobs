"""Próba danych Adzuna (okres testowy): ile ofert prostych prac i ze stawką w NL/BE/CH/AT/DE. NIC NIE ZAPISUJE.

Warunki API Adzuna (https://developer.adzuna.com/docs/terms_of_service): okres próbny służy tylko do oceny pokrycia
i jakości danych; danych nie wolno publikować ani agregować bez pisemnej zgody. Dlatego tylko raport w logu.
Budżet: liczba krajów × liczba zapytań wywołań (domyślnie 5 × 6 = 30).
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import Settings
from app.sources.base import SourceNotConfigured

log = logging.getLogger(__name__)
API = "https://api.adzuna.com/v1/api/jobs/{cc}/search/1"
COUNTRIES = ["nl", "be", "ch", "at", "de"]
QUERIES = {
    "nl": ["magazijn", "productie", "schoonmaak", "bouw", "chauffeur", "horeca"],
    "be": ["magazijn", "productie", "schoonmaak", "bouw", "chauffeur", "horeca"],
    "ch": ["Lager", "Produktion", "Reinigung", "Bau", "Chauffeur", "Küche"],
    "at": ["Lager", "Produktion", "Reinigung", "Bau", "Fahrer", "Küche"],
    "de": ["Lager", "Produktion", "Reinigung", "Bau", "Fahrer", "Küche"],
}


def probe(settings: Settings, countries: list[str] | None = None) -> list[dict[str, Any]]:
    if not settings.adzuna_app_id or not settings.adzuna_app_key:
        raise SourceNotConfigured("Brak ADZUNA_APP_ID/ADZUNA_APP_KEY w sekretach Actions.")
    out = []
    with httpx.Client(timeout=20, headers={"User-Agent": settings.user_agent}) as c:
        for cc in countries or COUNTRIES:
            for q in QUERIES.get(cc, QUERIES["de"]):
                params = {"app_id": settings.adzuna_app_id, "app_key": settings.adzuna_app_key, "what": q,
                          "results_per_page": 50, "max_days_old": 7, "content-type": "application/json"}  # fmt: skip
                try:
                    r = c.get(API.format(cc=cc), params=params)
                    r.raise_for_status()
                    data = r.json()
                except Exception as e:
                    out.append({"country": cc, "query": q, "error": str(e)[:200]})
                    continue
                res = data.get("results") or []
                with_pay = [j for j in res if j.get("salary_min") and not str(j.get("salary_is_predicted")) == "1"]
                out.append({
                    "country": cc, "query": q, "total_last_7_days": data.get("count"), "sample": len(res),
                    "sample_with_real_salary": len(with_pay),
                    "avg_description_chars": int(sum(len(j.get("description") or "") for j in res) / max(len(res), 1)),
                    "titles": [j.get("title") for j in res[:3]],
                })  # fmt: skip
    return out
