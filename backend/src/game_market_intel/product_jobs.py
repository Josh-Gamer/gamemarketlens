"""Typed durable job state; parsing never authorizes execution or settlement.

The repository must establish owner/session admission and compare the current
lease inside the same transaction as each protected side effect. This module
contains no production defaults, credentials, commands or provider responses.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from game_market_intel.daily_product_usage import (
    ProductAttempt,
    ProductKind,
    require_utc,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_contract import Hash

type ProductJobState = Literal[
    "queued",
    "processing",
    "awaiting_auth",
    "recovering",
    "completed",
    "partial",
    "failed",
    "cancelled",
    "expired",
]
type ProductJobPhase = Literal[
    "preparation",
    "sources",
    "extraction",
    "synthesis",
    "strategy",
    "translation",
    "publication",
]
TERMINAL_JOB_STATES = frozenset(
    {"completed", "partial", "failed", "cancelled", "expired"}
)


class JobRecord(BaseModel):
    model_config = ConfigDict(
        strict=True, frozen=True, extra="forbid", hide_input_in_errors=True
    )


class PublicProductJob(JobRecord):
    """Allowlisted owner response, never a claim or an execution permission.

    A processing claim can precede actual work. Only the execution timestamps
    and phase say that work began; recovering and awaiting_auth are not terminal.
    """

    request_id: UUID
    kind: ProductKind
    state: ProductJobState
    phase: ProductJobPhase | None
    revision: int = Field(ge=1, le=2_147_483_647)
    accepted_at: datetime
    wait_deadline: datetime
    execution_started_at: datetime | None
    execution_deadline: datetime | None
    closed_at: datetime | None
    cancellation_requested_at: datetime | None
    report_id: str | None = Field(pattern=r"^report-[0-9a-f]{12}$")
    waiting_for: Literal["source_accounting"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def coherent_public_state(self) -> Self:
        if not self.request_id.int:
            raise ValueError("Product request identity is unavailable.")
        if self.waiting_for is not None and (
            self.state != "recovering"
            or self.kind != "report"
            or self.cancellation_requested_at is not None
            or self.execution_started_at is None
        ):
            raise ValueError("Product accounting wait differs from its live task.")
        for timestamp in (
            self.accepted_at,
            self.wait_deadline,
            self.execution_started_at,
            self.execution_deadline,
            self.closed_at,
            self.cancellation_requested_at,
        ):
            if timestamp is not None:
                require_utc(timestamp)
        if self.wait_deadline <= self.accepted_at:
            raise ValueError("Product waiting interval is invalid.")
        if (self.execution_started_at is None) != (self.execution_deadline is None):
            raise ValueError("Product execution interval is incomplete.")
        if self.execution_started_at is not None and (
            not self.accepted_at <= self.execution_started_at < self.wait_deadline
            or self.execution_deadline is None
            or self.execution_deadline <= self.execution_started_at
            or self.state == "queued"
        ):
            raise ValueError("Product execution interval is invalid.")
        if (self.state in TERMINAL_JOB_STATES) != (self.closed_at is not None):
            raise ValueError("Product terminal state is inconsistent.")
        for timestamp in (self.closed_at, self.cancellation_requested_at):
            if timestamp is not None and timestamp < self.accepted_at:
                raise ValueError("Product state predates acceptance.")
        if self.closed_at is not None and (
            self.closed_at < (self.execution_started_at or self.accepted_at)
            or (
                self.cancellation_requested_at is not None
                and self.cancellation_requested_at > self.closed_at
            )
        ):
            raise ValueError("Product closure predates recorded work.")
        if self.phase is not None and self.execution_started_at is None:
            raise ValueError("Product phase requires started work.")
        if self.state in {"completed", "partial"} and (
            self.report_id is None or self.execution_started_at is None
        ):
            raise ValueError("Product result lacks its saved report binding.")
        return self

    @property
    def terminal(self) -> bool:
        return self.state in TERMINAL_JOB_STATES


type ProductJobRefusal = Literal[
    "closed",
    "owner_busy",
    "queue_full",
    "acceptance_rate",
    "owner_rate",
    "daily_unconfigured",
    "daily_reports",
    "daily_attempts",
    "daily_risk",
    "saved_capacity",
]


class ProductJobAccepted(JobRecord):
    accepted: Literal[True]
    replayed: bool
    job: PublicProductJob


class ProductJobRejected(JobRecord):
    accepted: Literal[False]
    reason: ProductJobRefusal


class ProductJobStarted(JobRecord):
    """Internal start receipt, never returned by an owner status endpoint."""

    started: Literal[True]
    replayed: bool
    job: PublicProductJob
    attempt: ProductAttempt = Field(repr=False)
    collection_run_id: UUID | None = Field(default=None, repr=False)

    @model_validator(mode="after")
    def same_execution(self) -> Self:
        if (
            (
                self.collection_run_id is not None
                and (
                    not self.replayed
                    or self.job.kind not in {"report", "strategy"}
                    or not any(
                        s.stage == "strategic_synthesis" and s.state == "planned"
                        for s in self.attempt.stages
                    )
                )
            )
            or self.job.state != "processing"
            or self.job.request_id != self.attempt.attempt_id
            or self.job.kind != self.attempt.kind
            or self.job.execution_started_at != self.attempt.created_at
            or self.job.execution_deadline != self.attempt.expires_at
            or self.job.cancellation_requested_at is not None
            or self.attempt.closed_at is not None
            or (
                not self.replayed
                and (
                    self.job.phase != "preparation"
                    or self.job.report_id is not None
                    or self.attempt.result is not None
                    or any(s.state != "planned" for s in self.attempt.stages)
                )
            )
        ):
            raise ValueError("Product start receipt differs from its journal.")
        return self


class ProductJobStartRefused(JobRecord):
    started: Literal[False]
    reason: Literal[
        "daily_unconfigured",
        "daily_reports",
        "daily_attempts",
        "daily_risk",
        "saved_capacity",
    ]
    job: PublicProductJob

    @model_validator(mode="after")
    def unused_claim(self) -> Self:
        if self.job.state != "processing" or self.job.execution_started_at is not None:
            raise ValueError("Product start refusal contains started work.")
        return self


class ProductQueueControl(JobRecord):
    """Operator-selected finite bounds; model/source limits are separate.

    These field ceilings bound malformed configuration, not adopted capacity.
    A migration installs a disabled control; activation requires exact approval.
    No timeout or concurrency value is inferred from the Render service tier.
    """

    revision: int = Field(ge=1, le=2_147_483_647)
    accepting: bool
    claiming: bool
    maximum_nonterminal: int = Field(ge=1, le=1_000)
    maximum_progress: int = Field(ge=1, le=32)
    accepted_per_minute: int = Field(ge=1, le=1_000)
    accepted_per_owner_minute: int = Field(ge=1, le=100)
    wait_seconds: int = Field(ge=1, le=14_400)
    lease_seconds: int = Field(ge=1, le=300)
    recovery_batch: int = Field(ge=1, le=100)

    @model_validator(mode="after")
    def coherent_bounds(self) -> Self:
        if (
            self.maximum_progress > self.maximum_nonterminal
            or self.accepted_per_owner_minute > self.accepted_per_minute
        ):
            raise ValueError("Product queue bounds are inconsistent.")
        return self


class ProductJobLease(JobRecord):
    """A job-bound fence, never a general owner/session impersonation grant."""

    owner_user_id: UUID = Field(repr=False)
    request_id: UUID
    request_sha256: Hash = Field(repr=False)
    worker_id: UUID = Field(repr=False)
    fence: int = Field(ge=1, le=9_223_372_036_854_775_807)
    claimed_at: datetime
    expires_at: datetime

    @model_validator(mode="after")
    def valid_claim(self) -> Self:
        ProductExecutionContext(
            self.owner_user_id, self.request_id, self.request_sha256
        )
        require_utc(self.claimed_at)
        require_utc(self.expires_at)
        if not self.worker_id.int or self.expires_at <= self.claimed_at:
            raise ValueError("Product job claim is invalid.")
        return self

    def require_current(
        self, context: ProductExecutionContext, worker_id: UUID, now: datetime
    ) -> None:
        """Local early refusal only; the database must check its current fence."""
        require_utc(now)
        if (
            self.owner_user_id != context.owner_user_id
            or self.request_id != context.attempt_id
            or self.request_sha256 != context.request_sha256
            or self.worker_id != worker_id
            or not self.claimed_at <= now < self.expires_at
        ):
            raise ValueError("Product job claim is unavailable.")


class ProductJobSnapshot(JobRecord):
    """Owned metadata from a restricted read, excluding private execution input.

    Processing means a current worker claim, not proof of a paid invocation.
    Recovering is nonterminal and does not imply that remote fees were released.
    The original request and monotonic fence survive reauthentication/recovery.
    """

    owner_user_id: UUID = Field(repr=False)
    request_id: UUID
    request_sha256: Hash = Field(repr=False)
    command_sha256: Hash = Field(repr=False)
    quote_sha256: Hash = Field(repr=False)
    kind: ProductKind
    state: ProductJobState
    phase: ProductJobPhase | None = None
    revision: int = Field(ge=1, le=2_147_483_647)
    fence: int = Field(ge=0, le=9_223_372_036_854_775_807)
    accepted_at: datetime
    wait_deadline: datetime
    execution_seconds: int = Field(ge=1, le=14_400)
    execution_started_at: datetime | None = None
    execution_deadline: datetime | None = None
    closed_at: datetime | None = None
    cancellation_requested_at: datetime | None = None
    report_id: str | None = Field(default=None, pattern=r"^report-[0-9a-f]{12}$")
    lease: ProductJobLease | None = Field(default=None, repr=False)

    @model_validator(mode="after")
    def consistent_state(self) -> Self:
        context = ProductExecutionContext(
            self.owner_user_id, self.request_id, self.request_sha256
        )
        for timestamp in (
            self.accepted_at,
            self.wait_deadline,
            self.execution_started_at,
            self.execution_deadline,
            self.closed_at,
            self.cancellation_requested_at,
        ):
            if timestamp is not None:
                require_utc(timestamp)
        if self.wait_deadline <= self.accepted_at:
            raise ValueError("Product waiting interval is invalid.")
        if (self.execution_started_at is None) != (self.execution_deadline is None):
            raise ValueError("Product execution interval is incomplete.")
        if self.execution_started_at is not None:
            if (
                not self.accepted_at <= self.execution_started_at < self.wait_deadline
                or self.execution_deadline
                != self.execution_started_at + timedelta(seconds=self.execution_seconds)
            ):
                raise ValueError("Product execution interval changed.")
        if (self.state in TERMINAL_JOB_STATES) != (self.closed_at is not None):
            raise ValueError("Product terminal state is inconsistent.")
        for timestamp in (self.closed_at, self.cancellation_requested_at):
            if timestamp is not None and timestamp < self.accepted_at:
                raise ValueError("Product state predates acceptance.")
        if self.closed_at is not None and (
            self.closed_at < (self.execution_started_at or self.accepted_at)
            or (
                self.cancellation_requested_at is not None
                and self.cancellation_requested_at > self.closed_at
            )
        ):
            raise ValueError("Product closure predates recorded work.")
        if (self.state == "processing") != (self.lease is not None):
            raise ValueError("Product processing requires its current claim.")
        if self.lease is not None:
            self.lease.require_current(
                context, self.lease.worker_id, self.lease.claimed_at
            )
            if (
                self.lease.fence != self.fence
                or self.lease.claimed_at < self.accepted_at
            ):
                raise ValueError("Product claim differs from the current fence.")
        if self.state in {"completed", "partial"} and (
            self.report_id is None or self.execution_started_at is None
        ):
            raise ValueError("A published result requires a saved report binding.")
        if self.state == "queued" and self.execution_started_at is not None:
            raise ValueError("Started work cannot silently return to a new queue wait.")
        if self.phase is not None and self.execution_started_at is None:
            raise ValueError("A product phase needs an execution interval.")
        return self

    @property
    def terminal(self) -> bool:
        return self.state in TERMINAL_JOB_STATES

    def public_status(self) -> dict[str, object]:
        """Explicit allowlist; no owner, command, quote, lease or session proof."""
        return self.model_dump(
            mode="json",
            include={
                "request_id",
                "kind",
                "state",
                "phase",
                "revision",
                "accepted_at",
                "wait_deadline",
                "execution_started_at",
                "execution_deadline",
                "closed_at",
                "cancellation_requested_at",
                "report_id",
            },
        )
