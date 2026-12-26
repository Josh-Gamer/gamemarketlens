"""Synthetic SC150 lookup timings. No network, trusted data or live balances."""

import asyncio
import json
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from time import monotonic
from unittest.mock import AsyncMock, MagicMock, Mock
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr
from test_experiment_bridge import NOW
from test_experiment_lookup_retry import _retry
from test_experiment_native_steps import _gate
from test_itad_history import REQUEST, USE

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.research_reports.joint_contract import Stream
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    TURNS,
    turn,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    route,
)
from game_market_intel.services.experiment_bridge import Bridge, Worker
from game_market_intel.services.experiment_history import collect_history
from game_market_intel.services.experiment_supply import Supply
from game_market_intel.services.experiment_timing import Timing, monitor
from game_market_intel.services.experiment_transport import StudyTransport
from game_market_intel.source_scheduling import SourceWaitRejected
from game_market_intel.sources.itad_prices import ItadPriceSource, ItadSourceError
from tools.verification.itad_fixtures import KEY, SENTINEL, ItadFixture
from tools.verification.itad_fixtures import NOW as PRICE_AT


class Threads:
    async def run[T](self, operation: Callable[[], T]) -> T:
        return await asyncio.to_thread(operation)


def test_only_retry_turn_receives_extra_time() -> None:
    for mapped in (False, True):
        path = route(completed=False, mapped=mapped, references=3)
        for first, last, duration in TURNS:
            if first not in path:
                continue
            assert turn(path, first) == (last, duration)
            assert turn(path, first, lookup_retry=True) == (
                last,
                38 if first == 47 else duration,
            )


def _supply(monkeypatch: pytest.MonkeyPatch) -> Supply:
    base = _gate(monkeypatch, mapped=False, lane=2)
    worker = base.worker
    packet = worker.bridge.registration
    link = packet.continuation
    assert link is not None
    retry = _retry(tuple(uuid4() for _ in range(14)))
    until = NOW + timedelta(hours=1)
    updated = link.model_copy(update={"lookup_retry": retry, "until": until})
    order = packet.order.model_copy(update={"closes": until})
    registration = packet.model_copy(update={"continuation": updated, "order": order})
    bridge = replace(worker.bridge, registration=registration)
    return replace(
        base,
        first=47,
        worker=replace(worker, bridge=bridge),
        deadline=monotonic() + 52,
        executor=Threads(),
    )


