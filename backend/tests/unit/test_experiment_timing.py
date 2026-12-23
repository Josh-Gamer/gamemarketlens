"""Synthetic scheduler, permit, HTTP and cleanup faults. Never connect."""

import asyncio
import json
from collections.abc import Callable, Coroutine
from dataclasses import replace
from time import monotonic
from typing import Any
from unittest.mock import patch

import httpx
import pytest
from test_experiment_bridge import service
from test_experiment_supply import build, simulate

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.bff_study_host import _study_checks
from game_market_intel.identity.transport import (
    GAMES_URL,
    REVOKE_URL,
    TOKEN_URL,
    VALIDATE_URL,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import LAST
from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.services.experiment_supply import Supply
from game_market_intel.services.experiment_timing import Timing, margin, monitor
from game_market_intel.services.experiment_transport import (
    PROFILE_LIMITS,
    StudyTransport,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceError
from game_market_intel.storage.postgresql.evaluation_store import Method

CANARY = "private-synthetic-canary"


def transport(
    gate: Supply,
    send: Callable[[httpx.Request], httpx.Response]
    | Callable[[httpx.Request], Coroutine[None, None, httpx.Response]],
) -> StudyTransport:
    return StudyTransport(
        gate,
        "igdb",
        query="synthetic",
        synthetic=True,
        check=lambda: None,
        mock=httpx.MockTransport(send),
    )


def acquire() -> httpx.Request:
    return httpx.Request(
        "POST",
        TOKEN_URL,
        data=dict(
            client_id="offline", client_secret=CANARY, grant_type="client_credentials"
        ),
    )


def cleanup() -> httpx.Request:
    return httpx.Request(
        "POST", REVOKE_URL, data=dict(client_id="offline", token=CANARY)
    )


def test_complete_turn_and_frozen_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    gate = build(17)
    steps = simulate(monkeypatch, gate)
    logs: list[str] = []
    reporter = BffResearchObservation(logs.append)
    seen: list[str] = []

    def send(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, json={"expires_in": 120, "sensitive": CANARY})

    http = transport(gate, send)

    async def collect() -> None:
        for req in (
            acquire(),
            httpx.Request("GET", VALIDATE_URL),
            httpx.Request("POST", GAMES_URL, content=b"synthetic"),
            cleanup(),
        ):
            await http.handle_async_request(req)

    with monitor(reporter.study_timing):
        asyncio.run(gate.run(collect))
    assert seen == [TOKEN_URL, VALIDATE_URL, GAMES_URL, REVOKE_URL]
    assert steps == ["enter"] + ["supply", "source_result"] * 4 + ["finish"]
    samples = json.loads(logs[0])["samples"]
    assert [(n, p) for n, p, _, _ in samples] == [
        (17, "schedule"),
        *((n, p) for n in range(17, 21) for p in ("permit", "network", "record")),
        (20, "cleanup"),
        (20, "release"),
    ]
    assert all(ms >= 0 and result == "ok" for _, _, ms, result in samples)
    error = IgdbGameProfileSourceError("source_timeout", CANARY, 503)
    timer = Timing(17)
    with pytest.raises(IgdbGameProfileSourceError) as caught:
        with (
            monitor(reporter.study_timing),
            _study_checks("advance"),
            timer.turn(),
            timer.measure("network"),
        ):
            raise error
    assert caught.value is error
    reporter.study_failure(error)
    assert "source_timeout" in logs[-1]
    invalid: Any = ((17, CANARY, 2, "ok"),)
    with pytest.raises(ValueError):
        reporter.study_timing(invalid)
    assert len(logs) == 3
    assert not any(CANARY in log or TOKEN_URL in log for log in logs)


@pytest.mark.parametrize("slot", [1, 41, 42, 47, LAST])
def test_native_and_original_timing_receipts(slot: int) -> None:
    logs: list[str] = []
    reporter = BffResearchObservation(logs.append)
    timer = Timing(slot, clock=lambda: 1.0)
    with monitor(reporter.study_timing), timer.turn():
        timer.append("source_preflight", 0.0, "ok")
        timer.append("source_check", 0.5, "ok")
        margin("source_budget", 0.625)
        timer.append("source_recheck", 0.75, "ok")
        timer.append("network", 0.875, "timeout")
    assert len(logs) == 1
    receipt = json.loads(logs[0])
    assert receipt["event"] == "study_turn_ms"
    assert receipt["samples"] == [
        [slot, "source_preflight", 1000, "ok"],
        [slot, "source_check", 500, "ok"],
        [slot, "source_budget", 625, "ok"],
        [slot, "source_recheck", 250, "ok"],
        [slot, "network", 125, "timeout"],
    ]


@pytest.mark.parametrize(
    "invalid",
    [
        (),
        ((0, "network", 1, "ok"),),
        ((True, "network", 1, "ok"),),
        ((LAST + 1, "network", 1, "ok"),),
        ((47, "network", -1, "ok"),),
        ((47, "network", 1, CANARY),),
        ((47, CANARY, 1, "ok"),),
        ((47, "network", 1, "ok"),) * 49,
    ],
)
def test_invalid_timing_never_emitted(invalid: Any) -> None:
    logs: list[str] = []
    with pytest.raises(ValueError):
        BffResearchObservation(logs.append).study_timing(invalid)
    assert not logs


@pytest.mark.parametrize("count", [48, 49, 55, 96, 97, 128])
def test_bounded_batches_keep_failure_and_mark_loss(count: int) -> None:
    logs: list[str] = []
    timer = Timing(47)
    with monitor(BffResearchObservation(logs.append).study_timing), timer.turn():
        timer.record("source_check", 1, "failed")
        for i in range(count - 2):
            margin("source_budget", float(i))
        timer.record("network", 638, "timeout")
    batches = [json.loads(line)["samples"] for line in logs]
    sizes = [48] if count == 48 else [48, min(48, count - 48)]
    assert [len(b) for b in batches] == sizes
    result = [row for batch in batches for row in batch]
    assert len(timer.samples) == len(result) == min(count, 96)
    assert result[0] == [47, "source_check", 1, "failed"]
    assert result[-1] == [47, "network", 638, "timeout"]
    assert sum(row[1] == "timing_overflow" for row in result) == int(count > 96)


def test_first_sink_failure_cannot_hide_second_batch_or_change_error() -> None:
    logs: list[str] = []

    def flaky(line: str) -> None:
        logs.append(line)
        if len(logs) == 1:
            raise RuntimeError(CANARY)

    timer = Timing(47)
    original = TimeoutError(CANARY)
    with pytest.raises(TimeoutError) as caught:
        with monitor(BffResearchObservation(flaky).study_timing), timer.turn():
            for i in range(100):
                timer.record("network", i, "timeout")
            raise original
    assert caught.value is original
    assert len(logs) == 2 and all(CANARY not in line for line in logs)
    assert json.loads(logs[-1])["samples"][-2:] == [
        [47, "timing_overflow", 0, "failed"],
        [47, "network", 99, "timeout"],
    ]


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (httpx.ReadError(CANARY), "transport"),
        (httpx.ReadTimeout(CANARY), "timeout"),
        (TimeoutError(CANARY), "timeout"),
        (asyncio.CancelledError(), "cancelled"),
    ],
)
def test_one_unknown_without_replay(
    monkeypatch: pytest.MonkeyPatch, error: BaseException, expected: str
) -> None:
    gate = build(17)
    steps = simulate(monkeypatch, gate)
    sent: list[str] = []

    def send(request: httpx.Request) -> httpx.Response:
        sent.append(request.method)
        raise error

    http = transport(gate, send)
    with pytest.raises(type(error)):
        asyncio.run(gate.run(lambda: http.handle_async_request(acquire())))
    assert steps == ["enter", "supply", "cancel"]
    assert sent == ["POST"]
    assert [(p, o) for _, p, _, o in gate.timing.samples if p == "network"] == [
        ("network", expected)
    ]
    with pytest.raises(ValueError, match="replay"):
        asyncio.run(gate.run(lambda: http.handle_async_request(acquire())))
    assert len(sent) == 1


