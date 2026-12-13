"""Nocny przegląd losowych zatwierdzonych ofert (python -m app spotcheck --n 30).

Dla każdej oferty otwieramy stronę ogłoszenia (z poszanowaniem robots.txt) i sprawdzamy:
- strona zwraca 404/410 -> oferta zniknęła u źródła -> „wygasła”,
- strona to ta sama oferta (słowa z tytułu są na stronie), ale nie ma na niej naszej kwoty
  -> wraca do przejrzenia (kontrola „spot_salary_missing”),
- wszystko się zgadza -> last_verified_at = teraz.
Strony, których nie da się ocenić (np. renderowane w JavaScript, blokada robots.txt, błąd sieci),
zostawiamy bez zmian. Najpierw sprawdzamy ponownie oferty cofnięte przez poprzedni przegląd,
potem losujemy spośród zatwierdzonych jeszcze nigdy nie sprawdzonych.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx

from app.sources.http import PoliteClient, RobotsDisallowed
from app.sources.text import fix_broken_numbers, html_to_text
from app.verify import _find_amount, _norm

_WORD = re.compile(r"[^\W\d_]{4,}", re.U)
_GENERIC = {
    "praca", "pracownik", "pracownica", "oferta", "norwegia", "holandia", "niemcy", "szwecja", "belgia",
    "austria", "dania", "islandia", "finlandia", "szwajcaria", "francja", "irlandia", "luksemburg",
}  # fmt: skip


@dataclass
class SpotResult:
    counts: Counter[str] = field(default_factory=Counter)
    items: list[dict[str, Any]] = field(default_factory=list)

    def stats(self) -> dict[str, Any]:
        return {"checked": sum(self.counts.values()), **dict(self.counts)}


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def title_on_page(title: str, page: str) -> bool:
    """Czy strona to ta oferta: co najmniej połowa (min. 1) najdłuższych słów tytułu jest na stronie."""
    words = [w for w in dict.fromkeys(_WORD.findall(_fold(title))) if w not in _GENERIC]
    words = sorted(words, key=len, reverse=True)[:4]
    if not words:
        return False
    text = _fold(page)
    hits = sum(1 for w in words if w in text)
    return hits >= max(1, (len(words) + 1) // 2)


def judge(job: dict[str, Any], page_text: str) -> str:
    """ok / salary_missing / unverifiable (tylko na podstawie treści strony)."""
    if not title_on_page(job.get("title") or "", page_text):
        return "unverifiable"
    if job.get("salary_min") is None:
        return "unverifiable"
    # strona ładuje ogłoszenie skryptem (w HTML jest ułamek treści) – brak kwoty nic nie znaczy
    desc_len = job.get("desc_len") or 0
    if desc_len >= 400 and len(page_text) < desc_len * 0.4:
        return "unverifiable"
    page = _norm(fix_broken_numbers(page_text))
    raw = _norm((job.get("salary_raw_text") or "").strip())
    if raw and raw in page:
        return "ok"
    return "ok" if _find_amount(page, job["salary_min"]) is not None else "salary_missing"


def fetch(client: PoliteClient, url: str) -> tuple[str, str | None]:
    """(stan, tekst strony): ok / gone / robots / error."""
    try:
        r = client.get(url)
    except RobotsDisallowed:
        return "robots", None
    except httpx.HTTPStatusError as e:
        return ("gone" if e.response.status_code in (404, 410) else "error"), None
    except httpx.HTTPError:
        return "error", None
    return "ok", html_to_text(r.text)


def spot_check(conn, client: PoliteClient, n: int = 30, apply: bool = True) -> SpotResult:
    import psycopg
    from psycopg.types.json import Jsonb

    res = SpotResult()
    now = datetime.now(UTC)
    with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
        cur.execute(
            "select id, title, job_url, salary_min, salary_raw_text, review_status, length(description) as desc_len"
            " from public.jobs"
            " where review_status = 'approved'"
            " or (review_status = 'pending' and check_result -> 'fails' ? 'spot_salary_missing')"
            " order by (review_status = 'approved'), (last_verified_at is not null), random() limit %s",
            (n,),
        )
        jobs = cur.fetchall()
        conn.commit()  # bez otwartej transakcji w czasie zapytań do Claude/stron (blokowałaby migracje bazy)
        for j in jobs:
            state, text = fetch(client, j["job_url"])
            result = judge(j, text) if state == "ok" and text is not None else state
            res.counts[result] += 1
            if result not in ("ok", "unverifiable"):
                res.items.append({"id": str(j["id"]), "title": (j["title"] or "")[:120], "result": result})
            if not apply:
                continue
            if result in ("ok", "unverifiable") and j["review_status"] == "pending":
                # stawka wróciła albo strony nie da się ocenić: zdejmujemy blokadę, rano decyduje kontrola
                ok = Jsonb({"ok": True, "fails": [], "at": now.isoformat(timespec="seconds")})
                cur.execute(
                    "update public.jobs set last_verified_at = case when %s then now() else last_verified_at end,"
                    " check_result = %s where id = %s",
                    (result == "ok", ok, j["id"]),
                )
            elif result == "ok":
                cur.execute("update public.jobs set last_verified_at = now() where id = %s", (j["id"],))
            elif result == "gone":
                cur.execute(
                    "update public.jobs set review_status = 'expired', expires_at = coalesce(expires_at, now())"
                    " where id = %s",
                    (j["id"],),
                )
            elif result == "salary_missing":
                check = {"ok": False, "fails": ["spot_salary_missing"], "at": now.isoformat(timespec="seconds")}
                cur.execute(
                    "update public.jobs set review_status = 'pending', review_manual = false, reviewed_at = now(),"
                    " check_result = %s where id = %s",
                    (Jsonb(check), j["id"]),
                )
            conn.commit()
        if apply:
            cur.execute(
                "insert into public.review_runs (kind, started_at, finished_at, stats, items)"
                " values ('spot', %s, now(), %s, %s)",
                (now, Jsonb(res.stats()), Jsonb(res.items)),
            )
    if apply:
        conn.commit()
    else:
        conn.rollback()
    return res
