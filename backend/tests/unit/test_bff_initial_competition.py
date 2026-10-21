"""The ordinary initial report path selects exactly one strategic owner."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock, patch

import pytest
from starlette.responses import Response

from game_market_intel.api.bff_initial_report_language import (
    publish_with_initial_language,
)
from game_market_intel.api.bff_initial_strategy import (
    execute_initial_product_strategy,
    execute_initial_strategy,
)
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_strategy_runtime import BffStrategyRuntime
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.services.owned_competition_product import OwnedCompetitionProduct
from game_market_intel.services.owned_strategy import OwnedStrategyService

if TYPE_CHECKING:
    from test_owned_automatic_product import AutomaticProductOwner
    from test_owned_competition_product import ProductOwner
else:
    from tests.unit.test_owned_automatic_product import AutomaticProductOwner
    from tests.unit.test_owned_competition_product import ProductOwner


def test_initial_b_uses_saved_original_and_never_runs_a_in_addition() -> None:
    async def run() -> None:
        db = ProductOwner()
        history = Mock(spec=BffReportHistoryRuntime)
        client = Mock()
        competition = Mock(spec=OwnedCompetitionProduct)
        competition.execute = AsyncMock(
            return_value=SimpleNamespace(
                model_receipt=SimpleNamespace(
                    state="completed", plan=db.start.strategy_plan
                )
            )
        )
        original = db.originals[db.current.report_id]
        history.reports.read.return_value = SimpleNamespace(
            report_json_bytes=original,
            json_sha256=db.request.selections[0].original_sha256,
        )
        history.pdf_clock.return_value = db.clock
        legacy = Mock(spec=OwnedStrategyService)
        history.strategy = BffStrategyRuntime(legacy, client, competition)
        await execute_initial_product_strategy(history, db.start, db.current.report_id)
        args, kwargs = competition.execute.call_args
        assert args[:2] == (db.start, db.current.report_id)
        request = args[2]
        assert isinstance(request, CompetitionRequest)
        assert len(request.selections) == 1 and request.choices == ()
        assert request.selections[0].role == "target"
        assert (
            request.selections[0].original_sha256
            == db.request.selections[0].original_sha256
        )
        assert kwargs["client_factory"] is client
        client.assert_not_called()
        legacy.execute.assert_not_called()
        history.reports.read.assert_called_once_with(
            db.product.owner_user_id, db.current.report_id
        )

    asyncio.run(run())


@pytest.mark.parametrize("sources", ["both", "profiles", "history"])
def test_automatic_initial_request_uses_frozen_limits_and_no_legacy_owner(
    sources: str,
) -> None:
    async def run() -> None:
        db = AutomaticProductOwner(sources=sources)
        report = db.target.original_report_id
        history = Mock(spec=BffReportHistoryRuntime)
        competition = Mock(spec=OwnedCompetitionProduct)
        competition.execute = AsyncMock(
            return_value=SimpleNamespace(
                model_receipt=SimpleNamespace(
                    state="completed", plan=db.execution.model_plan
                )
            )
        )
        history.reports.read.return_value = SimpleNamespace(
            report_json_bytes=db.originals[report],
            json_sha256=db.target.original_sha256,
        )
        history.pdf_clock.return_value = db.clock
        legacy, client = Mock(spec=OwnedStrategyService), Mock()
        history.strategy = BffStrategyRuntime(legacy, client, competition)
        await execute_initial_product_strategy(history, db.start, report)
        args, kwargs = competition.execute.call_args
        assert args[:2] == (db.start, report)
        request = args[2]
        assert isinstance(request, CompetitionRequest)
        assert request.maximum_comparisons == db.execution.policy.maximum_comparisons
        assert request.history_days == db.execution.policy.history_days
        assert len(request.selections) == 1 and request.choices == ()
        assert request.selections[0].original_sha256 == db.target.original_sha256
        assert kwargs["client_factory"] is client
        legacy.execute.assert_not_called()
        client.assert_not_called()
        history.reports.read.assert_called_once_with(db.execution.owner_user_id, report)

    asyncio.run(run())


@pytest.mark.parametrize("missing", ["strategy", "competition", "direct_legacy"])
def test_automatic_request_cannot_fall_back_to_a_fixed_account_plan(
    missing: str,
) -> None:
    async def run() -> None:
        db = AutomaticProductOwner()
        history = Mock(spec=BffReportHistoryRuntime)
        legacy = Mock(spec=OwnedStrategyService)
        history.strategy = (
            None if missing == "strategy" else BffStrategyRuntime(legacy, Mock())
        )
        with pytest.raises(ResearchCostUnavailable):
            if missing == "direct_legacy":
                execute_initial_strategy(
                    history, db.start, db.target.original_report_id
                )
            else:
                await execute_initial_product_strategy(
                    history, db.start, db.target.original_report_id
                )
        history.reports.read.assert_not_called()
        legacy.execute.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("candidate", [False, True])
def test_missing_b_runtime_fails_without_falling_back_to_a(candidate: bool) -> None:
    async def run() -> None:
        db = ProductOwner()
        history = Mock(spec=BffReportHistoryRuntime)
        history.strategy = BffStrategyRuntime(Mock(spec=OwnedStrategyService), Mock())
        if candidate:
            with pytest.raises(ResearchCostUnavailable):
                await execute_initial_product_strategy(
                    history, db.start, db.current.report_id
                )
            history.reports.read.assert_not_called()
        else:
            selected = replace(db.start, competition_authority=None)
            with patch(
                "game_market_intel.api.bff_initial_strategy.execute_initial_strategy"
            ) as existing:
                await execute_initial_product_strategy(
                    history, selected, db.current.report_id
                )
            existing.assert_called_once()
            assert existing.call_args.args == (history, selected, db.current.report_id)
            assert set(existing.call_args.kwargs) == {"cancelled"}
            assert existing.call_args.kwargs["cancelled"]() is False

    asyncio.run(run())


@pytest.mark.parametrize("fail", [False, True])
def test_publication_waits_for_strategy_before_completion(fail: bool) -> None:
    async def run() -> None:
        db = ProductOwner()
        runtime, metadata, context, prepared = Mock(), Mock(), Mock(), Mock()
        prepared.result.run_metadata.report_id = db.current.report_id
        order: list[str] = []

        def publish(*_: object) -> Response:
            order.append("base")
            return Response(status_code=200)

        async def strategy(*_: object) -> None:
            order.append("strategy")
            if fail:
                raise ResearchCostUnavailable()

        def finish(*_: object) -> None:
            order.append("complete")

        runtime.history.products.completion.finish.side_effect = finish
        with (
            patch(
                "game_market_intel.api.bff_initial_report_language._publish", publish
            ),
            patch(
                "game_market_intel.api.bff_initial_report_language.execute_initial_product_strategy",
                strategy,
            ),
        ):
            if fail:
                with pytest.raises(ResearchCostUnavailable):
                    await publish_with_initial_language(
                        runtime, metadata, context, prepared, product=db.start
                    )
                assert order == ["base", "strategy"]
                runtime.history.products.completion.finish.assert_not_called()
            else:
                response = await publish_with_initial_language(
                    runtime, metadata, context, prepared, product=db.start
                )
                assert response.status_code == 200 and order == [
                    "base",
                    "strategy",
                    "complete",
                ]

    asyncio.run(run())
