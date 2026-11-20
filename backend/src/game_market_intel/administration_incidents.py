"""Bounded incident journal views; read markers never mean recovery or settlement."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AfterValidator, Field, field_validator, model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.daily_product_usage import require_utc

PAGE_SIZE = 10
type OperationKind = Literal["research", "translation", "strategy", "news"]
type IncidentScope = Literal["product", "research", "translation", "strategy"]
type IncidentEventName = Literal[
    "product_stopped",
    "product_updated",
    "execution_isolated",
    "remote_status_known",
    "recovery_waiting",
    "recovery_leased",
    "recovery_provisioned",
    "recovery_settled",
    "verification_finished",
    "cost_settled",
    "recovery_snapshot",
    "followup_manual",
    "followup_overdue",
    "followup_assessed",
    "followup_settled",
    "followup_financial_exception",
]


def _identifier(value: UUID) -> UUID:
    if not value.int:
        raise ValueError("Incident identifier is invalid.")
    return value


type NonzeroId = Annotated[UUID, AfterValidator(_identifier)]
type Revision = Annotated[int, Field(ge=1, le=9_223_372_036_854_775_807)]
type Units = Annotated[int, Field(ge=0, le=9_223_372_036_854_775_807)]


class IncidentCursor(AdministrationRecord):
    first_recorded_at: datetime
    incident_id: NonzeroId

    @model_validator(mode="after")
    def check_cursor(self) -> Self:
        require_utc(self.first_recorded_at)
        if not self.incident_id.int:
            raise ValueError("Incident cursor is invalid.")
        return self


class IncidentQuery(AdministrationRecord):
    cursor: IncidentCursor | None = None


class IncidentSummary(IncidentCursor):
    owner_user_id: NonzeroId
    scope: IncidentScope
    subject_id: NonzeroId
    revision: Revision
    acknowledged_revision: int = Field(ge=0)
    last_recorded_at: datetime
    latest_event: IncidentEventName

    @model_validator(mode="after")
    def check_summary(self) -> Self:
        require_utc(self.last_recorded_at)
        if (
            not self.owner_user_id.int
            or not self.subject_id.int
            or self.acknowledged_revision > self.revision
            or self.last_recorded_at < self.first_recorded_at
        ):
            raise ValueError("Incident summary is invalid.")
        return self

    @property
    def cursor(self) -> IncidentCursor:
        return IncidentCursor(
            first_recorded_at=self.first_recorded_at, incident_id=self.incident_id
        )


class IncidentPage(AdministrationRecord):
    observed_at: datetime
    items: tuple[IncidentSummary, ...] = Field(max_length=PAGE_SIZE)
    next_cursor: IncidentCursor | None

    @model_validator(mode="after")
    def check_page(self) -> Self:
        require_utc(self.observed_at)
        keys = [(i.first_recorded_at, i.incident_id) for i in self.items]
        if (
            keys != sorted(set(keys), reverse=True)
            or any(i.last_recorded_at > self.observed_at for i in self.items)
            or (
                self.next_cursor is not None
                and (
                    len(self.items) != PAGE_SIZE
                    or self.next_cursor != self.items[-1].cursor
                )
            )
        ):
            raise ValueError("Incident page is invalid.")
        return self


class IncidentTimelineQuery(AdministrationRecord):
    incident_id: NonzeroId
    after_revision: int = Field(default=0, ge=0)
    through_revision: Revision | None = None

    @model_validator(mode="after")
    def check_query(self) -> Self:
        if (
            not self.incident_id.int
            or (self.after_revision and self.through_revision is None)
            or (
                self.through_revision is not None
                and self.after_revision >= self.through_revision
            )
        ):
            raise ValueError("Incident timeline cursor is invalid.")
        return self


class OperationFacts(AdministrationRecord):
    operation_kind: OperationKind
    operation_id: NonzeroId

    @field_validator("*")
    @classmethod
    def check_timestamp(cls, value: object) -> object:
        if isinstance(value, datetime):
            require_utc(value)
        return value

    @model_validator(mode="after")
    def check_operation(self) -> Self:
        if not self.operation_id.int:
            raise ValueError("Incident operation is invalid.")
        return self


class ProductFacts(AdministrationRecord):
    product_kind: Literal["report", "translation", "strategy"]
    action: Literal[
        "reserve",
        "claim",
        "dispatch",
        "settle",
        "fence",
        "complete",
        "reconcile",
        "abandon",
        "expire",
        "late",
        "publish",
        "native_language",
    ]
    closed: bool
    complete_saved: bool
    original_saved: bool
    held_units: Units
    actual_units: Units
    unknown_stages: int = Field(ge=0)
    dispatched_stages: int = Field(ge=0)


class ProductOutcomeFacts(ProductFacts):
    """Successor-only reading metadata; old immutable journal facts stay valid."""

    reading_outcome: Literal["outputs_received", "interrupted", "unknown"]

    @model_validator(mode="after")
    def check_reading_outcome(self) -> Self:
        if not self.closed or not self.original_saved or self.complete_saved:
            raise ValueError("Reading outcome requires a closed saved partial result.")
        if self.reading_outcome != "unknown" and self.unknown_stages:
            raise ValueError("Unknown stages cannot assert a known reading outcome.")
        if self.reading_outcome == "outputs_received" and self.held_units:
            raise ValueError("Received outputs cannot assert outstanding reservations.")
        return self


class IsolationFacts(OperationFacts):
    held_at_isolation: Units
    isolated_at: datetime
    remote_status_known_at: datetime | None


class RecoveryFacts(OperationFacts):
    stage: str = Field(min_length=1, max_length=64)
    state: Literal["waiting", "leased", "provisioned", "settled"]
    attempts: int = Field(ge=0, le=4)
    held_units: Units
    next_at: datetime
    deadline: datetime
    provisioned_units: Units
    settled_at: datetime | None


class VerificationFacts(OperationFacts):
    stage: str = Field(min_length=1, max_length=64)
    attempt: int = Field(ge=1, le=4)
    issued_at: datetime
    outcome: Literal[
        "terminal_usage",
        "terminal_usage_missing",
        "pending",
        "binding_mismatch",
        "not_found",
        "transport_unavailable",
        "invalid_response",
        "local_deadline",
        "unverified",
    ]


class SettlementFacts(OperationFacts):
    stage: str = Field(min_length=1, max_length=64)
    actual_units: Units
    released_units: Units


class EventBase(AdministrationRecord):
    revision: Revision
    occurred_at: datetime
    recorded_at: datetime

    @model_validator(mode="after")
    def check_times(self) -> Self:
        require_utc(self.occurred_at)
        require_utc(self.recorded_at)
        return self


class ProductEvent(EventBase):
    event: Literal["product_stopped", "product_updated"]
    facts: ProductOutcomeFacts | ProductFacts


class IsolationEvent(EventBase):
    event: Literal["execution_isolated", "remote_status_known"]
    facts: IsolationFacts


class RecoveryEvent(EventBase):
    event: Literal[
        "recovery_waiting",
        "recovery_leased",
        "recovery_provisioned",
        "recovery_settled",
    ]
    facts: RecoveryFacts

    @model_validator(mode="after")
    def check_state(self) -> Self:
        if self.event != "recovery_" + self.facts.state:
            raise ValueError("Recovery event is invalid.")
        return self


class RecoverySnapshotEvent(EventBase):
    """Current state observed at backfill; not a historical transition timestamp."""

    event: Literal["recovery_snapshot"]
    facts: RecoveryFacts


class VerificationEvent(EventBase):
    event: Literal["verification_finished"]
    facts: VerificationFacts


class SettlementEvent(EventBase):
    event: Literal["cost_settled"]
    facts: SettlementFacts


type FollowupReason = Literal[
    "missing_response_id",
    "identity_conflict",
    "unknown_risk_bound",
    "check_interrupted",
    "usage_missing",
    "response_pending",
    "lookup_unavailable",
    "awaiting_receipt",
]


class FollowupFacts(AdministrationRecord):
    case_id: NonzeroId
    stage: Literal["extraction", "synthesis", "translation"]
    reason: FollowupReason | None
    assignee: NonzeroId | None
    due_at: datetime | None
    escalated_at: datetime | None
    review_due_at: datetime | None
    final_due_at: datetime | None
    original_units: Units


class FollowupEvent(EventBase):
    event: Literal[
        "followup_manual",
        "followup_overdue",
        "followup_assessed",
        "followup_settled",
        "followup_financial_exception",
    ]
    facts: FollowupFacts


type IncidentEvent = Annotated[
    ProductEvent
    | IsolationEvent
    | RecoveryEvent
    | RecoverySnapshotEvent
    | VerificationEvent
    | SettlementEvent
    | FollowupEvent,
    Field(discriminator="event"),
]


class IncidentTimeline(AdministrationRecord):
    observed_at: datetime
    incident: IncidentSummary
    after_revision: int = Field(ge=0)
    through_revision: Revision
    events: tuple[IncidentEvent, ...] = Field(min_length=1, max_length=PAGE_SIZE)
    next_after_revision: int | None

    @model_validator(mode="after")
    def check_timeline(self) -> Self:
        require_utc(self.observed_at)
        end = min(self.after_revision + PAGE_SIZE, self.through_revision)
        if (
            not self.after_revision < self.through_revision <= self.incident.revision
            or [e.revision for e in self.events]
            != list(range(self.after_revision + 1, end + 1))
            or self.next_after_revision
            != (end if end < self.through_revision else None)
            or self.incident.last_recorded_at > self.observed_at
            or any(e.recorded_at > self.observed_at for e in self.events)
        ):
            raise ValueError("Incident timeline is incomplete or invalid.")
        return self


class IncidentAcknowledgement(AdministrationRecord):
    incident_id: NonzeroId
    acknowledged_revision: Revision

    @model_validator(mode="after")
    def check_identifier(self) -> Self:
        if not self.incident_id.int:
            raise ValueError("Incident acknowledgement is invalid.")
        return self


class IncidentAcknowledgementRequest(IncidentAcknowledgement):
    request_id: NonzeroId

    @model_validator(mode="after")
    def check_request(self) -> Self:
        if not self.request_id.int:
            raise ValueError("Incident request is invalid.")
        return self
