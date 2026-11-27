"""Bounded deferred web accounting metadata, never dispatch or fee authority.

SQL must independently seal collected sources, acknowledge the product handoff,
claim a lookup before I/O, and verify posted receipts before waking that product.
These values contain no credential, page body, new reservation or model permit.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.itad_projection import Closed

type WebAccountingPolicy = Literal[
    "official-web-accounting-wait-v1", "official-web-accounting-wait-v2"
]
type WebAccountingVersion = Literal[
    "official-web-accounting-wait-v1",
    "reviewed-event-accounting-wait-v1",
    "official-web-accounting-wait-v2",
    "reviewed-event-accounting-wait-v2",
]

# The execution plan allocates the same time to the news phase in both policies.
WEB_ACCOUNTING_WAIT_SECONDS = 1800
# A lookup lease covers source-queue waiting, the Logs request and acknowledgement.
WEB_ACCOUNTING_LOOKUP_LEASE_SECONDS = 120
WEB_ACCOUNTING_MIN_READ_INTERVAL = 300
WEB_ACCOUNTING_READ_OFFSETS = (0, 300, 900, 1500)
LATE_LOG_READ_OFFSETS = (0, 900, 1500, 2400)


def lookup_offsets(version: WebAccountingVersion) -> tuple[int, ...]:
    if version.endswith("-v2"):
        return LATE_LOG_READ_OFFSETS
    return WEB_ACCOUNTING_READ_OFFSETS


def accounting_window_seconds(version: WebAccountingVersion) -> int:
    if version.endswith("-v2"):
        return LATE_LOG_READ_OFFSETS[-1] + WEB_ACCOUNTING_LOOKUP_LEASE_SECONDS
    return WEB_ACCOUNTING_WAIT_SECONDS


class WebAccountingReference(Closed):
    operation_id: UUID
    binding_sha256: Hash
    content_sha256: Hash
    endpoint: Literal["search", "extract"]

    @model_validator(mode="after")
    def nonempty_operation(self) -> Self:
        if not self.operation_id.int:
            raise ValueError("Web accounting operation is empty.")
        return self


class WebAccountingLookup(Closed):
    ordinal: int = Field(ge=1, le=4)
    lookup_id: UUID
    worker_id: UUID
    claimed_at: datetime
    lease_expires_at: datetime
    finished_at: datetime | None = None
    outcome: Literal["missing", "matched", "unavailable", "abandoned"] | None = None
    log_response_sha256: Hash | None = None
    matched_operations: tuple[UUID, ...] = Field(default=(), max_length=2)
    _utc = field_validator("claimed_at", "lease_expires_at")(utc)

    @model_validator(mode="after")
    def finite_lookup(self) -> Self:
        if (
            not self.lookup_id.int
            or not self.worker_id.int
            or not self.claimed_at
            < self.lease_expires_at
            <= self.claimed_at + timedelta(seconds=WEB_ACCOUNTING_LOOKUP_LEASE_SECONDS)
            or (self.finished_at is None) != (self.outcome is None)
            or len(set(self.matched_operations)) != len(self.matched_operations)
            or any(not operation.int for operation in self.matched_operations)
        ):
            raise ValueError("Web accounting lookup identity or lease differs.")
        if self.finished_at is not None:
            utc(self.finished_at)
            if self.finished_at < self.claimed_at or (
                self.outcome == "abandoned" and self.finished_at < self.lease_expires_at
            ):
                raise ValueError("Web accounting lookup completion is out of order.")
        if self.outcome == "matched":
            if not self.matched_operations or self.log_response_sha256 is None:
                raise ValueError(
                    "Matched accounting requires exact receipt references."
                )
        elif self.matched_operations or self.log_response_sha256 is not None:
            raise ValueError("Unavailable accounting cannot invent matched receipts.")
        return self


class OfficialWebAccountingWait(Closed):
    version: WebAccountingVersion = "official-web-accounting-wait-v1"
    owner_user_id: UUID
    request_id: UUID
    request_sha256: Hash
    plan_sha256: Hash
    checkpoint_sha256: Hash
    news_run_id: UUID
    news_collection_sha256: Hash
    sources: tuple[WebAccountingReference, ...] = Field(min_length=1, max_length=2)
    opened_at: datetime
    deadline_at: datetime
    lookups: tuple[WebAccountingLookup, ...] = Field(default=(), max_length=4)
    closed_at: datetime | None = None
    close_reason: Literal["ready", "expired", "cancelled", "unavailable"] | None = None
    _utc = field_validator("opened_at", "deadline_at")(utc)

    @property
    def policy(self) -> WebAccountingPolicy:
        if self.version.endswith("-v2"):
            return "official-web-accounting-wait-v2"
        return "official-web-accounting-wait-v1"

    @property
    def after_event_review(self) -> bool:
        return self.version.startswith("reviewed-event-")

    @property
    def context(self) -> ProductExecutionContext:
        return ProductExecutionContext(
            self.owner_user_id, self.request_id, self.request_sha256
        )

    @property
    def sha256(self) -> str:
        return fingerprint(self.model_dump(mode="json"))

    def _due_after(self, previous: tuple[WebAccountingLookup, ...]) -> datetime | None:
        offsets = lookup_offsets(self.version)
        if len(previous) >= len(offsets):
            return None
        due = self.opened_at + timedelta(seconds=offsets[len(previous)])
        if previous:
            ended = previous[-1].finished_at
            if ended is None:
                return None
            # Missed slots never produce a burst of catch-up queries after restart.
            due = max(due, ended + timedelta(seconds=WEB_ACCOUNTING_MIN_READ_INTERVAL))
        return due if due < self.deadline_at else None

    @property
    def next_lookup_at(self) -> datetime | None:
        return None if self.closed_at is not None else self._due_after(self.lookups)

    @model_validator(mode="after")
    def immutable_scope_and_schedule(self) -> Self:
        self.context
        operations = {row.operation_id for row in self.sources}
        if (
            not self.news_run_id.int
            or len(operations) != len(self.sources)
            or len({row.endpoint for row in self.sources}) != len(self.sources)
            or len({row.binding_sha256 for row in self.sources}) != len(self.sources)
            or not self.opened_at
            < self.deadline_at
            <= self.opened_at
            + timedelta(seconds=accounting_window_seconds(self.version))
            or (self.closed_at is None) != (self.close_reason is None)
        ):
            raise ValueError("Web accounting wait scope or fixed deadline differs.")
        if len({row.lookup_id for row in self.lookups}) != len(self.lookups):
            raise ValueError("Web accounting lookup identity was reused.")
        matched: set[UUID] = set()
        for index, row in enumerate(self.lookups):
            due = self._due_after(self.lookups[:index])
            if (
                row.ordinal != index + 1
                or due is None
                or not due <= row.claimed_at < self.deadline_at
                or row.lease_expires_at > self.deadline_at
                or not set(row.matched_operations) <= operations
                or (row.finished_at is None and index != len(self.lookups) - 1)
            ):
                raise ValueError(
                    "Web accounting lookup is outside its finite schedule."
                )
            matched.update(row.matched_operations)
        if self.closed_at is not None:
            utc(self.closed_at)
            if self.closed_at < self.opened_at or any(
                row.finished_at is None or row.finished_at > self.closed_at
                for row in self.lookups
            ):
                raise ValueError(
                    "Web accounting closure precedes completed lookup work."
                )
            if self.close_reason == "ready" and (
                matched != operations
                or self.closed_at >= self.deadline_at
                or any(row.finished_at is None for row in self.lookups)
            ):
                raise ValueError(
                    "Ready accounting lacks all bounded receipt references."
                )
            if self.close_reason == "expired" and self.closed_at < self.deadline_at:
                raise ValueError("Web accounting deadline has not expired.")
        return self

    def require_continuation(self, previous: OfficialWebAccountingWait) -> None:
        """Reject rewritten history; storage still owns transition and fee checks."""
        mutable = {"lookups", "closed_at", "close_reason"}
        if self.model_dump(exclude=mutable) != previous.model_dump(exclude=mutable):
            raise ValueError("Web accounting continuation changed its original scope.")
        if previous.closed_at is not None:
            if self != previous:
                raise ValueError("Closed web accounting cannot be reopened.")
            return
        if (
            len(self.lookups) < len(previous.lookups)
            or len(self.lookups) > len(previous.lookups) + 1
        ):
            raise ValueError("Web accounting continuation changed its lookup prefix.")
        for index, old in enumerate(previous.lookups):
            new = self.lookups[index]
            if old.finished_at is not None:
                if new != old:
                    raise ValueError("Web accounting continuation rewrote a receipt.")
            elif new.model_dump(
                exclude={
                    "finished_at",
                    "outcome",
                    "log_response_sha256",
                    "matched_operations",
                }
            ) != old.model_dump(
                exclude={
                    "finished_at",
                    "outcome",
                    "log_response_sha256",
                    "matched_operations",
                }
            ):
                raise ValueError(
                    "Web accounting continuation replaced its claimed lookup."
                )
