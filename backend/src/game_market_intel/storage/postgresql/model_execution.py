"""Owner-bound short transactions for remote execution evidence."""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_execution import (
    ExecutionKind,
    ModelExecutionObservation,
    ModelRequestBinding,
)


class PostgresqlModelExecutionRepository:
    def __init__(
        self, session: Session, owner: UUID, assert_active: Callable[[], None]
    ) -> None:
        self._session, self._owner, self._assert_active = session, owner, assert_active

    def _bound(self) -> None:
        self._assert_active()
        self._session.execute(text("SET LOCAL statement_timeout='5s'"))
        self._session.execute(text("SET LOCAL lock_timeout='1s'"))

    def record(
        self,
        kind: ExecutionKind,
        binding: ModelRequestBinding,
        observation: ModelExecutionObservation | None = None,
    ) -> None:
        self._bound()
        if observation is not None and observation.binding != binding:
            raise ResearchCostUnavailable()
        value = self._session.execute(
            text(
                "SELECT gmi.record_model_execution(:owner,:kind,:operation,:stage,"
                "CAST(:binding AS jsonb),CAST(:observation AS jsonb))"
            ),
            {
                "owner": self._owner,
                "kind": kind,
                "operation": binding.operation_id,
                "stage": binding.stage,
                "binding": binding.model_dump_json(),
                "observation": (
                    observation.model_dump_json() if observation is not None else None
                ),
            },
        ).scalar_one()
        if value is not True:
            raise ResearchCostUnavailable()

    def finish(self, kind: ExecutionKind, operation: UUID) -> bool:
        self._bound()
        value = self._session.execute(
            text("SELECT gmi.release_model_execution(:owner,:kind,:operation)"),
            {"owner": self._owner, "kind": kind, "operation": operation},
        ).scalar_one()
        if type(value) is not bool:
            raise ResearchCostUnavailable()
        return value