@pytest.mark.parametrize("fail", ["supply", "delay", "short", "source_result"])
def test_not_enough_time_or_missing_receipt(
    monkeypatch: pytest.MonkeyPatch, fail: str
) -> None:
    gate = build(17)
    steps = simulate(monkeypatch, gate, fail)
    apply = Bridge.apply
    sent: list[str] = []
    now = monotonic()
    gate.timing.clock = lambda: now

    def delayed(self: Bridge, method: Method, *args: object) -> object:
        nonlocal now
        raw = apply(self, method, *args)
        if method == "turn" and args[-2] == "enter" and fail == "short":
            return dict(outcome="running", remaining_ms=4300)
        if method == "supply" and fail == "delay":
            now += 2
        return raw

    monkeypatch.setattr(Bridge, "apply", delayed)

    def send(request: httpx.Request) -> httpx.Response:
        sent.append(str(request.url))
        return httpx.Response(200, json={"expires_in": 60})

    http = transport(gate, send)

    async def collect() -> None:
        await http.handle_async_request(acquire())
        assert fail == "source_result"
        with pytest.raises(ValueError, match="Unconfirmed"):
            await http.handle_async_request(httpx.Request("GET", VALIDATE_URL))
        with pytest.raises(TimeoutError):
            await http.handle_async_request(cleanup())

    with pytest.raises(ValueError if fail == "source_result" else TimeoutError):
        asyncio.run(gate.run(collect))
    assert steps[-1] == "cancel"
    samples = gate.timing.samples
    if fail == "source_result":
        assert sent == [TOKEN_URL, REVOKE_URL]
        assert steps.count("source_result") == 2
        assert (20, "cleanup", 0, "timeout") in samples
    else:
        assert not sent
        assert steps.count("supply") == int(fail != "short")
        if fail == "supply":
            assert (17, "permit", 0, "timeout") in samples
        else:
            assert (17, "withheld", 0, "timeout") in samples
        if fail == "delay":
            assert (17, "permit", 2000, "ok") in samples


