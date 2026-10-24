"""Original-only C preparation uses real owners; storage and IO stay synthetic."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock, patch
from uuid import UUID

import pytest

from game_market_intel.api.bff_initial_strategy import _initial_request
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.automatic_strategy_inputs import (
    AutomaticOriginalInput,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.product_execution import product_execution_scope
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.services.owned_competition_product import (
    PreparedCompetitionProduct,
)

if TYPE_CHECKING:
    import test_owned_automatic_original as original_owner
    from test_automatic_news_planning import news_policy
else:
    import tests.unit.test_owned_automatic_original as original_owner
    from tests.unit.test_automatic_news_planning import news_policy


def no_b_policy(**changes: Any) -> UniformResearchPolicy:
    policy = news_policy(version="uniform-research-policy-v7", **changes)
    assert policy.news is not None
    return UniformResearchPolicy.model_validate(
        {
            **policy.model_dump(),
            "profile_permission": None,
            "history_permission": None,
            "maximum_comparisons": 0,
            "source_charge": None,
            "news": {**policy.news.model_dump(), "maximum_subjects": 1},
        }
    )


def owner(
    *, game: int = 0, resumed: bool = False, permitted: bool = True
) -> original_owner.OriginalOwner:
    with patch.object(original_owner, "selected_policy", side_effect=no_b_policy):
        db = original_owner.OriginalOwner(game=game, permitted=permitted)
    assert db.execution.version == "automatic-research-plan-v5"
    assert db.target.plan is None
    if resumed:
        saved = db.daily_products.read.return_value
        assert isinstance(saved, ProductAttempt)
        db.start = replace(db.start, attempt=saved, resumed=True)

    def register(prepared: AutomaticOriginalInput, run: UUID) -> str:
        # Simulate the successor's atomic identity registration, not a model
        # reservation. Native lease/phase/custody guards have separate evidence.
        db.bound = True
        return db.register_original(prepared, run)

    db.strategy.register_automatic_original.side_effect = register
    return db


async def prepare(db: original_owner.OriginalOwner) -> PreparedCompetitionProduct:
    with authorization_scope(db.proof), product_execution_scope(db.product):
        return await db.service.prepare(
            db.start, db.target.original_report_id, db.request
        )


def no_paid_or_source_work(db: original_owner.OriginalOwner) -> None:
    db.assert_no_collection()
    db.daily_products.operation.assert_not_called()
    db.daily_products.collection_operation.assert_not_called()
    db.queue.acquire.assert_not_called()
    db.strategy.command.assert_not_called()
    db.recorder.assert_not_called()
    assert not db.recorder.mock_calls
    assert not db.transport.requests and not db.client_threads
    assert db.model is None and db.saved_bytes is None


@pytest.mark.parametrize("game", [0, 2])
@pytest.mark.parametrize("resumed", [False, True])
def test_one_or_multiple_valid_sources_prepare_without_auxiliary_collection(
    game: int, resumed: bool
) -> None:
    db = owner(game=game, resumed=resumed)
    before = db.daily_products.read.return_value.model_dump_json()
    result = asyncio.run(prepare(db))
    assert result.target == db.target and result.collected is None
    assert result.execution == db.execution
    assert result.operation.product == db.product
    assert result.operation.operation_id == db.operation.operation_id
    assert len(db.registered) == 1
    material = db.registered[0]
    assert len(material.original.report.source_records) == (2 if game == 0 else 1)
    assert any(row.model_allowed for row in material.bundle.evidence)
    assert material.bundle.limitations == (
        *material.bundle.limitations[:3],
        *db.target.limitations,
    )
    assert db.daily_products.read.return_value.model_dump_json() == before
    assert db.commits == 1
    no_paid_or_source_work(db)


def test_preparation_reopens_identically_without_new_clock_or_binding() -> None:
    db = owner(resumed=True)
    first = asyncio.run(prepare(db))
    db.start = replace(db.start, collection_run_id=first.operation.operation_id)
    db.clock += timedelta(seconds=40)
    second = asyncio.run(prepare(db))
    assert second == first
    assert db.registered[0] == db.registered[1]
    assert db.registered[0].bundle.sha256 == db.registered[1].bundle.sha256
    assert db.start.attempt.created_at == db.execution.created_at
    assert db.start.attempt.expires_at == db.execution.deadline_at
    no_paid_or_source_work(db)


@pytest.mark.parametrize(
    "failure", ["guard", "binding", "commit", "no_evidence", "cutoff"]
)
def test_preparation_failure_never_falls_back_to_model_admission(
    failure: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    db = owner(permitted=failure != "no_evidence")
    if failure == "guard":
        db.strategy.register_automatic_original.side_effect = ResearchCostUnavailable()
    elif failure == "binding":
        db.strategy.register_automatic_original.side_effect = None
        db.strategy.register_automatic_original.return_value = "0" * 64
    elif failure == "commit":
        monkeypatch.setattr(
            db,
            "commit",
            Mock(side_effect=RuntimeError("Synthetic lost acknowledgement.")),
        )
    elif failure == "cutoff":
        db.clock += timedelta(seconds=40)
        db.request = db.request.model_copy(update={"as_of": db.clock})
    error = (
        ResearchCostUncertain
        if failure == "commit"
        else ValueError
        if failure == "no_evidence"
        else ResearchCostUnavailable
    )
    with pytest.raises(error):
        asyncio.run(prepare(db))
    assert db.strategy.register_automatic_original.call_count <= 1
    if failure in {"cutoff", "no_evidence"}:
        db.strategy.register_automatic_original.assert_not_called()
    assert db.commits == 0
    no_paid_or_source_work(db)


@pytest.mark.parametrize("phased", [False, True])
def test_initial_cutoff_is_stable_only_for_new_phased_execution(phased: bool) -> None:
    db = owner() if phased else original_owner.OriginalOwner()
    history = Mock(spec=BffReportHistoryRuntime)
    history.strategy = Mock()
    history.reports.read.return_value = SimpleNamespace(
        report_json_bytes=db.originals[db.target.original_report_id],
        json_sha256=db.target.original_sha256,
    )
    history.pdf_clock.return_value = db.clock
    first = _initial_request(history, db.start, db.target.original_report_id)
    history.pdf_clock.return_value = db.clock + timedelta(seconds=40)
    second = _initial_request(history, db.start, db.target.original_report_id)
    assert first.as_of == db.clock
    assert second.as_of == (first.as_of if phased else history.pdf_clock.return_value)
    assert second.selections == first.selections
    history.strategy.execute.assert_not_called()
