"""Inactive C dispatch adapter; no admission, worker wiring or provider retry."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any, Literal, Protocol
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.event_model_input import PreparedEventInput
from game_market_intel.research_reports.model_execution import (
    ModelRequestBinding,
    ProductModelExecutionRecorder,
)
from game_market_intel.research_reports.news_model_input import (
    PreparedNewsInput,
)
from game_market_intel.research_reports.news_provider import NewsModelBinding
from game_market_intel.research_reports.product_execution import (
    current_product_execution,
)
from game_market_intel.storage.postgresql.automatic_collection import canonical
from game_market_intel.storage.postgresql.product_request_registration import (
    ProductRegistrationUnitOfWork,
    confirm_product_registration,
    record_product_dispatch,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation


class PostgresqlNewsModelCostRepository:
    """Candidate restricted calls expose checked receipts, never credential rows."""

    def __init__(
        self, session: Session, owner: UUID, assert_active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._assert_active = session, owner, assert_active

    def reserve(
        self, prepared: PreparedNewsInput | PreparedEventInput, operation: UUID
    ) -> NewsModelBinding:
        """Recapture stored authority and reserve on the database's fixed clock."""
        self._assert_active()
        if (
            prepared.journal.owner_user_id != self._owner
            or type(operation) is not UUID
            or not operation.int
        ):
            raise ResearchCostUnavailable()
        stamp = self._session.scalar(text("SELECT clock_timestamp()"))
        if type(stamp) is not datetime or stamp.utcoffset() is None:
            raise ResearchCostUnavailable()
        binding = prepared.model_binding(operation, now=stamp)
        digest = self._session.scalar(
            text("SELECT gmi.reserve_news_models(:owner,:operation,:binding)"),
            dict(owner=self._owner, operation=operation, binding=canonical(binding)),
        )
        if type(digest) is not str or digest != binding.sha256:
            raise ResearchCostUnavailable()
        return binding

    def require_binding(self, binding: NewsModelBinding) -> None:
        self._assert_active()
        if binding.owner_user_id != self._owner:
            raise ResearchCostUnavailable()
        # The existing restricted entry checks identity, live phase, fees and
        # retained input, returning only a boolean. Internal execution rows and
        # their session/credential fields remain inaccessible to this role.
        valid = self._session.scalar(
            text(
                "SELECT gmi.news_model_cost_command("
                ":owner,:operation,:digest,'check',NULL,NULL)"
            ),
            dict(
                owner=self._owner,
                operation=binding.operation_id,
                digest=binding.sha256,
            ),
        )
        if valid is not True:
            raise ResearchCostUnavailable()

    def command(
        self,
        binding: NewsModelBinding,
        action: Literal["dispatch", "settle", "close"],
        stage: CostStage | None = None,
        amount: int | None = None,
    ) -> None:
        self._assert_active()
        if (
            binding.owner_user_id != self._owner
            or action not in {"dispatch", "settle", "close"}
            or (action == "close" and stage is not None)
            or (action != "close" and stage not in {"extraction", "synthesis"})
            or (action == "settle" and (type(amount) is not int or amount < 0))
            or (action != "settle" and amount is not None)
        ):
            raise ResearchCostUnavailable()
        accepted = self._session.scalar(
            text(
                "SELECT gmi.news_model_cost_command("
                ":owner,:operation,:digest,:action,:stage,:amount)"
            ),
            dict(
                owner=self._owner,
                operation=binding.operation_id,
                digest=binding.sha256,
                action=action,
                stage=stage,
                amount=amount,
            ),
        )
        # False is an exact idempotent settlement/closure, never a new dispatch.
        if type(accepted) is not bool or (action == "dispatch" and not accepted):
            raise ResearchCostUnavailable()


class NewsCostUnitOfWork(ProductRegistrationUnitOfWork, Protocol):
    @property
    def news_model_cost(self) -> PostgresqlNewsModelCostRepository: ...
    def __enter__(self) -> NewsCostUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...


