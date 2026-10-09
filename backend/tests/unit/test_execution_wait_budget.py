"""Boundary simulation, not a measured production latency distribution."""

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.research_reports.execution_wait_budget import (
    remaining_execution_seconds,
    require_product_execution_budget,
)
from game_market_intel.research_reports.model_execution import ExecutionKind
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable

if TYPE_CHECKING:
    from test_daily_product_usage import NOW, OWNER, attempt
    from test_model_queue import Harness
else:
    from tests.unit.test_daily_product_usage import NOW, OWNER, attempt
    from tests.unit.test_model_queue import Harness


def proof() -> BusinessSessionAuthorization:
    return BusinessSessionAuthorization(
        OWNER,
        UUID(int=7),
        b"x" * 32,
        NOW + timedelta(hours=4),
        V2,
        NOW + timedelta(minutes=30),
    )


def test_three_full_queue_waits_and_all_operations_fit_finite_product() -> None:
    value = attempt(expanded=True)
    stages: tuple[tuple[ExecutionKind, int, int], ...] = (
        ("research", 330, 1410),
        ("strategy", 960, 780),
        ("translation", 1440, 300),
    )
    for kind, start, required in stages:
        assert remaining_execution_seconds(value, kind) == required
        require_product_execution_budget(
            value, kind, NOW + timedelta(seconds=start), proof()
        )
        assert start + required == 1740
    assert value.expires_at == NOW + timedelta(minutes=30)


@pytest.mark.parametrize("kind", ["research", "strategy", "translation"])
def test_stage_cannot_start_without_its_remaining_plan(kind: ExecutionKind) -> None:
    value = attempt(expanded=True)
    seconds = remaining_execution_seconds(value, kind)
    boundary = value.expires_at - timedelta(seconds=seconds)
    require_product_execution_budget(value, kind, boundary, proof())
    with pytest.raises(ModelQueueUnavailable, match="admission unavailable"):
        require_product_execution_budget(
            value, kind, boundary + timedelta(microseconds=1), proof()
        )


def test_idle_or_absolute_boundary_cannot_be_extended_by_queue() -> None:
    value = attempt(expanded=True)
    for authorization in (
        replace(proof(), idle_deadline=NOW + timedelta(seconds=1409)),
        replace(
            proof(),
            deadline=NOW + timedelta(seconds=1409),
            idle_deadline=NOW + timedelta(seconds=1409),
        ),
        replace(proof(), owner=UUID(int=72)),
        None,
    ):
        with pytest.raises(SessionAuthorizationRequired):
            require_product_execution_budget(value, "research", NOW, authorization)


@pytest.mark.parametrize("kind", ["strategy", "translation"])
def test_independent_child_only_reserves_its_own_plan(kind: ExecutionKind) -> None:
    assert kind == "strategy" or kind == "translation"
    value = attempt(kind=kind)
    expected = 150 if kind == "strategy" else 300
    assert remaining_execution_seconds(value, kind) == expected


def test_queue_survives_normal_eighty_second_predecessor() -> None:
    fixture = Harness(["waiting"] * 40 + ["ready"])
    fixture.queue().acquire(OWNER, "research", UUID(int=51))
    assert fixture.now == 80
    assert fixture.actions.count("enter") == 1
    assert fixture.actions.count("claim") == 40
    assert "cancel" not in fixture.actions
    assert not fixture.open


def test_cancel_after_eighty_seconds_never_returns_execution_permit() -> None:
    fixture = Harness(["waiting"] * 50)
    with pytest.raises(ModelQueueUnavailable):
        fixture.queue().acquire(
            OWNER,
            "translation",
            UUID(int=52),
            cancelled=lambda: fixture.now >= 80,
        )
    assert fixture.now == 80
    assert fixture.actions[-1] == "cancel"
    assert not fixture.open


@pytest.mark.parametrize("result", ["ready", "waiting"])
def test_slow_claim_past_deadline_never_sleeps_or_returns_permit(result: str) -> None:
    fixture = Harness([result])
    command = fixture.command

    def delayed(kind: str, operation: UUID, action: str) -> str:
        value = command(kind, operation, action)
        if action != "cancel":
            fixture.now = 331
        return value

    fixture.command = delayed  # type: ignore[method-assign]
    with pytest.raises(ModelQueueUnavailable):
        fixture.queue().acquire(OWNER, "strategy", UUID(int=53))
    assert fixture.now == 331
    assert fixture.actions == ["enter", "cancel"]
    assert not fixture.open
