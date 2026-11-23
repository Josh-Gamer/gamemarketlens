"""Owned C phase: retained sources, metered roles, then atomic publication.

Construction grants no runtime route or catalog admission. The existing worker
must enter the persisted news phase before calling this service. Every source
and model remains bound to that worker, account and original product request.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID, uuid5

import httpx

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.automatic_news_phase import prepare_news_phase
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import ProviderResponseMetadata
from game_market_intel.research_reports.event_model_input import PreparedEventInput
from game_market_intel.research_reports.news_agents import generate_news_events
from game_market_intel.research_reports.news_model_input import (
    PreparedNewsInput,
    prepare_news_model_input,
)
from game_market_intel.research_reports.news_provider import NewsCostClient
from game_market_intel.research_reports.news_review import NewsEventArtifact
from game_market_intel.research_reports.official_web_accounting_wait import (
    OfficialWebAccountingWait,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.services.event_collection import collect_event_input
from game_market_intel.services.event_publication import (
    DurableEventPublication,
    PublishedEventPhase,
)
from game_market_intel.services.news_collection import collect_saved_news
from game_market_intel.services.news_collection_accounting import (
    NewsCollectionUnitOfWork,
    register_news_collection,
)
from game_market_intel.services.news_publication import (
    DurableNewsPublication,
    NewsPublicationUnitOfWork,
    PublishedNewsPhase,
)
from game_market_intel.services.owned_event_accounting_wait import (
    OwnedEventAccountingWait,
)
from game_market_intel.services.owned_official_web_phase import OwnedOfficialWebPhase
from game_market_intel.services.product_accounting_pause import ProductAccountingPause
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.strategy_model_work import model_worker
from game_market_intel.storage.postgresql.news_cost_execution import NewsCostUnitOfWork
from game_market_intel.storage.postgresql.news_model_admission import NewsModelAdmission
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository


class NewsPhaseUnitOfWork(
    NewsCollectionUnitOfWork, NewsPublicationUnitOfWork, NewsCostUnitOfWork, Protocol
):
    @property
    def strategy(self) -> PostgresqlStrategyRepository: ...
    def __enter__(self) -> NewsPhaseUnitOfWork: ...


class OwnedNewsPhase:
    def __init__(
        self,
        factory: Callable[[UUID], NewsPhaseUnitOfWork],
        executor: ResearchReportSyncExecutor,
        gate: SourceAcquisitionGate,
        models: NewsModelAdmission,
        *,
        web: OwnedOfficialWebPhase | None = None,
        accounting_wait: OwnedEventAccountingWait | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._factory, self._executor = factory, executor
        self._gate, self._models = gate, models
        self._web, self._accounting_wait = web, accounting_wait
        self._transport, self._clock = transport, clock

    async def execute(
        self,
        execution: AutomaticResearchPlan,
        quote: ProductJobQuote,
        *,
        client_factory: Callable[[], OpenAIClient],
        cancelled: Callable[[], bool],
        check: Callable[[], None],
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
    ) -> PublishedNewsPhase | PublishedEventPhase | ProductAccountingPause:
        context = ProductExecutionContext(
            execution.owner_user_id, execution.attempt_id, execution.request_sha256
        )
        worker = current_product_job_execution(context.owner_user_id)
        if worker is None or worker.product != context:
            raise SessionAuthorizationRequired()

        def active() -> None:
            if (
                current_product_job_execution(context.owner_user_id) != worker
                or current_authorization() != worker.authorization
            ):
                raise SessionAuthorizationRequired()
            if cancelled():
                raise ResearchCostUnavailable()
            check()

        active()

        def capture() -> tuple[
            AutomaticNewsInput,
            UniformResearchPolicy,
            ProductJobCheckpoint,
            datetime,
        ]:
            active()
            with self._factory(context.owner_user_id) as uow:
                raw, policy_bytes, checkpoint_bytes, stamp = (
                    uow.strategy.capture_automatic_news_phase(execution)
                )
            # Parse and validate on the worker after SQL closes. Registration
            # independently recaptures the same custody under its write guard.
            before = AutomaticNewsInput.capture(raw)
            policy = UniformResearchPolicy.model_validate_json(policy_bytes)
            checkpoint = ProductJobCheckpoint.model_validate_json(checkpoint_bytes)
            if before.execution != execution:
                raise ResearchCostUnavailable()
            return before, policy, checkpoint, stamp

        before, policy, checkpoint, stamp = await self._executor.run(capture)
        if execution.version == "automatic-research-plan-v7":
            if self._web is None:
                raise ResearchCostUnavailable()
            selected = await self._event_input(
                before, policy, quote, checkpoint, cancelled=cancelled, check=active
            )
            if isinstance(selected, ProductAccountingPause):
                return selected
            mixed, waiting = selected
            reviewed = None
            if mixed.records:
                reviewed = await self._models_and_close(
                    mixed,
                    client_factory=client_factory,
                    cancelled=cancelled,
                    check=active,
                    on_response=on_response,
                )
            publication_v2 = DurableEventPublication(
                self._factory, self._executor, context, check=active
            )
            return await publication_v2.publish_events(
                before,
                mixed.journal,
                reviewed,
                policy=policy,
                quote=quote,
                checkpoint=checkpoint,
                accounting_wait=waiting,
            )
        # v7 checks a sealed recovery before fresh-source preparation. Its
        # collector still validates the original clock when no recovery exists.
        # The earlier plan has no accounting wait and keeps its first-entry guard.
        binding = prepare_news_phase(
            before, context, policy, quote, checkpoint, now=stamp
        )
        run_id = uuid5(context.attempt_id, "news:" + execution.sha256)
        accounting = await register_news_collection(
            self._factory,
            self._executor,
            context,
            binding,
            run_id,
            check=active,
        )
        journal = await collect_saved_news(
            accounting,
            self._gate,
            check=active,
            transport=self._transport,
            clock=self._clock,
        )

        def prepare() -> PreparedNewsInput:
            active()
            with self._factory(context.owner_user_id) as uow:
                projections = uow.news_projections.capture_known(journal)
            return prepare_news_model_input(
                before,
                context,
                policy,
                quote,
                checkpoint,
                journal,
                projections,
                now=self._clock(),
            )

        prepared = await self._executor.run(prepare)
        artifact = None
        if prepared.absence is None:
            artifact = await self._models_and_close(
                prepared,
                client_factory=client_factory,
                cancelled=cancelled,
                check=active,
                on_response=on_response,
            )
        # A classified empty C inventory skips only its two unused roles.
        # It does not discard the root/B evidence, create a successful report,
        # or turn a failed/unknown model result into absence.
        publication = DurableNewsPublication(
            self._factory, self._executor, context, check=active
        )
        return await publication.publish(
            before, journal, artifact, quote=quote, checkpoint=checkpoint
        )

    async def _event_input(
        self,
        before: AutomaticNewsInput,
        policy: UniformResearchPolicy,
        quote: ProductJobQuote,
        checkpoint: ProductJobCheckpoint,
        *,
        cancelled: Callable[[], bool],
        check: Callable[[], None],
    ) -> (
        tuple[PreparedEventInput, OfficialWebAccountingWait | None]
        | ProductAccountingPause
    ):
        waiting = self._accounting_wait
        opted = before.execution.budget.official_web_accounting_seconds > 0
        if self._web is None or (opted and waiting is None):
            raise ResearchCostUnavailable()
        if opted:
            assert waiting is not None
            resumed = await waiting.resume(
                before, policy, quote, checkpoint, check=check
            )
            if resumed is not None:
                return resumed.prepared, resumed.waiting
        collected = await collect_event_input(
            before,
            policy,
            quote,
            checkpoint,
            self._factory,
            self._executor,
            self._gate,
            self._web,
            cancelled=cancelled,
            check=check,
            transport=self._transport,
            clock=self._clock,
        )
        web_policy = policy.official_web
        if (
            opted
            and web_policy is not None
            and web_policy.event_model_funding is not None
            and collected.records
            and any(
                row.state == "finished"
                and row.money is None
                and row.budget_assessment is None
                for row in collected.web
            )
        ):
            # Read back the committed source ledger after both collectors finish.
            # The pre-collection attempt cannot demonstrate a persisted hold.
            def fund() -> PreparedEventInput:
                check()
                with self._factory(before.execution.owner_user_id) as work:
                    raw, policy_bytes, checkpoint_bytes, stamp = (
                        work.strategy.capture_automatic_news_phase(before.execution)
                    )
                if (
                    UniformResearchPolicy.model_validate_json(policy_bytes) != policy
                    or ProductJobCheckpoint.model_validate_json(checkpoint_bytes)
                    != checkpoint
                ):
                    raise ResearchCostUnavailable()
                current = AutomaticNewsInput.capture(raw)
                funded = collected.with_source_reservations(current, policy, stamp)
                if any(row.uncorrelatable_event_response for row in funded.web):
                    logging.getLogger(__name__).warning(
                        "Tavily receipt stage=event_funding log_lookup=unavailable "
                        "source_content=excluded full_reservation=retained"
                    )
                check()
                return funded

            return await self._executor.run(fund), None
        if opted:
            assert waiting is not None
            paused = await waiting.pause(
                before, quote, checkpoint, collected, check=check
            )
            if paused is not None:
                return paused
        return collected, None

    async def _models_and_close(
        self,
        prepared: PreparedNewsInput | PreparedEventInput,
        *,
        client_factory: Callable[[], OpenAIClient],
        cancelled: Callable[[], bool],
        check: Callable[[], None],
        on_response: Callable[[ProviderResponseMetadata], None] | None,
    ) -> NewsEventArtifact:
        def execute(
            client: OpenAIClient, stopped: Callable[[], bool]
        ) -> NewsEventArtifact:
            def active() -> None:
                if stopped():
                    raise ResearchCostUnavailable()
                check()

            active()
            # Source work is complete. Queue waiting precedes C fee reservation.
            reserved = self._models.reserve(prepared, cancelled=stopped)
            bounded: NewsCostClient | None = None
            try:
                active()
                bounded = NewsCostClient(
                    client,
                    reserved.admission,
                    reserved.operation,
                    reserved.binding,
                    reserved.records,
                    clock=self._clock,
                    check=active,
                    on_response=on_response,
                )
                result = generate_news_events(
                    reserved.records,
                    owner_user_id=str(reserved.binding.owner_user_id),
                    product_request_id=str(reserved.binding.attempt_id),
                    synthetic=reserved.binding.cost.synthetic,
                    analysis_id=reserved.binding.operation_id,
                    client=bounded,
                    model=reserved.binding.cost.model,
                    cost=reserved.binding.cost,
                    subjects=reserved.binding.subjects,
                    clock=self._clock,
                    check=active,
                )
                active()
            except BaseException as failure:
                # Closure keeps unknown usage; it cannot authorize another call.
                # Preserve typed ambiguity across the structured parse adapter.
                try:
                    reserved.admission.close(reserved.operation)
                except Exception as closing:
                    raise ResearchCostUncertain() from closing
                if bounded is not None and bounded.failure is not None:
                    raise bounded.failure from failure
                raise
            reserved.admission.close(reserved.operation)
            return result

        return await model_worker(
            self._executor,
            execute,
            client=None,
            client_factory=client_factory,
            cancelled=cancelled,
        )
