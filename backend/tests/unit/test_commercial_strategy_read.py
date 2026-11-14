"""Actual service/repository boundaries using synthetic commercial custody."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, patch

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.services.owned_strategy import OwnedStrategyService
from game_market_intel.storage.commercial_strategy_snapshot import (
    StoredCommercialStrategySnapshot,
)
from game_market_intel.storage.news_strategy_snapshot import StoredNewsStrategySnapshot
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository

if TYPE_CHECKING:
    from test_automatic_strategy_news import CapturedOwner
    from test_commercial_strategy_snapshot import commercial_case
    from test_report_extension_snapshot import unit
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_strategy_news import CapturedOwner
    from tests.unit.test_commercial_strategy_snapshot import commercial_case
    from tests.unit.test_report_extension_snapshot import unit
    from tests.unit.test_strategy_core import NOW


@pytest.mark.parametrize("competition", [False, True])
def test_generation_captures_inside_and_parses_after_transaction(
    monkeypatch: pytest.MonkeyPatch, competition: bool
) -> None:
    case, snapshot, _, saved = commercial_case(monkeypatch, competition=competition)
    owner = CapturedOwner(case, monkeypatch)
    owner.base = saved.artifact.bundle.base
    captured = snapshot.commercial
    assert captured is not None

    def capture(report: str, context: Any, digest: str) -> Any:
        assert owner.open
        assert (report, context, digest) == (
            case.value.original.report_id,
            case.value.context,
            case.evidence.execution.sha256,
        )
        return captured

    actual_compose = StoredCommercialStrategySnapshot.compose

    def compose(self: Any, *args: Any) -> Any:
        assert not owner.open
        return actual_compose(self, *args)

    owner.work.strategy.capture_commercial_sources.side_effect = capture
    monkeypatch.setattr(StoredCommercialStrategySnapshot, "compose", compose)
    assert owner.run() == saved.artifact.bundle
    owner.work.commit.assert_not_called()
    owner.work.strategy.command.assert_not_called()


@pytest.mark.parametrize("competition", [False, True])
@pytest.mark.parametrize("shared_read", [False, True])
def test_read_routes_owned_journals_to_batched_capture_without_parsing(
    monkeypatch: pytest.MonkeyPatch, competition: bool, shared_read: bool
) -> None:
    _, snapshot, receipt, _ = commercial_case(monkeypatch, competition=competition)
    session, active = MagicMock(), MagicMock()
    repository = PostgresqlStrategyRepository(session, receipt.owner_user_id, active)
    with (
        patch.object(
            repository, "read_snapshot", return_value=(snapshot.artifact, receipt)
        ),
        patch.object(repository, "_read_competition_snapshot") as comparison,
        patch(
            "game_market_intel.storage.postgresql.strategy.capture_news_sources",
            return_value=snapshot,
        ) as capture,
        patch.object(
            StoredNewsStrategySnapshot, "validate", side_effect=AssertionError
        ),
        patch.object(repository, "read_automatic_plan_bytes") as plan,
        patch.object(repository, "capture_commercial_sources") as commercial,
    ):
        assert repository.read_product_snapshot(
            receipt.report_id, shared_read=shared_read
        ) == (snapshot, receipt)
        capture.assert_called_once_with(
            session,
            receipt.owner_user_id,
            active,
            receipt.report_id,
            snapshot.artifact,
            shared_read=shared_read,
        )
        comparison.assert_not_called()
        plan.assert_not_called()
        commercial.assert_not_called()
    session.commit.assert_not_called()
    session.execute.assert_not_called()


@pytest.mark.parametrize("competition", [False, True])
def test_normal_owned_reopen_preserves_source_loss_and_charges(
    monkeypatch: pytest.MonkeyPatch, competition: bool
) -> None:
    case, snapshot, receipt, saved = commercial_case(
        monkeypatch, competition=competition, failure="failure", invalid_news=True
    )
    before = snapshot.news.attempt.model_dump_json(), snapshot.commercial
    work = unit(case.canonical)
    work.strategy.command.return_value = receipt
    work.strategy.read_product_snapshot.return_value = (snapshot, receipt)
    result = OwnedStrategyService(
        MagicMock(return_value=work), clock=lambda: NOW + timedelta(days=200)
    ).read(case.value.owner_user_id, receipt.report_id)
    assert isinstance(result.saved, SavedSemanticResearch)
    assert result.saved == saved and result.saved.artifact.partial
    assert before == (snapshot.news.attempt.model_dump_json(), snapshot.commercial)
    work.commit.assert_not_called()
    work.daily_products.complete.assert_not_called()
    work.news_outcomes.publish.assert_not_called()


def test_capture_calls_current_authorization_and_rejects_foreign_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case, snapshot, receipt, _ = commercial_case(monkeypatch)
    captured = snapshot.commercial
    assert captured is not None
    session = MagicMock()
    session.execute.return_value.all.return_value = captured.phases
    repository = PostgresqlStrategyRepository(
        session, receipt.owner_user_id, lambda: None
    )
    with patch(
        "game_market_intel.storage.postgresql.strategy.require_transaction_authorization"
    ) as authorize:
        result = repository.capture_commercial_sources(
            receipt.report_id, case.value.context, captured.execution_sha256
        )
        assert result == captured
        authorize.assert_called_once_with(session, receipt.owner_user_id)
        query, parameters = session.execute.call_args.args
        assert "read_saved_gamalytic_phases" in str(query)
        assert parameters == dict(
            owner=receipt.owner_user_id,
            report=receipt.report_id,
            attempt=case.value.attempt_id,
            execution=captured.execution_sha256,
        )
        session.reset_mock()
        with pytest.raises(ResearchCostUnavailable):
            repository.capture_commercial_sources(
                receipt.report_id,
                replace(case.value.context, owner_user_id=receipt.run_id),
                captured.execution_sha256,
            )
        session.execute.assert_not_called()
    # Capture and failure handling must leave fees and source journals unchanged.
    session.commit.assert_not_called()


@pytest.mark.parametrize("fault", ["absent", "wrong-plan"])
def test_generation_does_not_dispatch_after_missing_commercial_custody(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    case, snapshot, _, saved = commercial_case(monkeypatch)
    owner = CapturedOwner(case, monkeypatch)
    owner.base = saved.artifact.bundle.base
    captured = snapshot.commercial
    assert captured is not None
    owner.work.strategy.capture_commercial_sources.return_value = (
        None if fault == "absent" else replace(captured, execution_sha256="f" * 64)
    )
    with pytest.raises(ResearchCostUnavailable):
        owner.run()
    owner.work.commit.assert_not_called()
    owner.work.strategy.command.assert_not_called()
