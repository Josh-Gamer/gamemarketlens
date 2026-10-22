"""Current incident-linked execution and fee records, without recovery side effects."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.administration_incidents import NonzeroId, OperationKind, Units
from game_market_intel.daily_product_usage import require_utc


class SnapshotRecord(AdministrationRecord):
    @field_validator("*")
    @classmethod
    def utc_timestamps(cls, value: object) -> object:
        if isinstance(value, datetime):
            require_utc(value)
        return value


class IncidentStateQuery(AdministrationRecord):
    incident_id: NonzeroId


class HistoricalRiskDisposition(SnapshotRecord):
    request_id: NonzeroId
    revision: int = Field(ge=1, le=1000)
    action: Literal["close", "reinstate"]
    original_units: Units
    changed_at: datetime

    @model_validator(mode="after")
    def check_revision(self) -> Self:
        if self.original_units == 0 or (self.revision % 2 == 1) != (
            self.action == "close"
        ):
            raise ValueError("Historical risk receipt is inconsistent.")
        return self


class FeeStage(AdministrationRecord):
    stage: Literal["extraction", "synthesis", "translation"]
    state: Literal[
        "reserved",
        "dispatched",
        "settled",
        "released",
        "completed",
        "failed_before_dispatch",
        "failed_after_settlement",
        "uncertain",
    ]
    reserved_units: Units
    actual_units: Units | None
    held_units: Units
    # Absent on old catalogs. A smaller unknown hold requires this bound receipt.
    risk_disposition: HistoricalRiskDisposition | None = None

    @model_validator(mode="after")
    def check_ledger(self) -> Self:
        held = self.state in {"reserved", "dispatched", "uncertain"}
        expected = self.reserved_units if held and self.actual_units is None else 0
        disposition = self.risk_disposition
        if disposition is not None:
            if (
                disposition.original_units != self.reserved_units
                or self.stage != "extraction"
                or self.state not in {"dispatched", "settled"}
            ):
                raise ValueError("Historical risk stage binding is inconsistent.")
            if disposition.action == "close":
                expected = 0
        if (
            self.reserved_units == 0
            or self.held_units != expected
            or (
                self.actual_units is not None
                and self.actual_units > self.reserved_units
            )
            or (
                self.state in {"settled", "completed", "failed_after_settlement"}
                and self.actual_units is None
            )
            or (
                self.state
                in {"reserved", "dispatched", "released", "failed_before_dispatch"}
                and self.actual_units is not None
            )
        ):
            raise ValueError("Fee ledger snapshot is inconsistent.")
        return self


class OperationLedger(AdministrationRecord):
    slot_released: bool
    stages: tuple[FeeStage, ...] = Field(min_length=1, max_length=2)


class QueueSnapshot(SnapshotRecord):
    state: Literal[
        "waiting", "ready", "running", "recovering", "finished", "cancelled", "expired"
    ]
    created_at: datetime
    deadline: datetime
    finished_at: datetime | None

    @model_validator(mode="after")
    def check_queue(self) -> Self:
        terminal = self.state in {"finished", "cancelled", "expired"}
        if (
            self.deadline <= self.created_at
            or terminal != (self.finished_at is not None)
            or (self.finished_at is not None and self.finished_at < self.created_at)
        ):
            raise ValueError("Queue snapshot is inconsistent.")
        return self


class RemoteSnapshot(SnapshotRecord):
    stage: Literal["extraction", "synthesis", "translation"]
    status: Literal[
        "unknown",
        "queued",
        "in_progress",
        "completed",
        "failed",
        "incomplete",
        "cancelled",
    ]
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="after")
    def check_order(self) -> Self:
        if self.updated_at < self.created_at:
            raise ValueError("Remote observation times are inconsistent.")
        return self


class IsolationSnapshot(SnapshotRecord):
    held_at_isolation: Units
    isolated_at: datetime
    remote_status_known_at: datetime | None

    @model_validator(mode="after")
    def check_order(self) -> Self:
        if (
            self.remote_status_known_at is not None
            and self.remote_status_known_at < self.isolated_at
        ):
            raise ValueError("Isolation times are inconsistent.")
        return self


class OperationSnapshot(AdministrationRecord):
    operation_kind: OperationKind
    operation_id: NonzeroId
    # Missing ledger/queue/observation is unknown, never a zero-cost release.
    ledger: OperationLedger | None
    queue: QueueSnapshot | None
    remote: tuple[RemoteSnapshot, ...] = Field(max_length=2)
    isolation: IsolationSnapshot | None

    @model_validator(mode="after")
    def check_stages(self) -> Self:
        expected = (
            ("translation",)
            if self.operation_kind == "translation"
            else ("extraction", "synthesis")
        )
        if (
            (
                self.ledger is not None
                and tuple(s.stage for s in self.ledger.stages) != expected
            )
            or (
                self.ledger is not None
                and any(
                    stage.risk_disposition is not None for stage in self.ledger.stages
                )
                and (self.operation_kind != "research" or not self.ledger.slot_released)
            )
            or len({r.stage for r in self.remote}) != len(self.remote)
            or any(r.stage not in expected for r in self.remote)
        ):
            raise ValueError("Operation stage binding is inconsistent.")
        return self


class IncidentOperationState(SnapshotRecord):
    incident_id: NonzeroId
    owner_user_id: NonzeroId
    observed_at: datetime
    basis: Literal["current_operation_records"]
    operations: tuple[OperationSnapshot, ...] = Field(max_length=3)

    @model_validator(mode="after")
    def check_operations(self) -> Self:
        keys = [(o.operation_kind, o.operation_id) for o in self.operations]
        if keys != sorted(set(keys)):
            raise ValueError("Operation listing is inconsistent.")
        if any(
            r.updated_at > self.observed_at for o in self.operations for r in o.remote
        ) or any(
            stage.risk_disposition is not None
            and stage.risk_disposition.changed_at > self.observed_at
            for operation in self.operations
            if operation.ledger is not None
            for stage in operation.ledger.stages
        ):
            raise ValueError("Operation observation is in the future.")
        return self