def test_transaction_boundaries_and_nested_total() -> None:
    bridge, _, transactions = service()
    timer = Timing(17)
    store = "game_market_intel.storage.postgresql.evaluation_store.EvaluationStore"
    with patch(f"{store}.apply", autospec=True) as apply, timer.turn():
        bridge.apply("supply")
        bridge.apply("source_result")
    assert apply.call_count == 2
    assert [phase for _, phase, _, _ in timer.samples] == [
        "permit_sql",
        "permit_commit",
        "result_sql",
        "result_commit",
    ]
    assert len(transactions) == 2
    for tx in transactions:
        tx.commit.assert_called_once_with()
    timer.clock = lambda: 15.2
    timer.started = 0.0
    left = timer.remaining(PROFILE_LIMITS, "games", 15.0, 99.0, issued=True)
    assert left == pytest.approx(0.6)
    with pytest.raises(TimeoutError):
        timer.remaining(PROFILE_LIMITS, "games", 14.7, 99.0, issued=True)
    reduced = replace(PROFILE_LIMITS, stages=(("games", 0.6),))
    with pytest.raises(TimeoutError):
        timer.remaining(reduced, "games", 15.0, 99.0, issued=True)
    with pytest.raises(ValueError):
        replace(PROFILE_LIMITS, minimum_network=float("nan"))


def test_elapsed_preserves_whole_milliseconds_across_clock_boundary() -> None:
    # The third 125 ms interval crosses a power of two in the float clock.
    start = 511.727752242
    timer = Timing(17, clock=lambda: start + 0.375)
    timer.append("headers", start + 0.250, "timeout")
    timer.append("network", start, "timeout")
    timer.append("permit", start + 0.374001, "ok")
    assert timer.samples == [
        (17, "headers", 125, "timeout"),
        (17, "network", 375, "timeout"),
        (17, "permit", 0, "ok"),
    ]


