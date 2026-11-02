"""Original-only C model owner uses saved news and the existing fee ledger."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import Mock, patch
from uuid import uuid5

import pytest

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import (
    authorization_scope,
)
from game_market_intel.product_job_checkpoint import ProductPhaseClock
from game_market_intel.research_reports.automatic_gamalytic_target import (
    AutomaticGamalyticTarget,
)
from game_market_intel.research_reports.gamalytic_phase_binding import (
    GamalyticPhaseBinding,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.product_execution import product_execution_scope
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.services import automatic_strategy_news as reader
from game_market_intel.services import automatic_strategy_phase as phase_reader
from game_market_intel.services.owned_automatic_original import OwnedAutomaticOriginal
from game_market_intel.storage.commercial_strategy_snapshot import (
    StoredCommercialStrategySnapshot,
)

if TYPE_CHECKING:
    import test_owned_automatic_original as original_owner
    import test_saved_news as saved_fixture
    from test_automatic_news_planning import news_policy
    from test_automatic_strategy_news import checkpoint_for
    from test_commercial_product_phases import commercial_policy
    from test_saved_news_projection import absence_case
    from test_strategy_news_bundle import capture
    from test_strategy_news_generation import Responses
else:
    import tests.unit.test_owned_automatic_original as original_owner
    import tests.unit.test_saved_news as saved_fixture
    from tests.unit.test_automatic_news_planning import news_policy
    from tests.unit.test_automatic_strategy_news import checkpoint_for
    from tests.unit.test_commercial_product_phases import commercial_policy
    from tests.unit.test_saved_news_projection import absence_case
    from tests.unit.test_strategy_news_bundle import capture
    from tests.unit.test_strategy_news_generation import Responses


class NewsOwner(original_owner.OriginalOwner):
    """Owned ledger with injected, independently captured source snapshots."""

    news_outcomes: Mock


def commercial_omission(
    case: saved_fixture.Fixture,
) -> StoredCommercialStrategySnapshot:
    """Zero-call synthetic phase; not evidence of successful supplier collection."""
    plan = case.evidence.execution
    start = plan.created_at
    preview = AutomaticGamalyticTarget(
        execution_sha256=plan.sha256,
        command_sha256="a" * 64,
        identity_sha256="b" * 64,
        phase=ProductPhaseClock(
            phase="commercial_target",
            started_at=start,
            deadline_at=start + timedelta(seconds=150),
        ),
        operation_id=uuid5(
            plan.attempt_id, "gamalytic:commercial_target:" + plan.sha256
        ),
        purchase_option_not_measured=False,
        collection=None,
        omission="missing_steam_identity",
    )
    phase = GamalyticPhaseResult(
        binding=GamalyticPhaseBinding.bind(plan, preview),
        records=(),
        completed_at=start,
    )
    return StoredCommercialStrategySnapshot.capture(
        case.value.context,
        plan.sha256,
        (("commercial_target", phase.model_dump_json().encode()),),
    )


@pytest.mark.parametrize("kind", ["reviewed", "empty", "timeout"])
@pytest.mark.parametrize("invalid_news", [False, True])
@pytest.mark.parametrize("commercial", [False, True])
def test_post_c_original_models_preserve_source_loss_and_exact_fees(
    kind: str, invalid_news: bool, commercial: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_b_policy(**kwargs: Any) -> Any:
        selected = (
            commercial_policy(0, without_collection=True)
            if commercial
            else news_policy(**kwargs)
        )
        assert selected.news is not None
        return type(selected).model_validate(
            {
                **selected.model_dump(),
                "profile_permission": None,
                "history_permission": None,
                "maximum_comparisons": 0,
                "source_charge": None,
                "news": {**selected.news.model_dump(), "maximum_subjects": 1},
            }
        )

    with patch.object(saved_fixture, "news_policy", side_effect=no_b_policy):
        case = saved_fixture.fixture("reviewed" if kind == "reviewed" else "empty")
    if kind == "timeout":
        rows = []
        for row in case.value.collection:
            assert row.observation is not None
            failed = row.model_copy(
                update={
                    "outcome": None,
                    "observation": row.observation.model_copy(
                        update={"status_code": 504, "body_complete": False}
                    ),
                }
            )
            rows.append(failed.fail("news_timeout", row.updated_at))
        case = absence_case(case, tuple(rows), ())
    checkpoint, quote = checkpoint_for(case)

    async def run() -> None:
        with patch.object(
            original_owner,
            "selected_policy",
            return_value=case.evidence.execution.policy,
        ):
            owner = NewsOwner(game=1)
        assert owner.execution == case.evidence.execution
        assert owner.target.plan is None
        owner.clock = case.value.completed_at
        owner.bound = True  # Existing request operation; not a new product attempt.
        owner.daily_products.read.return_value = case.evidence.after
        owner.strategy.capture_strategy_phase_clock.return_value = (
            checkpoint.model_dump_json().encode(),
            owner.clock,
        )
        owner.news_outcomes = Mock()
        owner.news_outcomes.read.return_value = capture(case)
        if commercial:
            owner.strategy.capture_commercial_sources.return_value = (
                commercial_omission(case)
            )
        cast(Any, owner.transport).fake = Responses(invalid_news=invalid_news)
        worker = SimpleNamespace(product=owner.product, authorization=owner.proof)
        for module in (reader, phase_reader):
            monkeypatch.setattr(
                module, "current_product_job_execution", lambda *_: worker
            )
        service = OwnedAutomaticOriginal(
            owner.factory, BffWorkerExecutor(), owner.queue, clock=lambda: owner.clock
        )
        before = case.value.to_bytes(), case.evidence.after
        with authorization_scope(owner.proof), product_execution_scope(owner.product):
            result = await service.execute(
                owner.operation,
                owner.execution,
                owner.target,
                owner.request,
                client_factory=owner.client,
                quote=quote,
            )
        assert isinstance(result.saved, SavedSemanticResearch)
        assert result.saved.schema_version == (
            "saved_strategic_research_v5"
            if commercial
            else "saved_strategic_research_v4"
        )
        assert isinstance(result.saved.artifact.bundle, NewsStrategyBundle)
        assert result.saved.artifact.bundle.news == case.value
        assert len(result.saved.artifact.accepted) == (
            2 if kind == "reviewed" and not invalid_news else 1
        )
        assert result.saved.artifact.partial is (kind == "reviewed" and invalid_news)
        assert owner.saved_bytes is not None
        assert (
            SavedSemanticResearch.model_validate_json(owner.saved_bytes) == result.saved
        )
        assert result.model_receipt.state == "completed"
        assert result.model_receipt.slot_released
        assert result.model_receipt.synthesis_spent == 440
        assert result.model_receipt.review_spent == 440
        assert len(owner.transport.requests) == 2
        assert 1 == owner.news_outcomes.read.call_count
        assert owner.strategy.capture_commercial_sources.call_count == int(commercial)
        assert (result.saved.artifact.bundle.commercial is not None) is commercial
        assert owner.daily_products.settle_bound.call_count == 2
        assert (case.value.to_bytes(), case.evidence.after) == before
        owner.assert_no_collection()

    asyncio.run(run())
