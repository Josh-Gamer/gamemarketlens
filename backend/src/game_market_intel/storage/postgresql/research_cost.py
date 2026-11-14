"""Short owner-bound UoW commands; never hold a transaction across provider IO."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
    current_authorization,
)
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
    ControlledResearchExecution,
)
from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostPolicy,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.model_execution import (
    ModelExecutionFactory,
    ModelExecutionRecorder,
    ModelRequestBinding,
)
from game_market_intel.research_reports.model_queue import ModelQueue
from game_market_intel.research_reports.product_execution import (
    ProductExecutionContext,
    current_product_execution,
)
from game_market_intel.research_reports.root_wait_budget import RootExecutionWindow
from game_market_intel.storage.postgresql.daily_product import (
    PostgresqlDailyProductRepository,
)
from game_market_intel.storage.postgresql.model_execution import (
    PostgresqlModelExecutionRepository,
)
from game_market_intel.storage.postgresql.password_authorization import (
    require_transaction_authorization,
)
from game_market_intel.storage.postgresql.product_request_registration import (
    bind_product_operation,
    confirm_product_registration,
    register_product_request,
)


class CostUnitOfWork(Protocol):
    @property
    def daily_products(self) -> PostgresqlDailyProductRepository: ...
    @property
    def research_cost(self) -> PostgresqlResearchCostRepository: ...
    @property
    def model_executions(self) -> PostgresqlModelExecutionRepository: ...
    def __enter__(self) -> CostUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...


class PostgresqlResearchCostRepository:
    def __init__(
        self, session: Session, owner: UUID, assert_active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._assert_active = session, owner, assert_active

    def authorize_source(self) -> None:
        self._assert_active()
        require_transaction_authorization(self._session, self._owner)

    def check_availability(self) -> None:
        self._assert_active()
        value = self._session.execute(
            text("SELECT gmi.research_cost_availability(:owner)"),
            {"owner": self._owner},
        ).scalar_one()
        if value == "authentication_required":
            raise SessionAuthorizationRequired()
        if value in {
            "busy",
            "recovery_required",
            "disabled",
            "owner_risk_pending",
            "risk_capacity",
            "owner_risk_cooldown",
            "owner_risk_rate_limit",
            "risk_cooldown",
            "risk_budget",
        }:
            raise ResearchCostUnavailable(value)
        if value != "available":
            raise ResearchCostUnavailable()

    def policy(self) -> ResearchCostPolicy:
        self._assert_active()
        value = self._session.execute(
            text("SELECT policy FROM gmi.research_cost_control")
        ).scalar_one()
        return ResearchCostPolicy.model_validate(value)

    def command(
        self,
        operation: UUID,
        action: str,
        *,
        policy: ResearchCostPolicy | None = None,
        stage: CostStage | None = None,
        amount: int | None = None,
    ) -> dict[str, Any]:
        self._assert_active()
        value = self._session.execute(
            text(
                "SELECT gmi.research_cost_command(:owner,:operation,:action,"
                ":stage,CAST(:policy AS jsonb),:amount)"
            ),
            {
                "owner": self._owner,
                "operation": operation,
                "action": action,
                "stage": stage,
                "policy": policy.model_dump_json() if policy is not None else None,
                "amount": amount,
            },
        ).scalar_one()
        if type(value) is not dict:
            raise ResearchCostUnavailable()
        if value == {"outcome": "authentication_required"}:
            raise SessionAuthorizationRequired()
        return value


@dataclass(frozen=True, repr=False)
class ResearchCostOperation:
    operation_id: UUID
    owner: UUID
    policy: ResearchCostPolicy
    context: ControlledResearchExecution | None = None
    authorization: BusinessSessionAuthorization | None = None
    execution: ModelExecutionRecorder | None = None
    product: ProductExecutionContext | None = field(default=None, kw_only=True)
    root_window: RootExecutionWindow | None = field(default=None, kw_only=True)

    def __post_init__(self) -> None:
        current = current_product_execution(self.owner)
        product = self.product if self.product is not None else current
        if product is not None and (
            product.owner_user_id != self.owner
            or self.execution is None
            or (current is not None and current != product)
        ):
            raise ResearchCostUnavailable()
        if self.root_window is not None and (
            product is None
            or self.root_window.owner_user_id != self.owner
            or self.root_window.operation_id != self.operation_id
            or self.root_window.request_id != product.attempt_id
            or self.root_window.request_sha256 != product.request_sha256
        ):
            raise ResearchCostUnavailable()
        object.__setattr__(self, "product", product)


class ResearchCostAdmission:
    def __init__(
        self,
        uow_factory: Callable[[UUID], CostUnitOfWork],
        *,
        controlled: ControlledResearchAdmission | None = None,
        context: ControlledResearchExecution | None = None,
        availability: bool = False,
        execution_factory: ModelExecutionFactory | None = None,
        queue: ModelQueue | None = None,
    ) -> None:
        self._queue = queue
        self._execution_factory = execution_factory
        self._uow_factory = uow_factory
        self._controlled, self._context = controlled, context
        self._availability = availability

    @property
    def scheduled(self) -> bool:
        return self._queue is not None

    def for_controlled(
        self, controlled: ControlledResearchAdmission
    ) -> ResearchCostAdmission:
        if self._context is not None:
            raise ResearchCostUnavailable()
        return ResearchCostAdmission(
            self._uow_factory,
            controlled=controlled,
            availability=self._availability,
            execution_factory=self._execution_factory,
            queue=self._queue,
        )

    def for_execution(
        self, context: ControlledResearchExecution
    ) -> ResearchCostAdmission:
        if self._controlled is None:
            raise ResearchCostUnavailable()
        self._controlled.check(context, context.owner)
        return ResearchCostAdmission(
            self._uow_factory,
            controlled=self._controlled,
            context=context,
            availability=self._availability,
            execution_factory=self._execution_factory,
            queue=self._queue,
        )

    def authorize_source(self, owner: UUID) -> None:
        try:
            with self._uow_factory(owner) as uow:
                uow.research_cost.authorize_source()
        except SessionAuthorizationRequired:
            raise
        except Exception:
            raise ResearchCostUnavailable() from None

    def reserve(
        self,
        owner: UUID,
        model: str,
        *,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> ResearchCostOperation:
        # Authorization is checked again under the cost transaction's locks.
        if type(owner) is not UUID or type(model) is not str or cancelled():
            raise ResearchCostUnavailable()
        if (
            current_product_execution(owner) is not None
            and self._execution_factory is None
        ):
            raise ResearchCostUnavailable()
        operation = uuid4()
        joint = self._controlled.config.joint if self._controlled is not None else None
        if joint is not None and joint.one_root is not None:
            operation = joint.one_root.operation_id
        product = bind_product_operation(
            self._uow_factory, owner, "research", operation
        )
        if self._queue is not None:
            self._queue.acquire(owner, "research", operation, cancelled=cancelled)
        try:
            if cancelled():
                raise ResearchCostUnavailable()
            with self._uow_factory(owner) as uow:
                uow.daily_products.lock_execution(required=product is not None)
                if self._availability:
                    uow.research_cost.check_availability()
                policy = uow.research_cost.policy()
                policy.check_execution()
                if policy.model != model:
                    raise ResearchCostUnavailable()
                if self._controlled is not None:
                    self._controlled.check(self._context, owner, policy)
                    joint = self._controlled.config.joint
                    if joint is not None and joint.one_root is not None:
                        joint.one_root.require_run(
                            joint.scope,
                            joint.manifest_id,
                            joint.one_root.operation_id,
                            joint.one_root.opencritic_grant_id,
                        )
                        # The existing durable operation PK rejects reuse even
                        # after close, process restart, deployment or sign-in.
                        operation = joint.one_root.operation_id
                proof = current_authorization()
                recorder = (
                    self._execution_factory(operation, owner, proof)
                    if self._execution_factory is not None
                    else None
                )
                result = uow.research_cost.command(operation, "reserve", policy=policy)
                budget = (
                    uow.daily_products.operation(product, "research", operation)
                    if product is not None
                    else None
                )
                expected: dict[str, Any] = {
                    "outcome": "reserved",
                    "policy": policy.model_dump(mode="json"),
                }
                root_window = None
                if isinstance(budget, AutomaticProductBudget) and budget.root_wait:
                    raw_window = result.get("root_window")
                    root_window = RootExecutionWindow.model_validate_json(
                        json.dumps(raw_window)
                    )
                    if (
                        root_window.profile != budget.root_wait
                        or root_window.plan_sha256 != budget.plan_sha256
                    ):
                        raise ResearchCostUnavailable()
                    expected["root_window"] = raw_window
                if result != expected:
                    raise ResearchCostUnavailable()
                reserved = ResearchCostOperation(
                    operation,
                    owner,
                    policy,
                    self._context,
                    proof,
                    recorder,
                    product=product,
                    root_window=root_window,
                )
                uow.commit()
        except (SessionAuthorizationRequired, ResearchCostUnavailable):
            if self._queue is not None:
                self._queue.cancel(owner, "research", operation)
            raise
        except Exception as error:
            if self._queue is not None:
                self._queue.cancel(owner, "research", operation)
            from game_market_intel.storage.postgresql.model_risk_errors import (
                model_risk_rejection,
            )

            # A failed reservation never yields an executable provider permit.
            raise model_risk_rejection(error) or ResearchCostUnavailable() from None
        return reserved

    def _command(
        self,
        operation: ResearchCostOperation,
        action: str,
        expected: str,
        *,
        stage: CostStage | None = None,
        amount: int | None = None,
        registration: ModelRequestBinding | None = None,
    ) -> None:
        if registration is not None and (
            action != "dispatch" or stage != registration.stage
        ):
            raise ResearchCostUnavailable()
        if self._controlled is not None and (
            self._context is None
            or operation.context is not self._context
            or operation.owner != self._context.owner
        ):
            raise ResearchCostUnavailable()
        from game_market_intel.authentication.password_revalidation_scope import (
            completion_scope,
        )

        commit_attempted = False
        try:
            with (
                authorization_scope(operation.authorization),
                completion_scope(action in {"settle", "close"}),
                self._uow_factory(operation.owner) as uow,
            ):
                uow.daily_products.lock_execution(
                    required=operation.product is not None
                )
                if action == "dispatch" and self._controlled is not None:
                    self._controlled.check(
                        operation.context, operation.owner, operation.policy
                    )
                result = uow.research_cost.command(
                    operation.operation_id,
                    action,
                    policy=operation.policy,
                    stage=stage,
                    amount=amount,
                )
                if result != {"outcome": expected}:
                    raise ResearchCostUnavailable()
                if registration is not None:
                    register_product_request(uow, operation, "research", registration)
                if action == "settle" and operation.product is not None:
                    if stage is None or amount is None:
                        raise ResearchCostUnavailable()
                    uow.daily_products.settle_bound(
                        operation.product,
                        "research",
                        operation.operation_id,
                        stage,
                        amount,
                    )
                commit_attempted = True
                uow.commit()
            if registration is not None:
                confirm_product_registration(operation, registration)
        except Exception:
            if commit_attempted:
                raise ResearchCostUncertain() from None
            raise

    def dispatch(self, operation: ResearchCostOperation, stage: CostStage) -> None:
        try:
            operation.policy.check_execution()
            self._command(operation, "dispatch", "authorized", stage=stage)
        except (ResearchCostUnavailable, ResearchCostUncertain):
            raise
        except Exception:
            raise ResearchCostUnavailable() from None

    def dispatch_product(
        self, operation: ResearchCostOperation, binding: ModelRequestBinding
    ) -> None:
        try:
            operation.policy.check_execution()
            self._command(
                operation,
                "dispatch",
                "authorized",
                stage=binding.stage,
                registration=binding,
            )
        except (ResearchCostUnavailable, ResearchCostUncertain):
            raise
        except Exception:
            raise ResearchCostUnavailable() from None

    def settle(
        self, operation: ResearchCostOperation, stage: CostStage, amount: int
    ) -> None:
        try:
            self._command(operation, "settle", "settled", stage=stage, amount=amount)
        except Exception:
            raise ResearchCostUncertain() from None

    def close(self, operation: ResearchCostOperation) -> None:
        try:
            self._command(operation, "close", "closed")
            if operation.execution is not None:
                operation.execution.finish()
        except Exception:
            raise ResearchCostUncertain() from None


def configure_synthetic_cost(
    session: Session,
    policy: ResearchCostPolicy,
    *,
    limit: int,
    concurrent: int,
    enabled: bool,
    owner: UUID | None = None,
    owner_limit: int = 0,
    owner_concurrent: int = 1,
    eligible: bool = False,
) -> None:
    """Task-PG helper only. Operator role owns configuration, never runtime.

    No URL/env loader, Web endpoint, first-user provisioning or implicit commit.
    Production activation needs a separately approved operator procedure.
    """
    if not policy.synthetic:
        raise ResearchCostUnavailable()
    session.execute(
        text(
            "SELECT gmi.configure_research_cost(CAST(:policy AS jsonb),:limit,"
            ":concurrent,:enabled,:owner,:owner_limit,:owner_concurrent,:eligible)"
        ),
        {
            "policy": json.dumps(policy.model_dump(mode="json")),
            "limit": limit,
            "concurrent": concurrent,
            "enabled": enabled,
            "owner": owner,
            "owner_limit": owner_limit,
            "owner_concurrent": owner_concurrent,
            "eligible": eligible,
        },
    )
