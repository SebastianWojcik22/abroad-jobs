"""Otwarte dane na platformie Opendatasoft (Explore API v2.1). Pierwszy zbiór: Belgia – Le Forem.

Zbiór:     https://www.odwb.be/explore/dataset/offres-d-emploi-forem/  (Le Forem, aktualizacja codziennie ok. 02:00 UTC)
Licencja:  CC BY-SA 4.0 – wymagane oznaczenie "Źródło: Le Forem, CC BY-SA 4.0"; treści pochodne
           udostępniane publicznie – na tej samej licencji (share-alike), patrz LEGAL_NOTES.md.
API:       https://help.opendatasoft.com/apis/ods-explore-v2/  – endpoint exports/json zwraca cały wynik
           zapytania w JEDNYM wywołaniu (limit anonimowy ODWB liczy wywołania, nie rekordy).

Zbiór nie ma stawek ani opisu – tylko pola strukturalne. Stawki zostawiamy puste (zasada: nie dopisujemy),
opis składamy wyłącznie z pól źródła. Proste prace wybieramy po kodzie zawodu (DIMECO, oparty na ROME),
poziomie wykształcenia i typie umowy. Tylko oferty z datefindiffusion >= dziś.

config (profil "forem" – inne zbiory ODS wymagają własnego mapowania pól):
{
  "adapter": "opendatasoft", "profile": "forem",
  "base_url": "https://www.odwb.be", "dataset": "offres-d-emploi-forem",
  "code_prefixes": ["F16", "N41", ...],   # kody zawodów (DIMECO/ROME) prostych prac
  "full_time_only": true, "max_jobs": 3000
}
"""

from __future__ import annotations

import html
import logging
import re
from datetime import UTC, date, datetime
from typing import Any

from app.config import Settings
from app.sources.base import NormalizedJob, RawJob, Source, make_dedup_hash
from app.sources.http import PoliteClient
from app.sources.registry import register

log = logging.getLogger(__name__)

ATTRIBUTION = "Źródło: Le Forem, CC BY-SA 4.0"

# Kody ROME/DIMECO prac fizycznych i prostych (bez kadry, projektowania, sprzedaży, biura).
DEFAULT_CODE_PREFIXES = [
    "A11", "A12", "A13", "A14",                       # rolnictwo, ogrody, zwierzęta
    "F13", "F15", "F16", "F17",                       # budowa: maszyny, montaż konstrukcji, wykończenia, stan surowy
    "G15", "G16", "G17", "G18",                       # hotele i gastronomia (pokoje, kuchnia, sala)
    "H21", "H22", "H23", "H24", "H25", "H26", "H27", "H28", "H29",
    "H31", "H32", "H33", "H34",                       # produkcja, montaż, pakowanie
    "I12", "I13", "I16",                              # utrzymanie budynków, maszyn, mechanika pojazdów
    "K1304", "K22", "K23",                            # sprzątanie, pralnie, gospodarka komunalna
    "N11", "N41",                                     # magazyn, kierowcy
    "D11", "D1507",                                   # rzeźnik/piekarz, wykładanie towaru
]  # fmt: skip

# Umowy niedostępne/nieopłacalne dla osoby z zagranicy (student, flexi-job, samozatrudnienie, staż...).
EXCLUDED_CONTRACT = re.compile(r"tudiant|flexi|ind[ée]pendant|statutaire|stagiaire|repr[ée]sentant|collaboration", re.I)
# Oferty dla osób z wyższym wykształceniem pomijamy.
HIGHER_EDUCATION = re.compile(r"sup[ée]rieur|universitaire|baccalaur|ma[iî]trise|master|doctorat|petite enfance", re.I)

# Agencje pracy tymczasowej: w nomemployeur bywa nazwa oddziału ("Liège", "Gosselies") – pokazujemy agencję.
STAFFING_SOURCES = re.compile(
    r"accent|adecco|randstad|synergie|let'?s work|actief|sd worx|start people|peps interim|talentsquare|"
    r"the bozz|\bimpact\b|^unique$|manpower|vivaldis|itzu|trixxo|tempo-team|daoust|proman|jobmatch|forum jobs|"
    r"ago jobs|morgan services|quality jobs|konvert|select hr|asap\.be|talentus|michael page|hays|robert half|"
    r"house of hr|t-interim|interim|intérim|staffing|uitzend|dajobs|dahome|jubil|job store|humae|sander & partners|"
    r"abalone|winsearch|123cdi|ressources humaines|solutions rh|\bhr\b|ad[ée]quat|l\.i\.p\.|recruit|consultancy",
    re.I,
)

