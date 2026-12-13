"""Source scheduling values and scoped dispatch identity shared across adapters.

No database, HTTP, service orchestration or execution-capacity ownership here.
"""

from __future__ import annotations

import asyncio
import math
from contextvars import ContextVar
from dataclasses import dataclass
from time import monotonic
from typing import Literal, get_args
from uuid import UUID

type SourceProvider = Literal[
    "igdb",
    "wikidata",
    "steam",
    "opencritic",
    "itad",
    "gamalytic",
    "tavily",
    "official_site",
]
type SourcePurpose = Literal[
    "search", "prepare", "report", "price_refresh", "fee_read", "experiment"
]
type SourceWaitReason = Literal[
    "source_queue_full",
    "source_queue_duplicate",
    "source_owner_queue_full",
    "source_wait_expired",
    "source_budget_insufficient",
    "source_nested_acquisition",
    "source_turn_inactive",
]

PROVIDERS = get_args(SourceProvider.__value__)
PURPOSES = get_args(SourcePurpose.__value__)
MAX_SERVICE_SECONDS = 44.0
type TurnAction = Literal["enter", "claim", "finish", "cancel"]


class SourceTurnExpired(TimeoutError):
    """This scheduler's active turn expired; not proof of dispatch or fee state."""


class SourceWaitRejected(Exception):
    """A local pre-dispatch rejection, never proof about an earlier remote call."""

    def __init__(self, reason: SourceWaitReason) -> None:
        self.reason = reason
        super().__init__(reason)

    @property
    def outcome_reason(
        self,
    ) -> Literal["source_queue_busy", "source_wait_expired"] | None:
        """Project only ordinary pre-dispatch congestion, never a broken fence."""
        if self.reason in {"source_wait_expired", "source_budget_insufficient"}:
            return "source_wait_expired"
        if self.reason in {
            "source_queue_full",
            "source_owner_queue_full",
            "source_queue_duplicate",
        }:
            return "source_queue_busy"
        return None


@dataclass(frozen=True)
class SourceWork:
    owner: UUID
    request: UUID
    provider: SourceProvider
    purpose: SourcePurpose
    deadline: float
    service_seconds: float
    operation: UUID | None = None
    step: str = "primary"

    def validate(self) -> None:
        if (
            type(self.owner) is not UUID
            or type(self.request) is not UUID
            or self.owner.int == 0
            or self.request.int == 0
            or self.provider not in PROVIDERS
            or self.purpose not in PURPOSES
            or (
                self.purpose == "experiment"
                and (
                    self.provider not in ("igdb", "steam", "itad")
                    or type(self.operation) is not UUID
                    or not self.operation.int
                    or not isinstance(self.step, str)
                    or not self.step.startswith("study-")
                )
            )
            or (
                self.purpose == "fee_read"
                and (
                    self.provider != "tavily"
                    or self.step != "official-web-logs"
                    or self.service_seconds != 10
                    or self.operation != self.request
                )
            )
            or (
                self.purpose == "price_refresh"
                and (
                    self.provider != "itad"
                    or self.step != "primary"
                    or self.service_seconds != 8
                    or type(self.operation) is not UUID
                    or self.operation.int == 0
                )
            )
            or type(self.deadline) not in (int, float)
            or not math.isfinite(self.deadline)
            or self.deadline <= 0
            or type(self.service_seconds) not in (int, float)
            or not math.isfinite(self.service_seconds)
            or not 0 < self.service_seconds <= MAX_SERVICE_SECONDS
        ):
            raise ValueError("Invalid source scheduling scope.")


@dataclass(frozen=True)
class SourceTurnResult:
    outcome: str
    remaining_ms: int | None = None


@dataclass
class SourceDispatch:
    work: SourceWork
    task: asyncio.Task[object]
    deadline: float
    active: bool = True


SOURCE_TURN: ContextVar[SourceDispatch | None] = ContextVar(
    "durable_source_turn", default=None
)


def current_source_turn(owner: UUID) -> UUID | None:
    """An inherited worker context ceases to authorize after its scope closes."""
    value = SOURCE_TURN.get()
    if value is None:
        return None
    if not value.active or value.work.owner != owner or monotonic() >= value.deadline:
        raise SourceWaitRejected("source_turn_inactive")
    return value.work.request
