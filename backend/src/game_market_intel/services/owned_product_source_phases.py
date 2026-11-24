"""Advance root/B/C sources from owned checkpoints without replaying providers.

This coordinator is not installed in the live worker. Its result is a prepared
strategy boundary, not a completed report. Collection owners classify ordinary
source failures; unknown commits, fees, cancellation and lost authority propagate.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace

from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_commands import ReportJobCommand
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.cost_provider import (
    NewsReviewOutputLimit,
    ProviderResponseMetadata,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.root_response_replay import (
    recoverable_root_stages,
)
from game_market_intel.services.owned_commercial_phase import OwnedCommercialPhase
from game_market_intel.services.owned_competition_product import OwnedCompetitionProduct
from game_market_intel.services.owned_news_phase import OwnedNewsPhase
from game_market_intel.services.owned_product_phase import (
    OwnedProductPhase,
    ProductPhaseProgress,
)
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.product_accounting_pause import ProductAccountingPause
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError


@dataclass(frozen=True, slots=True, repr=False)
class ProductSourcesReady:
    """Exact post-C custody to reopen strategy; no model permission or success."""

    progress: ProductPhaseProgress
    product: ProductStart


class OwnedProductSourcePhases:
    def __init__(
        self,
        phases: OwnedProductPhase,
        competition: OwnedCompetitionProduct,
        news: OwnedNewsPhase,
        executor: ResearchReportSyncExecutor,
        *,
        commercial: OwnedCommercialPhase | None = None,
        interrupted_event_review: bool = False,
        refresh_site: Callable[
            [ProductJobClaim, ProductPhaseProgress, Callable[[], None]], Awaitable[None]
        ]
        | None = None,
    ) -> None:
        self._phases, self._competition = phases, competition
        self._news, self._executor = news, executor
        self._commercial = commercial
        self._interrupted_event_review = interrupted_event_review
        self._refresh_site = refresh_site

    async def execute(
        self,
        claim: ProductJobClaim,
        product: ProductStart,
        *,
        generate_original: Callable[[], Awaitable[tuple[str, str]]],
        recover_original: Callable[[], Awaitable[tuple[str, str]]] | None = None,
        request_for: Callable[[ProductStart, str], CompetitionRequest],
        client_factory: Callable[[], OpenAIClient],
        cancelled: Callable[[], bool],
        check: Callable[[], None],
        prepare_saved: Callable[[ProductStart], Awaitable[None]] | None = None,
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
    ) -> ProductSourcesReady | ProductPhaseProgress | ProductAccountingPause:
        execution = product.automatic_plan
        if (
            execution is None
            or execution.version
            not in {
                "automatic-research-plan-v5",
                "automatic-research-plan-v6",
                "automatic-research-plan-v7",
            }
            or (
                execution.version
                in {"automatic-research-plan-v6", "automatic-research-plan-v7"}
                and self._commercial is None
            )
            or not isinstance(claim.stored.command, ReportJobCommand)
            or product.replayed
            or product.attempt.closed_at is not None
            or product.attempt.result is not None
            or product.context != claim.context
            or product.strategy_plan != execution.model_plan
            or product.competition_authority is not None
        ):
            raise ResearchCostUnavailable()

        def active() -> None:
            if cancelled():
                raise ResearchCostUnavailable()
            check()

        def bound(progress: ProductPhaseProgress) -> None:
            if (
                type(progress) is not ProductPhaseProgress
                or progress.execution != execution
                or progress.attempt.closed_at is not None
                or progress.attempt.result is not None
            ):
                raise PersistenceConflictError()
            progress.checkpoint.require_bound(
                claim.context, claim.quote, execution, progress.attempt
            )

        async def read() -> ProductPhaseProgress:
            active()
            value = await self._executor.run(lambda: self._phases.read(claim))
            bound(value)
            if value.released_worker is not None:
                # A read cannot create an acknowledged pause for this worker.
                raise PersistenceConflictError()
            active()
            return value

        def continued(
            before: ProductPhaseProgress,
            after: ProductPhaseProgress,
            *,
            entered: bool = False,
        ) -> None:
            bound(after)
            after.checkpoint.require_continuation(before.checkpoint)
            if (
                len(after.checkpoint.completed)
                != len(before.checkpoint.completed) + (not entered)
                or (
                    before.attempt.original is not None
                    and after.attempt.original != before.attempt.original
                )
                or (
                    entered
                    and (
                        after.checkpoint.current is None
                        or after.checkpoint.current.phase
                        != before.checkpoint.next_phase
                    )
                )
            ):
                raise PersistenceConflictError()
            if after.awaiting_authentication:
                # No post-fence read or check: only the acknowledged writer's
                # receipt may pause the enclosing worker without closing it.
                after.require_authentication_pause(claim, execution)
            elif after.released_worker is not None:
                raise PersistenceConflictError()
            else:
                active()

        progress = await read()
        if progress.attempt != product.attempt:
            raise PersistenceConflictError()
        if progress.awaiting_authentication:
            entered = await self._executor.run(
                lambda: self._phases.advance(claim, progress, "enter")
            )
            continued(progress, entered, entered=True)
            progress = entered

        # The research handoff binds the saved report ID to the worker's job.
        # A crash can leave an original saved before that handoff commits.
        if (
            prepare_saved is not None
            and progress.attempt.original is not None
            and any(row.phase == "research" for row in progress.checkpoint.completed)
        ):
            await prepare_saved(
                replace(product, attempt=progress.attempt, resumed=True)
            )
            active()

        run_id = product.collection_run_id
        # At most target, root, B, comparisons, news and strategy entry.
        # Each turn consumes one saved phase; never retry a provider or extend
        # the execution deadline to obtain a successful source result.
        for _ in range(6):
            active()
            phase = progress.checkpoint.current
            if phase is None:
                raise PersistenceConflictError()
            if phase.phase in {"commercial_target", "commercial_comparisons"}:
                if self._commercial is None:
                    raise ResearchCostUnavailable()
                result = await self._commercial.execute(
                    claim, progress, cancelled=cancelled, check=active
                )
                active()
                latest = await read()
                if latest != progress:
                    raise PersistenceConflictError()
                after = await self._executor.run(
                    lambda: self._phases.advance(claim, latest, phase.phase)
                )
                continued(latest, after)
                reference = after.checkpoint.completed[-1].reference
                if (
                    reference.kind != phase.phase
                    or reference.content_sha256 != result.sha256
                    or reference.operation_id != result.binding.preview.operation_id
                ):
                    raise PersistenceConflictError()
                if after.awaiting_authentication:
                    return after
                progress = after
                continue
            original = progress.attempt.original
            if phase.phase == "research":
                generated = None
                if original is None:
                    if product.resumed and (
                        execution.version
                        not in {
                            "automatic-research-plan-v6",
                            "automatic-research-plan-v7",
                        }
                        or tuple(p.phase for p in progress.checkpoint.completed)
                        != ("commercial_target",)
                    ):
                        raise PersistenceConflictError()
                    if product.resumed and any(
                        s.state != "planned" for s in progress.attempt.stages
                    ):
                        if (
                            recover_original is None
                            or recoverable_root_stages(progress.attempt, claim.stored)
                            is None
                        ):
                            raise PersistenceConflictError()
                        generated = await recover_original()
                    else:
                        generated = await generate_original()
                latest = await read()
                if latest.checkpoint != progress.checkpoint:
                    raise PersistenceConflictError()
                saved = latest.attempt.original
                if saved is None or (
                    generated is not None
                    and generated != (saved.report_id, saved.content_sha256)
                ):
                    raise PersistenceConflictError()
                web = execution.policy.official_web
                if web is not None and web.origin_refresh:
                    if self._refresh_site is None:
                        raise PersistenceConflictError()
                    await self._refresh_site(claim, latest, active)
                    active()
                after = await self._executor.run(
                    lambda: self._phases.advance(claim, latest, "research")
                )
                continued(latest, after)
                if after.awaiting_authentication:
                    return after
                if prepare_saved is not None:
                    await prepare_saved(
                        replace(product, attempt=after.attempt, resumed=True)
                    )
                    active()
                progress = after
                continue

            if original is None:
                raise PersistenceConflictError()
            prior_collection = next(
                (
                    row.reference.operation_id
                    for row in progress.checkpoint.completed
                    if row.phase == "competition_collection"
                ),
                None,
            )
            if prior_collection is not None:
                if run_id is not None and run_id != prior_collection:
                    raise PersistenceConflictError()
                run_id = prior_collection

            if phase.phase == "strategy":
                if (
                    run_id is None
                    or not progress.checkpoint.completed
                    or progress.checkpoint.completed[-1].phase != "news"
                ):
                    raise PersistenceConflictError()
                return ProductSourcesReady(
                    progress,
                    replace(
                        product,
                        attempt=progress.attempt,
                        resumed=True,
                        collection_run_id=run_id,
                    ),
                )
            if phase.phase not in {"competition_collection", "news"}:
                raise PersistenceConflictError()

            has_collection = any(
                row.phase == "competition_collection"
                for row in progress.checkpoint.inventory.phases
            )
            if phase.phase == "competition_collection" or not has_collection:
                current = replace(
                    product,
                    attempt=progress.attempt,
                    resumed=True,
                    collection_run_id=run_id,
                )
                request = await self._executor.run(
                    lambda: request_for(current, original.report_id)
                )
                active()
                prepared = await self._competition.prepare(
                    current,
                    original.report_id,
                    request,
                    cancelled=cancelled,
                )
                active()
                if (
                    prepared.execution != execution
                    or prepared.operation.product != claim.context
                    or prepared.report_id != original.report_id
                    or prepared.target is None
                    or (prepared.collected is not None) != has_collection
                    or (prepared.target.plan is not None) != has_collection
                    or (
                        run_id is not None and prepared.operation.operation_id != run_id
                    )
                ):
                    raise PersistenceConflictError()
                run_id = prepared.operation.operation_id
                if phase.phase == "competition_collection":
                    latest = await read()
                    if (
                        latest.checkpoint != progress.checkpoint
                        or latest.attempt != progress.attempt
                    ):
                        raise PersistenceConflictError()
                    after = await self._executor.run(
                        lambda: self._phases.advance(
                            claim, latest, "competition_collection"
                        )
                    )
                    continued(latest, after)
                    if after.awaiting_authentication:
                        return after
                    progress = after
                    continue
            if run_id is None:
                raise PersistenceConflictError()
            news_states = tuple(
                s.state
                for s in progress.attempt.stages
                if s.stage in {"news_research", "news_review"}
            )
            if news_states == ("settled", "settled"):
                # A restarted worker must verify the committed output or exact
                # interruption. Never dispatch either settled model stage again.
                after = await self._executor.run(
                    lambda: self._phases.advance(claim, progress, "news")
                )
            else:
                try:
                    published = await self._news.execute(
                        execution,
                        claim.quote,
                        client_factory=client_factory,
                        cancelled=cancelled,
                        check=active,
                        on_response=on_response,
                    )
                except NewsReviewOutputLimit:
                    if not self._interrupted_event_review:
                        raise
                    latest = await read()
                    if latest.checkpoint != progress.checkpoint:
                        raise PersistenceConflictError() from None
                    after = await self._executor.run(
                        lambda: self._phases.advance(claim, latest, "news")
                    )
                    if (
                        after.checkpoint.completed[-1].reference.kind
                        != "news_output_limit"
                    ):
                        raise PersistenceConflictError()
                else:
                    if isinstance(published, ProductAccountingPause):
                        published.require_pause(claim, execution)
                        return published
                    after = published.progress
            continued(progress, after)
            if (
                after.checkpoint.completed[-1].phase != "news"
                or after.checkpoint.next_phase != "strategy"
            ):
                raise PersistenceConflictError()
            if after.awaiting_authentication:
                return after
            progress = after
        raise PersistenceConflictError()
