"""Commercial plans keep the phased entry, immutable cutoffs and model guards."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import datetime, timedelta
from threading import Event
from typing import TYPE_CHECKING, cast
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_initial_strategy import _initial_request
from game_market_intel.api.bff_product_job_operation import BffProductJobOperation
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_execution import (
    ProductModelExecutionRecorder,
)
from game_market_intel.research_reports.product_execution import product_execution_scope
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.services import owned_competition_models as models
from game_market_intel.services.automatic_strategy_phase import strategy_phase_deadline
from game_market_intel.services.owned_competition_collection import CollectedCompetition
from game_market_intel.services.owned_product_report_phases import (
    OwnedProductReportPhases,
)
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.storage.postgresql import strategy as repository
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from tools.verification.strategy_fixtures import request_for

if TYPE_CHECKING:
    from test_automatic_research_planning import context
    from test_automatic_strategy_phase import strategy_ready
    from test_commercial_report_coordinator import Harness
    from test_product_job_start import prepared
else:
    from tests.unit.test_automatic_research_planning import context
    from tests.unit.test_automatic_strategy_phase import strategy_ready
    from tests.unit.test_commercial_report_coordinator import Harness
    from tests.unit.test_product_job_start import prepared


@pytest.mark.parametrize("original_only", [False, True])
@pytest.mark.parametrize("delay", [-1, 0, 330, 331, 630])
def test_commercial_strategy_uses_entered_clock_without_renewal(
    original_only: bool,
    delay: int,
) -> None:
    captured, attempt, checkpoint, quote = strategy_ready(
        original_only, commercial=True
    )
    phase = checkpoint.current
    assert phase is not None
    before = checkpoint.model_dump_json(), attempt.model_dump_json()
    now = phase.started_at + timedelta(seconds=delay)
    if delay in {0, 330}:
        assert (
            strategy_phase_deadline(
                captured.execution, context(), attempt, checkpoint, quote, now=now
            )
            == phase.deadline_at
        )
    else:
        with pytest.raises(ResearchCostUnavailable):
            strategy_phase_deadline(
                captured.execution, context(), attempt, checkpoint, quote, now=now
            )
    assert (checkpoint.model_dump_json(), attempt.model_dump_json()) == before


@pytest.mark.parametrize("missing_coordinator", [False, True])
def test_bff_never_falls_back_to_the_old_sequence(
    missing_coordinator: bool,
) -> None:
    h = Harness()
    runtime = Mock(spec=BffDirectResearchRuntime)
    runtime.history = Mock()
    runtime.history.strategy = Mock()
    phases = Mock(spec=OwnedProductReportPhases)
    phases.execute = AsyncMock(return_value=None)
    operation = BffProductJobOperation(
        runtime, report_phases=None if missing_coordinator else phases
    )

    async def run() -> None:
        with product_job_execution_scope(
            h.claim.lease, h.claim.authorization, now=h.claim.lease.claimed_at
        ):
            assert await operation(h.claim, h.product, Event()) is None

    if missing_coordinator:
        with pytest.raises(ResearchCostUnavailable):
            asyncio.run(run())
        phases.execute.assert_not_called()
    else:
        asyncio.run(run())
        assert phases.execute.await_count == 1
        assert phases.execute.call_args.args == (h.claim, h.product)
    runtime.history.products.jobs.checkpoint.assert_not_called()
    runtime.history.reports.read.assert_not_called()


@pytest.mark.parametrize("delay", [0, 200])
def test_initial_request_keeps_the_original_cutoff(delay: int) -> None:
    captured, attempt, checkpoint, _ = strategy_ready(commercial=True)
    assert checkpoint.current is not None and attempt.original is not None
    plan = captured.execution
    runtime = Mock(spec=BffReportHistoryRuntime)
    runtime.strategy = Mock()
    runtime.reports = Mock()
    runtime.reports.read.return_value.report_json_bytes = captured.original_bytes
    runtime.reports.read.return_value.json_sha256 = attempt.original.content_sha256
    runtime.pdf_clock = lambda: checkpoint.current.started_at + timedelta(seconds=delay)
    start = ProductStart(
        attempt, False, plan.model_plan, automatic_plan=plan, resumed=True
    )
    request = _initial_request(runtime, start, attempt.original.report_id)
    assert request.as_of == plan.created_at
    assert request.selections[0].original_sha256 == attempt.original.content_sha256
    runtime.reports.read.assert_called_once_with(
        plan.owner_user_id, attempt.original.report_id
    )


@pytest.mark.parametrize("fault", ["none", "foreign", "authority", "missing"])
def test_repository_capture_retains_current_authority(
    fault: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured, _, checkpoint, _ = strategy_ready(commercial=True)
    plan = captured.execution
    assert checkpoint.current is not None
    raw = checkpoint.model_dump_json().encode()
    session = Mock(spec=Session)
    session.scalar.return_value = checkpoint.current.started_at
    authorization = Mock(
        side_effect=ResearchCostUnavailable() if fault == "authority" else None
    )
    read = Mock(return_value=None if fault == "missing" else raw)
    monkeypatch.setattr(repository, "require_transaction_authorization", authorization)
    monkeypatch.setattr(repository, "risk_command", read)
    active = Mock()
    service = repository.PostgresqlStrategyRepository(
        session, UUID(int=99) if fault == "foreign" else plan.owner_user_id, active
    )
    if fault == "none":
        assert service.capture_strategy_phase_clock(plan) == (
            raw,
            checkpoint.current.started_at,
        )
        authorization.assert_called_once_with(session, plan.owner_user_id)
    else:
        with pytest.raises(ResearchCostUnavailable):
            service.capture_strategy_phase_clock(plan)
    if fault in {"foreign", "authority"}:
        read.assert_not_called()
    session.commit.assert_not_called()


@pytest.mark.parametrize("fault", ["none", "quote", "expired", "shifted"])
def test_comparison_model_owner_checks_phase_before_queue_and_after_wait(
    fault: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured, attempt, checkpoint, quote = strategy_ready(commercial=True)
    phase, execution = checkpoint.current, captured.execution
    assert phase is not None and captured.collection is not None
    assert captured.bundle is not None
    claim, _ = prepared()
    proof = replace(claim.authorization, owner=execution.owner_user_id)
    recorder = Mock(spec=ProductModelExecutionRecorder)
    operation = ResearchCostOperation(
        captured.run_id,
        execution.owner_user_id,
        execution.model_plan.cost,
        authorization=proof,
        execution=recorder,
        product=context(),
    )
    request = CompetitionRequest.model_validate(
        {
            **request_for(
                (captured.original_bytes,), execution.created_at
            ).model_dump(),
            "maximum_comparisons": execution.policy.maximum_comparisons,
            "history_days": execution.policy.history_days,
        }
    )
    queue, factory, client = Mock(), Mock(), Mock(spec=OpenAIClient)
    service = models.OwnedCompetitionModels(
        factory,
        InlineResearchReportExecutor(),
        queue,
        clock=lambda: phase.started_at,
    )
    reads = []

    def deadline(*_args: object, **_kwargs: object) -> datetime:
        reads.append(1)
        if fault == "quote":
            raise ResearchCostUnavailable()
        value = strategy_phase_deadline(
            execution,
            context(),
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

    boundary = Mock(
        side_effect=LookupError("Reached the existing saved-evidence owner.")
    )
    monkeypatch.setattr(models, "read_strategy_phase_deadline", deadline)
    monkeypatch.setattr(service, "_read", boundary)
    with authorization_scope(proof), product_execution_scope(context()):
        with pytest.raises(LookupError if fault == "none" else ResearchCostUnavailable):
            service._execute(
                captured.target.original_report_id,
                operation,
                request,
                CollectedCompetition(captured.bundle, captured.collection),
                cast(OpenAIClient, client),
                lambda: False,
                None,
                None,
                execution,
                captured.target,
                quote,
            )
    assert len(reads) == (2 if fault in {"none", "shifted"} else 1)
    assert queue.acquire.call_count == int(fault in {"none", "shifted"})
    assert boundary.call_count == int(fault == "none")
    assert not recorder.mock_calls and not client.mock_calls
    factory.assert_not_called()
