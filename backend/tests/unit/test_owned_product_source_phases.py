"""C routing tests with typed custody; providers/SQL retain separate proofs."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING, cast
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_usage import ProductAttempt, VerifiedNewsAbsence
from game_market_intel.product_job_checkpoint import ProductPhaseClock
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.model_execution import (
    ProductModelExecutionRecorder,
)
from game_market_intel.services.news_publication import PublishedNewsPhase
from game_market_intel.services.owned_competition_collection import CollectedCompetition
from game_market_intel.services.owned_competition_product import (
    OwnedCompetitionProduct,
    PreparedCompetitionProduct,
)
from game_market_intel.services.owned_news_phase import OwnedNewsPhase
from game_market_intel.services.owned_product_phase import (
    OwnedProductPhase,
    ProductPhaseProgress,
)
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.owned_product_source_phases import (
    OwnedProductSourcePhases,
    ProductSourcesReady,
)
from game_market_intel.services.product_accounting_pause import ProductAccountingPause
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.storage.news_snapshot import StoredNewsSnapshot
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from tools.verification.strategy_fixtures import request_for

if TYPE_CHECKING:
    from test_automatic_strategy_phase import strategy_ready
    from test_product_job_start import prepared
else:
    from tests.unit.test_automatic_strategy_phase import strategy_ready
    from tests.unit.test_product_job_start import prepared


class Harness:
    def __init__(
        self,
        *,
        original_only: bool = False,
        start: str = "research",
        absence: bool = False,
        paused: bool = False,
        pause_after: str | None = None,
    ) -> None:
        captured, after_news, final, quote = strategy_ready(original_only)
        self.captured, self.plan = captured, captured.execution
        self.final = final
        self.claim, _ = prepared()
        self.claim = replace(
            self.claim,
            lease=self.claim.lease.model_copy(
                update=dict(
                    owner_user_id=self.plan.owner_user_id,
                    request_id=self.plan.attempt_id,
                    request_sha256=self.plan.request_sha256,
                )
            ),
            authorization=replace(
                self.claim.authorization, owner=self.plan.owner_user_id
            ),
            quote=quote,
        )
        if absence:
            assert captured.attempt.original is not None
            proof = VerifiedNewsAbsence(
                owner_user_id=self.plan.owner_user_id,
                attempt_id=self.plan.attempt_id,
                request_sha256=self.plan.request_sha256,
                execution_sha256=self.plan.sha256,
                news_plan_sha256="d" * 64,
                collection_sha256="e" * 64,
                original=captured.attempt.original,
                verified_at=final.completed[-1].completed_at,
            )
            after_news = captured.attempt.accept_news_absence(proof)
            tail = final.completed[-1]
            self.final = final.model_copy(
                update=dict(
                    completed=(
                        *final.completed[:-1],
                        tail.model_copy(
                            update=dict(
                                reference=tail.reference.model_copy(
                                    update=dict(kind="news_absence")
                                )
                            )
                        ),
                    )
                )
            )
        self.after_news = after_news
        stages = tuple(row.phase for row in final.inventory.phases)
        index = stages.index(start)
        initial = (
            ProductAttempt.model_validate(
                {
                    **captured.attempt.model_dump(),
                    "stages": self.plan.stages,
                    "original": None,
                }
            )
            if start == "research"
            else after_news
            if start == "strategy"
            else captured.attempt
        )
        self.state = self.at(index, initial)
        if paused:
            self.state = replace(
                self.state,
                checkpoint=self.state.checkpoint.model_copy(update=dict(current=None)),
            )
        self.product = ProductStart(
            initial,
            False,
            self.plan.model_plan,
            automatic_plan=self.plan,
            resumed=start != "research",
            collection_run_id=(
                captured.run_id
                if start == "strategy" or (original_only and start == "news")
                else None
            ),
        )
        self.calls: list[str] = []
        self.stopped = False
        self.fenced = False
        self.pause_after = pause_after
        self.phases = Mock(spec=OwnedProductPhase)
        self.phases.read.side_effect = self.read
        self.phases.advance.side_effect = self.advance
        self.competition = Mock(spec=OwnedCompetitionProduct)
        self.competition.prepare = AsyncMock(side_effect=self.collect)
        self.news = Mock(spec=OwnedNewsPhase)
        self.news.execute = AsyncMock(side_effect=self.publish_news)
        self.generate = AsyncMock(side_effect=self.generate_root)
        self.client = Mock(
            side_effect=AssertionError("Coordinator constructs no client")
        )
        self.service = OwnedProductSourcePhases(
            self.phases,
            self.competition,
            self.news,
            InlineResearchReportExecutor(),
        )

    def at(self, index: int, attempt: ProductAttempt) -> ProductPhaseProgress:
        final = self.final
        row = final.completed[index] if index < len(final.completed) else final.current
        assert row is not None
        checkpoint = final.model_copy(
            update=dict(
                completed=final.completed[:index],
                current=ProductPhaseClock(
                    phase=row.phase,
                    started_at=row.started_at,
                    deadline_at=row.deadline_at,
                ),
            )
        )
        return ProductPhaseProgress(self.plan, attempt, checkpoint)

    def check(self) -> None:
        assert not self.fenced, "No protected work after an acknowledged pause"

    def read(self, claim: ProductJobClaim) -> ProductPhaseProgress:
        assert claim == self.claim
        self.check()
        self.calls.append("read")
        return self.state

    def pause(self, value: ProductPhaseProgress) -> ProductPhaseProgress:
        self.fenced = True
        self.state = replace(
            value,
            checkpoint=value.checkpoint.model_copy(update=dict(current=None)),
            released_worker=(self.claim.lease.worker_id, self.claim.lease.fence),
        )
        return self.state

    def advance(
        self, claim: ProductJobClaim, before: ProductPhaseProgress, action: str
    ) -> ProductPhaseProgress:
        self.check()
        assert claim == self.claim and before == self.state
        self.calls.append(action)
        index = len(before.checkpoint.completed) + (action != "enter")
        self.state = self.at(index, before.attempt)
        return self.pause(self.state) if self.pause_after == action else self.state

    async def generate_root(self) -> tuple[str, str]:
        self.calls.append("generate")
        self.state = replace(self.state, attempt=self.captured.attempt)
        original = self.captured.attempt.original
        assert original is not None
        return original.report_id, original.content_sha256

    def request(self, product: ProductStart, report: str) -> CompetitionRequest:
        assert product.attempt == self.state.attempt
        assert product.context == self.claim.context and product.resumed
        assert report == self.captured.target.original_report_id
        return CompetitionRequest.model_validate(
            {
                **request_for(
                    (self.captured.original_bytes,), self.plan.created_at
                ).model_dump(),
                "maximum_comparisons": self.plan.policy.maximum_comparisons,
                "history_days": self.plan.policy.history_days,
            }
        )

    async def collect(
        self,
        product: ProductStart,
        report_id: str,
        request: CompetitionRequest,
        **_: object,
    ) -> PreparedCompetitionProduct:
        self.calls.append("prepare")
        captured = self.captured
        return PreparedCompetitionProduct(
            report_id,
            ResearchCostOperation(
                captured.run_id,
                product.context.owner_user_id,
                self.plan.model_plan.cost,
                authorization=self.claim.authorization,
                execution=Mock(spec=ProductModelExecutionRecorder),
                product=product.context,
            ),
            request,
            self.plan,
            captured.target,
            (
                CollectedCompetition(captured.bundle, captured.collection)
                if captured.collection is not None and captured.bundle is not None
                else None
            ),
        )

    async def publish_news(self, *_: object, **__: object) -> PublishedNewsPhase:
        self.calls.append("news")
        self.state = ProductPhaseProgress(self.plan, self.after_news, self.final)
        if self.pause_after == "news":
            self.pause(self.state)
        return PublishedNewsPhase(cast(StoredNewsSnapshot, Mock()), self.state)

    async def run(
        self,
    ) -> ProductSourcesReady | ProductPhaseProgress | ProductAccountingPause:
        return await self.service.execute(
            self.claim,
            self.product,
            generate_original=self.generate,
            request_for=self.request,
            client_factory=self.client,
            cancelled=lambda: self.stopped,
            check=self.check,
        )


@pytest.mark.parametrize("original_only", [False, True])
@pytest.mark.parametrize("absence", [False, True])
def test_root_optional_b_and_known_c_outcome_keep_one_product(
    original_only: bool, absence: bool
) -> None:
    h = Harness(original_only=original_only, absence=absence)
    result = asyncio.run(h.run())
    assert isinstance(result, ProductSourcesReady)
    assert result.progress.checkpoint == h.final
    assert result.product.context == h.product.context
    assert result.product.automatic_plan == h.plan
    assert result.product.collection_run_id == h.captured.run_id
    assert result.product.attempt == h.after_news
    assert result.product.attempt.original == h.captured.attempt.original
    assert result.product.resumed and not result.product.attempt.successful_report
    assert not result.product.attempt.result
    assert (
        h.calls.count("generate")
        == h.calls.count("prepare")
        == h.calls.count("news")
        == 1
    )
    assert h.calls.count("competition_collection") == int(not original_only)
    h.client.assert_not_called()


@pytest.mark.parametrize("original_only", [False, True])
@pytest.mark.parametrize("start", ["news", "strategy"])
def test_recovered_source_prefix_is_not_recollected(
    original_only: bool, start: str
) -> None:
    h = Harness(original_only=original_only, start=start)
    result = asyncio.run(h.run())
    assert isinstance(result, ProductSourcesReady)
    h.generate.assert_not_awaited()
    assert h.calls.count("prepare") == int(original_only and start == "news")
    assert h.calls.count("news") == int(start == "news")
    if original_only and start == "news":
        assert (
            h.competition.prepare.await_args.args[0].collection_run_id
            == h.captured.run_id
        )
    assert result.product.collection_run_id == h.captured.run_id


@pytest.mark.parametrize("original_only", [False, True])
def test_reauthentication_enters_only_the_saved_next_phase(original_only: bool) -> None:
    h = Harness(original_only=original_only, start="news", paused=True)
    result = asyncio.run(h.run())
    assert isinstance(result, ProductSourcesReady)
    assert h.calls[:2] == ["read", "enter"]
    assert h.product.automatic_plan is not None
    assert result.progress.execution.deadline_at == h.product.automatic_plan.deadline_at
    h.generate.assert_not_awaited()


@pytest.mark.parametrize("boundary", ["research", "competition_collection", "news"])
def test_acknowledged_pause_has_no_post_fence_read_or_dispatch(boundary: str) -> None:
    h = Harness(pause_after=boundary)
    result = asyncio.run(h.run())
    assert isinstance(result, ProductPhaseProgress)
    result.require_authentication_pause(h.claim, h.plan)
    assert h.fenced and not result.attempt.successful_report
    if boundary == "research":
        h.competition.prepare.assert_not_awaited()
    if boundary != "news":
        h.news.execute.assert_not_awaited()


@pytest.mark.parametrize("stage", ["root", "collection", "news"])
@pytest.mark.parametrize(
    "failure",
    [ResearchCostUncertain, SessionAuthorizationRequired, asyncio.CancelledError],
)
def test_safety_or_unacknowledged_failure_never_advances_or_retries(
    stage: str, failure: type[BaseException]
) -> None:
    h = Harness()
    target = {
        "root": h.generate,
        "collection": h.competition.prepare,
        "news": h.news.execute,
    }[stage]
    target.side_effect = failure()
    with pytest.raises(failure):
        asyncio.run(h.run())
    target.assert_awaited_once()
    h.client.assert_not_called()
    if stage == "root":
        h.phases.advance.assert_not_called()
        h.competition.prepare.assert_not_awaited()
    if stage != "news":
        h.news.execute.assert_not_awaited()
    else:
        assert "strategy" not in h.calls


def test_cancellation_before_entry_does_no_work() -> None:
    h = Harness()
    h.stopped = True
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(h.run())
    assert not h.calls


@pytest.mark.parametrize(
    "mismatch", ["original", "operation", "attempt", "pause", "history"]
)
def test_changed_saved_binding_or_unacknowledged_pause_is_refused(
    mismatch: str,
) -> None:
    h = Harness()
    if mismatch == "original":
        generate = h.generate_root

        async def changed_root() -> tuple[str, str]:
            report, _digest = await generate()
            return report, "a" * 64

        h.generate.side_effect = changed_root
    elif mismatch == "operation":
        h = Harness(start="strategy")
        h.product = replace(h.product, collection_run_id=UUID(int=123))
    elif mismatch == "attempt":
        h = Harness(start="news")
        h.product = replace(h.product, attempt=h.after_news)
    else:
        publish = h.publish_news

        async def changed_news(*args: object, **kwargs: object) -> PublishedNewsPhase:
            result = await publish(*args, **kwargs)
            progress = result.progress
            if mismatch == "pause":
                checkpoint = progress.checkpoint.model_copy(update=dict(current=None))
            else:
                checkpoint = progress.checkpoint.model_copy(
                    update=dict(plan_sha256="f" * 64)
                )
            return replace(result, progress=replace(progress, checkpoint=checkpoint))

        h.news.execute.side_effect = changed_news
    with pytest.raises((PersistenceConflictError, ValueError)):
        asyncio.run(h.run())
    h.client.assert_not_called()
