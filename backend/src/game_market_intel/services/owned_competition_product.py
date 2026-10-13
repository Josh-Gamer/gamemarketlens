"""Run one admitted B product through the existing source and model owners.

Admission owns the product reservation; this owner binds its single strategic run.
Collection and models own their durable receipts, while product completion remains
with the enclosing BFF. No provider retry or new request is inferred from failure.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID, uuid4

from game_market_intel.authentication.business_session import current_authorization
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
from game_market_intel.services.owned_competition_collection import (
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


class OwnedCompetitionProduct:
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
            or authority.plan.version != "strategic-competition-plan-v2"
            or proof is None
            or proof.owner != owner
            or current_product_execution(owner) != product.context
            or self._clock() >= proof.admission_deadline
        ):
            raise ResearchCostUnavailable()
        # The original reservation bounds the total lease; do not grant or demand
        # a fresh full-product duration after the base report has completed.
        authority.plan.require_current(owner, self._clock())
        run_id = self._new_id()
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
                ):
                    raise ResearchCostUnavailable()
                uow.daily_products.operation(
                    product.context, "strategy", run_id, bind=True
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
    ) -> CompletedCompetition:
        # Revalidate nested copied values before any durable binding.
        request = CompetitionRequest.model_validate_json(request.model_dump_json())
        if request.selections[0].report_id != report_id or cancelled():
            raise ResearchCostUnavailable()
        operation, was_cancelled = await _drain(
            asyncio.create_task(self._executor.run(lambda: self._bind(product)))
        )
        if was_cancelled:
            # Only an operation link exists. The product owner closes unfinished
            # work; no source/model receipt exists to retry or invent settlement.
            raise asyncio.CancelledError()
        authority = product.competition_authority
        if authority is None or cancelled():
            raise ResearchCostUnavailable()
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
        return await self._models.execute(
            report_id,
            operation,
            request,
            collected,
            client_factory=client_factory,
            prior=prior,
            cancelled=cancelled,
            on_response=on_response,
        )