CATEGORY_BY_PREFIX = [
    ("A1", "harvest"), ("F", "construction"), ("I12", "construction"), ("G15", "cleaning"), ("G17", "cleaning"),
    ("G", "hospitality"), ("K", "cleaning"), ("N11", "warehouse"), ("D1507", "warehouse"), ("N4", "transport"),
    ("H", "production"), ("I13", "production"), ("D11", "production"), ("I16", "other"),
]  # fmt: skip
# Zawody zwykle bez wymaganego doświadczenia (manutention, pakowanie, sprzątanie, pokoje, pomocnik budowlany...).
NO_EXPERIENCE_PREFIXES = ("A14", "F1704", "G15", "G1605", "G17", "H33", "K22", "K23", "N1103", "N1105", "D1507")
# Zawody fachowe (elektryk, hydraulik, mechanik, spawacz, kierowca C/CE, rzeźnik, operator maszyn budowlanych...).
SPECIALIST_PREFIXES = ("F13", "F16", "I13", "I16", "H29", "N41", "D11", "H2602", "H2913")
SPECIALIST_TITLE = re.compile(r"exp[ée]riment|confirm[ée]|chef|responsable|coordinat|ervaren|meestergast", re.I)

LANG_PL = {
    "Français": "francuski", "Néerlandais": "niderlandzki", "Anglais": "angielski", "Allemand": "niemiecki",
    "Luxembourgeois": "luksemburski", "Polonais": "polski",
}  # fmt: skip


def _list(v: Any) -> list[str]:
    return [str(x) for x in v if x] if isinstance(v, list) else []


def is_simple_offer(
    r: dict[str, Any], prefixes: tuple[str, ...], full_time_only: bool = True, pro_prefixes: tuple[str, ...] = ()
) -> bool:
    """Proste prace; zawody z pro_prefixes (np. M18 = informatyka) bierzemy też przy wymaganych studiach."""
    code = r.get("metiercodedimeco") or ""
    pro = bool(pro_prefixes) and code.startswith(pro_prefixes)
    if not (pro or code.startswith(prefixes)):
        return False
    if full_time_only and r.get("regimetravail") != "Temps plein":
        return False
    if EXCLUDED_CONTRACT.search(r.get("typecontrat") or ""):
        return False
    return pro or not any(HIGHER_EDUCATION.search(e) for e in _list(r.get("niveauxetudes")))


ANONYMOUS = "Pracodawca (Belgia)"
_NAME_WORD = r"[A-ZÀ-Ýa-zà-ÿ][\w'À-ÿ.-]*"
_PERSON = re.compile(rf"^({_NAME_WORD}(?: {_NAME_WORD})?), ({_NAME_WORD}(?: {_NAME_WORD}){{0,2}})(?: - (.+))?$")
_LEGAL = re.compile(r"\b(a\.?s\.?b\.?l|s\.?r\.?l|s\.?p\.?r\.?l|s\.?a|n\.?v|b\.?v|scrl?|sc)\b\.?", re.I)


def company_name(raw: str | None) -> str:
    """Tylko nazwa firmy. Osoby fizyczne ("Nazwisko, Imię - Firma") – RODO: bez imienia i nazwiska."""
    name = re.sub(r"\s+", " ", html.unescape(raw or "").strip())
    if not name or re.fullmatch(r"(entreprise|employeur|soci[ée]t[ée]) anonyme|confidentiel", name, re.I):
        return ANONYMOUS
    m = _PERSON.match(name)
    if m and not _LEGAL.search(f"{m.group(1)} {m.group(2)}"):
        business = (m.group(3) or "").strip()
        surname = m.group(1).split()[0].lower()
        return business if business and surname not in business.lower() else ANONYMOUS
    return re.split(r" [-–] ", name, maxsplit=1)[0].strip() or ANONYMOUS


