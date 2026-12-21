"""Wspólne wywołanie Claude z odpowiedzią w JSON: lista {id, …} dla paczki ofert.

Używają go tłumaczenie tytułów (app/translate.py) oraz opis oferty i jego kontrola (app/localize.py).
Odmowa modelu albo ucięta odpowiedź – pusta lista (oferta czeka do następnego przebiegu).
"""

from __future__ import annotations

import json
import logging
import threading
import time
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
    if resp is None:  # zapytanie z paczki Batch bez wyniku – oferta czeka do następnego przebiegu
        log.warning("%s: brak wyniku z paczki Batch", what)
        return []
    u = getattr(resp, "usage", None)
    tin, tout = (getattr(u, "input_tokens", 0) or 0), (getattr(u, "output_tokens", 0) or 0)
    log.info("%s: %d ofert, tokeny wejście %d, wyjście %d", what, len(payload), tin, tout)
    if usage is not None and u is not None:
        usage["input_tokens"] = usage.get("input_tokens", 0) + tin
        usage["output_tokens"] = usage.get("output_tokens", 0) + tout
        key = f"{what}: wyjście"
        usage[key] = usage.get(key, 0) + tout
    if resp.stop_reason in ("refusal", "max_tokens"):
        log.warning("%s przerwane (%s), request %s", what, resp.stop_reason, getattr(resp, "_request_id", "-"))
        return []
    text = next((b.text for b in resp.content if b.type == "text"), "")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        log.warning("%s: nieczytelna odpowiedź, request %s", what, getattr(resp, "_request_id", "-"))
        return []
    items = data.get("items") if isinstance(data, dict) else None
    return [it for it in items or [] if isinstance(it, dict)]


# --- Klient z licznikiem tokenów i Batch API (DECISIONS D23) ---------------------------------------
# Batch API: te same zapytania, wynik po kilku minutach zamiast od razu, za połowę ceny.
# Wątki robocze wołają `client.messages.create(...)` jak zwykle; zapytania zebrane w ciągu `gather`
# sekund idą razem jako jedna paczka, a każdy wątek dostaje swoją odpowiedź po jej przetworzeniu.


class _Slot:
    def __init__(self, params: dict[str, Any]) -> None:
        self.params = params
        self.message: Any = None
        self.error: BaseException | None = None
        self.done = threading.Event()


def batch_error(msg: str):
    """Błąd paczki jako błąd połączenia SDK: wywołujący traktują go jak niedostępne API (spróbują jutro)."""
    import anthropic
    import httpx

    return anthropic.APIConnectionError(
        message=msg, request=httpx.Request("POST", "https://api.anthropic.com/v1/messages/batches")
    )


class _Messages:
    def __init__(self, owner: Client) -> None:
        self._owner = owner

    def create(self, **params: Any) -> Any:
        return self._owner.create(**params)


class Client:
    """Owija klienta SDK: liczy tokeny (strażnik budżetu) i opcjonalnie wysyła zapytania przez Batch API.

    Zapytanie z paczki, które się nie udało (errored/expired), zwraca None – `call_items` daje wtedy
    pustą listę i oferta czeka do następnego przebiegu. Gdy paczka nie skończy się w `timeout`
    sekund, zostaje anulowana; gotowe wyniki są użyte, reszta czeka.
    """

    def __init__(self, raw, batch: bool = False, gather: float = 3.0, poll: float = 20.0, timeout: float = 3600.0):
        self.raw = raw
        self.batch = batch
        self.gather, self.poll, self.timeout = gather, poll, timeout
        self.input_tokens = 0
        self.output_tokens = 0
        self.requests = 0
        self.batches = 0
        self._lock = threading.Lock()
        self._queue: list[_Slot] = []
        self._last = 0.0
        self._flusher: threading.Thread | None = None
        self.messages = _Messages(self)

    def _count(self, resp: Any) -> None:
        u = getattr(resp, "usage", None)
        with self._lock:
            self.requests += 1
            self.input_tokens += getattr(u, "input_tokens", 0) or 0
            self.output_tokens += getattr(u, "output_tokens", 0) or 0

    def create(self, **params: Any) -> Any:
        if not self.batch:
            resp = self.raw.messages.create(**params)
            self._count(resp)
            return resp
        slot = _Slot(params)
        with self._lock:
            self._queue.append(slot)
            self._last = time.monotonic()
            if self._flusher is None:
                self._flusher = threading.Thread(target=self._flush_loop, daemon=True)
                self._flusher.start()
        slot.done.wait()
        if slot.error is not None:
            raise slot.error
        if slot.message is not None:
            self._count(slot.message)
        return slot.message

    def _flush_loop(self) -> None:
        while True:
            with self._lock:
                if not self._queue:
                    self._flusher = None
                    return
                wait = self.gather - (time.monotonic() - self._last)
                take: list[_Slot] = []
                if wait <= 0:
                    take, self._queue = self._queue, []
            if not take:
                time.sleep(wait)
                continue
            self._run(take)

    def _run(self, slots: list[_Slot]) -> None:
        import anthropic

        try:
            reqs = [{"custom_id": f"r{i}", "params": s.params} for i, s in enumerate(slots)]
            b = self.raw.messages.batches.create(requests=reqs)
            self.batches += 1
            log.info("Batch %s: %d zapytań", b.id, len(reqs))
            deadline = time.monotonic() + self.timeout
            cancelled = False
            while b.processing_status != "ended":
                if not cancelled and time.monotonic() > deadline:
                    log.warning("Batch %s: brak wyniku po %.0f s – anuluję, gotowe wyniki zostają", b.id, self.timeout)
                    self.raw.messages.batches.cancel(b.id)
                    cancelled = True
                    deadline = time.monotonic() + 900
                elif cancelled and time.monotonic() > deadline:
                    raise batch_error(f"Batch {b.id}: anulowanie nie skończyło się")
                time.sleep(self.poll)
                try:
                    b = self.raw.messages.batches.retrieve(b.id)
                except anthropic.APIConnectionError:
                    log.warning("Batch %s: chwilowy brak połączenia przy sprawdzaniu", b.id)
            got = {r.custom_id: r.result for r in self.raw.messages.batches.results(b.id)}
            bad = 0
            for i, s in enumerate(slots):
                res = got.get(f"r{i}")
                if res is not None and res.type == "succeeded":
                    s.message = res.message
                else:
                    bad += 1
            log.info("Batch %s: gotowe %d, bez wyniku %d", b.id, len(slots) - bad, bad)
        except Exception as e:  # błąd utworzenia/odczytu paczki – każdy wątek dostaje ten sam błąd
            for s in slots:
                if s.message is None:
                    s.error = e
        finally:
            for s in slots:
                s.done.set()


def workers(client, n: int, default: int = 4) -> int:
    """Ile zapytań naraz: w trybie Batch wszystkie paczki kroku jednocześnie (jedna paczka Batch)."""
    return max(1, n) if getattr(client, "batch", False) else max(1, min(default, n))
