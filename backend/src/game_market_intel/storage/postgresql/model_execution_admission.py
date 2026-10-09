"""Confirmed, proof-bound execution receipts; never own provider IO or retries."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any, Literal, Protocol
from uuid import UUID

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.authentication.password_revalidation_scope import (
    completion_scope,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostPolicy,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.model_execution import (
    ExecutionKind,
    ModelExecutionObservation,
    ModelRequestBinding,
)
from game_market_intel.research_reports.product_execution import (
    current_product_execution,
)
from game_market_intel.storage.postgresql.daily_product import (
    PostgresqlDailyProductRepository,
)
from game_market_intel.storage.postgresql.model_execution import (
    PostgresqlModelExecutionRepository,
)


class ProductExecutionUnitOfWork(Protocol):
    @property
    def daily_products(self) -> PostgresqlDailyProductRepository: ...


class ExecutionUnitOfWork(ProductExecutionUnitOfWork, Protocol):
    @property
    def model_executions(self) -> PostgresqlModelExecutionRepository: ...
    def __enter__(self) -> ExecutionUnitOfWork: ...
    def __exit__(self, *args: Any) -> Literal[False]: ...
    def commit(self) -> None: ...


class BoundModelExecution:
    def __init__(
        self,
        factory: Callable[[UUID], ExecutionUnitOfWork],
        kind: ExecutionKind,
        operation: UUID,
        owner: UUID,
        authorization: BusinessSessionAuthorization | None,
        *,
        on_change: Callable[[], None] = lambda: None,
    ) -> None:
        if authorization is None or authorization.owner != owner:
            raise ResearchCostUncertain()
        self._factory, self._kind = factory, kind
        self._product = current_product_execution(owner)
        self._uncalled: ModelRequestBinding | None = None
        self._abandoned: ModelRequestBinding | None = None
        self._on_change = on_change
        self._operation, self._owner, self._authorization = (
            operation,
            owner,
            authorization,
        )

    def _record(
        self,
        binding: ModelRequestBinding,
        observation: ModelExecutionObservation | None,
        policy: ResearchCostPolicy | None = None,
    ) -> None:
        if self._product is not None and observation is None and policy is None:
            raise ResearchCostUncertain()
        if binding.operation_id != self._operation:
            raise ResearchCostUncertain()
        try:
            with (
                authorization_scope(self._authorization),
                completion_scope(observation is not None),
                self._factory(self._owner) as uow,
            ):
                uow.daily_products.lock_execution(required=self._product is not None)
                uow.model_executions.record(self._kind, binding, observation)
                if self._product is not None:
                    if observation is None:
                        assert policy is not None
                        uow.daily_products.claim_bound(
                            self._product, self._kind, binding, policy
                        )
                    else:
                        uow.daily_products.confirm_invocation(
                            self._product, self._kind, binding
                        )
                uow.commit()
        except Exception:
            # Unknown commit cannot yield a fresh executable provider permit.
            raise ResearchCostUncertain() from None

    def _changed(self) -> None:
        try:
            self._on_change()
        except Exception:
            logging.getLogger(__name__).warning("Model recovery wakeup failed.")

    def register(
        self, binding: ModelRequestBinding, policy: ResearchCostPolicy | None = None
    ) -> None:
        self._record(binding, None, policy)
        self._uncalled = binding
        self._changed()

    def registration_committed(self, binding: ModelRequestBinding) -> None:
        """Called only after the owning atomic dispatch transaction committed."""
        if self._product is None or binding.operation_id != self._operation:
            raise ResearchCostUncertain()
        self._uncalled = binding
        self._changed()

    def observe(self, observation: ModelExecutionObservation) -> None:
        self._uncalled = None
        self._record(observation.binding, observation)
        self._changed()

    def invoked(self, binding: ModelRequestBinding) -> None:
        """A completed transport call records a fact, not another execution permit."""
        self._uncalled = None
        if binding.operation_id != self._operation:
            raise ResearchCostUncertain()
        if self._product is None:
            return
        try:
            with (
                authorization_scope(self._authorization),
                completion_scope(True),
                self._factory(self._owner) as uow,
            ):
                uow.daily_products.confirm_invocation(
                    self._product, self._kind, binding
                )
                uow.commit()
        except Exception:
            raise ResearchCostUncertain() from None

    def abandon_before_invocation(self, binding: ModelRequestBinding) -> None:
        """Only the same worker's successful registration can attest no call.

        An observation/invocation, lost registration commit or restarted worker
        cannot infer this from a missing response. Unknown abandonment commits
        also do not authorize a local retry.
        """
        if binding.operation_id != self._operation or binding not in (
            self._uncalled,
            self._abandoned,
        ):
            raise ResearchCostUncertain()
        self._uncalled = None
        try:
            with (
                authorization_scope(self._authorization),
                completion_scope(True),
                self._factory(self._owner) as uow,
            ):
                uow.daily_products.lock_execution(required=self._product is not None)
                receipt = uow.model_executions.abandon_before_invocation(
                    self._kind, binding
                )
                if self._product is not None:
                    uow.daily_products.abandon_before_invocation(self._product, receipt)
                uow.commit()
        except Exception:
            # A lost acknowledgement retains uncertainty; never retry the POST.
            raise ResearchCostUncertain() from None
        self._abandoned = binding
        self._changed()

    def finish(self) -> None:
        try:
            with (
                authorization_scope(self._authorization),
                completion_scope(True),
                self._factory(self._owner) as uow,
            ):
                uow.daily_products.lock_execution(required=self._product is not None)
                uow.model_executions.finish(self._kind, self._operation)
                uow.commit()
        except Exception:
            raise ResearchCostUncertain() from None
        self._changed()
