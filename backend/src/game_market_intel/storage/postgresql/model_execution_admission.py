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
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.model_execution import (
    ExecutionKind,
    ModelExecutionObservation,
    ModelRequestBinding,
)
from game_market_intel.storage.postgresql.model_execution import (
    PostgresqlModelExecutionRepository,
)


class ExecutionUnitOfWork(Protocol):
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
    ) -> None:
        if binding.operation_id != self._operation:
            raise ResearchCostUncertain()
        try:
            with (
                authorization_scope(self._authorization),
                completion_scope(observation is not None),
                self._factory(self._owner) as uow,
            ):
                uow.model_executions.record(self._kind, binding, observation)
                uow.commit()
        except Exception:
            # Unknown commit cannot yield a fresh executable provider permit.
            raise ResearchCostUncertain() from None

    def _changed(self) -> None:
        try:
            self._on_change()
        except Exception:
            logging.getLogger(__name__).warning("Model recovery wakeup failed.")

    def register(self, binding: ModelRequestBinding) -> None:
        self._record(binding, None)
        self._changed()

    def observe(self, observation: ModelExecutionObservation) -> None:
        self._record(observation.binding, observation)

    def finish(self) -> None:
        try:
            with (
                authorization_scope(self._authorization),
                completion_scope(True),
                self._factory(self._owner) as uow,
            ):
                uow.model_executions.finish(self._kind, self._operation)
                uow.commit()
        except Exception:
            raise ResearchCostUncertain() from None
        self._changed()
