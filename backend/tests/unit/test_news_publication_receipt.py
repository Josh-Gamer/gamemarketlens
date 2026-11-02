"""C handoff acknowledgement routing; native verifier owns SQL/custody proof."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest

from game_market_intel.product_job_checkpoint import ProductPhaseReference
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.services.news_publication import DurableNewsPublication
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)

if TYPE_CHECKING:
    from test_owned_product_phase import case
else:
    from tests.unit.test_owned_product_phase import case


@pytest.mark.parametrize("absence", [False, True])
@pytest.mark.parametrize("paused", [False, True])
@pytest.mark.parametrize("fault", ["none", "commit", "exit", "request", "digest"])
def test_publication_receipt_requires_exact_history_and_acknowledgement(
    absence: bool, paused: bool, fault: str
) -> None:
    _service, claim, work, state, _commands, after = case(2, absence=absence)
    execution = AutomaticResearchPlan.model_validate_json(
        work.strategy.read_automatic_plan_bytes.return_value
    )
    if paused:
        after = after.model_copy(update=dict(current=None))
    saved = MagicMock()
    saved.outcome.kind = "no_evidence" if absence else "reviewed"
    reference = after.completed[-1].reference
    assert isinstance(reference, ProductPhaseReference)
    saved.original.report_id = reference.report_id
    saved.sha256 = reference.content_sha256
    before = MagicMock()
    before.execution = execution
    actual = MagicMock()
    actual.payload = b"bounded synthetic saved outcome"
    actual.attempt = work.daily_products.read.return_value
    actual.model_completion = None if absence else MagicMock()
    actual.seal = MagicMock()
    evidence = MagicMock()
    evidence.after = actual.attempt
    evidence.model_completion = actual.model_completion
    work.news_outcomes.read.return_value = actual
    if fault == "request":
        after = after.model_copy(update=dict(request_sha256="0" * 64))
    if fault == "digest":
        data = after.model_dump()
        data["completed"][-1]["reference"]["content_sha256"] = "0" * 64
        after = type(after).model_validate(data)
    work.news_outcomes.publish.return_value = after
    if fault == "commit":
        work.commit.side_effect = RuntimeError("Injected lost acknowledgement")
    if fault == "exit":
        work.__exit__.side_effect = RuntimeError("Injected transaction exit failure")
    check = MagicMock()

    with product_job_execution_scope(
        claim.lease, claim.authorization, now=claim.lease.claimed_at
    ):
        publication = DurableNewsPublication(
            lambda _owner: work,
            InlineResearchReportExecutor(),
            claim.context,
            check=check,
        )

        def publish() -> object:
            return publication._publish(
                MagicMock(),
                saved,
                evidence,
                actual.payload,
                actual.seal,
                before,
                claim.quote,
                state[0],
            )

        if fault in {"commit", "exit"}:
            with pytest.raises(ResearchCostUncertain):
                publish()
            work.commit.assert_called_once()
            with pytest.raises(ResearchCostUncertain):
                publish()
        elif fault in {"request", "digest"}:
            with pytest.raises((ValueError, ResearchCostUnavailable)):
                publish()
            work.commit.assert_not_called()
            assert not publication._uncertain
        else:
            result = publication._publish(
                MagicMock(),
                saved,
                evidence,
                actual.payload,
                actual.seal,
                before,
                claim.quote,
                state[0],
            )
            work.commit.assert_called_once()
            assert result.snapshot is actual
            assert result.progress.checkpoint == after
            assert result.progress.execution == execution
            assert result.progress.attempt == actual.attempt
            assert not result.progress.attempt.successful_report
            if paused:
                result.progress.require_authentication_pause(claim, execution)
                assert result.progress.released_worker == (
                    claim.lease.worker_id,
                    claim.lease.fence,
                )
            else:
                assert result.progress.released_worker is None
            with pytest.raises(ResearchCostUnavailable):
                publish()
    # A pause is conveyed by the committed result, never by another old-lease read.
    work.news_outcomes.publish.assert_called_once()
    work.news_outcomes.read.assert_called_once()
    work.product_jobs.execution_phase.assert_not_called()
