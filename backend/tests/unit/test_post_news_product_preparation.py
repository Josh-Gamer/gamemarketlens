"""Reopen the existing pre-C binding under the saved post-C strategy clock."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast
from unittest.mock import MagicMock, Mock
from uuid import UUID

import pytest

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import VerifiedNewsAbsence
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_execution import (
    ProductModelExecutionRecorder,
)
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    product_execution_scope,
)
from game_market_intel.services import automatic_strategy_phase as phase_reader
from game_market_intel.services.owned_competition_collection import (
    OwnedCompetitionCollection,
)
from game_market_intel.services.owned_competition_models import OwnedCompetitionModels
from game_market_intel.services.owned_competition_product import OwnedCompetitionProduct
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.owned_strategy import StrategyUnitOfWork
from game_market_intel.storage.postgresql.automatic_candidates import (
    AutomaticCollectionPhase,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from tools.verification.strategy_fixtures import request_for

if TYPE_CHECKING:
    from test_automatic_strategy_phase import strategy_ready
    from test_product_job_start import prepared
else:
    from tests.unit.test_automatic_strategy_phase import strategy_ready
    from tests.unit.test_product_job_start import prepared


@pytest.mark.parametrize("original_only", [False, True])
@pytest.mark.parametrize("commercial", [False, True])
@pytest.mark.parametrize(
    "fault", ["none", "absence", "quote", "operation", "paused", "expired", "bundle"]
)
def test_post_news_reopening_preserves_sources_and_rechecks_phase(
    original_only: bool, commercial: bool, fault: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured, attempt, checkpoint, quote = strategy_ready(
        original_only, commercial=commercial
    )
    plan = captured.execution
    assert checkpoint.current is not None and attempt.original is not None
    now = checkpoint.current.started_at
    if fault == "absence":
        attempt = captured.attempt.accept_news_absence(
            VerifiedNewsAbsence(
                owner_user_id=plan.owner_user_id,
                attempt_id=plan.attempt_id,
                request_sha256=plan.request_sha256,
                execution_sha256=plan.sha256,
                news_plan_sha256="d" * 64,
                collection_sha256="e" * 64,
                original=attempt.original,
                verified_at=now,
            )
        )
        rows = checkpoint.completed
        checkpoint = checkpoint.model_copy(
            update={
                "completed": (
                    *rows[:-1],
                    rows[-1].model_copy(
                        update={
                            "reference": rows[-1].reference.model_copy(
                                update={"kind": "news_absence"}
                            )
                        }
                    ),
                )
            }
        )
    elif fault == "paused":
        checkpoint = checkpoint.model_copy(update={"current": None})
    elif fault == "expired":
        assert checkpoint.current is not None
        now = checkpoint.current.deadline_at
    claim, _ = prepared()
    proof = replace(claim.authorization, owner=plan.owner_user_id)
    context = ProductExecutionContext(
        plan.owner_user_id, plan.attempt_id, plan.request_sha256
    )
    product = ProductStart(
        attempt,
        False,
        plan.model_plan,
        automatic_plan=plan,
        resumed=True,
        collection_run_id=None if fault == "operation" else captured.run_id,
    )
    work = MagicMock()
    opened = [False]

    def enter() -> MagicMock:
        assert not opened[0]
        opened[0] = True
        return work

    def leave(*_args: object) -> bool:
        opened[0] = False
        return False

    def validate() -> SimpleNamespace:
        assert not opened[0]
        return SimpleNamespace(report_json_bytes=captured.original_bytes)

    work.__enter__.side_effect = enter
    work.__exit__.side_effect = leave
    work.daily_products.read.return_value = attempt
    work.strategy.read_automatic_plan_bytes.return_value = (
        plan.model_dump_json().encode()
    )
    work.strategy.capture_strategy_phase_clock.return_value = (
        checkpoint.model_dump_json().encode(),
        now,
    )
    work.automatic_reports.read_active_snapshot.return_value.validate.side_effect = (
        validate
    )
    work.strategy.register_automatic_original.return_value = captured.target.sha256
    if captured.collection is not None:
        assert captured.candidate is not None and captured.bundle is not None
        work.strategy.read_automatic_phase.return_value = AutomaticCollectionPhase(
            captured.candidate, captured.collection
        )
        work.strategy.read_collection_bytes.return_value = (
            b"changed" if fault == "bundle" else canonical(captured.bundle)
        )
    elif fault == "bundle":
        work.strategy.register_automatic_original.side_effect = (
            ResearchCostUnavailable()
        )

    def factory(owner: UUID) -> StrategyUnitOfWork:
        assert owner == plan.owner_user_id
        return cast(StrategyUnitOfWork, work)

    collection = Mock(spec=OwnedCompetitionCollection)
    models = Mock(spec=OwnedCompetitionModels)
    recorder = Mock(spec=ProductModelExecutionRecorder)
    service = OwnedCompetitionProduct(
        factory,
        BffWorkerExecutor(),
        collection,
        models,
        lambda *_: recorder,
        clock=lambda: now,
        new_id=Mock(side_effect=AssertionError("Never allocate a new operation.")),
    )
    worker = SimpleNamespace(product=context, authorization=proof)
    monkeypatch.setattr(
        phase_reader, "current_product_job_execution", lambda *_: worker
    )
    request = CompetitionRequest.model_validate(
        {
            **request_for((captured.original_bytes,), plan.created_at).model_dump(),
            "maximum_comparisons": plan.policy.maximum_comparisons,
            "history_days": plan.policy.history_days,
        }
    )
    before = attempt.model_dump_json(), checkpoint.model_dump_json()

    async def run() -> None:
        with authorization_scope(proof), product_execution_scope(context):
            result = await service.prepare(
                product,
                captured.target.original_report_id,
                request,
                quote=None if fault == "quote" else quote,
            )
        assert result.execution == plan and result.target == captured.target
        assert result.operation.operation_id == captured.run_id
        assert result.operation.product == context
        if original_only:
            assert result.collected is None
            work.daily_products.operation.assert_not_called()
            work.strategy.register_automatic_original.assert_called_once()
        else:
            assert result.collected is not None
            assert result.collected.bundle == captured.bundle
            assert result.collected.receipt == captured.collection
            work.daily_products.operation.assert_called_once_with(
                context, "strategy", captured.run_id, bind=False
            )
        assert before == (attempt.model_dump_json(), checkpoint.model_dump_json())

    if fault in {"none", "absence"}:
        asyncio.run(run())
    else:
        with pytest.raises((ResearchCostUnavailable, ValueError)):
            asyncio.run(run())
    work.daily_products.collection_operation.assert_not_called()
    collection.execute.assert_not_called()
    collection.execute_automatic.assert_not_called()
    models.execute.assert_not_called()
    models.execute_original.assert_not_called()
    work.strategy.command.assert_not_called()
    work.daily_products.reserve.assert_not_called()
    assert not recorder.mock_calls and not opened[0]
