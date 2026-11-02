"""Run one admitted B product through the existing source and model owners.

Admission owns the product reservation; this owner binds its single strategic run.
Collection and models own their durable receipts, while product completion remains
with the enclosing BFF. No provider retry or new request is inferred from failure.
"""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_collection_plan import (
    AutomaticCollectionBinding,
    bind_target_collection,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.automatic_strategy_inputs import (
    AutomaticOriginalInput,
    prepare_original,
)
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_inputs import CompetitionRequest
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import ProviderResponseMetadata
from game_market_intel.research_reports.model_execution import (
    ModelExecutionFactory,
    ProductModelExecutionRecorder,
)
from game_market_intel.research_reports.product_execution import (
    current_product_execution,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.strategy_inputs import StrategyRequest
from game_market_intel.services.automatic_strategy_phase import read_strategy_phase
from game_market_intel.services.owned_automatic_original import CompletedOriginal
from game_market_intel.services.owned_competition_collection import (
    CollectedCompetition,
    OwnedCompetitionCollection,
    _drain,
)
from game_market_intel.services.owned_competition_models import (
    CompletedCompetition,
    OwnedCompetitionModels,
)
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.services.owned_strategy import StrategyUnitOfWork
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


@dataclass(frozen=True, slots=True, repr=False)
class PreparedCompetitionProduct:
    """A collected source boundary, never a model or resume authorization.

    The model owner independently reads the saved collection and current guards.
    Keep this value separate from a durable phase checkpoint: it cannot authorize
    reauthentication, advance a product, or replace its SQL proof.
    """

    report_id: str
    operation: ResearchCostOperation
    request: CompetitionRequest
    execution: AutomaticResearchPlan | None
    target: AutomaticCollectionBinding | None
    collected: CollectedCompetition | None


class OwnedCompetitionProduct:
    """Prepare source evidence independently before guarded model execution."""

    def __init__(
        self,
        factory: Callable[[UUID], StrategyUnitOfWork],
        executor: ResearchReportSyncExecutor,
        collection: OwnedCompetitionCollection,
        models: OwnedCompetitionModels,
        execution_factory: ModelExecutionFactory,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        new_id: Callable[[], UUID] = uuid4,
    ) -> None:
        self._factory, self._executor = factory, executor
        self._collection, self._models = collection, models
        self._execution_factory = execution_factory
        self._clock, self._new_id = clock, new_id

    def _bind(self, product: ProductStart) -> ResearchCostOperation:
        proof = current_authorization()
        authority, model = product.competition_authority, product.strategy_plan
        owner = product.attempt.owner_user_id
        if (
            product.replayed
            or product.attempt.kind not in {"report", "strategy"}
            or product.attempt.closed_at is not None
            or self._clock() >= product.attempt.expires_at
            or authority is None
            or product.attempt.execution_budget != authority.budget
            or model is None
            or authority.plan.model_plan != model
            or not authority.plan.supports_collection_lifecycle
            or proof is None
            or proof.owner != owner
            or current_product_execution(owner) != product.context
            or self._clock() >= proof.admission_deadline
        ):
            raise ResearchCostUnavailable()
        # The original reservation bounds the total lease; do not grant or demand
        # a fresh full-product duration after the base report has completed.
        authority.plan.require_current(owner, self._clock())
        if product.resumed or product.collection_run_id is not None:
            if (
                not product.resumed
                or product.collection_run_id is None
                or product.attempt.kind != "strategy"
                or product.attempt.original is None
                or tuple(s.stage for s in product.attempt.stages)
                != ("strategic_synthesis", "strategic_review")
                or any(s.state != "planned" for s in product.attempt.stages)
            ):
                raise ResearchCostUnavailable()
        run_id = product.collection_run_id or self._new_id()
        recorder = self._execution_factory(run_id, owner, proof)
        if not isinstance(recorder, ProductModelExecutionRecorder):
            raise ResearchCostUnavailable()
        committing = False
        try:
            with self._factory(owner) as uow:
                uow.daily_products.lock_execution(required=True)
                if (
                    uow.strategy.competition_plan() != authority
                    or uow.strategy.plan() != model
                    or (
                        product.resumed
                        and uow.daily_products.read(product.context.attempt_id)
                        != product.attempt
                    )
                ):
                    raise ResearchCostUnavailable()
                uow.daily_products.operation(
                    product.context,
                    "strategy",
                    run_id,
                    bind=product.collection_run_id is None,
                )
                committing = True
                uow.commit()
        except Exception:
            if committing:
                raise ResearchCostUncertain() from None
            raise
        return ResearchCostOperation(
            run_id, owner, model.cost, authorization=proof, execution=recorder
        )

    def _bind_automatic(
        self,
        product: ProductStart,
        report_id: str,
        request: CompetitionRequest,
        *,
        quote: ProductJobQuote | None = None,
    ) -> tuple[ResearchCostOperation, AutomaticCollectionBinding]:
        """Bind one committed request, never a mutable per-account catalog."""
        execution, proof = product.automatic_plan, current_authorization()
        owner = product.attempt.owner_user_id
        if execution is None or proof is None:
            raise ResearchCostUnavailable()
        execution = AutomaticResearchPlan.model_validate_json(
            execution.model_dump_json()
        )
        post_news = (
            execution.version
            in {
                "automatic-research-plan-v5",
                "automatic-research-plan-v6",
                "automatic-research-plan-v7",
            }
            and quote is not None
        )
        if post_news and (not product.resumed or product.collection_run_id is None):
            raise ResearchCostUnavailable()

        def check() -> None:
            if (
                product.replayed
                or (product.collection_run_id is not None and not product.resumed)
                or product.attempt.kind != "report"
                or product.attempt.closed_at is not None
                or product.competition_authority is not None
                or product.strategy_plan != execution.model_plan
                or product.attempt.execution_budget != execution.budget
                or product.attempt.created_at != execution.created_at
                or (not product.resumed and product.attempt.stages != execution.stages)
                or tuple(
                    (s.stage, s.reserved_units, s.cost_policy)
                    for s in product.attempt.stages
                )
                != tuple(
                    (s.stage, s.reserved_units, s.cost_policy) for s in execution.stages
                )
                or (
                    product.resumed
                    and not post_news
                    and any(
                        s.state
                        != (
                            "settled"
                            if s.stage in {"extraction", "synthesis"}
                            else "planned"
                        )
                        for s in product.attempt.stages
                    )
                )
                or proof is None
                or current_authorization() != proof
                or proof.owner != owner
                or current_product_execution(owner) != product.context
                or self._clock() >= proof.admission_deadline
            ):
                raise ResearchCostUnavailable()
            execution.require_bound(product.context, execution.policy, self._clock())

        def check_parent(parent: ProductAttempt | None) -> None:
            if (
                parent is None
                or parent.owner_user_id != owner
                or parent.attempt_id != product.context.attempt_id
                or parent.request_sha256 != product.context.request_sha256
                or parent.kind != "report"
                or parent.closed_at is not None
                or parent.execution_budget != execution.budget
                or parent.created_at != execution.created_at
                or self._clock() >= parent.expires_at
                or (product.resumed and parent != product.attempt)
                or parent.original is None
                or parent.original.report_id != report_id
                or parent.original.content_sha256
                != request.selections[0].original_sha256
                or sum(
                    stage.stage in {"extraction", "synthesis"}
                    and stage.state == "settled"
                    for stage in parent.stages
                )
                != 2
            ):
                raise ResearchCostUnavailable()

        check()
        if (
            len(request.selections) != 1
            or request.selections[0].report_id != report_id
            or request.choices
            or request.maximum_comparisons != execution.policy.maximum_comparisons
            or request.history_days != execution.policy.history_days
            or not execution.created_at <= request.as_of <= self._clock()
        ):
            raise ResearchCostUnavailable()
        with self._factory(owner) as uow:
            uow.daily_products.lock_execution(required=True)
            check_parent(uow.daily_products.read(product.context.attempt_id))
            frozen = uow.strategy.read_automatic_plan_bytes(product.context)
            snapshot = uow.automatic_reports.read_active_snapshot(report_id)
            uow.rollback()
        # Snapshot parsing and deterministic planning must not retain SQL locks.
        if (
            frozen is None
            or AutomaticResearchPlan.model_validate_json(frozen) != execution
        ):
            raise ResearchCostUnavailable()
        original = snapshot.validate()
        target = bind_target_collection(
            execution,
            product.context,
            execution.policy,
            report_id=report_id,
            original_sha256=request.selections[0].original_sha256,
            original_bytes=original.report_json_bytes,
            now=self._clock(),
        )
        original_input: AutomaticOriginalInput | None = None
        if (
            execution.version
            in {
                "automatic-research-plan-v5",
                "automatic-research-plan-v6",
                "automatic-research-plan-v7",
            }
            and target.plan is None
        ):
            original_input = prepare_original(
                execution,
                target,
                StrategyRequest.model_validate(
                    request.model_dump(include=set(StrategyRequest.model_fields))
                ),
                original.report_json_bytes,
                now=self._clock(),
            )
            # Reconstruct this preparation identically after C or authentication.
            # The saved original owns the cutoff, never a fresh resume clock.
            if request.as_of != max(
                execution.created_at, original_input.original.report.generated_at
            ):
                raise ResearchCostUnavailable()
        check()
        run_id = product.collection_run_id or self._new_id()
        recorder = self._execution_factory(run_id, owner, proof)
        if not isinstance(recorder, ProductModelExecutionRecorder):
            raise ResearchCostUnavailable()
        operation = ResearchCostOperation(
            run_id,
            owner,
            execution.model_plan.cost,
            authorization=proof,
            execution=recorder,
        )
        if post_news:
            _, current, _ = read_strategy_phase(
                self._factory, operation, execution, quote, cancelled=lambda: False
            )
            if current != product.attempt:
                raise ResearchCostUnavailable()
        committing = False
        try:
            with self._factory(owner) as uow:
                uow.daily_products.lock_execution(required=True)
                check_parent(uow.daily_products.read(product.context.attempt_id))
                if uow.strategy.read_automatic_plan_bytes(product.context) != frozen:
                    raise ResearchCostUnavailable()
                if execution.version in {
                    "automatic-research-plan-v5",
                    "automatic-research-plan-v6",
                    "automatic-research-plan-v7",
                }:
                    if original_input is not None:
                        # Registration binds or verifies the same original.
                        # SQL distinguishes preparation from post-C replay and
                        # independently checks the active phase in either case.
                        binding = uow.strategy.register_automatic_original(
                            original_input, run_id
                        )
                        if binding != target.sha256:
                            raise ResearchCostUnavailable()
                    elif post_news:
                        uow.daily_products.operation(
                            product.context, "strategy", run_id, bind=False
                        )
                    else:
                        uow.daily_products.collection_operation(
                            product.context,
                            run_id,
                            bind=product.collection_run_id is None,
                        )
                else:
                    uow.daily_products.operation(
                        product.context,
                        "strategy",
                        run_id,
                        bind=product.collection_run_id is None,
                    )
                check()
                committing = True
                uow.commit()
        except Exception:
            if committing:
                raise ResearchCostUncertain() from None
            raise
        # No model permit, fees or new source call are reserved by this binding.
        return operation, target

    def _saved_collection(
        self,
        product: ProductStart,
        operation: ResearchCostOperation,
        target: AutomaticCollectionBinding,
        request: CompetitionRequest,
    ) -> tuple[CollectedCompetition, CompetitionRequest]:
        execution = product.automatic_plan
        if (
            not product.resumed
            or execution is None
            or product.collection_run_id != operation.operation_id
            or target.plan is None
        ):
            raise ResearchCostUnavailable()
        with self._factory(operation.owner) as uow:
            uow.daily_products.lock_execution(required=True)
            phase = uow.strategy.read_automatic_phase(
                execution, target, operation.operation_id
            )
            payload = uow.strategy.read_collection_bytes(
                target.original_report_id, operation.operation_id
            )
            uow.rollback()
        receipt = phase.receipt
        if (
            phase.binding.phase != "candidates"
            or receipt.state != "collected"
            or payload is None
            or not 0 < len(payload) <= 1_048_576
            or hashlib.sha256(payload).hexdigest() != receipt.bundle_sha256
        ):
            raise ResearchCostUnavailable()
        bundle = CompetitionBundle.model_validate_json(payload)
        bundle.require_retained(self._clock())
        # The saved source scope owns its original as-of instant. Reopening does
        # not silently shift the time window. The model owner rebuilds and compares
        # every other request/scope field against the immutable original again.
        restored = CompetitionRequest.model_validate(
            {
                **request.model_dump(),
                "as_of": bundle.base.scope.as_of,
            }
        )
        return CollectedCompetition(bundle, receipt), restored

    def _saved_extension_collection(
        self,
        product: ProductStart,
        operation: ResearchCostOperation,
        report_id: str,
        request: CompetitionRequest,
    ) -> CollectedCompetition:
        authority, original = product.competition_authority, product.attempt.original
        if (
            not product.resumed
            or product.automatic_plan is not None
            or authority is None
            or product.collection_run_id != operation.operation_id
            or original is None
            or original.report_id != report_id
            or original.content_sha256 != request.selections[0].original_sha256
        ):
            raise ResearchCostUnavailable()
        authority.plan.require_current(operation.owner, self._clock())
        binding = fingerprint(
            [
                str(operation.owner),
                request.model_dump(mode="json"),
                authority.plan.sha256,
            ]
        )
        with self._factory(operation.owner) as uow:
            uow.daily_products.lock_execution(required=True)
            receipt = uow.strategy.collection_command(
                report_id,
                operation.operation_id,
                "inspect",
                binding=binding,
                plan=authority.plan,
            )
            payload = uow.strategy.read_collection_bytes(
                report_id, operation.operation_id
            )
            uow.rollback()
        if (
            receipt is None
            or receipt.state != "collected"
            or receipt.plan != authority.plan
            or receipt.binding_sha256 != binding
            or payload is None
            or not 0 < len(payload) <= 1_048_576
            or hashlib.sha256(payload).hexdigest() != receipt.bundle_sha256
        ):
            raise ResearchCostUnavailable()
        bundle = CompetitionBundle.model_validate_json(payload)
        bundle.require_retained(self._clock())
        # The model owner rebuilds the full base from current saved originals and
        # compares it to this exact bundle. No new as-of instant or collection.
        return CollectedCompetition(bundle, receipt)

    async def prepare(
        self,
        product: ProductStart,
        report_id: str,
        request: CompetitionRequest,
        *,
        cancelled: Callable[[], bool] = lambda: False,
        quote: ProductJobQuote | None = None,
    ) -> PreparedCompetitionProduct:
        """Bind and save source evidence, with no model client or queue permit.

        For C, no quote means preparation; a quote requests post-news reopening
        and must match a current saved strategy checkpoint. The successor SQL
        independently guards both paths. Missing custody never recollects.
        """
        # Revalidate nested copied values before any durable binding.
        request = CompetitionRequest.model_validate_json(request.model_dump_json())
        if request.selections[0].report_id != report_id or cancelled():
            raise ResearchCostUnavailable()
        execution = product.automatic_plan
        target: AutomaticCollectionBinding | None = None
        if execution is None:
            operation, was_cancelled = await _drain(
                asyncio.create_task(self._executor.run(lambda: self._bind(product)))
            )
        else:
            (operation, target), was_cancelled = await _drain(
                asyncio.create_task(
                    self._executor.run(
                        lambda: self._bind_automatic(
                            product, report_id, request, quote=quote
                        )
                    )
                )
            )
        if was_cancelled:
            # Only an operation link exists. The product owner closes unfinished
            # work; no source/model receipt exists to retry or invent settlement.
            raise asyncio.CancelledError()
        if cancelled():
            raise ResearchCostUnavailable()
        if execution is not None and target is not None:
            if target.plan is None:
                return PreparedCompetitionProduct(
                    report_id, operation, request, execution, target, None
                )
            if product.collection_run_id is not None:
                (collected, request), was_cancelled = await _drain(
                    asyncio.create_task(
                        self._executor.run(
                            lambda: self._saved_collection(
                                product, operation, target, request
                            )
                        )
                    )
                )
                if was_cancelled:
                    raise asyncio.CancelledError()
            else:
                collected = await self._collection.execute_automatic(
                    operation, request, execution, target, cancelled=cancelled
                )
        else:
            authority = product.competition_authority
            if authority is None:
                raise ResearchCostUnavailable()
            if product.collection_run_id is not None:
                collected, was_cancelled = await _drain(
                    asyncio.create_task(
                        self._executor.run(
                            lambda: self._saved_extension_collection(
                                product, operation, report_id, request
                            )
                        )
                    )
                )
                if was_cancelled:
                    raise asyncio.CancelledError()
            else:
                collected = await self._collection.execute(
                    report_id,
                    operation,
                    request,
                    authority.plan,
                    translation_required=any(
                        stage.stage == "language" for stage in product.attempt.stages
                    ),
                    cancelled=cancelled,
                )
        if cancelled():
            raise ResearchCostUnavailable()
        return PreparedCompetitionProduct(
            report_id, operation, request, execution, target, collected
        )

    async def analyze(
        self,
        prepared: PreparedCompetitionProduct,
        *,
        client_factory: Callable[[], OpenAIClient],
        prior: UUID | None = None,
        cancelled: Callable[[], bool] = lambda: False,
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
        quote: ProductJobQuote | None = None,
    ) -> CompletedCompetition | CompletedOriginal:
        """Recheck the same authority, then let models reread exact saved evidence.

        Preparing evidence does not reserve a model permit or make an old session
        current. Durable reauthentication must reconstruct a newly authorized
        operation from its persisted binding, not reuse this in-memory value.
        """
        operation = prepared.operation
        proof = operation.authorization
        request = CompetitionRequest.model_validate_json(
            prepared.request.model_dump_json()
        )
        execution, target = prepared.execution, prepared.target
        if (
            cancelled()
            or proof is None
            or current_authorization() != proof
            or proof.owner != operation.owner
            or self._clock() >= proof.admission_deadline
            or operation.product is None
            or current_product_execution(operation.owner) != operation.product
            or request.selections[0].report_id != prepared.report_id
            or (execution is None) != (target is None)
            or (
                target is not None
                and (prepared.collected is None) != (target.plan is None)
            )
        ):
            raise ResearchCostUnavailable()
        if prepared.collected is None:
            if execution is None or target is None:
                raise ResearchCostUnavailable()
            return await self._models.execute_original(
                operation,
                execution,
                target,
                request,
                client_factory=client_factory,
                prior=prior,
                cancelled=cancelled,
                on_response=on_response,
                quote=quote,
            )
        return await self._models.execute(
            prepared.report_id,
            operation,
            request,
            prepared.collected,
            client_factory=client_factory,
            prior=prior,
            cancelled=cancelled,
            on_response=on_response,
            execution=execution,
            target=target,
            quote=quote,
        )

    async def execute(
        self,
        product: ProductStart,
        report_id: str,
        request: CompetitionRequest,
        *,
        client_factory: Callable[[], OpenAIClient],
        prior: UUID | None = None,
        cancelled: Callable[[], bool] = lambda: False,
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
        quote: ProductJobQuote | None = None,
    ) -> CompletedCompetition | CompletedOriginal:
        """Preserve the existing A/B entry while exposing its saved boundary."""
        prepared = await self.prepare(
            product, report_id, request, cancelled=cancelled, quote=quote
        )
        return await self.analyze(
            prepared,
            client_factory=client_factory,
            prior=prior,
            cancelled=cancelled,
            on_response=on_response,
            quote=quote,
        )
