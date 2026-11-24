"""Compose the existing C source and saved-model owners under one worker lease.

No retries or alternative evidence path live here. Current SQL phase custody
owns dispatch; canonical completion owns success. Runtime installation remains
separate from this injected coordinator.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import replace

from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_commands import ReportJobCommand
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.cost_provider import ProviderResponseMetadata
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.services.owned_competition_product import OwnedCompetitionProduct
from game_market_intel.services.owned_product_completion import (
    OwnedProductCompletionService,
)
from game_market_intel.services.owned_product_phase import (
    OwnedProductPhase,
    PhaseAction,
    ProductPhaseProgress,
)
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.owned_product_source_phases import (
    OwnedProductSourcePhases,
    ProductSourcesReady,
)
from game_market_intel.services.product_accounting_pause import ProductAccountingPause
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError


class OwnedProductReportPhases:
    def __init__(
        self,
        phases: OwnedProductPhase,
        sources: OwnedProductSourcePhases,
        competition: OwnedCompetitionProduct,
        completion: OwnedProductCompletionService,
        executor: ResearchReportSyncExecutor,
    ) -> None:
        self._phases, self._sources = phases, sources
        self._competition, self._completion = competition, completion
        self._executor = executor

    async def execute(
        self,
        claim: ProductJobClaim,
        product: ProductStart,
        *,
        generate_original: Callable[[], Awaitable[tuple[str, str]]],
        recover_original: Callable[[], Awaitable[tuple[str, str]]] | None = None,
        request_for: Callable[[ProductStart, str], CompetitionRequest],
        prepare_saved: Callable[[ProductStart], Awaitable[None]],
        translate: Callable[[str, str], Awaitable[None]],
        client_factory: Callable[[], OpenAIClient],
        cancelled: Callable[[], bool],
        check: Callable[[], None],
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
    ) -> ProductPhaseProgress | ProductAccountingPause | None:
        execution, command = product.automatic_plan, claim.stored.command
        if (
            execution is None
            or execution.version
            not in {
                "automatic-research-plan-v5",
                "automatic-research-plan-v6",
                "automatic-research-plan-v7",
            }
            or not isinstance(command, ReportJobCommand)
            or product.replayed
            or product.context != claim.context
            or product.strategy_plan != execution.model_plan
            or product.competition_authority is not None
            or (command.report_language is None) != (execution.translation_cost is None)
        ):
            raise ResearchCostUnavailable()

        def active() -> None:
            if cancelled():
                raise ResearchCostUnavailable()
            check()

        def bound(value: ProductPhaseProgress) -> None:
            if (
                type(value) is not ProductPhaseProgress
                or value.execution != execution
                or value.attempt.closed_at is not None
                or value.attempt.result is not None
            ):
                raise PersistenceConflictError()
            value.checkpoint.require_bound(
                claim.context, claim.quote, execution, value.attempt
            )

        async def read() -> ProductPhaseProgress:
            active()
            value = await self._executor.run(lambda: self._phases.read(claim))
            bound(value)
            if value.released_worker is not None:
                raise PersistenceConflictError()
            active()
            return value

        async def advance(
            before: ProductPhaseProgress, action: PhaseAction
        ) -> ProductPhaseProgress:
            active()
            after = await self._executor.run(
                lambda: self._phases.advance(claim, before, action)
            )
            bound(after)
            after.checkpoint.require_continuation(before.checkpoint)
            if (
                after.attempt != before.attempt
                or len(after.checkpoint.completed)
                != len(before.checkpoint.completed) + (action != "enter")
                or (
                    action == "enter"
                    and (
                        after.checkpoint.current is None
                        or after.checkpoint.current.phase
                        != before.checkpoint.next_phase
                    )
                )
            ):
                raise PersistenceConflictError()
            if after.awaiting_authentication:
                after.require_authentication_pause(claim, execution)
            elif after.released_worker is not None:
                raise PersistenceConflictError()
            else:
                active()
            return after

        async def refresh(before: ProductPhaseProgress) -> ProductPhaseProgress:
            after = await read()
            if (
                after.checkpoint != before.checkpoint
                or after.attempt.original != before.attempt.original
            ):
                raise PersistenceConflictError()
            return after

        progress = await read()
        if progress.attempt != product.attempt:
            raise PersistenceConflictError()
        has_source_work = progress.checkpoint.next_phase in {
            "commercial_target",
            "research",
            "competition_collection",
            "commercial_comparisons",
            "news",
        }
        if has_source_work:
            ready = await self._sources.execute(
                claim,
                product,
                generate_original=generate_original,
                recover_original=recover_original,
                prepare_saved=prepare_saved,
                request_for=request_for,
                client_factory=client_factory,
                cancelled=cancelled,
                check=active,
                on_response=on_response,
            )
            if isinstance(ready, ProductAccountingPause):
                ready.require_pause(claim, execution)
                return ready
            if isinstance(ready, ProductPhaseProgress):
                ready.require_authentication_pause(claim, execution)
                return ready
            if type(ready) is not ProductSourcesReady:
                raise PersistenceConflictError()
            progress, product = ready.progress, ready.product
            bound(progress)
            if (
                product.context != claim.context
                or product.attempt != progress.attempt
                or product.automatic_plan != execution
                or product.strategy_plan != execution.model_plan
                or product.competition_authority is not None
            ):
                raise PersistenceConflictError()
        if progress.awaiting_authentication:
            progress = await advance(progress, "enter")

        original = progress.attempt.original
        if original is None:
            raise PersistenceConflictError()
        product = replace(product, attempt=progress.attempt, resumed=True)
        # A worker resuming directly at analysis/publication missed the source
        # callback. The saved claim prevents a second supplier preparation.
        active()
        if not has_source_work:
            await prepare_saved(product)
            active()

        if progress.checkpoint.next_phase == "strategy":
            if product.collection_run_id is None:
                raise PersistenceConflictError()
            states = tuple(
                row.state
                for row in progress.attempt.stages
                if row.stage in {"strategic_synthesis", "strategic_review"}
            )
            interrupted = (
                progress.checkpoint.completed[-1].reference.kind == "news_output_limit"
            )
            if interrupted:
                if states != ("planned", "planned"):
                    raise PersistenceConflictError()
            elif states == ("planned", "planned"):
                request = await self._executor.run(
                    lambda: request_for(product, original.report_id)
                )
                active()
                await self._competition.execute(
                    product,
                    original.report_id,
                    request,
                    client_factory=client_factory,
                    cancelled=cancelled,
                    on_response=on_response,
                    quote=claim.quote,
                )
            elif states != ("settled", "settled"):
                # In-flight/unknown work is not a retryable missing result.
                raise ResearchCostUnavailable()
            progress = await refresh(progress)
            progress = await advance(progress, "strategy")
            if progress.awaiting_authentication:
                return progress

        if progress.checkpoint.next_phase == "translation":
            language = command.report_language
            if language is None:
                raise PersistenceConflictError()
            stage = next(s for s in progress.attempt.stages if s.stage == "language")
            if stage.state == "planned":
                active()
                if (
                    progress.checkpoint.completed[-1].reference.kind
                    == "strategy_omitted"
                ):
                    if any(
                        not charge.resolved
                        for charge in progress.attempt.source_charges
                    ):
                        raise ResearchCostUnavailable()
                    native = await self._executor.run(
                        lambda: self._completion.prepare_original_language(
                            claim.context,
                            language,
                            interrupted_checkpoint=progress.checkpoint,
                        )
                    )
                else:
                    native = await self._executor.run(
                        lambda: self._completion.prepare_original_language(
                            claim.context, language
                        )
                    )
                active()
                if native is None:
                    await translate(original.report_id, original.content_sha256)
            elif stage.state not in {"settled", "native_language"}:
                raise ResearchCostUnavailable()
            progress = await refresh(progress)
            progress = await advance(progress, "translation")
            if progress.awaiting_authentication:
                raise PersistenceConflictError()

        if (
            progress.checkpoint.current is not None
            or progress.checkpoint.next_phase is not None
        ):
            raise PersistenceConflictError()
        active()
        if progress.attempt.review_output_limit_sha256 is not None:
            # The verified translation handoff already sealed the edition. The
            # worker closes the interrupted report without claiming full success.
            return None
        # Canonical saved-result validation owns full success.
        await self._executor.run(
            lambda: self._completion.finish(claim.context, command.report_language)
        )
        return None
