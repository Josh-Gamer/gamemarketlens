"""Minimal owner notices: an acknowledgement never changes product authority."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.administration_allowance import AllowanceReason, AllowanceValues
from game_market_intel.daily_product_usage import DailyWindow, require_utc

NOTICE_PAGE_SIZE = 50


class AllowanceNoticeCursor(AdministrationRecord):
    created_at: datetime
    notification_id: UUID

    @model_validator(mode="after")
    def check_cursor(self) -> Self:
        require_utc(self.created_at)
        if not self.notification_id.int:
            raise ValueError("Notice cursor is invalid.")
        return self


class AllowanceNotice(AdministrationRecord):
    notification_id: UUID
    created_at: datetime
    acknowledged_at: datetime | None
    day: date
    policy_version: str = Field(min_length=1, max_length=96)
    previous: AllowanceValues
    proposed: AllowanceValues
    expires_at: datetime
    revision: int = Field(ge=1, le=2_147_483_647)
    reason: AllowanceReason

    @model_validator(mode="after")
    def check_notice(self) -> Self:
        require_utc(self.created_at)
        require_utc(self.expires_at)
        if self.acknowledged_at is not None:
            require_utc(self.acknowledged_at)
        if (
            not self.notification_id.int
            or self.day != self.created_at.date()
            or self.expires_at != DailyWindow.containing(self.expires_at).starts_at
            or self.expires_at.date() != self.day + timedelta(days=1)
            or self.previous == self.proposed
            or (
                self.acknowledged_at is not None
                and self.acknowledged_at < self.created_at
            )
        ):
            raise ValueError("Allowance notice is invalid.")
        return self

    @property
    def cursor(self) -> AllowanceNoticeCursor:
        return AllowanceNoticeCursor(
            created_at=self.created_at, notification_id=self.notification_id
        )


class AllowanceNoticePage(AdministrationRecord):
    observed_at: datetime
    unread_count: int = Field(ge=0)
    items: tuple[AllowanceNotice, ...] = Field(max_length=NOTICE_PAGE_SIZE)
    next_cursor: AllowanceNoticeCursor | None

    @model_validator(mode="after")
    def check_page(self) -> Self:
        require_utc(self.observed_at)
        keys = [(item.created_at, item.notification_id) for item in self.items]
        if (
            keys != sorted(set(keys), reverse=True)
            or self.unread_count
            < sum(item.acknowledged_at is None for item in self.items)
            or any(
                item.created_at > self.observed_at
                or (
                    item.acknowledged_at is not None
                    and item.acknowledged_at > self.observed_at
                )
                for item in self.items
            )
            or (
                self.next_cursor is not None
                and (
                    len(self.items) != NOTICE_PAGE_SIZE
                    or self.next_cursor != self.items[-1].cursor
                )
            )
        ):
            raise ValueError("Allowance notice page is invalid.")
        return self


class AllowanceNoticeAcknowledgement(AdministrationRecord):
    notification_id: UUID
    acknowledged_at: datetime

    @model_validator(mode="after")
    def check_acknowledgement(self) -> Self:
        require_utc(self.acknowledged_at)
        if not self.notification_id.int:
            raise ValueError("Notice acknowledgement is invalid.")
        return self
