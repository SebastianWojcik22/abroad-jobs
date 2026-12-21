"""D23: Batch API (wspólny klient z licznikiem tokenów) i strażnik budżetu w złotówkach."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from types import SimpleNamespace as NS

from app import budget as bud
from app.llm import Client, call_items, items_schema, workers


def _msg(text: str, tin: int = 100, tout: int = 20):
    return NS(
        content=[NS(type="text", text=text)],
        stop_reason="end_turn",
        usage=NS(input_tokens=tin, output_tokens=tout),
    )


class FakeBatches:
    def __init__(self, fail: set[str] | None = None):
        self.created: list[list[dict]] = []
        self.fail = fail or set()
        self.lock = threading.Lock()

    def create(self, requests):
        with self.lock:
            self.created.append(requests)
        self._last = requests
        return NS(id=f"b{len(self.created)}", processing_status="in_progress")

    def retrieve(self, bid):
        return NS(id=bid, processing_status="ended")

    def cancel(self, bid):
        pass

    def results(self, bid):
        reqs = self.created[int(bid[1:]) - 1]
        for r in reqs:
            ids = r["params"]["messages"][0]["content"]
            if r["custom_id"] in self.fail:
                yield NS(custom_id=r["custom_id"], result=NS(type="errored"))
            else:
                import json

                items = [{"id": p["id"], "pl": "ok-" + p["id"]} for p in json.loads(ids)]
                yield NS(
                    custom_id=r["custom_id"], result=NS(type="succeeded", message=_msg(json.dumps({"items": items})))
                )


class FakeRaw:
    def __init__(self, fail=None):
        self.messages = NS(batches=FakeBatches(fail), create=lambda **kw: _msg('{"items": []}'))


def _call(client, i):
    return call_items(client, "s", [{"id": str(i)}], items_schema("pl"), max_tokens=100, what="t")


def test_parallel_requests_go_as_one_batch_and_tokens_are_counted():
    raw = FakeRaw()
    c = Client(raw, batch=True, gather=0.2, poll=0.01)
    with ThreadPoolExecutor(max_workers=workers(c, 6)) as ex:
        out = list(ex.map(lambda i: _call(c, i), range(6)))
    assert len(raw.messages.batches.created) == 1
    assert len(raw.messages.batches.created[0]) == 6
    assert [o[0]["pl"] for o in out] == [f"ok-{i}" for i in range(6)]
    assert (c.input_tokens, c.output_tokens, c.requests) == (600, 120, 6)


def test_errored_request_in_batch_returns_empty_not_api_down():
    raw = FakeRaw(fail={"r0"})
    c = Client(raw, batch=True, gather=0.05, poll=0.01)
    assert _call(c, 1) == []


def test_sync_client_counts_tokens_and_workers_default():
    c = Client(FakeRaw(), batch=False)
    _call(c, 1)
    assert (c.input_tokens, c.requests) == (100, 1)
    assert workers(c, 25, 4) == 4
    assert workers(Client(FakeRaw(), batch=True), 25, 4) == 25


def test_budget_daily_pool_carries_unspent_money():
    b = bud.Budget(limit_pln=50, today=date(2026, 12, 22))  # 10 dni do końca grudnia
    assert round(b.today_left(), 2) == 5.0
    b.spent_before_today = 45
    assert round(b.today_left(), 2) == 0.5
    b.spent_today = 0.5
    assert b.today_left() == 0
    assert b.affordable(0.004) == 0


def test_budget_cost_in_pln_with_vat_and_batch_discount():
    b = bud.Budget(usd_pln=4.0, vat=0.23)
    usd, pln = b.cost(2_100_000, 460_000, batch=True)  # dzień opisów z logów 21.12
    assert round(usd, 3) == 0.22
    assert round(pln, 2) == round(0.22 * 4.0 * 1.23, 2)
    assert b.cost(1_000_000, 0, batch=False)[0] == 0.10


def test_budget_month_limit_covers_daily_descriptions():
    """50 zł/mies. wystarcza na ok. 300 opisów dziennie przy Batch (szacunek DEFAULT_PER_ITEM)."""
    b = bud.Budget(limit_pln=50, today=date(2026, 12, 1))
    assert b.affordable(bud.DEFAULT_PER_ITEM["localize"]) >= 300
