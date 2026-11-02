"""Original-only automatic analysis through the existing strategic ledger."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from game_market_intel.authentication.business_session import (
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_collection_plan import (
    AutomaticCollectionBinding,
    bind_discovered_candidates,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.automatic_strategy_inputs import (
    AutomaticOriginalInput,
    prepare_original,
)
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import ProviderResponseMetadata
from game_market_intel.research_reports.model_execution import (
    ProductModelExecutionRecorder,
)
from game_market_intel.research_reports.model_queue import ModelQueue
from game_market_intel.research_reports.product_execution import (
    current_product_execution,
    product_execution_scope,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_figures import SavedStrategy
from game_market_intel.research_reports.strategy_inputs import StrategyRequest
from game_market_intel.research_reports.strategy_receipt import StrategyReceipt
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.services.automatic_strategy_news import read_news_strategy
from game_market_intel.services.automatic_strategy_phase import (
    read_strategy_phase_deadline,
)
from game_market_intel.services.owned_strategy import StrategyUnitOfWork
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.services.strategy_model_work import execute_roles, model_worker
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


@dataclass(frozen=True, slots=True, repr=False)
class CompletedOriginal:
    saved: SavedStrategy | SavedSemanticResearch
    model_receipt: StrategyReceipt


class OwnedAutomaticOriginal:
    def __init__(
        self,
        factory: Callable[[UUID], StrategyUnitOfWork],
        executor: ResearchReportSyncExecutor,
        queue: ModelQueue,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._factory, self._executor, self._queue = factory, executor, queue
        self._clock = clock

    def _read(
        self,
        operation: ResearchCostOperation,
        execution: AutomaticResearchPlan,
        target: AutomaticCollectionBinding,
        request: StrategyRequest,
        check: Callable[[], None],
    ) -> AutomaticOriginalInput:
        check()
        if operation.product is None:
            raise ResearchCostUnavailable()
        with self._factory(operation.owner) as uow:
            uow.daily_products.lock_execution(required=True)
            frozen = uow.strategy.read_automatic_plan_bytes(operation.product)
            snapshot = uow.automatic_reports.read_active_snapshot(
                target.original_report_id
            )
            prior = uow.strategy.command(
                target.original_report_id, operation.operation_id, "inspect"
            )
            uow.rollback()
        if (
            frozen is None
            or AutomaticResearchPlan.model_validate_json(frozen) != execution
            or prior is not None
        ):
            raise ResearchCostUnavailable()
        prepared = prepare_original(
            execution,
            target,
            request,
            snapshot.validate().report_json_bytes,
            now=self._clock(),
        )
        check()
        return prepared

    def _bind(
        self,
        operation: ResearchCostOperation,
        prepared: AutomaticOriginalInput,
        check: Callable[[], None],
        *,
        reserve: bool,
        prior: UUID | None,
    ) -> None:
        committing = False
        try:
            with self._factory(operation.owner) as uow:
                uow.daily_products.lock_execution(required=True)
                check()
                binding = uow.strategy.register_automatic_original(
                    prepared, operation.operation_id
                )
                if binding != prepared.target.sha256 or operation.product is None:
                    raise ResearchCostUnavailable()
                if reserve:
                    receipt = uow.strategy.command(
                        prepared.target.original_report_id,
                        operation.operation_id,
                        "reserve",
                        binding=binding,
                        plan=prepared.execution.model_plan,
                        request=prepared.request,
                        prior=prior,
                    )
                    if (
                        receipt is None
                        or receipt.state != "reserved"
                        or receipt.run_id != operation.operation_id
                        or receipt.binding_sha256 != binding
                    ):
                        raise ResearchCostUnavailable()
                uow.daily_products.operation(
                    operation.product, "strategy", operation.operation_id
                )
                check()
                committing = True
                uow.commit()
        except Exception:
            if committing:
                raise ResearchCostUncertain() from None
            raise

    def _execute(
        self,
        operation: ResearchCostOperation,
        execution: AutomaticResearchPlan,
        target: AutomaticCollectionBinding,
        request: CompetitionRequest,
        client: OpenAIClient,
        cancelled: Callable[[], bool],
        prior: UUID | None,
        on_response: Callable[[ProviderResponseMetadata], None] | None,
        quote: ProductJobQuote | None,
    ) -> CompletedOriginal:
        execution = AutomaticResearchPlan.model_validate_json(
            execution.model_dump_json()
        )
        target = AutomaticCollectionBinding.model_validate_json(
            target.model_dump_json()
        )
        request = CompetitionRequest.model_validate_json(request.model_dump_json())
        proof, plan = operation.authorization, execution.model_plan
        if (
            proof is None
            or current_authorization() != proof
            or proof.owner != operation.owner
            or operation.product is None
            or current_product_execution(operation.owner) != operation.product
            or not isinstance(operation.execution, ProductModelExecutionRecorder)
            or operation.policy != plan.cost
            or target.plan is not None
            or target.phase != "target"
            or target.execution_sha256 != execution.sha256
            or request.maximum_comparisons != execution.policy.maximum_comparisons
            or request.choices
        ):
            raise ResearchCostUnavailable()
        base = StrategyRequest.model_validate(
            request.model_dump(include=set(StrategyRequest.model_fields))
        )
        # Same queue + two-role allowance as the collected path, bounded by the
        # original product lease; no retry or replay refreshes the product end.
        total_end = min(
            execution.deadline_at,
            self._clock()
            + timedelta(seconds=330 + execution.model_plan.deadline_seconds + 30),
        )
        phased = execution.version in {
            "automatic-research-plan-v5",
            "automatic-research-plan-v6",
            "automatic-research-plan-v7",
        }
        if phased:
            total_end = read_strategy_phase_deadline(
                self._factory, operation, execution, quote, cancelled=cancelled
            )
        deadline = time.monotonic() + (total_end - self._clock()).total_seconds()
        retention_end = total_end

        def stopped() -> bool:
            return (
                cancelled()
                or self._clock() >= total_end
                or self._clock() >= retention_end
                or self._clock() >= proof.admission_deadline
                or time.monotonic() >= deadline
            )

        def check() -> None:
            if operation.product is None or stopped():
                raise ResearchCostUnavailable()
            execution.require_bound(operation.product, execution.policy, self._clock())
            plan.require_current(operation.owner, self._clock())

        with (
            authorization_scope(proof),
            product_execution_scope(operation.product),
            completion_scope(False),
        ):
            prepared = self._read(operation, execution, target, base, check)
            allowed = {
                row.original_fact_id
                for row in prepared.bundle.evidence
                if row.model_allowed
            }
            streams = {
                row.stream
                for row in prepared.original.report.structured_facts
                if row.fact_id in allowed
            }
            retention_end = min(
                (
                    use.retention_until
                    for use in prepared.original.descriptor.scope.use_versions
                    if use.stream in streams and use.retention_until is not None
                ),
                default=total_end,
            )
            self._bind(operation, prepared, check, reserve=False, prior=prior)
            self._queue.acquire(
                operation.owner, "strategy", operation.operation_id, cancelled=stopped
            )
            try:
                if phased:
                    current_end = read_strategy_phase_deadline(
                        self._factory, operation, execution, quote, cancelled=stopped
                    )
                    if current_end != total_end:
                        raise ResearchCostUnavailable()
                current = self._read(operation, execution, target, base, check)
                if current != prepared:
                    raise ResearchCostUnavailable()
                # C seals the candidate boundary even when no B calls exist.
                # Derive that empty boundary; never trust a hash in saved C alone.
                news_binding = (
                    bind_discovered_candidates(
                        execution,
                        operation.product,
                        execution.policy,
                        target,
                        None,
                        now=self._clock(),
                    )
                    if phased
                    else target
                )
                model_bundle = (
                    read_news_strategy(
                        self._factory,
                        operation,
                        execution,
                        current.bundle,
                        quote,
                        collection_binding_sha256=news_binding.sha256,
                        clock=self._clock,
                        check=check,
                    )
                    if phased
                    else current.bundle
                )
                self._bind(operation, current, check, reserve=True, prior=prior)
            except Exception:
                try:
                    self._queue.cancel(
                        operation.owner, "strategy", operation.operation_id
                    )
                except Exception:
                    raise ResearchCostUncertain() from None
                raise
            model_deadline = min(deadline, time.monotonic() + plan.deadline_seconds)

            def model_check() -> None:
                check()
                if time.monotonic() >= model_deadline:
                    raise ResearchCostUnavailable()

            saved, receipt = execute_roles(
                self._factory,
                self._clock,
                target.original_report_id,
                operation,
                target.sha256,
                plan,
                model_bundle,
                client,
                check=model_check,
                deadline=model_deadline,
                on_response=on_response,
            )
            if not isinstance(saved, (SavedStrategy, SavedSemanticResearch)):
                raise ResearchCostUncertain()
            return CompletedOriginal(saved, receipt)

    async def execute(
        self,
        operation: ResearchCostOperation,
        execution: AutomaticResearchPlan,
        target: AutomaticCollectionBinding,
        request: CompetitionRequest,
        *,
        client: OpenAIClient | None = None,
        client_factory: Callable[[], OpenAIClient] | None = None,
        cancelled: Callable[[], bool] = lambda: False,
        prior: UUID | None = None,
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
        quote: ProductJobQuote | None = None,
    ) -> CompletedOriginal:
        return await model_worker(
            self._executor,
            lambda selected, stopped: self._execute(
                operation,
                execution,
                target,
                request,
                selected,
                stopped,
                prior,
                on_response,
                quote,
            ),
            client=client,
            client_factory=client_factory,
            cancelled=cancelled,
        )
