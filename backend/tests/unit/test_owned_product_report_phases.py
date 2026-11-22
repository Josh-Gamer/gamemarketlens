"""Whole C routing uses typed phase receipts; SQL custody is tested separately."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock

import pytest

from game_market_intel.daily_product_usage import (
    ProductAttempt,
    ProductStage,
    VerifiedOriginalLanguage,
)
from game_market_intel.product_job_checkpoint import (
    CompletedProductPhase,
    ProductJobCheckpoint,
    ProductPhaseClock,
    ProductPhaseReference,
)
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_commands import ReportJobCommand
from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_product_phase import ProductPhaseProgress
from game_market_intel.services.owned_product_report_phases import (
    OwnedProductReportPhases,
)
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.product_accounting_pause import ProductAccountingPause
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError

if TYPE_CHECKING:
    from test_owned_product_source_phases import Harness as Sources
else:
    from tests.unit.test_owned_product_source_phases import Harness as Sources


class Harness(Sources):
    def __init__(
        self,
        *,
        language: bool = False,
        native: bool = False,
        partial: bool = False,
        original_only: bool = False,
        start: str = "research",
        absence: bool = False,
        pause_after: str | None = None,
    ) -> None:
        super().__init__(
            original_only=original_only,
            start=start,
            absence=absence,
            pause_after=pause_after,
        )
        self.native, self.partial = native, partial
        if language:
            assert self.state.checkpoint.next_phase == "strategy"
            self.plan = AutomaticResearchPlan.model_validate_json(
                self.plan.model_copy(
                    update=dict(
                        translation_cost=self.plan.root_cost.model_copy(
                            update=dict(translation_output=512)
                        )
                    )
                ).model_dump_json()
            )
            attempt = ProductAttempt.model_validate_json(
                self.state.attempt.model_copy(
                    update=dict(
                        stages=(*self.state.attempt.stages, self.plan.stages[-1]),
                        expires_at=self.plan.deadline_at,
                        execution_budget=self.plan.budget,
                    )
                ).model_dump_json()
            )
            quote = ProductJobQuote.automatic(self.plan)
            checkpoint = ProductJobCheckpoint.model_validate_json(
                self.state.checkpoint.model_copy(
                    update=dict(
                        plan_sha256=self.plan.sha256,
                        quote_sha256=quote.sha256,
                        inventory=ProductJobPhaseInventory.automatic(self.plan),
                        execution_deadline=self.plan.deadline_at,
                    )
                ).model_dump_json()
            )
            command = self.claim.stored.command
            assert isinstance(command, ReportJobCommand)
            self.claim = replace(
                self.claim,
                quote=quote,
                stored=self.claim.stored.model_copy(
                    update=dict(
                        command=command.model_copy(update=dict(report_language="zh-CN"))
                    )
                ),
            )
            self.state = ProductPhaseProgress(self.plan, attempt, checkpoint)
            self.product = replace(
                self.product, automatic_plan=self.plan, attempt=attempt
            )
        self.phases.advance.side_effect = self.advance_report
        self.competition.execute = AsyncMock(side_effect=self.analyze)
        self.completion = Mock(spec=OwnedProductCompletionService)
        self.completion.prepare_original_language.side_effect = self.native_receipt
        self.completion.finish.side_effect = self.finish
        self.artwork = AsyncMock(side_effect=self.saved)
        self.translation = AsyncMock(side_effect=self.translate)
        self.report = OwnedProductReportPhases(
            self.phases,
            self.service,
            self.competition,
            self.completion,
            InlineResearchReportExecutor(),
        )
        self.success = 0

    def settle(self, stages: tuple[ProductStage, ...]) -> None:
        current = self.state.checkpoint.current
        assert current is not None
        attempt = self.state.attempt
        for name in stages:
            attempt = attempt.dispatch(name, current.started_at).settle(
                name, 1, current.started_at
            )
        self.state = replace(self.state, attempt=attempt)

    async def analyze(self, *args: object, **kwargs: object) -> None:
        self.calls.append("analyze")
        assert kwargs["quote"] == self.claim.quote
        assert args[0] == replace(
            self.product,
            attempt=self.state.attempt,
            resumed=True,
            collection_run_id=self.product.collection_run_id or self.captured.run_id,
        )
        self.settle(("strategic_synthesis", "strategic_review"))

    def advance_report(
        self, claim: ProductJobClaim, before: ProductPhaseProgress, action: str
    ) -> ProductPhaseProgress:
        if action == "enter" and before.checkpoint.next_phase in {
            "strategy",
            "translation",
        }:
            self.check()
            assert claim == self.claim and before == self.state
            assert before.checkpoint.current is None
            self.calls.append(action)
            row = before.checkpoint.inventory.phases[len(before.checkpoint.completed)]
            started = before.checkpoint.completed[-1].completed_at + timedelta(
                seconds=1
            )
            checkpoint = ProductJobCheckpoint.model_validate(
                {
                    **before.checkpoint.model_dump(),
                    "current": ProductPhaseClock(
                        phase=row.phase,
                        started_at=started,
                        deadline_at=started + timedelta(seconds=row.seconds),
                    ),
                }
            )
            self.state = replace(before, checkpoint=checkpoint)
            return self.state
        if action not in {"strategy", "translation"}:
            return super().advance(claim, before, action)
        self.check()
        assert claim == self.claim and before == self.state
        self.calls.append(action)
        clock = before.checkpoint.current
        original = before.attempt.original
        assert clock is not None and original is not None
        ended = clock.started_at + timedelta(seconds=1)
        reference = ProductPhaseReference(
            kind="strategy" if action == "strategy" else "translation",
            report_id=original.report_id,
            content_sha256=original.content_sha256,
            operation_id=None if self.native else self.captured.run_id,
        )
        rows = (
            *before.checkpoint.completed,
            CompletedProductPhase(
                **clock.model_dump(), completed_at=ended, reference=reference
            ),
        )
        inventory = before.checkpoint.inventory.phases
        next_clock = (
            ProductPhaseClock(
                phase=inventory[len(rows)].phase,
                started_at=ended,
                deadline_at=ended + timedelta(seconds=inventory[len(rows)].seconds),
            )
            if len(rows) < len(inventory)
            else None
        )
        checkpoint = ProductJobCheckpoint.model_validate(
            {**before.checkpoint.model_dump(), "completed": rows, "current": next_clock}
        )
        self.state = replace(before, checkpoint=checkpoint)
        if self.pause_after == action:
            return self.pause(self.state)
        return self.state

    async def saved(self, product: ProductStart) -> None:
        self.calls.append("artwork")
        assert product.context == self.claim.context
        assert product.attempt.original == self.state.attempt.original
        original = product.attempt.original
        assert original is not None
        assert any(
            row.phase == "research"
            and isinstance(row.reference, ProductPhaseReference)
            and row.reference.report_id == original.report_id
            for row in self.state.checkpoint.completed
        )

    def native_receipt(
        self, context: ProductExecutionContext, language: str
    ) -> ProductAttempt | None:
        assert context == self.claim.context and language == "zh-CN"
        self.calls.append("native_check")
        if not self.native:
            return None
        current, original = self.state.checkpoint.current, self.state.attempt.original
        assert current is not None and original is not None
        value = self.state.attempt.accept_original_language(
            VerifiedOriginalLanguage(
                original=original, language="zh-CN", verified_at=current.started_at
            )
        )
        self.state = replace(self.state, attempt=value)
        return value

    async def translate(self, report: str, digest: str) -> None:
        self.calls.append("translate")
        original = self.state.attempt.original
        assert original is not None
        assert (report, digest) == (original.report_id, original.content_sha256)
        self.settle(("language",))

    def finish(self, context: ProductExecutionContext, language: str | None) -> None:
        assert context == self.claim.context
        assert self.state.checkpoint.next_phase is None
        assert language == ("zh-CN" if self.plan.translation_cost else None)
        self.calls.append("finish")
        if self.partial:
            raise PersistenceConflictError()
        self.success += 1

    async def run_report(
        self,
    ) -> ProductPhaseProgress | ProductAccountingPause | None:
        return await self.report.execute(
            self.claim,
            self.product,
            generate_original=self.generate,
            request_for=self.request,
            prepare_saved=self.artwork,
            translate=self.translation,
            client_factory=self.client,
            cancelled=lambda: self.stopped,
            check=self.check,
        )


@pytest.mark.parametrize("original_only", [False, True])
@pytest.mark.parametrize("absence", [False, True])
def test_source_gaps_continue_to_saved_strategy_and_completion(
    original_only: bool, absence: bool
) -> None:
    h = Harness(original_only=original_only, absence=absence)
    assert asyncio.run(h.run_report()) is None
    assert h.success == 1
    assert (
        h.calls.count("generate")
        == h.calls.count("news")
        == h.calls.count("analyze")
        == 1
    )
    h.artwork.assert_awaited_once()
    h.client.assert_not_called()


@pytest.mark.parametrize("native", [False, True])
@pytest.mark.parametrize("partial", [False, True])
def test_partial_analysis_still_finishes_language_without_false_success(
    native: bool, partial: bool
) -> None:
    h = Harness(start="strategy", language=True, native=native, partial=partial)
    original = h.state.attempt.original
    if partial:
        with pytest.raises(PersistenceConflictError):
            asyncio.run(h.run_report())
    else:
        assert asyncio.run(h.run_report()) is None
    assert h.success == int(not partial)
    assert h.state.attempt.original == original
    assert h.state.checkpoint.next_phase is None
    assert h.translation.await_count == int(not native)
    h.generate.assert_not_awaited()
    h.news.execute.assert_not_awaited()


@pytest.mark.parametrize("point", ["strategy", "translation", "final"])
def test_settled_prefix_reentry_never_replays_models(point: str) -> None:
    h = Harness(start="strategy", language=True)
    h.settle(("strategic_synthesis", "strategic_review"))
    if point != "strategy":
        h.advance_report(h.claim, h.state, "strategy")
        h.settle(("language",))
    if point == "final":
        h.advance_report(h.claim, h.state, "translation")
    h.product = replace(h.product, attempt=h.state.attempt)
    assert asyncio.run(h.run_report()) is None
    h.competition.execute.assert_not_awaited()
    assert h.translation.await_count == int(point == "strategy")
    h.generate.assert_not_awaited()
    h.news.execute.assert_not_awaited()


@pytest.mark.parametrize("boundary", ["research", "news", "strategy"])
def test_acknowledged_pause_returns_before_any_post_fence_work(boundary: str) -> None:
    h = Harness(
        start="strategy" if boundary == "strategy" else "research",
        language=boundary == "strategy",
        pause_after=boundary,
    )
    result = asyncio.run(h.run_report())
    assert isinstance(result, ProductPhaseProgress)
    result.require_authentication_pause(h.claim, h.plan)
    assert h.fenced and h.success == 0
    if boundary == "research":
        h.artwork.assert_not_awaited()
    h.translation.assert_not_awaited()
    h.completion.finish.assert_not_called()


@pytest.mark.parametrize("phase", ["strategy", "translation"])
def test_reauthenticated_model_phase_preserves_settled_prefix(phase: str) -> None:
    h = Harness(start="strategy", language=True)
    if phase == "translation":
        h.settle(("strategic_synthesis", "strategic_review"))
        h.advance_report(h.claim, h.state, "strategy")
    h.state = replace(
        h.state,
        checkpoint=h.state.checkpoint.model_copy(update=dict(current=None)),
    )
    h.product = replace(h.product, attempt=h.state.attempt)
    prefix = h.state.checkpoint.completed
    assert asyncio.run(h.run_report()) is None
    assert h.calls.count("enter") == 1 and h.success == 1
    assert h.state.checkpoint.completed[: len(prefix)] == prefix
    assert h.competition.execute.await_count == int(phase == "strategy")
    h.translation.assert_awaited_once()
    h.generate.assert_not_awaited()
    h.news.execute.assert_not_awaited()


@pytest.mark.parametrize("stage", ["analyze", "translate", "native_check"])
@pytest.mark.parametrize("error", [ResearchCostUncertain, asyncio.CancelledError])
def test_unknown_dispatch_or_commit_is_not_retried(
    stage: str, error: type[BaseException]
) -> None:
    h = Harness(start="strategy", language=True)
    target = {
        "analyze": h.competition.execute,
        "translate": h.translation,
        "native_check": h.completion.prepare_original_language,
    }[stage]
    target.side_effect = error()
    with pytest.raises(error):
        asyncio.run(h.run_report())
    assert target.call_count == 1
    h.completion.finish.assert_not_called()
    assert h.success == 0


def test_resumed_saved_original_binds_job_before_preparing_artwork_once() -> None:
    h = Harness(start="research")
    asyncio.run(h.generate_root())
    h.product = replace(h.product, attempt=h.state.attempt, resumed=True)
    assert asyncio.run(h.run_report()) is None
    h.generate.assert_not_awaited()
    h.artwork.assert_awaited_once()
    assert h.success == 1


@pytest.mark.parametrize("start", ["research", "news"])
def test_saved_artwork_runs_before_a_news_failure(start: str) -> None:
    h = Harness(start=start)
    h.news.execute.side_effect = PersistenceConflictError()
    with pytest.raises(PersistenceConflictError):
        asyncio.run(h.run_report())
    h.artwork.assert_awaited_once()
    assert h.artwork.await_args is not None
    assert h.artwork.await_args.args[0].attempt.original == h.captured.attempt.original
    h.translation.assert_not_awaited()
    h.completion.finish.assert_not_called()


def test_cancelled_or_unknown_model_stage_refuses_dispatch() -> None:
    h = Harness(start="strategy")
    h.stopped = True
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(h.run_report())
    assert not h.calls
    h.stopped = False
    current = h.state.checkpoint.current
    assert current is not None
    attempt = h.state.attempt.dispatch("strategic_synthesis", current.started_at)
    h.state = replace(h.state, attempt=attempt)
    h.product = replace(h.product, attempt=attempt)
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(h.run_report())
    h.competition.execute.assert_not_awaited()
    h.completion.finish.assert_not_called()