@pytest.mark.parametrize(
    ("fault", "category", "phase"),
    [
        ("slow", "", ""),
        ("verify", "itad_timeout", "source_recheck"),
        ("permit", "itad_timeout", "permit"),
        ("group", "itad_timeout", "source_group"),
        ("late_permit", "itad_timeout", "source_group"),
        ("late_approval", "itad_timeout", "source_group"),
        ("approval_error", "itad_timeout", "source_check"),
        ("short", "itad_timeout", "source_turn"),
        ("connection", "itad_timeout", "connect"),
        ("response", "itad_timeout", "response"),
        ("stall", "itad_timeout", "network"),
        ("upstream", "itad_upstream", "http_5xx"),
        ("readback", "itad_timeout", "record"),
    ],
)
def test_lookup_timing_and_unknown(
    monkeypatch: pytest.MonkeyPatch, fault: str, category: str, phase: str
) -> None:
    gate = _supply(monkeypatch)
    assert gate._work.service_seconds == 38
    clock = monotonic()
    gate.timing.clock = lambda: clock
    actions: list[str] = []
    caps: list[float] = []
    fixture = ItadFixture()
    logs: list[str] = []
    reporter = BffResearchObservation(logs.append)

    def require_current(worker: Worker) -> None:
        nonlocal clock
        assert worker is gate.worker
        if fault == "verify":
            raise TimeoutError(KEY)
        if fault == "group":
            clock += 11
        if fault == "slow":
            clock += 3.25 if not caps else 0.5

    gate.before_permit = require_current

    def active(scope: object, query: str, target: object) -> bool:
        nonlocal clock
        assert actions[-1] == "supply"
        assert scope == gate.worker.bridge.approval.scope
        assert query == "authorized" and target == gate.worker.target
        with pytest.raises(RuntimeError):
            asyncio.get_running_loop()
        if fault == "approval_error":
            raise TimeoutError(KEY)
        clock += 11 if fault == "late_approval" else 0.125
        return True

    factory = MagicMock()
    factory.return_value.__enter__.return_value.evaluation.apply.side_effect = active
    bridge = replace(gate.worker.bridge, factory=factory)
    gate.worker = replace(gate.worker, bridge=bridge)

    def command(self: Bridge, method: str, *args: object) -> object:
        nonlocal clock
        if method == "turn":
            actions.append(str(args[-2]))
            if args[-2] == "enter":
                left = 22000 if fault == "short" else 38000
                return dict(outcome="running", remaining_ms=left)
            return dict(outcome="closed")
        actions.append(method)
        if method == "supply":
            if fault == "permit":
                raise TimeoutError(KEY)
            clock += 11 if fault == "late_permit" else 0.75
        else:
            assert method == "source_result"
            if fault == "readback":
                raise TimeoutError(KEY)
            if fault == "upstream":
                assert args[-3] == 503
            clock += 0.5
        return NOW

    monkeypatch.setattr(Bridge, "apply", command)

    def send(request: httpx.Request) -> httpx.Response:
        nonlocal clock
        caps.append(request.extensions["timeout"]["read"])
        if fault == "connection":
            raise httpx.ConnectTimeout(KEY)
        if fault == "response":
            raise httpx.ReadTimeout(KEY)
        if fault == "upstream":
            return httpx.Response(503, content=SENTINEL.encode())
        if fault == "stall":
            clock += 10.01
        if fault == "slow":
            clock += 9.875 if len(caps) == 1 else 5.75
        return fixture.handle(request)

    plan = Mock(mapping=None)
    plan.proof.return_value = gate.proof
    transport = StudyTransport(
        gate,
        "itad",
        steam=fixture.app_id,
        route=plan,
        synthetic=True,
        check=lambda: None,
        mock=httpx.MockTransport(send),
    )
    source = ItadPriceSource(
        SecretStr(KEY),
        transport=transport,
        clock=gate.timing.clock,
        utc_clock=lambda: PRICE_AT,
        before_stage=transport.prepare_price,
    )

    async def collect() -> None:
        await source.acquire(
            igdb_id=None,
            steam_app_id=fixture.app_id,
            title=fixture.title,
            revision=1,
        )

    with monitor(reporter.study_timing):
        if not category:
            asyncio.run(gate.run(collect))
            assert actions == ["enter"] + ["supply", "source_result"] * 3 + ["finish"]
            assert caps == [10, 6, 6]
            assert factory.call_count == 3
            assert (47, "source_check", 125, "ok") in gate.timing.samples
            assert (47, "source_recheck", 3250, "ok") in gate.timing.samples
            assert (47, "permit", 750, "ok") in gate.timing.samples
            assert (47, "network", 9875, "ok") in gate.timing.samples
            assert (47, "record", 500, "ok") in gate.timing.samples
        else:
            with pytest.raises(ItadSourceError) as error:
                asyncio.run(gate.run(collect))
            reporter.study_failure(error.value)
            assert error.value.category == json.loads(logs[-1])["reason"] == category
            expected = "failed" if fault == "upstream" else "timeout"
            assert any(
                i == 47 and p == phase and outcome == expected
                for i, p, _, outcome in gate.timing.samples
            )
            assert actions[-1] == "cancel"
            known = fault in ("readback", "upstream")
            reserved = fault not in ("verify", "short", "group")
            assert actions.count("supply") == int(reserved)
            assert actions.count("source_result") == int(known)
            blocked = ("permit", "late_permit", "late_approval", "approval_error")
            assert len(caps) == int(reserved and fault not in blocked)
    with pytest.raises(ValueError, match="replay"):
        asyncio.run(gate.run(collect))
    assert not any(KEY in line or SENTINEL in line for line in logs)


@pytest.mark.parametrize(
    "boundary",
    [
        "source_turn",
        "source_group",
        "source_parent",
        "source_lease",
        "source_ticket",
        "source_authority",
    ],
)
def test_tightest_clock_is_unchanged(boundary: str) -> None:
    def remaining(name: str) -> float:
        return 10.5 if name == boundary else 60.0

    timer = Timing(47, clock=lambda: 1.0)
    with timer.turn(), pytest.raises(TimeoutError):
        timer.quote_budget(
            required=10.5,
            turn=remaining("source_turn") + 1.0,
            group=remaining("source_group") + 1.0,
            parent=remaining("source_parent") + 1.0,
            lease=remaining("source_lease"),
            ticket=remaining("source_ticket"),
            authority=remaining("source_authority"),
        )
    assert len(timer.samples) == 2
    assert timer.samples[0] == (47, boundary, 10500, "timeout")
    assert timer.samples[1] == (47, "source_budget", 10500, "timeout")