def employer_of(r: dict[str, Any]) -> tuple[str, bool]:
    """(nazwa, czy agencja). Dla agencji: nazwa agencji ze źródła zamiast oddziału."""
    src = (r.get("source") or "").strip()
    name = company_name(r.get("nomemployeur"))
    if src and STAFFING_SOURCES.search(src):
        return src, True
    if name and STAFFING_SOURCES.search(name):
        return name, True
    return name, False


def _contract(t: str | None) -> str | None:
    t = (t or "").lower()
    if "saisonnier" in t:
        return "seasonal"
    if "indéterminée" in t and "intérim" not in t:
        return "full_time"
    if "intérim" in t or "déterminée" in t or "remplacement" in t or "journalier" in t:
        return "temporary"
    return "other" if t else None


def classify_forem(r: dict[str, Any], title: str) -> tuple[str, str]:
    code = r.get("metiercodedimeco") or ""
    cat = next((c for p, c in CATEGORY_BY_PREFIX if code.startswith(p)), "other")
    if SPECIALIST_TITLE.search(title) or code.startswith(SPECIALIST_PREFIXES):
        level = "specialist"
    elif r.get("experiencerequise"):
        level = "some"
    else:
        level = "none"  # Le Forem podaje wprost, czy doświadczenie jest wymagane (experiencerequise)
    return level, cat


def describe(r: dict[str, Any]) -> str:
    """Opis wyłącznie z pól źródła (zbiór nie zawiera treści ogłoszenia)."""
    rows = [
        ("Métier", r.get("metier")),
        ("Secteur", ", ".join(_list(r.get("secteurs")))),
        ("Contrat", r.get("typecontrat")),
        ("Régime", r.get("regimetravail")),
        ("Postes", r.get("nombrepostes")),
        ("Lieu", ", ".join(dict.fromkeys(x.title() for x in _list(r.get("lieuxtravaillocalite"))))),
        ("Études", ", ".join(_list(r.get("niveauxetudes")))),
        ("Expérience", r.get("experiencerequise")),
        ("Langues", ", ".join(_list(r.get("langues")))),
        ("Permis", ", ".join(_list(r.get("permisdeconduire")))),
        ("Diffusion jusqu'au", r.get("datefindiffusion")),
    ]
    body = "\n".join(f"{k} : {v}" for k, v in rows if v not in (None, ""))
    return f"{body}\n\n{ATTRIBUTION}"


