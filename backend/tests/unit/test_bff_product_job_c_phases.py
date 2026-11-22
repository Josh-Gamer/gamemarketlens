"""Actual BFF operation routes C through saved phase owners, never legacy A/B."""

from __future__ import annotations

import asyncio
from threading import Event
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock, patch

import pytest

from game_market_intel.api.bff_direct_research_runtime import BffDirectResearchRuntime
from game_market_intel.api.bff_product_job_operation import BffProductJobOperation
from game_market_intel.product_job_checkpoint import ProductPhaseReference
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.services.owned_product_phase import ProductPhaseProgress
from game_market_intel.services.owned_product_request import ProductStart

if TYPE_CHECKING:
    from test_owned_product_report_phases import Harness
else:
    from tests.unit.test_owned_product_report_phases import Harness


@pytest.mark.parametrize("absence", [False, True])
@pytest.mark.parametrize("pause", [False, True])
def test_bff_routes_c_and_preserves_acknowledged_pause(
    absence: bool, pause: bool
) -> None:
    h = Harness(absence=absence, pause_after="news" if pause else None)

    async def generate(
        claim: ProductJobClaim, product: ProductStart, cancelled: Event
    ) -> tuple[str, str]:
        assert claim == h.claim and product == h.product and not cancelled.is_set()
        return await h.generate_root()

    def check_artwork_fence(*_args: object) -> None:
        assert h.state.attempt.original is not None
        assert h.state.checkpoint.current is not None
        handoff = h.state.checkpoint.completed[-1]
        assert handoff.phase == "research"
        assert isinstance(handoff.reference, ProductPhaseReference)
        assert handoff.reference.report_id == h.state.attempt.original.report_id
        assert not h.state.awaiting_authentication and h.state.released_worker is None

    async def run() -> None:
        runtime = Mock(spec=BffDirectResearchRuntime)
        runtime.history.strategy.client_factory = h.client
        operation = BffProductJobOperation(runtime, report_phases=h.report)
        with (
            product_job_execution_scope(
                h.claim.lease, h.claim.authorization, now=h.claim.lease.claimed_at
            ),
            patch.object(operation, "_report", generate),
            patch.object(
                operation,
                "_saved_original",
                return_value=(
                    h.captured.target.original_report_id,
                    h.captured.target.original_sha256,
                ),
            ) as reopened,
            patch(
                "game_market_intel.api.bff_product_job_operation."
                "initial_competition_request",
                side_effect=lambda _runtime, product, report: h.request(
                    product, report
                ),
            ),
            patch(
                "game_market_intel.api.bff_product_job_operation."
                "prepare_product_artwork",
                side_effect=check_artwork_fence,
            ) as artwork,
            patch(
                "game_market_intel.api.bff_product_job_operation."
                "execute_initial_product_strategy"
            ) as legacy,
        ):
            outcome = await operation(h.claim, h.product, Event())
        legacy.assert_not_called()
        if pause:
            assert isinstance(outcome, ProductPhaseProgress)
            outcome.require_authentication_pause(h.claim, h.plan)
        else:
            assert outcome is None and h.success == 1
        artwork.assert_called_once()
        reopened.assert_called_once()
        runtime.history.products.completion.finish.assert_not_called()
        runtime.history.products.jobs.checkpoint.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("native", [False, True])
def test_bff_uses_owned_translation_with_same_request(native: bool) -> None:
    h = Harness(start="strategy", language=True, native=native)
    event = Event()
    report, digest = (
        h.captured.target.original_report_id,
        h.captured.target.original_sha256,
    )

    def translated(*args: object, **kwargs: object) -> None:
        assert args == (
            h.claim.context.owner_user_id,
            report,
            digest,
            "zh-CN",
            None,
            "add",
            event,
        )
        assert kwargs == {"initial": True}
        h.settle(("language",))

    async def run() -> None:
        runtime = Mock(spec=BffDirectResearchRuntime)
        runtime.history.strategy.client_factory = h.client
        operation = BffProductJobOperation(runtime, report_phases=h.report)
        with (
            product_job_execution_scope(
                h.claim.lease, h.claim.authorization, now=h.claim.lease.claimed_at
            ),
            patch.object(operation, "_report", AsyncMock()) as generated,
            patch.object(operation, "_saved_original", return_value=(report, digest)),
            patch.object(
                operation, "_translate", side_effect=translated
            ) as translation,
            patch(
                "game_market_intel.api.bff_product_job_operation."
                "initial_competition_request",
                side_effect=lambda _runtime, product, report: h.request(
                    product, report
                ),
            ),
            patch(
                "game_market_intel.api.bff_product_job_operation."
                "prepare_product_artwork"
            ),
        ):
            assert await operation(h.claim, h.product, event) is None
        assert h.success == 1 and translation.call_count == int(not native)
        generated.assert_not_awaited()
        runtime.history.products.jobs.checkpoint.assert_not_called()

    asyncio.run(run())


def test_missing_c_composition_never_falls_back_or_dispatches() -> None:
    h = Harness()

    async def run() -> None:
        runtime = Mock(spec=BffDirectResearchRuntime)
        operation = BffProductJobOperation(runtime)
        with (
            product_job_execution_scope(
                h.claim.lease, h.claim.authorization, now=h.claim.lease.claimed_at
            ),
            patch.object(operation, "_report", AsyncMock()) as generate,
        ):
            with pytest.raises(ResearchCostUnavailable):
                await operation(h.claim, h.product, Event())
        generate.assert_not_awaited()
        runtime.history.products.jobs.checkpoint.assert_not_called()
        runtime.history.products.completion.finish.assert_not_called()

    asyncio.run(run())
