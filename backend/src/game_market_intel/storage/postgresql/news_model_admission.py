"""Inactive C model reservation: saved evidence, fair wait, then bound fees.

Waiting owns no application transaction or C fee reservation. This factory does
not acquire sources, dispatch a model, retry, publish, or activate C in runtime.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
    current_authorization,
)
from game_market_intel.product_job_execution import current_product_job_execution
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.event_evidence import RetainedEventExcerpt
from game_market_intel.research_reports.event_model_input import PreparedEventInput
from game_market_intel.research_reports.model_queue import ModelQueue
from game_market_intel.research_reports.news_model_input import PreparedNewsInput
from game_market_intel.research_reports.news_provider import NewsModelBinding
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    current_product_execution,
)
from game_market_intel.storage.postgresql.model_execution_admission import (
    BoundModelExecution,
)
from game_market_intel.storage.postgresql.model_risk_errors import model_risk_rejection
from game_market_intel.storage.postgresql.news_cost_execution import (
    NewsCostUnitOfWork,
    NewsModelCostExecution,
)
from game_market_intel.storage.postgresql.product_request_registration import (
    bind_product_operation,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


@dataclass(frozen=True, slots=True, repr=False)
class ReservedNewsModels:
    operation: ResearchCostOperation
    binding: NewsModelBinding
    records: tuple[RetainedEventExcerpt, ...]
    admission: NewsModelCostExecution


class NewsModelAdmission:
    def __init__(
        self,
        factory: Callable[[UUID], NewsCostUnitOfWork],
        queue: ModelQueue,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        on_change: Callable[[], None] = lambda: None,
    ) -> None:
        self._factory, self._queue = factory, queue
        self._clock, self._on_change = clock, on_change

    def reserve(
        self,
        prepared: PreparedNewsInput | PreparedEventInput,
        *,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> ReservedNewsModels:
        context = ProductExecutionContext(
            prepared.journal.owner_user_id,
            prepared.journal.attempt_id,
            prepared.journal.request_sha256,
        )
        proof = current_authorization()
        worker = current_product_job_execution(context.owner_user_id)
        if (
            proof is None
            or proof.owner != context.owner_user_id
            or worker is None
            or worker.product != context
            or worker.authorization != proof
            or current_product_execution(context.owner_user_id) != context
        ):
            raise SessionAuthorizationRequired()
        if cancelled():
            raise ResearchCostUnavailable()
        prepared.require_model_wait(self._clock())
        operation_id = uuid4()
        # SQL rechecks saved input and the full queue + execution budget before
        # committing the immutable original-request link. No fee is held yet.
        product = bind_product_operation(
            self._factory, context.owner_user_id, "news", operation_id
        )
        if product != context:
            raise ResearchCostUnavailable()
        # acquire owns its bounded waiting/cancellation cleanup. Its errors must
        # not be retried here or converted into an executable reservation.
        self._queue.acquire(
            context.owner_user_id, "news", operation_id, cancelled=cancelled
        )
        commit_attempted = False
        try:
            if (
                current_authorization() != proof
                or current_product_job_execution(context.owner_user_id) != worker
            ):
                raise SessionAuthorizationRequired()
            if cancelled():
                raise ResearchCostUnavailable()
            with self._factory(context.owner_user_id) as uow:
                uow.daily_products.lock_execution(required=True)
                binding = uow.news_model_cost.reserve(prepared, operation_id)
                if binding.context != context or binding.operation_id != operation_id:
                    raise ResearchCostUnavailable()
                # SQL has checked the operation, lease and exact saved evidence.
                # A failed budget check rolls the provisional reservation back.
                uow.daily_products.validate_news_execution_budget(context)
                recorder = BoundModelExecution(
                    self._factory,
                    "news",
                    operation_id,
                    context.owner_user_id,
                    proof,
                    on_change=self._on_change,
                )
                operation = ResearchCostOperation(
                    operation_id,
                    context.owner_user_id,
                    binding.cost,
                    authorization=proof,
                    execution=recorder,
                    product=context,
                )
                result = ReservedNewsModels(
                    operation,
                    binding,
                    prepared.records,
                    NewsModelCostExecution(self._factory, operation, binding),
                )
                commit_attempted = True
                uow.commit()
        except Exception as error:
            if commit_attempted:
                # A lost acknowledgement may mean the fee/queue transition
                # committed. Durable recovery owns it; never cancel, rebind or
                # return a call capability based on a guessed rollback.
                raise ResearchCostUncertain() from None
            try:
                self._queue.cancel(context.owner_user_id, "news", operation_id)
            except Exception:
                raise ResearchCostUncertain() from None
            if isinstance(
                error, (SessionAuthorizationRequired, ResearchCostUnavailable)
            ):
                raise
            raise model_risk_rejection(error) or ResearchCostUnavailable() from None
        return result
