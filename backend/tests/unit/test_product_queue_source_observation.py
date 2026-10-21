"""Interactive-source observations preserve refusals and missing evidence."""

import asyncio
from types import SimpleNamespace
from typing import Any, cast
from uuid import uuid4

import httpx
import pytest

from game_market_intel.source_scheduling import SOURCE_TURN
from tools.verification.product_queue_capacity_observation import CapacityObserver
from tools.verification.product_queue_source_observation import observe_interaction


@pytest.mark.parametrize("kind", ["search", "prepare"])
def test_success_records_no_private_response_or_selection(kind: str) -> None:
    data = (
        dict(operation="trial_game_search", matches={"private": "DO_NOT_LOG"})
        if kind == "search"
        else dict(selection={"private": "DO_NOT_LOG"})
    )
    response = httpx.Response(
        200,
        headers={"cache-control": "no-store"},
        json={"data": data, "warnings": [], "errors": []},
    )
    row = observe_interaction(
        lambda *a, **k: response,
        "/synthetic",
        owner=0,
        kind=kind,
        command={"private": "DO_NOT_LOG"},
        scheduled=0.0,
    )
    assert row["outcome"] == "available" and row["status"] == 200
    assert row["private_no_store"] is True and row["elapsed"] >= 0
    assert "DO_NOT_LOG" not in repr(row)


@pytest.mark.parametrize("status", [429, 503])
def test_source_refusal_is_not_waiting_or_transport_unknown(status: int) -> None:
    response = httpx.Response(
        status,
        json={
            "data": None,
            "warnings": [],
            "errors": [{"code": "identity_source_queue_busy", "message": "DO_NOT_LOG"}],
        },
    )
    row = observe_interaction(
        lambda *a, **k: response,
        "/synthetic",
        owner=0,
        kind="search",
        command={},
        scheduled=0.0,
    )
    assert row["outcome"] == "refused" and row["status"] == status
    assert row["error_codes"] == ["identity_source_queue_busy"]
    assert "DO_NOT_LOG" not in repr(row)


def test_transport_timeout_is_unknown_and_is_not_retried() -> None:
    calls: list[int] = []

    def request(*args: Any, **kwargs: Any) -> httpx.Response:
        calls.append(1)
        raise httpx.ReadTimeout("DO_NOT_LOG")

    row = observe_interaction(
        request, "/synthetic", owner=0, kind="prepare", command={}, scheduled=0.0
    )
    assert calls == [1]
    assert row["outcome"] == "unknown" and row["status"] is None
    assert row["transport_error"] == "ReadTimeout" and "DO_NOT_LOG" not in repr(row)


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"errors": None},
        {"errors": [], "warnings": [], "data": None},
        {"errors": [], "warnings": [], "data": {"operation": "wrong", "matches": {}}},
    ],
)
def test_missing_fields_never_become_success(payload: dict[str, Any]) -> None:
    response = httpx.Response(200, json=payload)
    row = observe_interaction(
        lambda *a, **k: response,
        "/synthetic",
        owner=0,
        kind="search",
        command={},
        scheduled=0.0,
    )
    assert row["outcome"] == "unknown" and "observation_error" in row


@pytest.mark.parametrize("outcome", ["return", "failure", "cancelled"])
def test_source_call_observer_keeps_scope_return_and_exception_identity(
    outcome: str,
) -> None:
    rows: list[dict[str, Any]] = []
    observer = CapacityObserver(
        lambda event, **fields: rows.append(dict(event=event, **fields))
    )
    expected = object()
    failure = (
        asyncio.CancelledError("DO_NOT_LOG")
        if outcome == "cancelled"
        else ValueError("DO_NOT_LOG")
    )
    work = SimpleNamespace(
        owner=uuid4(),
        provider="igdb",
        purpose="search",
        request=uuid4(),
        operation=uuid4(),
    )

    async def operation() -> object:
        if outcome != "return":
            raise failure
        return expected

    async def run() -> None:
        token = SOURCE_TURN.set(cast(Any, SimpleNamespace(work=work)))
        try:
            if outcome == "return":
                assert await observer.source_call("igdb", operation) is expected
            else:
                with pytest.raises(type(failure)) as caught:
                    await observer.source_call("igdb", operation)
                assert caught.value is failure
        finally:
            SOURCE_TURN.reset(token)

    asyncio.run(run())
    assert len(rows) == 2 and rows[0]["turn"] == str(work.request)
    assert rows[1]["outcome"] == ("returned" if outcome == "return" else "failed")
    assert rows[1]["ended"] >= rows[0]["started"] and "DO_NOT_LOG" not in repr(rows)
