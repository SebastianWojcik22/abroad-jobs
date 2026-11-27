"""Dostęp do Postgresa (Supabase). Silnik łączy się DATABASE_URL (rola z pominięciem RLS)."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import psycopg

from app.config import Settings
from app.fx.nbp import FxTable


@contextmanager
def connect(settings: Settings) -> Iterator[psycopg.Connection]:
    if not settings.database_url:
        raise RuntimeError("Brak DATABASE_URL (ustaw w .env lub w sekretach GitHub Actions).")
    with psycopg.connect(settings.database_url, autocommit=False) as conn:
        yield conn


def save_fx_table(conn: psycopg.Connection, fx: FxTable) -> int:
    rows = [(fx.rate_date, code, "PLN", rate, fx.source) for code, rate in fx.to_pln.items()]
    with conn.cursor() as cur:
        cur.executemany(
            """insert into public.fx_rates (rate_date, from_currency, to_currency, rate, source)
               values (%s, %s, %s, %s, %s)
               on conflict (rate_date, from_currency, to_currency) do update set rate = excluded.rate""",
            rows,
        )
    conn.commit()
    return len(rows)
