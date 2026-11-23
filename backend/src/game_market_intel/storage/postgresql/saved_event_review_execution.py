"""Short transactions for the single review's ledger and execution receipts."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from game_market_intel.daily_product_usage import StageCharge
from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from game_market_intel.research_reports.model_abandonment import ModelRequestAbandonment
from game_market_intel.research_reports.model_execution import (
    ModelExecutionObservation,
    ModelRequestBinding,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.saved_event_review_input import (
    SavedEventReviewGrant,
)
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
)


class SavedReviewExecution:
    def __init__(
        self,
        factory: Callable[[UUID], PostgresqlAuthenticatedPersistenceUnitOfWork],
        grant: SavedEventReviewGrant,
        policy: ResearchCostPolicy,
    ) -> None:
        self.factory, self.grant, self.policy = factory, grant, policy
        self.context = ProductExecutionContext(
            grant.owner_user_id, grant.operation_id, grant.review_manifest_sha256
        )
        self.registered: ModelRequestBinding | None = None

    def require_request(self, binding: ModelRequestBinding) -> None:
        if (
            binding.operation_id != self.grant.operation_id
            or binding.stage != "synthesis"
            or binding.model != self.policy.model
            or binding.request_sha256 != self.grant.expected_request_sha256
        ):
            raise ResearchCostUnavailable()

    def dispatch(self, operation: ResearchCostOperation, stage: CostStage) -> None:
        raise ResearchCostUnavailable()

    def register(
        self, binding: ModelRequestBinding, policy: ResearchCostPolicy | None = None
    ) -> None:
        raise ResearchCostUnavailable()

    def dispatch_product(
        self, operation: ResearchCostOperation, binding: ModelRequestBinding
    ) -> None:
        self.require_request(binding)
        if (
            self.registered is not None
            or operation.execution is not self
            or operation.product != self.context
            or operation.policy != self.policy
            or operation.owner != self.grant.owner_user_id
            or operation.operation_id != self.grant.operation_id
        ):
            raise ResearchCostUnavailable()
        with self.factory(operation.owner) as uow:
            reserved = uow.daily_products.reserve(
                self.context.attempt_id,
                self.context.request_sha256,
                "event_review",
                (
                    StageCharge(
                        stage="news_review",
                        reserved_units=self.policy.reserve("synthesis"),
                        state="planned",
                        cost_policy=self.policy,
                    ),
                ),
            )
            if reserved.replayed:
                raise ResearchCostUnavailable()
            uow.saved_event_reviews.admit(self.grant, binding)
            uow.daily_products.claim_bound(self.context, "news", binding, self.policy)
            uow.commit()
        self.registration_committed(binding)

    def registration_committed(self, binding: ModelRequestBinding) -> None:
        self.require_request(binding)
        self.registered = binding

    def invoked(self, binding: ModelRequestBinding) -> None:
        self.require_request(binding)
        with self.factory(self.context.owner_user_id) as uow:
            uow.saved_event_reviews.record(
                binding.operation_id, "invoked", binding.model_dump(mode="json")
            )
            uow.daily_products.record_saved_event_review(self.context, binding)
            uow.commit()

    def observe(self, receipt: ModelExecutionObservation) -> None:
        self.require_request(receipt.binding)
        with self.factory(self.context.owner_user_id) as uow:
            uow.saved_event_reviews.record(
                self.grant.operation_id, "observe", receipt.model_dump(mode="json")
            )
            uow.commit()

    def abandon_before_invocation(self, binding: ModelRequestBinding) -> None:
        if binding != self.registered:
            raise ResearchCostUnavailable()
        with self.factory(self.context.owner_user_id) as uow:
            state = uow.saved_event_reviews.read(self.grant.report_id)
            if state is None or state.registered_at is None or state.request != binding:
                raise ResearchCostUnavailable()
            proof = ModelRequestAbandonment(
                kind="news",
                binding=binding,
                reason="deadline_before_create",
                registered_at=state.registered_at,
                permit_dispatched_at=None,
                abandoned_at=datetime.now(UTC),
                prior_state_sha256=fingerprint(state.request.model_dump(mode="json")),
                released_units=self.policy.reserve("synthesis"),
            )
            uow.saved_event_reviews.record(
                binding.operation_id, "abandon", proof.model_dump(mode="json")
            )
            uow.daily_products.abandon_before_invocation(self.context, proof)
            uow.commit()

    def settle(
        self, operation: ResearchCostOperation, stage: CostStage, amount: int
    ) -> None:
        # Settlement requires the bound usage receipt.
        raise ResearchCostUnavailable()

    def settle_review(
        self,
        operation: ResearchCostOperation,
        receipt: ModelExecutionObservation,
        billing: dict[str, object],
        output_sha256: str | None,
        amount: int,
    ) -> None:
        self.require_request(receipt.binding)
        if (
            operation.owner != self.grant.owner_user_id
            or operation.operation_id != receipt.binding.operation_id
            or not receipt.terminal
            or self.policy.usage_cost("synthesis", billing) != amount
        ):
            raise ResearchCostUnavailable()
        with self.factory(operation.owner) as uow:
            observed = receipt.model_dump(mode="json")
            uow.saved_event_reviews.record(operation.operation_id, "observe", observed)
            uow.saved_event_reviews.record(
                operation.operation_id,
                "settle",
                {
                    "observation": observed,
                    "billing": billing,
                    "output_sha256": output_sha256,
                    "units": amount,
                },
            )
            uow.daily_products.record_saved_event_review(
                self.context, receipt.binding, amount=amount
            )
            uow.commit()

    def finish(self) -> None:
        # The grant remains consumed if no response or usage could be established.
        pass
