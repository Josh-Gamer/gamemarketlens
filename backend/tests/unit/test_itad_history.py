"""Original synthetic history protocol cases; the suite's transport guard applies."""

from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from game_market_intel.sources.itad_history import ItadHistorySource, project_history
from game_market_intel.sources.itad_history_contract import (
    HISTORY_BYTES,
    HistoryRequest,
    HistorySnapshot,
    HistoryUse,
)
from game_market_intel.sources.itad_prices import ItadSourceError, bounded_json
from game_market_intel.sources.joint_native_bindings import NativePriceBinding

NOW = datetime(2026, 2, 2, tzinfo=UTC)
UUID = "00000000-0000-4000-8000-000000000061"
KEY = "original-synthetic-history-key"
REQUEST = HistoryRequest(
    binding=NativePriceBinding(steam_app_id=900001, itad_id=UUID, selection_revision=1),
    window_start=datetime(2026, 1, 1, tzinfo=UTC),
    window_end=datetime(2026, 2, 1, tzinfo=UTC),
)
USE = HistoryUse(
    request_sha256=REQUEST.sha256,
    authorization_reference="original-fixture-only",
    expires_at=NOW + timedelta(hours=1),
    retention_until=NOW + timedelta(days=1),
    collection=True,
    storage=True,
    model_metrics=False,
    display=True,
    export=True,
    synthetic=True,
)


def event(timestamp: str, amount: str | None = "19.99") -> dict[str, Any]:
    return {
        "timestamp": timestamp,
        "shop": {"id": 61, "name": "Steam"},
        "deal": None
        if amount is None
        else {
            "price": {"amount": amount, "amountInt": 1999, "currency": "USD"},
            "regular": {"amount": "29.99", "amountInt": 2999, "currency": "USD"},
            "cut": 33,
        },
    }


def body() -> bytes:
    # Provider reverse order, missing observation, zero, exact decimals and
    # offset timestamp: none may be filled, interpolated or rounded by parsing.
    return json.dumps(
        [
            event("2026-02-01T00:00:00Z", "19.999999"),
            event("2026-01-15T00:00:00Z", None),
            event("2026-01-10T01:00:00+01:00", "0"),
            event("2025-12-20T00:00:00Z", "29.99"),
        ]
    ).encode()


def test_one_exact_dispatch_and_change_log_custody() -> None:
    order: list[str] = []
    requests: list[httpx.Request] = []

    async def reserve(request: HistoryRequest) -> None:
        assert request == REQUEST
        order.append("reserved")

    def handle(request: httpx.Request) -> httpx.Response:
        assert order == ["reserved"]
        order.append("sent")
        requests.append(request)
        return httpx.Response(
            200, content=body(), headers={"content-type": "application/json"}
        )

    source = ItadHistorySource(
        SecretStr(KEY),
        before_dispatch=reserve,
        transport=httpx.MockTransport(handle),
        utc_clock=lambda: NOW,
    )
    result = asyncio.run(source.acquire(REQUEST, USE))
    assert len(requests) == 1
    wire = requests[0]
    assert wire.method == "GET"
    assert str(wire.url).startswith("https://api.isthereanydeal.com/games/history/v2?")
    assert dict(wire.url.params) == {
        "id": UUID,
        "country": "US",
        "shops": "61",
        "since": "2025-12-02T00:00:00+00:00",
    }
    assert wire.content == b""
    assert wire.headers["ITAD-API-Key"] == KEY
    assert KEY not in str(wire.url) + repr(source)
    assert result.response_sha256 == hashlib.sha256(body()).hexdigest()
    assert result.baseline is not None
    assert result.baseline.timestamp.isoformat() == "2025-12-20T00:00:00+00:00"
    assert len(result.observations) == 3
    assert result.observations[0].deal is not None
    assert result.observations[0].deal.price.amount == Decimal("0")
    assert result.observations[1].deal is None
    assert result.observations[2].deal is not None
    assert result.observations[2].deal.price.amount == Decimal("19.999999")
    assert result.coverage == "change_log_only"
    assert result.use.model_metrics is False
    assert HistorySnapshot.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize(
    ("window_start", "wire_since"),
    [
        ("2026-01-01T00:00:00Z", "2025-12-02T00:00:00+00:00"),
        ("2026-01-01T00:00:00.000001Z", "2025-12-02T00:00:01+00:00"),
        ("2026-01-01T00:00:00.219597Z", "2025-12-02T00:00:01+00:00"),
        ("2026-01-01T00:00:00.999999Z", "2025-12-02T00:00:01+00:00"),
        ("2026-01-01T00:00:59.999999Z", "2025-12-02T00:01:00+00:00"),
        ("2026-01-01T00:59:59.999999Z", "2025-12-02T01:00:00+00:00"),
        ("2026-01-01T23:59:59.999999Z", "2025-12-03T00:00:00+00:00"),
        ("2026-01-30T23:59:59.999999Z", "2026-01-01T00:00:00+00:00"),
    ],
)
def test_wire_seconds_preserve_exact_request_and_projection_bounds(
    window_start: str,
    wire_since: str,
) -> None:
    request = HistoryRequest.model_validate(
        {
            **REQUEST.model_dump(),
            "window_start": datetime.fromisoformat(window_start),
        }
    )
    use = HistoryUse.model_validate(
        {**USE.model_dump(), "request_sha256": request.sha256}
    )
    exact_json, exact_sha = request.model_dump_json(), request.sha256
    sent: list[httpx.Request] = []
    claimed: list[HistoryRequest] = []
    # Model the provider's first record anchored at the transmitted cutoff.
    encoded = json.dumps([event(wire_since)]).encode()

    async def reserve(value: HistoryRequest) -> None:
        claimed.append(value)

    def handle(wire: httpx.Request) -> httpx.Response:
        sent.append(wire)
        assert wire.url.params["since"] == wire_since
        return httpx.Response(
            200, content=encoded, headers={"Content-Type": "application/json"}
        )

    result = asyncio.run(
        ItadHistorySource(
            SecretStr(KEY),
            before_dispatch=reserve,
            transport=httpx.MockTransport(handle),
            utc_clock=lambda: NOW,
        ).acquire(request, use)
    )
    assert len(sent) == 1 and claimed == [request]
    assert result.request == request
    assert result.events[0].timestamp == datetime.fromisoformat(wire_since)
    assert (
        timedelta(0)
        <= result.events[0].timestamp - request.since
        < timedelta(seconds=1)
    )
    assert request.model_dump_json() == exact_json and request.sha256 == exact_sha
    assert result.response_sha256 == hashlib.sha256(encoded).hexdigest()
    # Whole-second transport does not admit evidence before the exact bound.
    before = request.since - timedelta(microseconds=1)
    with pytest.raises(ValueError):
        project_history(
            json.dumps([event(before.isoformat())]).encode(), request, use, NOW
        )


