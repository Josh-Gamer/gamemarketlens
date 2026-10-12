"""Exact observed notification versions and actor-free batch request values.

These records carry no authentication authority. The database must bind a
snapshot to the verified administrator and enforce expiry, atomicity and replay.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.administration_attention import AttentionMask
from game_market_intel.administration_incidents import (
    PAGE_SIZE,
    NonzeroId,
    Revision,
)
from game_market_intel.daily_product_usage import require_utc

SNAPSHOT_LIFETIME = timedelta(minutes=5)
MAX_SNAPSHOT_ITEMS = 5000
type NotificationKind = Literal["fault", "risk", "outcome"]
type BatchScope = Literal["page", "all"]
type NoticeRevision = Annotated[int, Field(ge=0, le=9_223_372_036_854_775_807)]


class ObservedNotification(AdministrationRecord):
    """A journal fence plus the exact meaningful alert and escalation observed."""

    incident_id: NonzeroId
    revision: Revision
    notification_revision: NoticeRevision
    notification_kind: NotificationKind | None
    attention_mask: AttentionMask

    @model_validator(mode="after")
    def check_observation(self) -> Self:
        if self.notification_revision > self.revision or (
            (self.notification_revision == 0) != (self.notification_kind is None)
        ):
            raise ValueError("Notification observation is inconsistent.")
        return self


class NotificationReadState(ObservedNotification):
    acknowledged_revision: NoticeRevision
    acknowledged_mask: AttentionMask
    unread: bool

    @model_validator(mode="after")
    def check_read_state(self) -> Self:
        # Journal progress newer than a read marker is not itself a notification.
        expected = self.notification_revision > self.acknowledged_revision or bool(
            self.attention_mask & ~self.acknowledged_mask
        )
        if self.acknowledged_revision > self.revision or self.unread != expected:
            raise ValueError("Notification read state is inconsistent.")
        return self


class PrepareNotificationBatch(AdministrationRecord):
    """Page requests contain observed fences; all requests capture at the server."""

    request_id: NonzeroId
    scope: BatchScope
    items: tuple[ObservedNotification, ...] = Field(max_length=PAGE_SIZE)

    @model_validator(mode="after")
    def check_items(self) -> Self:
        identifiers = [item.incident_id for item in self.items]
        if (self.scope == "page") != bool(self.items) or len(set(identifiers)) != len(
            identifiers
        ):
            raise ValueError("Notification batch selection is invalid.")
        return self


class NotificationBatchQuery(AdministrationRecord):
    snapshot_id: NonzeroId


class ApplyNotificationBatch(NotificationBatchQuery):
    request_id: NonzeroId


class NotificationBatchSnapshot(NotificationBatchQuery):
    scope: BatchScope
    observed_at: datetime
    expires_at: datetime
    item_count: int = Field(ge=0, le=MAX_SNAPSHOT_ITEMS)

    @model_validator(mode="after")
    def check_snapshot(self) -> Self:
        require_utc(self.observed_at)
        require_utc(self.expires_at)
        if self.expires_at - self.observed_at != SNAPSHOT_LIFETIME or (
            self.scope == "page" and not 1 <= self.item_count <= PAGE_SIZE
        ):
            raise ValueError("Notification snapshot is invalid.")
        return self


class NotificationBatchReceipt(AdministrationRecord):
    snapshot_id: NonzeroId
    request_id: NonzeroId
    acknowledged_at: datetime
    acknowledged_count: int = Field(ge=0, le=MAX_SNAPSHOT_ITEMS)

    @model_validator(mode="after")
    def check_receipt(self) -> Self:
        require_utc(self.acknowledged_at)
        return self


class NotificationBatchStatus(AdministrationRecord):
    snapshot: NotificationBatchSnapshot
    observed_at: datetime
    state: Literal["ready", "expired", "applied"]
    receipt: NotificationBatchReceipt | None

    @model_validator(mode="after")
    def check_status(self) -> Self:
        require_utc(self.observed_at)
        receipt = self.receipt
        if self.observed_at < self.snapshot.observed_at:
            raise ValueError("Notification snapshot clock is invalid.")
        if receipt is not None:
            if (
                self.state != "applied"
                or receipt.snapshot_id != self.snapshot.snapshot_id
                or receipt.acknowledged_count != self.snapshot.item_count
                or not self.snapshot.observed_at
                <= receipt.acknowledged_at
                < self.snapshot.expires_at
                or receipt.acknowledged_at > self.observed_at
            ):
                raise ValueError("Notification batch receipt is inconsistent.")
        elif self.state != (
            "expired" if self.observed_at >= self.snapshot.expires_at else "ready"
        ):
            raise ValueError("Notification batch status is inconsistent.")
        return self
