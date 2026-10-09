"""Bounded offline ledger double; real PG concurrency is verified separately."""

from __future__ import annotations

from collections.abc import Callable
from threading import Lock
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from game_market_intel.research_reports.cost_policy import (
    CostStage,
    ResearchCostUnavailable,
)
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    ResearchCostOperation,
)

if TYPE_CHECKING:
    from test_research_cost_policy import synthetic_policy
else:
    from tests.unit.test_research_cost_policy import synthetic_policy


class SyntheticCostAdmission(ResearchCostAdmission):
    def __init__(self) -> None:
        self._queue = None
        self.policy = synthetic_policy()
        self.enabled = True
        self.eligible = {UUID(int=i) for i in (800, 900, 9876, *range(10000, 10100))}
        self.limit = 9_000_000
        self.held = self.spent = 0
        self.operations: dict[UUID, tuple[ResearchCostOperation, dict[str, str]]] = {}
        self.lock = Lock()
        self.source_authorizations: list[UUID] = []

    def authorize_source(self, owner: UUID) -> None:
        # This ledger double has no database. Real proof checks belong to task PG.
        if type(owner) is not UUID:
            raise ResearchCostUnavailable()
        self.source_authorizations.append(owner)

    def reserve(
        self,
        owner: UUID,
        model: str,
        *,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> ResearchCostOperation:
        if cancelled():
            raise ResearchCostUnavailable()
        with self.lock:
            risk = sum(self.policy.reserve(stage) for stage in self.policy.stages)
            if (
                not self.enabled
                or owner not in self.eligible
                or model != self.policy.model
            ):
                raise ResearchCostUnavailable()
            if self.held + self.spent + risk > self.limit:
                raise ResearchCostUnavailable()
            operation = ResearchCostOperation(uuid4(), owner, self.policy)
            self.operations[operation.operation_id] = (
                operation,
                {stage: "reserved" for stage in self.policy.stages},
            )
            self.held += risk
            return operation

    def dispatch(self, operation: ResearchCostOperation, stage: CostStage) -> None:
        with self.lock:
            receipt, states = self.operations[operation.operation_id]
            assert receipt == operation
            if not self.enabled or states.get(stage) != "reserved":
                raise ResearchCostUnavailable()
            before = operation.policy.stages[: operation.policy.stages.index(stage)]
            if any(states[prior] != "settled" for prior in before):
                raise ResearchCostUnavailable()
            states[stage] = "dispatched"

    def settle(
        self, operation: ResearchCostOperation, stage: CostStage, amount: int
    ) -> None:
        with self.lock:
            _, states = self.operations[operation.operation_id]
            assert states[stage] == "dispatched"
            assert type(amount) is int and 0 <= amount <= self.policy.reserve(stage)
            states[stage] = "settled"
            self.held -= self.policy.reserve(stage)
            self.spent += amount

    def close(self, operation: ResearchCostOperation) -> None:
        with self.lock:
            _, states = self.operations[operation.operation_id]
            for stage in operation.policy.stages:
                if states[stage] == "reserved":
                    states[stage] = "released"
                    self.held -= self.policy.reserve(stage)
