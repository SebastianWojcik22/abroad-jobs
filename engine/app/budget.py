"""Strażnik budżetu AI (DECISIONS D23): limit złotówek na miesiąc, ustawiony w bazie (tabela ai_budget).

Przed płatnym krokiem silnik pyta, ile ofert zmieści się w dzisiejszej części limitu:
  dzienna pula = (limit miesiąca − wydane przed dziś) / dni do końca miesiąca (z dzisiejszym) − wydane dziś.
Niewydane złotówki przechodzą więc na kolejne dni. Oferty ponad pulę czekają do jutra; kolejność
kandydatów w każdym kroku jest od najlepszych, więc czekają najsłabsze.
Koszt oferty = średnia z ostatnich 14 dni danego kroku (ai_usage), a bez historii – szacunek DEFAULT_PER_ITEM.
Po kroku zapisujemy prawdziwe zużycie tokenów (ai_usage) – licznik jest w złotówkach z VAT po kursie NBP.
"""

from __future__ import annotations

import calendar
import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

log = logging.getLogger(__name__)

# szacunek kosztu jednej oferty w zł z VAT przy Batch API, gdy brak historii w ai_usage (logi z 21.12.2026:
# opisy 300 ofert ≈ 2,1 mln tokenów wejścia + 0,46 mln wyjścia)
DEFAULT_PER_ITEM = {"localize": 0.004, "translate": 0.0004, "occupation": 0.0006, "judge": 0.0008}
USD_PLN_FALLBACK = 4.2


@dataclass
class Budget:
    limit_pln: float = 50.0
    vat: float = 0.23
    usd_in: float = 0.10
    usd_out: float = 0.50
    discount: float = 0.5
    use_batch: bool = True
    usd_pln: float = USD_PLN_FALLBACK
    spent_before_today: float = 0.0
    spent_today: float = 0.0
    today: date = date(2026, 1, 1)

    def cost(self, tin: int, tout: int, batch: bool) -> tuple[float, float]:
        """(koszt w USD bez VAT, koszt w zł z VAT)."""
        usd = (tin * self.usd_in + tout * self.usd_out) / 1e6 * (self.discount if batch else 1.0)
        return usd, usd * self.usd_pln * (1 + self.vat)

    @property
    def spent_month(self) -> float:
        return self.spent_before_today + self.spent_today

    def today_left(self) -> float:
        days = calendar.monthrange(self.today.year, self.today.month)[1] - self.today.day + 1
        return max(0.0, (self.limit_pln - self.spent_before_today) / days - self.spent_today)

    def affordable(self, per_item: float) -> int:
        """Ile ofert zmieści się dziś w puli przy danym koszcie jednej oferty."""
        if per_item <= 0:
            return 10**9
        return int(self.today_left() // per_item)


def _f(v: Any, default: float) -> float:
    return float(v) if isinstance(v, int | float | Decimal) else default


def load(conn, today: date | None = None) -> Budget:
    import psycopg

    today = today or datetime.now(UTC).date()
    b = Budget(today=today)
    try:
        _load(conn, b, today)
    except psycopg.errors.UndefinedTable:  # przed migracją ai_budget – domyślne ustawienia
        conn.rollback()
        log.warning("Brak tabeli ai_budget – limit domyślny %.0f zł", b.limit_pln)
    return b


def _load(conn, b: Budget, today: date) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "select monthly_limit_pln, vat_rate, usd_per_mtok_in, usd_per_mtok_out, batch_discount, use_batch"
            " from public.ai_budget where id = 1"
        )
        row = cur.fetchone()
        if row:
            b.limit_pln, b.vat = _f(row[0], b.limit_pln), _f(row[1], b.vat)
            b.usd_in, b.usd_out, b.discount = _f(row[2], b.usd_in), _f(row[3], b.usd_out), _f(row[4], b.discount)
            b.use_batch = bool(row[5])
        cur.execute(
            "select rate from public.fx_rates where from_currency = 'USD' and to_currency = 'PLN'"
            " order by rate_date desc limit 1"
        )
        row = cur.fetchone()
        if row:
            b.usd_pln = _f(row[0], USD_PLN_FALLBACK)
        start = today.replace(day=1)
        cur.execute(
            "select coalesce(sum(cost_pln) filter (where at < %s), 0),"
            " coalesce(sum(cost_pln) filter (where at >= %s), 0) from public.ai_usage where at >= %s",
            (today, today, start),
        )
        before, now = cur.fetchone()
        b.spent_before_today, b.spent_today = _f(before, 0.0), _f(now, 0.0)
    conn.commit()


def per_item(conn, step: str) -> float:
    """Średni koszt jednej oferty kroku z ostatnich 14 dni (zł z VAT); bez historii – szacunek."""
    import psycopg

    try:
        with conn.cursor() as cur:
            cur.execute(
                "select sum(cost_pln), sum(items) from public.ai_usage"
                " where step = %s and items > 0 and at > now() - interval '14 days'",
                (step,),
            )
            cost, items = cur.fetchone()
        conn.commit()
    except psycopg.errors.UndefinedTable:
        conn.rollback()
        cost, items = None, 0
    if cost is not None and items:
        return max(float(cost) / int(items), 1e-6)
    return DEFAULT_PER_ITEM.get(step, 0.001)


def allow(conn, budget: Budget, step: str, wanted: int) -> int:
    """Limit ofert dla kroku: min(chciany, ile zmieści dzisiejsza pula). Loguje, ile czeka."""
    n = min(wanted, budget.affordable(per_item(conn, step)))
    if n < wanted:
        log.warning(
            "Limit AI: %s – dziś %d z %d ofert (pula %.2f zł, w miesiącu wydane %.2f z %.2f zł); reszta czeka",
            step,
            n,
            wanted,
            budget.today_left(),
            budget.spent_month,
            budget.limit_pln,
        )
    return n


def record(conn, budget: Budget, step: str, client, items: int, model: str = "") -> float:
    """Zapisuje zużycie klienta (app.llm.Client) po kroku; zwraca koszt w zł z VAT."""
    tin, tout = int(getattr(client, "input_tokens", 0)), int(getattr(client, "output_tokens", 0))
    if not tin and not tout:
        return 0.0
    batch = bool(getattr(client, "batch", False))
    usd, pln = budget.cost(tin, tout, batch)
    import psycopg

    try:
        with conn.cursor() as cur:
            cur.execute(
                "insert into public.ai_usage (step, model, batch, requests, items, input_tokens, output_tokens,"
                " cost_usd, cost_pln) values (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    step,
                    model,
                    batch,
                    int(getattr(client, "requests", 0)),
                    items,
                    tin,
                    tout,
                    round(usd, 5),
                    round(pln, 4),
                ),
            )
        conn.commit()
    except psycopg.errors.UndefinedTable:
        conn.rollback()
        log.warning("Brak tabeli ai_usage – koszt %.4f zł niezapisany", pln)
    budget.spent_today += pln
    client.input_tokens = client.output_tokens = client.requests = 0  # kolejny krok liczy od zera
    log.info("Koszt AI %s: %d ofert, %.4f zł z VAT (%s)", step, items, pln, "Batch" if batch else "zwykłe API")
    return pln
