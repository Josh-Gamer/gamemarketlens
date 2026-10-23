"""C clock arithmetic only; native tests separately prove persisted SQL authority."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.research_reports.execution_wait_budget import (
    require_product_execution_budget,
)
from game_market_intel.research_reports.model_execution import ExecutionKind
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable

if TYPE_CHECKING:
    from test_product_job_checkpoint import frozen, receipt
else:
    from tests.unit.test_product_job_checkpoint import frozen, receipt


def authorization(checkpoint: ProductJobCheckpoint) -> BusinessSessionAuthorization:
    assert checkpoint.current is not None
    return BusinessSessionAuthorization(
        checkpoint.owner_user_id,
        UUID(int=99),
        b"s" * 32,
        checkpoint.execution_deadline,
        idle_deadline=checkpoint.current.deadline_at,
    )


@pytest.mark.parametrize(
    "kind,prefix", [("research", 0), ("news", 2), ("strategy", 3), ("translation", 4)]
)
def test_whole_entered_phase_covered_with_original_total_and_protected_future(
    kind: ExecutionKind,
    prefix: int,
) -> None:
    plan, quote, attempt = frozen()
    checkpoint = receipt(plan, quote, prefix=prefix)
    current = checkpoint.current
    assert current is not None and current.phase == kind
    before = (attempt.model_dump_json(), checkpoint.model_dump_json())
    proof = authorization(checkpoint)
    assert proof.admission_deadline < attempt.expires_at
    boundary = current.deadline_at - timedelta(seconds=300)
    for stamp in (current.started_at, boundary):
        require_product_execution_budget(
            attempt, kind, stamp, proof, checkpoint=checkpoint
        )
    with pytest.raises(ModelQueueUnavailable):
        require_product_execution_budget(
            attempt,
            kind,
            boundary + timedelta(microseconds=1),
            proof,
            checkpoint=checkpoint,
        )
    assert (attempt.model_dump_json(), checkpoint.model_dump_json()) == before


@pytest.mark.parametrize("mode", ["missing", "foreign", "short_idle", "short_absolute"])
def test_session_must_cover_fixed_phase_not_only_operation(mode: str) -> None:
    plan, quote, attempt = frozen()
    checkpoint = receipt(plan, quote, prefix=2)
    assert checkpoint.current is not None
    valid = authorization(checkpoint)
    proof: BusinessSessionAuthorization | None
    if mode == "missing":
        proof = None
    elif mode == "foreign":
        proof = replace(valid, owner=UUID(int=71))
    elif mode == "short_idle":
        proof = replace(
            valid, idle_deadline=valid.admission_deadline - timedelta(microseconds=1)
        )
    else:
        proof = replace(
            valid,
            deadline=valid.admission_deadline - timedelta(microseconds=1),
            idle_deadline=valid.admission_deadline - timedelta(microseconds=1),
        )
    with pytest.raises(SessionAuthorizationRequired):
        require_product_execution_budget(
            attempt,
            "news",
            checkpoint.current.started_at,
            proof,
            checkpoint=checkpoint,
        )


@pytest.mark.parametrize(
    "field", ["owner_user_id", "request_id", "request_sha256", "plan_sha256"]
)
def test_foreign_receipt_cannot_substitute_execution_binding(field: str) -> None:
    plan, quote, attempt = frozen()
    checkpoint = receipt(plan, quote)
    data = checkpoint.model_dump()
    data[field] = UUID(int=71) if field.endswith("_id") else "d" * 64
    changed = ProductJobCheckpoint.model_validate(data)
    with pytest.raises(ModelQueueUnavailable):
        require_product_execution_budget(
            attempt,
            "research",
            plan.created_at,
            authorization(checkpoint),
            checkpoint=changed,
        )


@pytest.mark.parametrize(
    "prefix,entered", [(0, False), (1, True), (2, True), (5, False)]
)
def test_missing_paused_wrong_or_finished_phase_cannot_dispatch(
    prefix: int, entered: bool
) -> None:
    plan, quote, attempt = frozen()
    checkpoint = receipt(plan, quote, prefix=prefix, entered=entered)
    with pytest.raises(ModelQueueUnavailable):
        require_product_execution_budget(
            attempt,
            "research",
            plan.created_at,
            None,
            checkpoint=checkpoint,
        )


def test_c_cannot_fall_back_to_legacy_whole_plan_without_receipt() -> None:
    plan, quote, attempt = frozen()
    checkpoint = receipt(plan, quote)
    proof = replace(authorization(checkpoint), idle_deadline=plan.deadline_at)
    with pytest.raises(ModelQueueUnavailable):
        require_product_execution_budget(attempt, "research", plan.created_at, proof)


def test_inventory_cannot_reallocate_future_phase_time_to_current_phase() -> None:
    plan, quote, attempt = frozen()
    checkpoint = receipt(plan, quote)
    data = checkpoint.model_dump()
    data["inventory"]["phases"][0]["seconds"] += 1
    data["inventory"]["protected_headroom_seconds"] -= 1
    data["current"]["deadline_at"] += timedelta(seconds=1)
    changed = ProductJobCheckpoint.model_validate(data)
    with pytest.raises(ModelQueueUnavailable):
        require_product_execution_budget(
            attempt,
            "research",
            plan.created_at,
            authorization(changed),
            checkpoint=changed,
        )


def test_reauthentication_does_not_reset_an_expired_first_entry_clock() -> None:
    plan, quote, attempt = frozen()
    checkpoint = receipt(plan, quote)
    assert checkpoint.current is not None
    proof = replace(authorization(checkpoint), idle_deadline=attempt.expires_at)
    with pytest.raises(ModelQueueUnavailable):
        require_product_execution_budget(
            attempt,
            "research",
            checkpoint.current.deadline_at,
            proof,
            checkpoint=checkpoint,
        )
    with pytest.raises(ModelQueueUnavailable):
        require_product_execution_budget(
            attempt,
            "research",
            plan.created_at - timedelta(microseconds=1),
            proof,
            checkpoint=checkpoint,
        )
