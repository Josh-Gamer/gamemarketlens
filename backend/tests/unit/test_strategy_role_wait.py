"""Opt-in strategic waits preserve role headroom and one-response accounting."""

from __future__ import annotations

import time
from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import ModelResponseWaitExpired
from game_market_intel.research_reports.model_execution import ModelExecutionRecorder
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_plan import StrategyPlan
from game_market_intel.research_reports.strategy_provider import StrategyCostClient
from game_market_intel.research_reports.strategy_versions import parse_saved
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation

if TYPE_CHECKING:
    from test_strategy_capacity_runtime import expanded_plan
    from test_strategy_commercial_bundle import CommercialResponses, commercial_bundle
    from test_strategy_core import NOW
    from test_strategy_provider import OWNER, Ledger, Transport
else:
    from tests.unit.test_strategy_capacity_runtime import expanded_plan
    from tests.unit.test_strategy_commercial_bundle import (
        CommercialResponses,
        commercial_bundle,
    )
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_provider import OWNER, Ledger, Transport


def role_plan(*, selected: bool = True) -> StrategyPlan:
    values = expanded_plan().model_dump()
    if selected:
        values.update(strategic_wait="strategic-role-wait-v1", deadline_seconds=960)
    return StrategyPlan.model_validate(values)


class DelayedTransport(Transport):
    def __init__(self, ledger: Ledger, clock: list[float], delays: tuple[float, float]):
        super().__init__(ledger)
        self.fake = CommercialResponses()
        self.clock = clock
        self.delays = delays
        self.due = 0.0
        self.completed: dict[str, Any] = {}
        self.reads: list[tuple[str, float]] = []

    def create(self, **request: Any) -> dict[str, Any]:
        self.completed = super().create(**request)
        self.completed["id"] = f"resp_role_{len(self.requests)}"
        self.due = self.clock[0] + self.delays[len(self.requests) - 1]
        return dict(self.completed, status="in_progress", usage=None, output=[])

    def retrieve(self, response_id: str) -> dict[str, Any]:
        assert response_id == self.completed["id"]
        self.reads.append((response_id, self.clock[0]))
        if self.clock[0] >= self.due:
            return self.completed
        return dict(self.completed, status="in_progress", usage=None, output=[])


def run(client: StrategyCostClient, plan: StrategyPlan) -> Any:
    with pytest.MonkeyPatch.context() as patches:
        source = commercial_bundle(patches, competition=True)
    return generate_strategy(
        source,
        client=client,
        model=plan.cost.model,
        run_id=UUID(int=552),
        clock=lambda: source.scope.as_of,
        check=lambda: None,
        semantic=True,
        plan=plan,
    )


def prepare(
    monkeypatch: pytest.MonkeyPatch,
    delays: tuple[float, float],
    *,
    selected: bool = True,
) -> tuple[StrategyCostClient, DelayedTransport, Ledger, list[float], StrategyPlan]:
    clock = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(
        time, "sleep", lambda value: clock.__setitem__(0, clock[0] + value)
    )
    plan, ledger = role_plan(selected=selected), Ledger()
    transport = DelayedTransport(ledger, clock, delays)
    client = StrategyCostClient(
        cast(OpenAIClient, transport),
        ledger,
        ResearchCostOperation(UUID(int=552), OWNER, plan.cost),
        plan,
        check=lambda: plan.require_current(OWNER, NOW),
    )
    return client, transport, ledger, clock, plan


@pytest.mark.parametrize("delays", [(260.0, 250.0), (590.0, 290.0)])
def test_late_same_response_completes_both_roles_and_reopens(
    monkeypatch: pytest.MonkeyPatch, delays: tuple[float, float]
) -> None:
    client, transport, ledger, clock, plan = prepare(monkeypatch, delays)
    saved = run(client, plan)
    assert parse_saved(saved.model_dump_json().encode()) == saved
    assert clock[0] == sum(delays) > 240
    assert clock[0] < plan.deadline_seconds - 30
    assert len(transport.requests) == 2
    assert {ref for ref, _ in transport.reads} == {"resp_role_1", "resp_role_2"}
    assert ledger.spent == 880
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert client.failure is None


