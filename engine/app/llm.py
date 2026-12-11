"""Wspólne wywołanie Claude z odpowiedzią w JSON: lista {id, …} dla paczki ofert.

Używają go tłumaczenie tytułów (app/translate.py) i krótkie podsumowania ofert (app/summary.py).
Odmowa modelu: włączony serwerowy fallback na inny model; gdy i tak brak odpowiedzi – pusta lista.
"""

from __future__ import annotations

import json
import logging
from typing import Any

log = logging.getLogger(__name__)

MODEL = "claude-sonnet-5-5"  # PLAN.md: tłumaczenie PL – Sonnet 5.5
FALLBACK_BETA = "server-side-fallback-2026-07-01"


def items_schema(field: str) -> dict[str, Any]:
    """Schemat odpowiedzi: {"items": [{"id": str, <field>: str}]}."""
    return {
        "type": "object",
        "properties": {
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"id": {"type": "string"}, field: {"type": "string"}},
                    "required": ["id", field],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["items"],
        "additionalProperties": False,
    }


def call_items(
    client, system: str, payload: list[dict[str, Any]], schema: dict[str, Any], *, max_tokens: int, what: str
) -> list[dict[str, Any]]:
    """Jedno zapytanie; zwraca listę `items` (pustą przy odmowie, ucięciu albo nieczytelnej odpowiedzi)."""
    resp = client.beta.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        betas=[FALLBACK_BETA],
        fallbacks="default",
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        system=system,
        messages=[{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
    )
    if resp.stop_reason in ("refusal", "max_tokens"):
        log.warning("%s przerwane (%s), request %s", what, resp.stop_reason, resp._request_id)
        return []
    text = next((b.text for b in resp.content if b.type == "text"), "")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        log.warning("%s: nieczytelna odpowiedź, request %s", what, resp._request_id)
        return []
    items = data.get("items") if isinstance(data, dict) else None
    return [it for it in items or [] if isinstance(it, dict)]
