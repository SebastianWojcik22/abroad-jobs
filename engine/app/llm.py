"""Wspólne wywołanie Claude z odpowiedzią w JSON: lista {id, …} dla paczki ofert.

Używają go tłumaczenie tytułów (app/translate.py) oraz opis oferty i jego kontrola (app/localize.py).
Odmowa modelu albo ucięta odpowiedź – pusta lista (oferta czeka do następnego przebiegu).
"""

from __future__ import annotations

import json
import logging
from typing import Any

log = logging.getLogger(__name__)

MODEL = "claude-haiku-5-5"  # najtańszy model (decyzja właściciela, DECISIONS D14); kontrole w kodzie bez zmian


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
    client,
    system: str,
    payload: list[dict[str, Any]],
    schema: dict[str, Any],
    *,
    max_tokens: int,
    what: str,
    usage: dict[str, int] | None = None,
    thinking: bool = True,
) -> list[dict[str, Any]]:
    """Jedno zapytanie; zwraca listę `items` (pustą przy odmowie, ucięciu albo nieczytelnej odpowiedzi).

    `usage` (opcjonalnie) sumuje tokeny wejścia i wyjścia – licznik kosztu w raporcie przebiegu.
    `thinking=False`: bez rozumowania modelu (tłumaczenie według szablonu go nie potrzebuje, a ono jest
    większością tokenów wyjścia); kontrole zostają z rozumowaniem.
    """
    extra: dict[str, Any] = {} if thinking else {"thinking": {"type": "disabled"}}
    resp = client.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        system=system,
        messages=[{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
        **extra,
    )
    u = getattr(resp, "usage", None)
    tin, tout = (getattr(u, "input_tokens", 0) or 0), (getattr(u, "output_tokens", 0) or 0)
    log.info("%s: %d ofert, tokeny wejście %d, wyjście %d", what, len(payload), tin, tout)
    if usage is not None and u is not None:
        usage["input_tokens"] = usage.get("input_tokens", 0) + tin
        usage["output_tokens"] = usage.get("output_tokens", 0) + tout
        key = f"{what}: wyjście"
        usage[key] = usage.get(key, 0) + tout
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
