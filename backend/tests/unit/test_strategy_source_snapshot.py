"""Batched capture preserves independently sealed bytes and applicable families."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch
from uuid import UUID

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.postgresql.strategy_source_snapshot import capture

if TYPE_CHECKING:
    from test_commercial_strategy_snapshot import commercial_case
    from test_news_strategy_snapshot import saved_case
else:
    from tests.unit.test_commercial_strategy_snapshot import commercial_case
    from tests.unit.test_news_strategy_snapshot import saved_case


@pytest.mark.parametrize("commercial", [False, True])
@pytest.mark.parametrize("competition", [False, True])
@pytest.mark.parametrize("fault", [None, "seal", "owner", "missing_phase"])
@pytest.mark.parametrize("shared_read", [False, True])
def test_owned_capture_matches_independent_snapshot_or_refuses(
    monkeypatch: pytest.MonkeyPatch,
    commercial: bool,
    competition: bool,
    fault: str | None,
    shared_read: bool,
) -> None:
    if fault == "missing_phase" and not commercial:
        pytest.skip("C-only custody has no commercial phase inventory.")
    _, expected, receipt, _ = (
        commercial_case(monkeypatch, competition=competition)
        if commercial
        else saved_case(source_failure=competition)
    )
    news = expected.news
    comp = expected.competition
    phases = expected.commercial.phases if expected.commercial else ()
    seal = news.seal.model_dump(mode="json")
    if fault == "seal":
        seal["outcome_sha256"] = "f" * 64
    row = (
        news.payload,
        seal,
        news.model_completion.model_dump(mode="json")
        if news.model_completion
        else None,
        comp.collection_payload if comp else None,
        {
            "receipt": comp.collection.model_dump(mode="json"),
            "product_attempt_id": str(comp.product.attempt_id),
            "product_request_sha256": comp.product.request_sha256,
        }
        if comp
        else None,
        expected.execution_payload,
        [name for name, _ in phases] if commercial else None,
        [] if fault == "missing_phase" else [raw for _, raw in phases],
    )
    session = MagicMock()
    session.execute.return_value.one.return_value = row
    active = MagicMock()
    owner = UUID(int=123456) if fault == "owner" else receipt.owner_user_id
    with patch(
        "game_market_intel.storage.postgresql.strategy_source_snapshot."
        "PostgresqlDailyProductRepository"
    ) as daily:
        selected = (
            daily.return_value.read_saved if shared_read else daily.return_value.read
        )
        unselected = (
            daily.return_value.read if shared_read else daily.return_value.read_saved
        )
        selected.return_value = news.attempt
        if fault is not None:
            with pytest.raises((ValueError, ResearchCostUnavailable)):
                capture(
                    session,
                    owner,
                    active,
                    receipt.report_id,
                    expected.artifact,
                    shared_read=shared_read,
                )
        else:
            assert (
                capture(
                    session,
                    owner,
                    active,
                    receipt.report_id,
                    expected.artifact,
                    shared_read=shared_read,
                )
                == expected
            )
            selected.assert_called_once_with(news.context.attempt_id)
            unselected.assert_not_called()
            statement = str(session.execute.call_args.args[0])
            assert ("read_saved_gamalytic_phases" in statement) is commercial
            assert ("read_competition_collection" in statement) is competition
            assert ("read_automatic_research_plan" in statement) is (
                commercial or not competition
            )
            session.execute.assert_called_once()
        if fault == "owner":
            session.execute.assert_not_called()
            daily.assert_not_called()
    session.commit.assert_not_called()
