"""Bounded root polling with synthetic responses, no provider or database IO."""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import ModelResponseWaitExpired
from game_market_intel.research_reports.model_execution import (
    ModelExecutionRecorder,
    ModelRequestBinding,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.root_provider import RootCostClient
from game_market_intel.research_reports.root_wait_budget import RootExecutionWindow
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from test_joint_result_cost import WireModel, invoke
    from test_research_cost_support import SyntheticCostAdmission
else:
    from tests.unit.test_joint_result_cost import WireModel, invoke
    from tests.unit.test_research_cost_support import SyntheticCostAdmission

NOW = datetime(2026, 11, 14, tzinfo=UTC)
OWNER = UUID(int=9876)


class Ledger(SyntheticCostAdmission):
    def dispatch_product(
        self, operation: ResearchCostOperation, binding: ModelRequestBinding
    ) -> None:
        assert binding.operation_id == operation.operation_id
        self.dispatch(operation, binding.stage)
        assert operation.execution is not None
        operation.execution.register(binding, operation.policy)


class Delayed(WireModel):
    def __init__(self, clock: list[float], delays: tuple[float, float]):
        super().__init__("none", "extraction")
        self.clock, self.delays = clock, delays
        self.completed: dict[str, Any] = {}
        self.due = 0.0
        self.reads: list[tuple[str, float]] = []

    def create(self, **request: Any) -> dict[str, Any]:
        self.completed = super().create(**request)
        self.completed["id"] = f"resp_root_{len(self.requests)}"
        self.completed["metadata"] = request["metadata"]
        self.due = self.clock[0] + self.delays[len(self.requests) - 1]
        return dict(self.completed, status="queued", usage=None, output=[])

    def retrieve(self, response_id: str) -> dict[str, Any]:
        assert response_id == self.completed["id"]
        self.reads.append((response_id, self.clock[0]))
        if self.clock[0] >= self.due:
            return self.completed
        return dict(self.completed, status="in_progress", usage=None, output=[])


def prepare(
    monkeypatch: pytest.MonkeyPatch, delays: tuple[float, float]
) -> tuple[RootCostClient, Delayed, Ledger, list[float]]:
    clock = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(
        time, "sleep", lambda value: clock.__setitem__(0, clock[0] + value)
    )

    class ClockDateTime:
        @staticmethod
        def now(zone: object) -> datetime:
            assert zone == UTC
            return NOW + timedelta(seconds=clock[0])

    monkeypatch.setattr(
        "game_market_intel.research_reports.root_provider.datetime", ClockDateTime
    )
    ledger, transport = Ledger(), Delayed(clock, delays)
    initial = ledger.reserve(OWNER, "synthetic-model")
    window = RootExecutionWindow(
        profile="root-role-wait-v1",
        owner_user_id=OWNER,
        request_id=UUID(int=42),
        request_sha256="a" * 64,
        operation_id=initial.operation_id,
        plan_sha256="b" * 64,
        started_at=NOW,
        deadline_at=NOW + timedelta(seconds=1110),
    )
    operation = replace(
        initial,
        root_window=window,
        product=ProductExecutionContext(
            OWNER, window.request_id, window.request_sha256
        ),
        execution=cast(ModelExecutionRecorder, Mock(spec=ModelExecutionRecorder)),
    )
    ledger.operations[operation.operation_id] = (
        operation,
        ledger.operations[operation.operation_id][1],
    )
    client = RootCostClient(transport, ledger, operation)
    client.bind_execution(window, lambda: None)
    clock[0] = 150.0  # Source and handoff time consume this same original clock.
    return client, transport, ledger, clock


@pytest.mark.parametrize("delays", [(374.0, 250.0), (590.0, 290.0)])
def test_both_roles_finish_beyond_legacy_wait_without_reposting(
    monkeypatch: pytest.MonkeyPatch, delays: tuple[float, float]
) -> None:
    client, transport, ledger, clock = prepare(monkeypatch, delays)
    for stage in ("extraction", "synthesis"):
        assert invoke(client, stage) is not None
    ledger.close(client._operation)
    assert clock[0] == 150 + sum(delays) < 1080
    assert len(transport.requests) == 2
    assert {ref for ref, _ in transport.reads} == {"resp_root_1", "resp_root_2"}
    assert ledger.spent == 840 and ledger.held == 0
    assert client.failure is None


@pytest.mark.parametrize("role", [0, 1])
def test_wait_expiry_retains_only_dispatched_unknown_risk(
    monkeypatch: pytest.MonkeyPatch, role: int
) -> None:
    client, transport, ledger, clock = prepare(
        monkeypatch, (1000.0, 2.0) if role == 0 else (374.0, 1000.0)
    )
    if role:
        invoke(client, "extraction")
    with pytest.raises(ModelResponseWaitExpired):
        invoke(client, "synthesis" if role else "extraction")
    ledger.close(client._operation)
    assert len(transport.requests) == role + 1
    assert clock[0] == (748 if not role else 822)
    assert ledger.spent == (420 if role else 0)
    assert ledger.held == ledger.policy.reserve("synthesis" if role else "extraction")


@pytest.mark.parametrize("reason", ["cancelled", "lease_lost", "revoked"])
def test_guard_stops_same_response_polling_and_keeps_cost_unknown(
    monkeypatch: pytest.MonkeyPatch, reason: str
) -> None:
    client, transport, ledger, clock = prepare(monkeypatch, (590.0, 2.0))
    observed: list[str] = []

    def stop() -> None:
        if clock[0] >= 400:
            observed.append(reason)
            raise ResearchCostUnavailable()

    monkeypatch.setattr(client, "_check", stop)
    with pytest.raises(ResearchCostUncertain):
        invoke(client, "extraction")
    ledger.close(client._operation)
    assert observed == [reason] and clock[0] == 400
    assert transport.reads[-1][1] == 398
    assert len(transport.requests) == 1
    assert ledger.spent == 0 and ledger.held == ledger.policy.reserve("extraction")


def test_late_cancelled_result_still_settles_before_rejection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, transport, ledger, _ = prepare(monkeypatch, (374.0, 2.0))

    def stop() -> None:
        if ledger.spent:
            raise ResearchCostUnavailable()

    monkeypatch.setattr(client, "_check", stop)
    with pytest.raises(ResearchCostUnavailable):
        invoke(client, "extraction")
    ledger.close(client._operation)
    assert len(transport.requests) == 1
    assert ledger.spent == 420 and ledger.held == 0


@pytest.mark.parametrize("settled_at,allowed", [(780.0, True), (780.001, False)])
def test_synthesis_keeps_its_full_window_and_closure_budget(
    monkeypatch: pytest.MonkeyPatch, settled_at: float, allowed: bool
) -> None:
    client, transport, ledger, clock = prepare(monkeypatch, (590.0, 2.0))
    invoke(client, "extraction")
    clock[0] = settled_at
    if allowed:
        invoke(client, "synthesis")
    else:
        with pytest.raises(ResearchCostUnavailable):
            invoke(client, "synthesis")
    ledger.close(client._operation)
    assert len(transport.requests) == (2 if allowed else 1)
    assert ledger.spent == (840 if allowed else 420) and ledger.held == 0


def test_recreating_adapter_never_renews_original_clock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, transport, ledger, clock = prepare(monkeypatch, (2.0, 2.0))
    clock[0] = 500
    recreated = RootCostClient(transport, ledger, client._operation)
    assert recreated._deadline == client._deadline == 1110
    with pytest.raises(ResearchCostUnavailable):
        invoke(recreated, "extraction")
    recreated.bind_execution(client.window, lambda: None)
    with pytest.raises(ResearchCostUnavailable):
        recreated.bind_execution(client.window, lambda: None)
    clock[0] = 1110
    with pytest.raises(ResearchCostUnavailable):
        RootCostClient(transport, ledger, client._operation)
    assert not transport.requests


def test_stalled_clock_still_has_finite_poll_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, transport, ledger, _ = prepare(monkeypatch, (1000.0, 2.0))
    monkeypatch.setattr(time, "sleep", lambda _: None)
    with pytest.raises(ModelResponseWaitExpired):
        invoke(client, "extraction")
    ledger.close(client._operation)
    assert len(transport.reads) == 315 and len(transport.requests) == 1
    assert ledger.spent == 0 and ledger.held == ledger.policy.reserve("extraction")
