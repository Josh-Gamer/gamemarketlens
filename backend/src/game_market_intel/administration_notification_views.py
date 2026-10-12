"""Validated notification views; unread and outstanding cost work are distinct."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.administration_attention import AttentionSummary
from game_market_intel.administration_incidents import (
    PAGE_SIZE,
    IncidentPage,
    NonzeroId,
)
from game_market_intel.administration_notifications import NotificationReadState
from game_market_intel.daily_product_usage import require_utc


class NotificationState(NotificationReadState):
    owner_user_id: NonzeroId
    cost_state: Literal["pending_cost", "records_missing", "no_pending_cost"]
    pending_since: datetime | None
    recent_incidents: int = Field(ge=0)
    work_state: Literal["monitoring", "review", "none"]

    @model_validator(mode="after")
    def check_work(self) -> Self:
        pending = self.pending_since
        if (self.cost_state == "no_pending_cost") != (pending is None):
            raise ValueError("Notification cost basis is inconsistent.")
        if pending is not None:
            require_utc(pending)
        expected = (
            "review"
            if self.cost_state == "records_missing"
            else "none"
            if self.cost_state == "no_pending_cost"
            else "review"
            if self.attention_mask & 1
            else "monitoring"
        )
        if self.work_state != expected:
            raise ValueError("Notification work state is inconsistent.")
        return self

    def check_clock(self, observed: datetime) -> None:
        require_utc(observed)
        pending = self.pending_since
        if pending is not None and pending > observed:
            raise ValueError("Notification cost clock is invalid.")
        expected = int(
            pending is not None and observed - pending >= timedelta(days=1)
        ) + 2 * int(self.recent_incidents >= 3)
        if self.attention_mask != expected:
            raise ValueError("Notification priority is inconsistent.")


class NotificationObservation(AdministrationRecord):
    observed_at: datetime
    state: NotificationState

    @model_validator(mode="after")
    def check_observation(self) -> Self:
        self.state.check_clock(self.observed_at)
        return self


class NotificationPage(AdministrationRecord):
    page: IncidentPage
    states: tuple[NotificationState, ...] = Field(max_length=PAGE_SIZE)
    summary: AttentionSummary

    @model_validator(mode="after")
    def check_page(self) -> Self:
        if (
            self.summary.observed_at != self.page.observed_at
            or len(self.states) != len(self.page.items)
            or any(state.unread for state in self.states)
            and not self.summary.has_unread
        ):
            raise ValueError("Notification page snapshot is inconsistent.")
        for item, state in zip(self.page.items, self.states, strict=True):
            if (
                item.incident_id != state.incident_id
                or item.owner_user_id != state.owner_user_id
                or item.revision != state.revision
                or item.acknowledged_revision != state.acknowledged_revision
            ):
                raise ValueError("Notification page binding is invalid.")
            state.check_clock(self.page.observed_at)
        return self
