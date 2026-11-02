"""Execute B's two model roles from the exact already-published collection.

This candidate owner reuses strategic model accounting. It neither recollects
sources nor completes a daily product; protected saved reads and product release
are separate responsibilities of the eventual integrated product path.
"""

from __future__ import annotations

import hashlib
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
)
from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
    parse_collection_run,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.competition_artifact import SavedCompetition
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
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
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.research_reports.strategy_receipt import StrategyReceipt
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.services.automatic_strategy_news import read_news_strategy
from game_market_intel.services.automatic_strategy_phase import (
    read_strategy_phase_deadline,
)
from game_market_intel.services.owned_automatic_original import (
    CompletedOriginal,
    OwnedAutomaticOriginal,
)
from game_market_intel.services.owned_competition_collection import CollectedCompetition
from game_market_intel.services.owned_strategy import StrategyUnitOfWork
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.services.strategy_model_work import execute_roles, model_worker
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


@dataclass(frozen=True, slots=True, repr=False)
class CompletedCompetition:
    saved: SavedCompetition | SavedSemanticResearch
    collection_receipt: CompetitionCollectionRun
    model_receipt: StrategyReceipt


class OwnedCompetitionModels:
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
        self._original = OwnedAutomaticOriginal(factory, executor, queue, clock=clock)

    async def execute_original(
        self,
        operation: ResearchCostOperation,
        execution: AutomaticResearchPlan,
        target: AutomaticCollectionBinding,
        request: CompetitionRequest,
        *,
        client_factory: Callable[[], OpenAIClient],
        prior: UUID | None = None,
        cancelled: Callable[[], bool] = lambda: False,
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
        quote: ProductJobQuote | None = None,
    ) -> CompletedOriginal:
        return await self._original.execute(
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

    def _read(
        self,
        operation: ResearchCostOperation,
        request: CompetitionRequest,
        collected: CollectedCompetition,
        check: Callable[[], None],
        execution: AutomaticResearchPlan | None,
        target: AutomaticCollectionBinding | None,
    ) -> CompetitionBundle:
        receipt = collected.receipt
        check()
        with self._factory(operation.owner) as uow:
            uow.daily_products.lock_execution(required=True)
            current = uow.strategy.collection_command(
                receipt.report_id,
                receipt.run_id,
                "inspect",
                binding=receipt.binding_sha256,
                plan=receipt.plan,
            )
            payload = uow.strategy.read_collection_bytes(
                receipt.report_id, receipt.run_id
            )
            if execution is None:
                model_plan = uow.strategy.plan()
                frozen = None
            else:
                if target is None or operation.product is None:
                    raise ResearchCostUnavailable()
                frozen = uow.strategy.read_automatic_plan_bytes(operation.product)
                phase = uow.strategy.read_automatic_phase(
                    execution, target, receipt.run_id
                )
                if phase.receipt != receipt or phase.binding.phase != "candidates":
                    raise ResearchCostUnavailable()
                model_plan = execution.model_plan
            prior = uow.strategy.command(receipt.report_id, receipt.run_id, "inspect")
            snapshots = {
                row.report_id: uow.automatic_reports.read_active_snapshot(row.report_id)
                for row in request.selections
            }
            uow.rollback()
        # Parsing/hashing and validation never hold the database transaction.
        if (
            current != receipt
            or model_plan != receipt.plan.model_plan
            or prior is not None
            or payload is None
            or not 0 < len(payload) <= 1_048_576
            or hashlib.sha256(payload).hexdigest() != receipt.bundle_sha256
        ):
            raise ResearchCostUnavailable()
        if execution is not None and (
            frozen is None
            or AutomaticResearchPlan.model_validate_json(frozen) != execution
        ):
            raise ResearchCostUnavailable()
        bundle = CompetitionBundle.model_validate_json(payload)
        originals = {
            key: snapshot.validate().report_json_bytes
            for key, snapshot in snapshots.items()
        }
        base = build_bundle(
            request, originals, receipt.plan.model_plan.source_grants, now=self._clock()
        )
        if (
            bundle != collected.bundle
            or bundle.base != base
            or bundle.sha256 != receipt.bundle_sha256
        ):
            raise ResearchCostUnavailable()
        check()
        return bundle

    def _reserve(
        self,
        operation: ResearchCostOperation,
        request: CompetitionRequest,
        receipt: CompetitionCollectionRun,
        check: Callable[[], None],
        prior: UUID | None,
    ) -> None:
        committing = False
        try:
            with self._factory(operation.owner) as uow:
                uow.daily_products.lock_execution(required=True)
                check()
                reserved = uow.strategy.command(
                    receipt.report_id,
                    receipt.run_id,
                    "reserve",
                    prior=prior,
                    binding=receipt.binding_sha256,
                    plan=receipt.plan.model_plan,
                    request=request,
                )
                if (
                    reserved is None
                    or reserved.state != "reserved"
                    or reserved.run_id != receipt.run_id
                    or reserved.binding_sha256 != receipt.binding_sha256
                ):
                    raise ResearchCostUnavailable()
                if operation.product is None:
                    raise ResearchCostUnavailable()
                uow.daily_products.operation(
                    operation.product, "strategy", receipt.run_id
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
        report_id: str,
        operation: ResearchCostOperation,
        request: CompetitionRequest,
        collected: CollectedCompetition,
        client: OpenAIClient,
        cancelled: Callable[[], bool],
        on_response: Callable[[ProviderResponseMetadata], None] | None,
        prior: UUID | None,
        execution: AutomaticResearchPlan | None,
        target: AutomaticCollectionBinding | None,
        quote: ProductJobQuote | None,
    ) -> CompletedCompetition:
        # Reparse nested frozen models: model_copy is not validation.
        receipt = parse_collection_run(collected.receipt.model_dump_json())
        request = CompetitionRequest.model_validate_json(request.model_dump_json())
        bundle = CompetitionBundle.model_validate_json(
            collected.bundle.model_dump_json()
        )
        if (execution is None) != (target is None) or (
            isinstance(receipt, AutomaticCollectionRun) != (execution is not None)
        ):
            raise ResearchCostUnavailable()
        if execution is not None and target is not None:
            execution = AutomaticResearchPlan.model_validate_json(
                execution.model_dump_json()
            )
            target = AutomaticCollectionBinding.model_validate_json(
                target.model_dump_json()
            )
            if (
                not isinstance(receipt, AutomaticCollectionRun)
                or receipt.automatic_budget != execution.budget
                or receipt.created_at < execution.created_at
                or receipt.plan.model_plan != execution.model_plan
                or target.phase != "target"
                or target.execution_sha256 != execution.sha256
                or len(request.selections) != 1
                or request.selections[0].report_id != target.original_report_id
                or request.selections[0].original_sha256 != target.original_sha256
                or request.choices
                or request.maximum_comparisons != execution.policy.maximum_comparisons
                or request.history_days != execution.policy.history_days
                or request.as_of < execution.created_at
            ):
                raise ResearchCostUnavailable()
        proof, plan = operation.authorization, receipt.plan
        if (
            proof is None
            or current_authorization() != proof
            or proof.owner != operation.owner
            or operation.product is None
            or current_product_execution(operation.owner) != operation.product
            or not isinstance(operation.execution, ProductModelExecutionRecorder)
            or (receipt.owner_user_id, receipt.run_id, receipt.report_id)
            != (operation.owner, operation.operation_id, report_id)
            or request.selections[0].report_id != report_id
            or receipt.state != "collected"
            or not plan.supports_collection_lifecycle
            or operation.policy != plan.model_plan.cost
            or bundle.synthetic != plan.model_plan.cost.synthetic
            or bundle.sha256 != receipt.bundle_sha256
            or (
                execution is None
                and receipt.binding_sha256
                != fingerprint(
                    [str(operation.owner), request.model_dump(mode="json"), plan.sha256]
                )
            )
        ):
            raise ResearchCostUnavailable()
        total_end = receipt.created_at + timedelta(seconds=plan.deadline_seconds)
        phased = execution is not None and execution.version in {
            "automatic-research-plan-v5",
            "automatic-research-plan-v6",
            "automatic-research-plan-v7",
        }
        if phased and execution is not None:
            total_end = read_strategy_phase_deadline(
                self._factory, operation, execution, quote, cancelled=cancelled
            )
        elif execution is not None:
            total_end = min(
                execution.deadline_at,
                receipt.created_at
                + timedelta(
                    seconds=receipt.collection_seconds
                    + 330
                    + plan.model_plan.deadline_seconds
                    + 30
                ),
            )
        remaining = (total_end - self._clock()).total_seconds()
        deadline = time.monotonic() + remaining

        def stopped() -> bool:
            return (
                cancelled()
                or self._clock() >= total_end
                or self._clock() >= proof.admission_deadline
                or time.monotonic() >= deadline
            )

        def check() -> None:
            if operation.product is None:
                raise ResearchCostUnavailable()
            if execution is not None:
                execution.require_bound(
                    operation.product, execution.policy, self._clock()
                )
            plan.require_current(operation.owner, self._clock())
            bundle.require_retained(self._clock())
            if stopped():
                raise ResearchCostUnavailable()

        with (
            authorization_scope(proof),
            product_execution_scope(operation.product),
            completion_scope(False),
        ):
            check()
            self._queue.acquire(
                operation.owner, "strategy", receipt.run_id, cancelled=stopped
            )
            try:
                if phased and execution is not None:
                    current_end = read_strategy_phase_deadline(
                        self._factory, operation, execution, quote, cancelled=stopped
                    )
                    if current_end != total_end:
                        raise ResearchCostUnavailable()
                bundle = self._read(
                    operation,
                    request,
                    CollectedCompetition(bundle, receipt),
                    check,
                    execution,
                    target,
                )
                model_bundle = (
                    read_news_strategy(
                        self._factory,
                        operation,
                        execution,
                        bundle,
                        quote,
                        collection_binding_sha256=receipt.binding_sha256,
                        clock=self._clock,
                        check=check,
                    )
                    if phased and execution is not None
                    else bundle
                )
                self._reserve(operation, request, receipt, check, prior)
            except Exception:
                # This releases only the queue permit, never an uncertain fee.
                try:
                    self._queue.cancel(operation.owner, "strategy", receipt.run_id)
                except Exception:
                    raise ResearchCostUncertain() from None
                raise
            model_deadline = min(
                deadline, time.monotonic() + plan.model_plan.deadline_seconds
            )

            def model_check() -> None:
                check()
                if time.monotonic() >= model_deadline:
                    raise ResearchCostUnavailable()

            saved, completed = execute_roles(
                self._factory,
                self._clock,
                report_id,
                operation,
                receipt.binding_sha256,
                plan.model_plan,
                model_bundle,
                client,
                check=model_check,
                deadline=model_deadline,
                on_response=on_response,
            )
            if not isinstance(saved, (SavedCompetition, SavedSemanticResearch)):
                raise ResearchCostUncertain()
            return CompletedCompetition(saved, receipt, completed)

    async def execute(
        self,
        report_id: str,
        operation: ResearchCostOperation,
        request: CompetitionRequest,
        collected: CollectedCompetition,
        *,
        client: OpenAIClient | None = None,
        client_factory: Callable[[], OpenAIClient] | None = None,
        prior: UUID | None = None,
        cancelled: Callable[[], bool] = lambda: False,
        on_response: Callable[[ProviderResponseMetadata], None] | None = None,
        execution: AutomaticResearchPlan | None = None,
        target: AutomaticCollectionBinding | None = None,
        quote: ProductJobQuote | None = None,
    ) -> CompletedCompetition:
        return await model_worker(
            self._executor,
            lambda selected, stopped: self._execute(
                report_id,
                operation,
                request,
                collected,
                selected,
                stopped,
                on_response,
                prior,
                execution,
                target,
                quote,
            ),
            client=client,
            client_factory=client_factory,
            cancelled=cancelled,
        )
