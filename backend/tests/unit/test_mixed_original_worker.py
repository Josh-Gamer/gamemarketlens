"""Original-only v7 model routing; custody/admission are injected, never live."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, cast
from unittest.mock import Mock

import pytest

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.automatic_strategy_inputs import (
    prepare_original,
)
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_execution import (
    ProductModelExecutionRecorder,
)
from game_market_intel.research_reports.product_execution import product_execution_scope
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.services import owned_automatic_original as models
from game_market_intel.services.automatic_strategy_phase import strategy_phase_deadline
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from tools.verification.strategy_fixtures import request_for

if TYPE_CHECKING:
    import test_automatic_strategy_phase as phases
    from test_automatic_official_web_search import case
else:
    from tests.unit import test_automatic_strategy_phase as phases
    from tests.unit.test_automatic_official_web_search import case


@pytest.mark.parametrize(
    "fault", ["none", "quote", "expired", "shifted", "source_changed"]
)
def test_original_mixed_model_path_rechecks_clock_before_read_and_reservation(
    fault: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured, quote, checkpoint, worker = case(urls=None)
    with monkeypatch.context() as local:
        local.setattr(phases, "prepared", lambda **_: (captured, quote, checkpoint))
        captured, attempt, checkpoint, quote = phases.strategy_ready(original_only=True)
    phase, execution = checkpoint.current, captured.execution
    assert phase is not None and execution.version == "automatic-research-plan-v7"
    assert captured.target.plan is None, "This is the no-comparator route."
    recorder = Mock(spec=ProductModelExecutionRecorder)
    operation = ResearchCostOperation(
        captured.run_id,
        execution.owner_user_id,
        execution.model_plan.cost,
        authorization=worker.authorization,
        execution=recorder,
        product=worker.product,
    )
    base = request_for((captured.original_bytes,), execution.created_at)
    request = CompetitionRequest.model_validate(
        {
            **base.model_dump(),
            "maximum_comparisons": 0,
            "history_days": execution.policy.history_days,
        }
    )
    prepared = prepare_original(
        execution, captured.target, base, captured.original_bytes, now=phase.started_at
    )
    queue, factory, client = Mock(), Mock(), Mock(spec=OpenAIClient)
    service = models.OwnedAutomaticOriginal(
        factory, InlineResearchReportExecutor(), queue, clock=lambda: phase.started_at
    )
    reads: list[datetime] = []

    def deadline(*_args: object, **_kwargs: object) -> datetime:
        reads.append(phase.started_at)
        if fault == "quote":
            raise ResearchCostUnavailable()
        value = strategy_phase_deadline(
            execution,
            worker.product,
            attempt,
            checkpoint,
            quote,
            now=phase.deadline_at if fault == "expired" else phase.started_at,
        )
        return (
            value + timedelta(seconds=1)
            if fault == "shifted" and len(reads) == 2
            else value
        )

    reopened = (
        replace(
            prepared,
            original=prepared.original.model_copy(
                update={"markdown": "Changed synthetic source; never used."}
            ),
        )
        if fault == "source_changed"
        else prepared
    )
    source = Mock(side_effect=[prepared, reopened])
    bind = Mock()
    evidence = Mock(side_effect=LookupError("Reached mixed evidence validation."))
    dispatch = Mock(
        side_effect=AssertionError("No model before mixed evidence validation.")
    )
    monkeypatch.setattr(models, "read_strategy_phase_deadline", deadline)
    monkeypatch.setattr(models, "read_news_strategy", evidence)
    monkeypatch.setattr(models, "execute_roles", dispatch)
    monkeypatch.setattr(service, "_read", source)
    monkeypatch.setattr(service, "_bind", bind)
    with (
        authorization_scope(worker.authorization),
        product_execution_scope(worker.product),
    ):
        with pytest.raises(LookupError if fault == "none" else ResearchCostUnavailable):
            service._execute(
                operation,
                execution,
                captured.target,
                request,
                cast(OpenAIClient, client),
                lambda: False,
                None,
                None,
                quote,
            )
    reached_queue = fault in {"none", "shifted", "source_changed"}
    assert len(reads) == (2 if reached_queue else 1)
    assert queue.acquire.call_count == queue.cancel.call_count == int(reached_queue)
    assert source.call_count == (
        2 if fault in {"none", "source_changed"} else 1 if fault == "shifted" else 0
    )
    assert bind.call_count == int(reached_queue)
    if reached_queue:
        assert bind.call_args.kwargs["reserve"] is False
    assert evidence.call_count == int(fault == "none")
    dispatch.assert_not_called()
    assert operation.execution is recorder and not recorder.mock_calls
    assert not client.mock_calls
    factory.assert_not_called()
