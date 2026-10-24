"""Worker receipt routing; native handoff/fence custody has separate SQL evidence."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import replace
from threading import Event
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_product_phase import ProductPhaseProgress
from game_market_intel.services.owned_product_request import ProductStart

if TYPE_CHECKING:
    from test_bff_product_job_worker import setup
    from test_owned_product_phase import case
else:
    from tests.unit.test_bff_product_job_worker import setup
    from tests.unit.test_owned_product_phase import case


@pytest.mark.parametrize(
    ("prefix", "absence"), [(0, False), (1, False), (2, False), (2, True)]
)
def test_committed_phase_pause_preserves_task_and_saved_source_gap(
    prefix: int, absence: bool
) -> None:
    async def run() -> None:
        service, claim, work, state, commands, after = case(prefix, absence=absence)
        worker, store, jobs, requests, operation, _, _ = setup()

        execution = AutomaticResearchPlan.model_validate_json(
            work.strategy.read_automatic_plan_bytes.return_value
        )
        product = ProductStart(
            work.daily_products.read.return_value,
            False,
            execution.model_plan,
            automatic_plan=execution,
        )
        jobs.start_report.return_value = product
        paused = after.model_copy(update=dict(current=None))
        read: Callable[[ProductExecutionContext, str], bytes] = (
            work.product_jobs.execution_phase.side_effect
        )
        committed: list[ProductPhaseProgress] = []
        sequence: list[str] = []

        def command(context: ProductExecutionContext, action: str) -> bytes:
            if action == "read":
                return read(context, action)
            assert context == claim.context
            commands.append(action)
            state[0] = paused
            return paused.model_dump_json().encode()

        def commit() -> None:
            sequence.append("committed pause")
            # The former worker has no right to reread or close after this point.
            work.daily_products.read.side_effect = AssertionError("Old fee read")
            work.product_jobs.execution_phase.side_effect = AssertionError("Old fence")

        work.product_jobs.execution_phase.side_effect = command
        work.commit.side_effect = commit

        async def execute(
            value: ProductJobClaim, start: ProductStart, cancelled: Event
        ) -> ProductPhaseProgress:
            assert value == claim and start == product and not cancelled.is_set()
            before = service.read(claim)
            assert before.checkpoint.current is not None
            action = before.checkpoint.current.phase
            assert action in ("research", "competition_collection", "news")
            result = service.advance(claim, before, action)
            committed.append(result)
            sequence.append("worker receipt")
            return result

        operation.side_effect = execute
        await worker._execute(claim, Event())
        assert sequence == ["committed pause", "worker receipt"]
        assert len(committed) == 1 and committed[0].awaiting_authentication
        result = committed[0]
        result.require_authentication_pause(claim, execution)
        assert result.released_worker == (claim.lease.worker_id, claim.lease.fence)
        assert result.checkpoint == paused
        assert result.execution == product.automatic_plan
        assert result.attempt == product.attempt
        assert not result.attempt.successful_report
        if absence:
            assert result.checkpoint.completed[-1].reference.kind == "news_absence"
            assert result.attempt.news_absence is not None
        assert commands.count("read") == 2
        work.commit.assert_called_once()
        requests.close_unfinished.assert_not_called()
        store.reject_unstarted.assert_not_called()
        operation.assert_awaited_once()
        await worker.aclose()

    asyncio.run(run())


@pytest.mark.parametrize(
    "fault",
    ["unacknowledged", "worker", "fence", "active", "quote", "request", "plan", "type"],
)
def test_unconfirmed_or_mismatched_outcome_keeps_original_closure(
    fault: str,
) -> None:
    async def run() -> None:
        _service, claim, work, _state, _commands, after = case(1)

        execution = AutomaticResearchPlan.model_validate_json(
            work.strategy.read_automatic_plan_bytes.return_value
        )
        product = ProductStart(
            work.daily_products.read.return_value,
            False,
            execution.model_plan,
            automatic_plan=execution,
        )
        outcome = ProductPhaseProgress(
            execution,
            product.attempt,
            after.model_copy(update=dict(current=None)),
            (claim.lease.worker_id, claim.lease.fence),
        )
        if fault == "unacknowledged":
            outcome = replace(outcome, released_worker=None)
        elif fault == "worker":
            outcome = replace(
                outcome,
                released_worker=(
                    UUID(int=claim.lease.worker_id.int + 1),
                    claim.lease.fence,
                ),
            )
        elif fault == "fence":
            outcome = replace(
                outcome, released_worker=(claim.lease.worker_id, claim.lease.fence + 1)
            )
        elif fault == "active":
            outcome = replace(outcome, checkpoint=after)
        elif fault in {"quote", "request"}:
            field = "quote_sha256" if fault == "quote" else "request_sha256"
            outcome = replace(
                outcome,
                checkpoint=outcome.checkpoint.model_copy(update={field: "e" * 64}),
            )
        elif fault == "plan":
            product = replace(product, automatic_plan=None)
        worker, store, jobs, requests, operation, _, _ = setup()
        jobs.start_report.return_value = product
        operation.return_value = Mock() if fault == "type" else outcome
        await worker._execute(claim, Event())
        operation.assert_awaited_once()
        requests.close_unfinished.assert_called_once_with(claim.context)
        store.reject_unstarted.assert_not_called()
        await worker.aclose()

    asyncio.run(run())


@pytest.mark.parametrize("fault", ["commit_unknown", "session", "cancel"])
def test_exception_is_never_mistaken_for_committed_authentication_pause(
    fault: str,
) -> None:
    async def run() -> None:
        worker, store, _jobs, requests, operation, claim, _product = setup()
        operation.side_effect = {
            "commit_unknown": ResearchCostUncertain,
            "session": SessionAuthorizationRequired,
            "cancel": asyncio.CancelledError,
        }[fault]()
        await worker._execute(claim, Event())
        operation.assert_awaited_once()
        requests.close_unfinished.assert_called_once_with(claim.context)
        store.reject_unstarted.assert_not_called()
        await worker.aclose()

    asyncio.run(run())
