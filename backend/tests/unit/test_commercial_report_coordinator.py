"""Report routing with commercial phases; SQL custody has independent tests."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING, cast
from unittest.mock import AsyncMock, Mock

import pytest

from game_market_intel.product_job_checkpoint import (
    CompletedProductPhase,
    ProductJobCheckpoint,
)
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.services.owned_commercial_phase import OwnedCommercialPhase
from game_market_intel.services.owned_product_phase import ProductPhaseProgress
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.owned_product_source_phases import (
    OwnedProductSourcePhases,
)
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError

if TYPE_CHECKING:
    from test_automatic_gamalytic_comparisons import case
    from test_automatic_news_planning import attempt
    from test_commercial_product_phases import checkpoint
    from test_owned_product_report_phases import Harness as ReportHarness
else:
    from tests.unit.test_automatic_gamalytic_comparisons import case
    from tests.unit.test_automatic_news_planning import attempt
    from tests.unit.test_commercial_product_phases import checkpoint
    from tests.unit.test_owned_product_report_phases import Harness as ReportHarness


class Harness(ReportHarness):
    def __init__(
        self, *, start: str = "commercial_target", pause_after: str | None = None
    ) -> None:
        super().__init__(pause_after=pause_after)
        commercial = case()
        self.captured = commercial.source
        self.plan = commercial.source.execution
        saved = self.captured.attempt.original
        assert saved is not None
        final = checkpoint(self.plan, prefix=5)
        rows = list(commercial.checkpoint.completed)
        for row in final.completed[3:]:
            rows.append(
                CompletedProductPhase.model_validate(
                    {
                        **row.model_dump(),
                        "reference": {
                            **row.reference.model_dump(),
                            "report_id": saved.report_id,
                        },
                    }
                )
            )
        self.final = ProductJobCheckpoint.model_validate(
            {**final.model_dump(), "completed": tuple(rows)}
        )
        self.after_news = self.captured.attempt
        clock = self.final.completed[-1]
        for stage in ("news_research", "news_review"):
            self.after_news = self.after_news.dispatch(
                stage,
                clock.started_at if stage == "news_research" else clock.completed_at,
            ).settle(stage, 1, clock.completed_at)
        self.claim = replace(
            self.claim,
            quote=ProductJobQuote.automatic(self.plan),
            lease=self.claim.lease.model_copy(
                update=dict(
                    owner_user_id=self.plan.owner_user_id,
                    request_id=self.plan.attempt_id,
                    request_sha256=self.plan.request_sha256,
                )
            ),
        )
        index = tuple(p.phase for p in final.inventory.phases).index(start)
        journal = (
            attempt(self.plan)
            if index <= 1
            else self.after_news
            if start == "strategy"
            else self.captured.attempt
        )
        self.state = self.at(index, journal)
        self.product = ProductStart(
            journal,
            False,
            self.plan.model_plan,
            automatic_plan=self.plan,
            resumed=index != 0,
        )
        self.commercial = Mock(spec=OwnedCommercialPhase)
        self.commercial.execute = AsyncMock(side_effect=self.collect_commercial)
        self.service = OwnedProductSourcePhases(
            self.phases,
            self.competition,
            self.news,
            InlineResearchReportExecutor(),
            commercial=self.commercial,
        )
        self.report._sources = self.service

    async def collect_commercial(
        self, claim: ProductJobClaim, progress: ProductPhaseProgress, **_: object
    ) -> GamalyticPhaseResult:
        assert claim == self.claim and progress == self.state
        phase = progress.checkpoint.current
        assert phase is not None
        self.calls.append("collect:" + phase.phase)
        reference = self.final.completed[len(progress.checkpoint.completed)].reference
        # This routing receipt is not SQL custody or provider-success evidence.
        value = Mock(spec=GamalyticPhaseResult)
        value.sha256 = reference.content_sha256
        value.binding = Mock()
        value.binding.preview.operation_id = reference.operation_id
        return cast(GamalyticPhaseResult, value)


@pytest.mark.parametrize(
    "start",
    [
        "commercial_target",
        "research",
        "competition_collection",
        "commercial_comparisons",
        "news",
    ],
)
def test_whole_report_reentry_keeps_prefix_and_one_product(start: str) -> None:
    h = Harness(start=start)
    before = h.state.checkpoint
    result = asyncio.run(h.run_report())
    assert result is None and h.success == 1
    assert h.state.checkpoint.completed[: len(before.completed)] == before.completed
    assert h.state.checkpoint.execution_deadline == before.execution_deadline
    assert h.state.attempt.attempt_id == h.product.attempt.attempt_id
    names = tuple(p.phase for p in before.inventory.phases)
    remaining = names[names.index(start) :]
    for name in ("commercial_target", "commercial_comparisons"):
        assert h.calls.count("collect:" + name) == int(name in remaining)
    assert h.calls.count("generate") == int(start in {"commercial_target", "research"})
    assert h.calls.count("prepare") == int(
        start in {"commercial_target", "research", "competition_collection"}
    )
    assert (
        h.calls.count("news")
        == h.calls.count("analyze")
        == h.calls.count("finish")
        == 1
    )


@pytest.mark.parametrize("boundary", ["commercial_target", "commercial_comparisons"])
def test_commercial_pause_returns_without_further_protected_work(boundary: str) -> None:
    h = Harness(pause_after=boundary)
    result = asyncio.run(h.run_report())
    assert isinstance(result, ProductPhaseProgress) and result.awaiting_authentication
    result.require_authentication_pause(h.claim, h.plan)
    assert h.fenced and h.calls[-1] == boundary and h.success == 0
    assert "analyze" not in h.calls and "finish" not in h.calls


@pytest.mark.parametrize("start", ["commercial_target", "commercial_comparisons"])
def test_uncertain_commercial_result_cannot_advance(start: str) -> None:
    h = Harness(start=start)
    original = h.state
    h.commercial.execute.side_effect = ResearchCostUncertain()
    with pytest.raises(ResearchCostUncertain):
        asyncio.run(h.run_report())
    assert h.state == original and h.success == 0
    assert h.commercial.execute.await_count == 1
    assert not any(c in h.calls for c in ("generate", "prepare", "news", "analyze"))


def test_resumed_root_with_dispatched_model_is_not_restarted() -> None:
    h = Harness(start="research")
    journal = h.state.attempt.dispatch("extraction", h.plan.created_at)
    h.state = replace(h.state, attempt=journal)
    h.product = replace(h.product, attempt=journal)
    with pytest.raises(PersistenceConflictError):
        asyncio.run(h.run_report())
    h.generate.assert_not_awaited()
    assert h.success == 0


def test_wrong_saved_commercial_reference_does_not_reach_next_phase() -> None:
    h = Harness()
    value = Mock(spec=GamalyticPhaseResult)
    value.sha256 = "f" * 64
    value.binding = Mock()
    value.binding.preview.operation_id = h.plan.attempt_id
    h.commercial.execute.side_effect = None
    h.commercial.execute.return_value = value
    with pytest.raises(PersistenceConflictError):
        asyncio.run(h.run_report())
    h.generate.assert_not_awaited()
    assert h.success == 0
