"""The target source cutoff preserves the frozen budget for independent research."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.research_reports.execution_wait_budget import (
    require_product_execution_budget,
)

if TYPE_CHECKING:
    from test_commercial_product_phases import checkpoint
    from test_owned_commercial_phase import CoordinatorProbe
else:
    from tests.unit.test_commercial_product_phases import checkpoint
    from tests.unit.test_owned_commercial_phase import CoordinatorProbe


@pytest.mark.parametrize("completion_seconds", [0, 10, 29])
def test_source_cutoff_seals_gap_before_root_without_spending_headroom(
    completion_seconds: int,
) -> None:
    probe = CoordinatorProbe("target")
    plan = probe.progress.execution
    probe.proof = replace(probe.proof, deadline=plan.deadline_at)
    probe.claim = replace(probe.claim, authorization=probe.proof)
    source = probe.phase.calls[0]
    phase = probe.phase.preview.phase
    assert phase.deadline_at - source.deadline_at == timedelta(seconds=30)

    def late_response() -> None:
        probe.now = source.deadline_at + timedelta(seconds=completion_seconds)

    probe.during_http = late_response

    async def run() -> None:
        with probe.scope():
            result = await probe.run_owned()
            requests = probe.requests
            assert await probe.run_owned() == result
        assert requests == probe.requests == 1
        assert result == probe.persisted
        assert result.version == "gamalytic-phase-result-v1"
        assert not result.snapshots
        (record,) = result.records
        assert record.receipt.state == "settled"
        assert record.receipt.dispatched_request_units == 1
        assert record.receipt.spent_usd_nano == 0
        assert record.receipt.observation is not None
        assert record.receipt.observation.status_code == 200
        assert source.deadline_at <= result.completed_at < phase.deadline_at
        probe.unit.gamalytic_collection.expire_phase.assert_not_called()
        assert not probe.progress.attempt.successful_report
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0

        # Synthetic checkpoint is only input to the independent timing guard;
        # it is not SQL handoff, execution authority or evidence of a model call.
        original = checkpoint(plan, prefix=1)
        following = original.current
        assert following is not None and following.phase == "research"
        finished = original.completed[0].model_copy(
            update=dict(completed_at=result.completed_at)
        )
        current = following.model_copy(
            update=dict(
                started_at=result.completed_at,
                deadline_at=result.completed_at
                + (following.deadline_at - following.started_at),
            )
        )
        advanced = ProductJobCheckpoint.model_validate(
            {
                **original.model_dump(),
                "completed": (finished,),
                "current": current,
            }
        )
        require_product_execution_budget(
            probe.progress.attempt,
            "research",
            result.completed_at,
            probe.proof,
            checkpoint=advanced,
        )
        assert advanced.inventory == original.inventory
        assert advanced.execution_deadline == plan.deadline_at

    asyncio.run(run())