@pytest.mark.parametrize(
    "change",
    [
        {"collection": False},
        {"storage": False},
        {"request_sha256": "0" * 64},
        {"expires_at": NOW},
        {"retention_until": NOW},
    ],
)
def test_permission_failure_precedes_budget_and_transport(
    change: dict[str, Any],
) -> None:
    calls: list[str] = []

    async def reserve(request: HistoryRequest) -> None:
        calls.append("budget")

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append("transport")
        return httpx.Response(200, json=[])

    use = HistoryUse.model_validate({**USE.model_dump(), **change})
    source = ItadHistorySource(
        SecretStr(KEY),
        before_dispatch=reserve,
        transport=httpx.MockTransport(handle),
        utc_clock=lambda: NOW,
    )
    with pytest.raises(ValueError, match="authority"):
        asyncio.run(source.acquire(REQUEST, use))
    assert not calls


def test_no_synthetic_real_transport_and_no_dispatch_after_budget_denial() -> None:
    calls: list[str] = []

    async def refuse(request: HistoryRequest) -> None:
        raise PermissionError("reserved run exhausted")

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append("transport")
        return httpx.Response(200, json=[])

    source = ItadHistorySource(
        SecretStr(KEY), before_dispatch=refuse, utc_clock=lambda: NOW
    )
    with pytest.raises(ValueError, match="mock transport"):
        asyncio.run(source.acquire(REQUEST, USE))
    source = ItadHistorySource(
        SecretStr(KEY),
        before_dispatch=refuse,
        transport=httpx.MockTransport(handle),
        utc_clock=lambda: NOW,
    )
    with pytest.raises(PermissionError, match="exhausted"):
        asyncio.run(source.acquire(REQUEST, USE))
    assert not calls


@pytest.mark.parametrize(
    ("status", "category"),
    [
        (400, "itad_request_rejected"),
        (401, "itad_permission"),
        (403, "itad_permission"),
        (418, "itad_response_invalid"),
        (404, "itad_unavailable"),
        (429, "itad_rate_limited"),
        (503, "itad_upstream"),
        (302, "itad_response_invalid"),
    ],
)
def test_no_redirect_retry_or_raw_error(status: int, category: str) -> None:
    calls: list[httpx.Request] = []

    async def reserve(request: HistoryRequest) -> None:
        pass

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(status, headers={"location": "http://127.0.0.1/"})

    source = ItadHistorySource(
        SecretStr(KEY),
        before_dispatch=reserve,
        transport=httpx.MockTransport(handle),
        utc_clock=lambda: NOW,
    )
    with pytest.raises(ItadSourceError) as error:
        asyncio.run(source.acquire(REQUEST, USE))
    assert str(error.value) == category and len(calls) == 1
    assert KEY not in str(error.value) + repr(error.value)