def test_old_plan_still_stops_at_original_observation_bound(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, transport, ledger, clock, plan = prepare(
        monkeypatch, (260.0, 2.0), selected=False
    )
    assert "strategic_wait" not in plan.model_dump(mode="json")
    with pytest.raises(ProviderExecutionError):
        run(client, plan)
    assert isinstance(client.failure, ModelResponseWaitExpired)
    assert 238 <= clock[0] <= 240
    assert len(transport.requests) == 1
    assert ledger.spent == 0
    assert ledger.states == {"extraction": "dispatched", "synthesis": "reserved"}


@pytest.mark.parametrize("role", [0, 1])
def test_unfinished_response_keeps_dispatched_risk_and_never_reposts(
    monkeypatch: pytest.MonkeyPatch, role: int
) -> None:
    delays = (1000.0, 2.0) if role == 0 else (260.0, 1000.0)
    client, transport, ledger, clock, plan = prepare(monkeypatch, delays)
    with pytest.raises(ProviderExecutionError):
        run(client, plan)
    assert isinstance(client.failure, ModelResponseWaitExpired)
    assert clock[0] == (598 if role == 0 else 558)
    assert len(transport.requests) == role + 1
    assert ledger.spent == (0 if role == 0 else 440)
    assert ledger.states == {
        "extraction": "dispatched" if role == 0 else "settled",
        "synthesis": "reserved" if role == 0 else "dispatched",
    }


@pytest.mark.parametrize("settled_at,review", [(630.0, True), (630.001, False)])
def test_review_needs_its_full_observation_and_save_allowance(
    monkeypatch: pytest.MonkeyPatch, settled_at: float, review: bool
) -> None:
    client, transport, ledger, clock, plan = prepare(monkeypatch, (590.0, 2.0))
    settle = ledger.settle

    def slow_settle(operation: ResearchCostOperation, stage: Any, amount: int) -> None:
        settle(operation, stage, amount)
        if stage == "extraction":
            clock[0] = settled_at

    monkeypatch.setattr(ledger, "settle", slow_settle)
    if review:
        assert run(client, plan) is not None
    else:
        with pytest.raises(ProviderExecutionError):
            run(client, plan)
        assert isinstance(client.failure, ResearchCostUnavailable)
        assert not isinstance(client.failure, ResearchCostUncertain)
    assert len(transport.requests) == (2 if review else 1)
    assert ledger.spent == (880 if review else 440)
    assert ledger.states["synthesis"] == ("settled" if review else "reserved")


@pytest.mark.parametrize("reason", ["cancelled", "lease_lost", "revoked"])
def test_existing_execution_guard_stops_observation_without_cost_erasure(
    monkeypatch: pytest.MonkeyPatch, reason: str
) -> None:
    client, transport, ledger, clock, plan = prepare(monkeypatch, (590.0, 2.0))
    guards: list[str] = []

    def check() -> None:
        if clock[0] >= 250:
            guards.append(reason)
            raise ResearchCostUnavailable()

    monkeypatch.setattr(client, "_check", check)
    with pytest.raises(ProviderExecutionError):
        run(client, plan)
    assert guards == [reason]
    assert clock[0] == 250
    assert max(moment for _, moment in transport.reads) == 248
    assert len(transport.requests) == 1
    assert isinstance(client.failure, ResearchCostUncertain)
    assert ledger.spent == 0 and ledger.states["extraction"] == "dispatched"


@pytest.mark.parametrize("role,late", [("extraction", 570.001), ("synthesis", 630.001)])
def test_slow_registration_keeps_role_headroom_without_a_new_post(
    monkeypatch: pytest.MonkeyPatch, role: str, late: float
) -> None:
    client, transport, ledger, clock, plan = prepare(monkeypatch, (260.0, 2.0))
    abandoned: list[str] = []

    def register(binding: Any, policy: Any) -> None:
        if binding.stage == role:
            clock[0] = late

    recorder = SimpleNamespace(
        register=register,
        invoked=lambda _: None,
        observe=lambda _: None,
        abandon_before_invocation=lambda binding: abandoned.append(binding.stage),
        finish=lambda: None,
    )
    client._operation = replace(
        client._operation, execution=cast(ModelExecutionRecorder, recorder)
    )
    with pytest.raises(ProviderExecutionError):
        run(client, plan)
    assert abandoned == [role]
    assert len(transport.requests) == (0 if role == "extraction" else 1)
    assert ledger.spent == (0 if role == "extraction" else 440)
    assert isinstance(client.failure, ResearchCostUnavailable)
    assert not isinstance(client.failure, ResearchCostUncertain)
    # This recorder proves abandonment, not a database settlement or risk release.
    assert ledger.states[role] == "dispatched"


def test_stopped_execution_still_settles_received_usage_before_refusing_result(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, transport, ledger, _, plan = prepare(monkeypatch, (260.0, 2.0))

    def stopped_after_settlement() -> None:
        if ledger.states["extraction"] == "settled":
            raise ResearchCostUnavailable()

    monkeypatch.setattr(client, "_check", stopped_after_settlement)
    with pytest.raises(ProviderExecutionError):
        run(client, plan)
    assert len(transport.requests) == 1
    assert ledger.spent == 440
    assert ledger.states == {"extraction": "settled", "synthesis": "reserved"}
    assert isinstance(client.failure, ResearchCostUnavailable)
    assert not isinstance(client.failure, ResearchCostUncertain)


def test_stalled_clock_has_finite_get_bound(monkeypatch: pytest.MonkeyPatch) -> None:
    client, transport, ledger, _, plan = prepare(monkeypatch, (1000.0, 2.0))
    monkeypatch.setattr(time, "sleep", lambda _: None)
    with pytest.raises(ProviderExecutionError):
        run(client, plan)
    assert len(transport.reads) == 315
    assert len(transport.requests) == 1
    assert isinstance(client.failure, ModelResponseWaitExpired)
    assert ledger.spent == 0 and ledger.states["extraction"] == "dispatched"