@pytest.mark.parametrize("slot", [*range(42, 50), *range(52, 58)])
def test_operator_withdraws_after_commit(
    monkeypatch: pytest.MonkeyPatch, slot: int
) -> None:
    base = _supply(monkeypatch)
    first = next(start for start, last, _ in TURNS if start <= slot <= last)
    tx = Mock()
    tx.evaluation.apply.return_value = False
    factory = MagicMock()
    factory.return_value.__enter__.return_value = tx
    bridge = replace(base.worker.bridge, factory=factory)
    worker = replace(base.worker, bridge=bridge)
    gate = replace(base, first=first, worker=worker)
    prior = set(range(first, slot))
    gate._attempted.update(prior)
    gate._ok.update(prior)
    action: list[str] = []

    def issue(self: Bridge, method: str, *args: object) -> object:
        if method == "turn":
            action.append(str(args[-2]))
            if args[-2] == "enter":
                left = gate._work.service_seconds * 1000
                return dict(outcome="running", remaining_ms=left)
            return dict(outcome="closed")
        assert method == "supply" and args[7] == slot
        factory.assert_not_called()
        action.append(method)
        return NOW

    monkeypatch.setattr(Bridge, "apply", issue)
    plan = Mock(mapping=None)
    plan.proof.return_value = gate.proof
    external = Mock(side_effect=AssertionError)
    mock = httpx.MockTransport(external)

    async def collect() -> None:
        call = gate._calls[slot - first]
        stream: Stream = "steam_store" if first in (42, 53) else "steam_reviews"
        if first == 47:
            stream = "itad"
        wire = StudyTransport(
            gate,
            stream,
            route=plan,
            steam=1145360 if first == 47 else None,
            synthetic=True,
            mock=mock,
            check=lambda: None,
        )
        if first == 47:
            await wire.prepare_price(10 if slot == 47 else 6, monotonic() + 34)
        await wire._exchange(
            httpx.Request("GET", "https://example.invalid"), call.stage, call.maximum
        )

    with pytest.raises(PermissionError, match="Inactive source approval"):
        if slot == 52:
            use = USE.model_copy(
                update=dict(
                    model_metrics=True,
                    expires_at=NOW + timedelta(hours=2),
                    retention_until=NOW + timedelta(days=1),
                )
            )
            run = Mock(worker=worker)
            run.steps.reuse.return_value = False
            run.resources.synthetic = True
            run.resources.itad_key.return_value = SecretStr(KEY)
            run.resources.transport_factory.return_value = mock
            run.reserve_turn = AsyncMock(return_value=gate)
            asyncio.run(
                collect_history(
                    run, REQUEST, use, lambda: None, gate.deadline, route=plan
                )
            )
        else:
            asyncio.run(gate.run(collect))
    assert action == ["enter", "supply", "cancel"]
    factory.assert_called_once_with(bridge.approval.scope.owner)
    tx.evaluation.apply.assert_called_once_with(
        bridge.approval.scope, "authorized", worker.target
    )
    assert gate._attempted == prior | {slot} and gate._ok == prior
    assert len(gate._outstanding) == 1
    external.assert_not_called()


@pytest.mark.parametrize("phase", ["turn", "group", "parent"])
@pytest.mark.parametrize("delta", [-0.000001, 0.0, 0.000001])
def test_quote_deadline_never_uses_display_milliseconds(
    phase: str, delta: float
) -> None:
    now = 1020.4
    timer = Timing(47, clock=lambda: now)
    deadline = now + 10.5 + delta

    def check() -> None:
        timer.quote_budget(
            required=10.5,
            turn=deadline if phase == "turn" else now + 30,
            group=deadline if phase == "group" else now + 30,
            parent=deadline if phase == "parent" else now + 30,
            lease=30,
            ticket=30,
            authority=30,
        )

    with timer.turn():
        if delta > 0:
            check()
        else:
            with pytest.raises(TimeoutError):
                check()
    assert timer.samples[0] == (
        47,
        "source_" + phase,
        10499 if delta < 0 else 10500,
        "ok" if delta > 0 else "timeout",
    )


# Crossing 1024 changes float spacing. Subtraction can err in either direction.
@pytest.mark.parametrize("clock", [1000.0, 1000.1, 1000.4])
@pytest.mark.parametrize("seconds", [37.5, 38.0])
def test_tight_parent_records_shortfall_before_enqueue(
    monkeypatch: pytest.MonkeyPatch, seconds: float, clock: float
) -> None:
    gate = replace(_supply(monkeypatch), deadline=clock + seconds)
    gate.timing.clock = lambda: clock
    action = Mock(side_effect=AssertionError)
    monkeypatch.setattr(Bridge, "apply", action)
    with pytest.raises(SourceWaitRejected) as refused:
        asyncio.run(gate.run(AsyncMock(side_effect=AssertionError)))
    assert refused.value.reason == "source_budget_insufficient"
    action.assert_not_called()
    assert (47, "source_parent", int(seconds * 1000), "timeout") in gate.timing.samples
    assert (47, "source_budget", 38000, "timeout") in gate.timing.samples