@pytest.mark.parametrize(
    "case",
    [
        "duplicate",
        "wrong_shop",
        "wrong_currency",
        "mixed_currency",
        "future",
        "before_request",
        "naive",
        "negative",
        "nonfinite",
        "wrong_shape",
        "oversize",
        "too_many",
        "duplicate_key",
        "too_deep",
    ],
)
def test_bad_response_rejected_without_plausible_partial(case: str) -> None:
    row = event("2026-01-20T00:00:00Z")
    rows: Any = [row]
    if case == "duplicate":
        rows.append(row)
    elif case == "wrong_shop":
        row["shop"]["id"] = 35
    elif case in {"wrong_currency", "mixed_currency"}:
        row["deal"]["price"]["currency"] = "EUR"
        if case == "wrong_currency":
            row["deal"]["regular"]["currency"] = "EUR"
    elif case in {"future", "before_request", "naive"}:
        row["timestamp"] = {
            "future": "2026-02-03T00:00:00Z",
            "before_request": "2025-12-01T00:00:00Z",
            "naive": "2026-01-20T00:00:00",
        }[case]
    elif case in {"negative", "nonfinite"}:
        row["deal"]["price"]["amount"] = "-1" if case == "negative" else "NaN"
    elif case == "wrong_shape":
        rows = {"data": rows}
    elif case == "too_many":
        rows *= 513
    encoded = json.dumps(rows).encode()
    if case == "oversize":
        encoded = b" " * HISTORY_BYTES + b"[]"
    elif case == "duplicate_key":
        encoded = b'[{"timestamp":1,"timestamp":2}]'
    elif case == "too_deep":
        encoded = b"[" * 17 + b"0" + b"]" * 17
    with pytest.raises((ValueError, KeyError, TypeError)):
        project_history(encoded, REQUEST, USE, NOW)


def test_no_baseline_empty_window_and_post_cutoff_events_are_distinct() -> None:
    empty = project_history(b"[]", REQUEST, USE, NOW)
    assert empty.baseline is None and empty.observations == ()
    snapshot = project_history(
        json.dumps(
            [
                event("2026-01-04T00:00:00Z"),
                event("2026-02-02T00:00:00Z"),
            ]
        ).encode(),
        REQUEST,
        USE,
        NOW,
    )
    assert snapshot.baseline is None
    assert len(snapshot.events) == 2 and len(snapshot.observations) == 1
    assert snapshot.observations[0].timestamp.day == 4
    assert snapshot.request.window_start.day == 1
    # Existing legacy decoder bounds are not loosened by the new consumer.
    with pytest.raises(ValueError):
        bounded_json(json.dumps([0] * 129).encode())


@pytest.mark.parametrize(
    "change",
    [
        {"country": "GB"},
        {"currency": "EUR"},
        {"shop": 35},
        {"window_end": REQUEST.window_start},
        {"window_start": REQUEST.window_end - timedelta(days=731)},
        {"baseline_lookback_days": 31},
    ],
)
def test_scope_is_closed_and_bounded(change: dict[str, Any]) -> None:
    """No implicit alternate country, currency, shop or unbounded window."""
    with pytest.raises(ValidationError):
        HistoryRequest.model_validate({**REQUEST.model_dump(), **change})


@pytest.mark.parametrize("case", ["html", "large", "deadline", "cancel"])
def test_transport_limits_and_cancellation(case: str) -> None:
    calls: list[str] = []

    async def reserve(request: HistoryRequest) -> None:
        if case == "cancel":
            raise asyncio.CancelledError()

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append("sent")
        return httpx.Response(
            200,
            content=b" " * (HISTORY_BYTES + 1) if case == "large" else b"[]",
            headers={
                "content-type": "text/html" if case == "html" else "application/json"
            },
        )

    times = iter([0.0, 0.0, 9.0] if case == "deadline" else [0.0, 0.0, 0.0])
    source = ItadHistorySource(
        SecretStr(KEY),
        before_dispatch=reserve,
        transport=httpx.MockTransport(handle),
        utc_clock=lambda: NOW,
        clock=lambda: next(times),
    )
    if case == "cancel":
        with pytest.raises(asyncio.CancelledError):
            asyncio.run(source.acquire(REQUEST, USE))
        assert not calls
    else:
        with pytest.raises(ItadSourceError) as error:
            asyncio.run(source.acquire(REQUEST, USE))
        assert str(error.value) == (
            "itad_timeout" if case == "deadline" else "itad_response_invalid"
        )
        assert calls == ["sent"]
