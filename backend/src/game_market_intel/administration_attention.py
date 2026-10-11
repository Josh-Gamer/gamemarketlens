"""Derived incident priority, independently acknowledged from fee settlement."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.administration_incidents import NonzeroId, Revision
from game_market_intel.administration_operation_state import SnapshotRecord

type AttentionMask = Annotated[int, Field(ge=0, le=3)]


class AttentionSummaryQuery(AdministrationRecord):
    """Strictly empty query; neither actor nor source clock is client supplied."""


class AttentionSummary(SnapshotRecord):
    observed_at: datetime
    has_unread: bool


class IncidentAttention(SnapshotRecord):
    """One incident's current priority and personal read marker."""

    incident_id: NonzeroId
    owner_user_id: NonzeroId
    revision: Revision
    observed_at: datetime
    cost_state: Literal["pending_cost", "records_missing", "no_pending_cost"]
    pending_since: datetime | None
    recent_incidents: int = Field(ge=0)
    attention_mask: AttentionMask
    acknowledged_revision: int = Field(ge=0)
    acknowledged_mask: AttentionMask
    unread: bool

    @model_validator(mode="after")
    def consistent_snapshot(self) -> Self:
        pending = self.pending_since
        if (self.cost_state == "no_pending_cost") != (pending is None) or (
            pending is not None and pending > self.observed_at
        ):
            raise ValueError("Incident attention cost basis is inconsistent.")
        expected = int(
            pending is not None and self.observed_at - pending >= timedelta(days=1)
        ) + 2 * int(self.recent_incidents >= 3)
        unread = self.revision > self.acknowledged_revision or bool(
            self.attention_mask & ~self.acknowledged_mask
        )
        if (
            self.attention_mask != expected
            or self.acknowledged_revision > self.revision
            or self.unread != unread
        ):
            raise ValueError("Incident attention watermark is inconsistent.")
        return self


class AttentionAcknowledgement(AdministrationRecord):
    incident_id: NonzeroId
    acknowledged_revision: Revision
    acknowledged_mask: AttentionMask


class AttentionAcknowledgementRequest(AdministrationRecord):
    incident_id: NonzeroId
    revision: Revision
    attention_mask: AttentionMask
    request_id: NonzeroId