@pytest.mark.parametrize("phase", ["connect", "tls", "headers", "body"])
def test_subphases_do_not_capture_payloads(
    monkeypatch: pytest.MonkeyPatch, phase: str
) -> None:
    gate = build(17)
    now = monotonic()
    gate.timing.clock = lambda: now
    history = simulate(monkeypatch, gate)
    logs: list[str] = []
    phases = {
        "connect": "connection.connect_tcp",
        "tls": "connection.start_tls",
        "headers": "http11.receive_response_headers",
        "body": "http11.receive_response_body",
    }

    async def send(request: httpx.Request) -> httpx.Response:
        nonlocal now
        trace = request.extensions["trace"]
        await trace(CANARY, {"request": request})
        for name, key in phases.items():
            await trace(key + ".started", {"secret": CANARY})
            now += 0.125
            if name == phase:
                await trace(key + ".failed", {"exception": CANARY})
                raise httpx.ReadTimeout(CANARY)
            await trace(key + ".complete", {"response": CANARY})
        raise AssertionError

    http = transport(gate, send)
    req = acquire()
    with monitor(BffResearchObservation(logs.append).study_timing):
        with pytest.raises(httpx.ReadTimeout):
            asyncio.run(gate.run(lambda: http.handle_async_request(req)))
    assert "trace" not in req.extensions and CANARY not in logs[0]
    assert (17, phase, 125, "timeout") in gate.timing.samples
    assert history == ["enter", "supply", "cancel"]


@pytest.mark.parametrize("fault", ["expired", "revoked", "scope", "cleanup"])
def test_one_grant_and_cleanup_after_authority_change(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    gate = build(17)
    history = simulate(monkeypatch, gate)
    sent: list[str] = []
    now = monotonic()
    gate.timing.clock = lambda: now

    def send(request: httpx.Request) -> httpx.Response:
        nonlocal now
        url = str(request.url)
        sent.append(url)
        if url == TOKEN_URL:
            return httpx.Response(200, json={"expires_in": 120})
        if url == VALIDATE_URL:
            now += 1.1
            return httpx.Response(
                200,
                json={
                    "expires_in": 1 if fault == "expired" else 120,
                    "scopes": ["other"] if fault == "scope" else [],
                },
            )
        assert url == REVOKE_URL
        if fault == "cleanup":
            raise httpx.ReadError(CANARY)
        return httpx.Response(200, content=b"")

    def current() -> None:
        if len(sent) == 2 and fault in ("revoked", "cleanup"):
            raise PermissionError

    http = StudyTransport(
        gate,
        "igdb",
        query="synthetic",
        synthetic=True,
        check=current,
        mock=httpx.MockTransport(send),
    )

    async def collect() -> None:
        results = await asyncio.gather(
            http.handle_async_request(acquire()),
            http.handle_async_request(acquire()),
            return_exceptions=True,
        )
        assert sum(isinstance(r, httpx.Response) for r in results) == 1
        assert sum(isinstance(r, ValueError) for r in results) == 1
        await http.handle_async_request(httpx.Request("GET", VALIDATE_URL))
        with pytest.raises(
            PermissionError if fault in ("revoked", "cleanup") else TimeoutError
        ):
            await http.handle_async_request(
                httpx.Request("POST", GAMES_URL, content=b"synthetic")
            )
        await http.handle_async_request(cleanup())

    with pytest.raises(httpx.ReadError if fault == "cleanup" else ValueError):
        asyncio.run(gate.run(collect))
    assert sent == [TOKEN_URL, VALIDATE_URL, REVOKE_URL]
    assert history.count("supply") == 3 and history[-1] == "cancel"
    assert history.count("source_result") == (2 if fault == "cleanup" else 3)
    assert (20, "cleanup", 0, "transport" if fault == "cleanup" else "ok") in (
        gate.timing.samples
    )
