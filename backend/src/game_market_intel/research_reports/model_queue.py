"""Fair admission is separate from cost, remote state and provider retries."""

from collections.abc import Callable
from typing import Literal, Protocol
from uuid import UUID

from game_market_intel.research_reports.model_execution import ExecutionKind

type QueueReason = Literal["queue_full", "queue_duplicate", "queue_expired"]


class ModelQueueUnavailable(Exception):
    def __init__(self, reason: QueueReason) -> None:
        self.reason = reason
        super().__init__("Model queue admission unavailable.")


class ModelQueue(Protocol):
    def acquire(
        self,
        owner: UUID,
        kind: ExecutionKind,
        operation: UUID,
        *,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> None: ...

    def cancel(self, owner: UUID, kind: ExecutionKind, operation: UUID) -> None: ...
