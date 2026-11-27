"""Kursy NBP (tabela A). Dokumentacja: https://api.nbp.pl/ (bez klucza, dane publiczne)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

NBP_TABLE_A_URL = "https://api.nbp.pl/api/exchangerates/tables/A/?format=json"


@dataclass(frozen=True)
class FxTable:
    """Kursy średnie: ile PLN za 1 jednostkę waluty, na dany dzień."""

    rate_date: date
    table_no: str
    to_pln: dict[str, Decimal]
    source: str = "NBP"

    def rate(self, currency: str) -> Decimal:
        currency = currency.upper()
        if currency == "PLN":
            return Decimal(1)
        try:
            return self.to_pln[currency]
        except KeyError as e:
            raise KeyError(f"Brak kursu {currency} w tabeli {self.table_no}") from e


def parse_table_a(data: list[dict[str, Any]]) -> FxTable:
    table = data[0]
    return FxTable(
        rate_date=date.fromisoformat(table["effectiveDate"]),
        table_no=table["no"],
        to_pln={r["code"].upper(): Decimal(str(r["mid"])) for r in table["rates"]},
    )


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10), reraise=True)
def fetch_table_a(client: httpx.Client | None = None) -> FxTable:
    own = client is None
    client = client or httpx.Client(timeout=20)
    try:
        resp = client.get(NBP_TABLE_A_URL, headers={"Accept": "application/json"})
        resp.raise_for_status()
        return parse_table_a(resp.json())
    finally:
        if own:
            client.close()