class NewsModelCostExecution:
    """Consume an already reserved C operation, preserving its original binding.

    No source work, queue acquisition or reservation happens here. Runtime
    construction and the successor catalog remain separate activation gates.
    """

    def __init__(
        self,
        factory: Callable[[UUID], NewsCostUnitOfWork],
        operation: ResearchCostOperation,
        binding: NewsModelBinding,
    ) -> None:
        self._binding = NewsModelBinding.model_validate_json(binding.model_dump_json())
        if (
            operation.operation_id != binding.operation_id
            or operation.owner != binding.owner_user_id
            or operation.product != binding.context
            or operation.policy != binding.cost
            or operation.context is not None
            or operation.authorization is None
            or operation.authorization.owner != operation.owner
            or not isinstance(operation.execution, ProductModelExecutionRecorder)
        ):
            raise ResearchCostUnavailable()
        self._factory, self._operation = factory, operation

    def require_news(self, binding: NewsModelBinding) -> None:
        if (
            binding != self._binding
            or current_product_execution(binding.owner_user_id) != binding.context
        ):
            raise ResearchCostUnavailable()
        with authorization_scope(self._operation.authorization):
            # These are nonmutating preflight checks, not one dispatch permit.
            # Release the first account lock before the independent fee/input
            # check. The later atomic dispatch still repeats both protections.
            with self._factory(binding.owner_user_id) as uow:
                uow.daily_products.lock_execution(required=True)
                uow.daily_products.operation(
                    binding.context, "news", binding.operation_id
                )
            with self._factory(binding.owner_user_id) as uow:
                uow.daily_products.lock_execution(required=True)
                uow.news_model_cost.require_binding(binding)
        # No commit, cached authority or transport permit is returned.

    def dispatch(self, operation: ResearchCostOperation, stage: CostStage) -> None:
        raise ResearchCostUnavailable()  # C cannot use an unregistered legacy path.

    def _command(
        self,
        operation: ResearchCostOperation,
        action: Literal["dispatch", "settle", "close"],
        *,
        stage: CostStage | None = None,
        amount: int | None = None,
        registration: ModelRequestBinding | None = None,
    ) -> None:
        if operation is not self._operation:
            raise ResearchCostUnavailable()
        if action == "dispatch" and (
            registration is None
            or registration.operation_id != operation.operation_id
            or registration.model != operation.policy.model
            or registration.stage not in {"extraction", "synthesis"}
            or stage != registration.stage
            or current_product_execution(operation.owner) != self._binding.context
        ):
            raise ResearchCostUnavailable()
        commit_attempted = False
        try:
            with (
                authorization_scope(operation.authorization),
                completion_scope(action != "dispatch"),
                self._factory(operation.owner) as uow,
            ):
                uow.daily_products.lock_execution(required=True)
                uow.news_model_cost.command(self._binding, action, stage, amount)
                if registration is not None:
                    # The dispatch command verified the original operation, live
                    # worker and complete saved input in this transaction.
                    uow.daily_products.validate_news_execution_budget(
                        self._binding.context
                    )
                    record_product_dispatch(
                        uow,
                        self._binding.context,
                        "news",
                        registration,
                        operation.policy,
                    )
                if action == "settle":
                    if stage is None or amount is None:
                        raise ResearchCostUnavailable()
                    uow.daily_products.settle_bound(
                        self._binding.context,
                        "news",
                        operation.operation_id,
                        stage,
                        amount,
                    )
                commit_attempted = True
                uow.commit()
            if registration is not None:
                confirm_product_registration(operation, registration)
        except Exception:
            if commit_attempted or action != "dispatch":
                raise ResearchCostUncertain() from None
            raise ResearchCostUnavailable() from None

    def dispatch_product(
        self, operation: ResearchCostOperation, binding: ModelRequestBinding
    ) -> None:
        self._command(operation, "dispatch", stage=binding.stage, registration=binding)

    def settle(
        self, operation: ResearchCostOperation, stage: CostStage, amount: int
    ) -> None:
        self._command(operation, "settle", stage=stage, amount=amount)

    def close(self, operation: ResearchCostOperation) -> None:
        self._command(operation, "close")
        if operation.execution is not None:
            operation.execution.finish()