@register
class OpenDataSoftSource(Source):
    kind = "opendatasoft"

    def __init__(self, slug: str, config: dict[str, Any] | None = None, client: PoliteClient | None = None):
        super().__init__(slug, config)
        self._client = client
        # Eksport zwraca WSZYSTKIE aktualne proste oferty, więc to pełna lista – także przy limicie max_jobs:
        # czego nie ma w listed_external_ids, to zdjęto ze źródła (pipeline oznacza jako wygasłe).
        self.full_listing = True
        self.listed_external_ids: set[str] = set()

    def _http(self) -> PoliteClient:
        if self._client is None:
            self._client = PoliteClient(Settings.from_env(), delay_s=float(self.config.get("delay_s", 1)))
        return self._client

    def _prefixes(self) -> tuple[str, ...]:
        return tuple(self.config.get("code_prefixes") or DEFAULT_CODE_PREFIXES)

    def _pro_prefixes(self) -> tuple[str, ...]:
        return tuple(self.config.get("pro_code_prefixes") or ())

    def export_url(self) -> str:
        base = (self.config.get("base_url") or "https://www.odwb.be").rstrip("/")
        dataset = self.config.get("dataset") or "offres-d-emploi-forem"
        return f"{base}/api/explore/v2.1/catalog/datasets/{dataset}/exports/json"

    def where(self, today: date | None = None) -> str:
        today = today or _today()
        parts = [f"datefindiffusion >= date'{today.isoformat()}'"]
        if self.config.get("full_time_only", True):
            parts.append('regimetravail = "Temps plein"')
        codes = " or ".join(f'startswith(metiercodedimeco, "{p}")' for p in self._prefixes() + self._pro_prefixes())
        parts.append(f"({codes})")
        return " and ".join(parts)

    def fetch(self) -> list[RawJob]:
        today = _today()
        params = {"where": self.where(today), "order_by": "datedebutdiffusion desc"}
        rows = self._http().get(self.export_url(), params=params, headers={"Accept": "application/json"}).json()
        prefixes = self._prefixes()
        full_time = bool(self.config.get("full_time_only", True))
        picked = [
            r
            for r in rows
            if r.get("numerooffreforem")
            and (r.get("datefindiffusion") or "") >= today.isoformat()
            and is_simple_offer(r, prefixes, full_time, self._pro_prefixes())
        ]
        # Przy limicie najpierw oferty prosto od pracodawców, potem agencje; w każdej grupie najnowsze.
        picked.sort(key=lambda r: r.get("datedebutdiffusion") or "", reverse=True)
        picked.sort(key=lambda r: employer_of(r)[1])
        max_jobs = int(self.config.get("max_jobs", 3000))
        self.listed_external_ids = {str(r["numerooffreforem"]) for r in picked}
        out = [
            RawJob(
                source_slug=self.slug,
                external_id=str(r["numerooffreforem"]),
                url=r.get("url"),
                payload=_clean_payload(r),
                hash_fields=["numerooffreforem", "titreoffre", "typecontrat", "datefindiffusion", "nomemployeur"],
            )
            for r in picked[:max_jobs]
        ]
        log.info("ODS %s: %d w zapytaniu, %d prostych, zapisujemy %d", self.slug, len(rows), len(picked), len(out))
        return out

    def normalize(self, raw: RawJob) -> NormalizedJob | None:
        r = raw.payload
        title = re.sub(r"\s*\((?:[FHX]/?){2,3}\)\s*$", "", (r.get("titreoffre") or "").strip())
        title = re.sub(r"\s*\(/X\)", "", title).strip()
        url = r.get("url")
        end = _date(r.get("datefindiffusion"))
        if not title or not url or (end and end < _today()):
            return None
        employer, _ = employer_of(r)
        regions = _list(r.get("lieuxtravailregion"))
        cities = _list(r.get("lieuxtravaillocalite"))
        level, cat = classify_forem(r, title)
        langs = [{"lang": LANG_PL.get(x, x), "level": "required"} for x in _list(r.get("langues"))]
        return NormalizedJob(
            dedup_hash=make_dedup_hash(self.slug, raw.external_id or str(r["numerooffreforem"])),
            title=title,
            description=describe(r),
            employer_name=employer,
            country="BE",
            region=(regions[-1].title() if len(regions) > 1 else None),
            city=(cities[0].title() if cities else None),
            industry=(_list(r.get("secteurs")) or [None])[0],
            contract_type=_contract(r.get("typecontrat")),
            seasonality="summer" if "saisonnier" in (r.get("typecontrat") or "").lower() else None,
            application_deadline=end,
            published_at=_dt(r.get("datedebutdiffusion")),
            languages_required=langs or None,
            drivers_license=_list(r.get("permisdeconduire")) or None,
            job_url=url,
            apply_url=url,
            experience_level=level,
            category=cat,
        )

    def employer_info(self, raw: RawJob) -> dict[str, Any] | None:
        name, agency = employer_of(raw.payload)
        if name == ANONYMOUS:
            return None
        return {
            "name": name,
            "country": "BE",
            "city": None if agency else ((_list(raw.payload.get("lieuxtravaillocalite")) or [""])[0].title() or None),
            "industry": "Agence d'intérim" if agency else (_list(raw.payload.get("secteurs")) or [None])[0],
        }


def _today() -> date:
    return datetime.now(UTC).date()


def _clean_payload(r: dict[str, Any]) -> dict[str, Any]:
    """Bez współrzędnych i bez imion/nazwisk osób fizycznych w nazwie pracodawcy (RODO)."""
    out = {k: v for k, v in r.items() if k != "lieuxtravailgeo"}
    out["nomemployeur"] = company_name(r.get("nomemployeur"))
    return out


def _date(v: str | None) -> date | None:
    try:
        return date.fromisoformat(v[:10]) if v else None
    except ValueError:
        return None


def _dt(v: str | None) -> datetime | None:
    d = _date(v)
    return datetime(d.year, d.month, d.day, tzinfo=UTC) if d else None
