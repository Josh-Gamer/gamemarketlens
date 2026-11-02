"""Small server-owned views for source-cost recovery, never new fee evidence."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.research_reports.cost_policy import MAX_MONEY
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash


class WebAccountingQuery(AdministrationRecord):
    owner_user_id: UUID
    after_operation_id: UUID | None = None

    @model_validator(mode="after")
    def identified(self) -> Self:
        if not self.owner_user_id.int or (
            self.after_operation_id is not None and not self.after_operation_id.int
        ):
            raise ValueError("A nonzero account/cursor is required.")
        return self


class WebAccountingItem(AdministrationRecord):
    operation_id: UUID
    attempt_id: UUID
    source: Literal["official_web_search", "official_web_extract"]
    created_at: datetime
    state: Literal["reserved", "dispatched", "returned", "finished", "released"]
    reserved_usd_nano: int = Field(ge=0, le=MAX_MONEY)
    held_usd_nano: int = Field(ge=0, le=MAX_MONEY)
    actual_usd_nano: int | None = Field(ge=0, le=MAX_MONEY)
    verified_usd_nano: int | None = Field(ge=0, le=MAX_MONEY)
    receipt_sha256: Hash | None
    assessed_usd_nano: int = Field(ge=0, le=MAX_MONEY)
    original_assessed_usd_nano: int | None = Field(ge=0, le=MAX_MONEY)
    budget_assessed_at: datetime | None
    money_status: Literal[
        "not_dispatched",
        "released",
        "unknown",
        "budget_assessed",
        "posting_pending",
        "posted",
    ]
    actual_credits: Decimal | None = Field(ge=0, le=1000, allow_inf_nan=False)
    held_credits: Decimal = Field(ge=0, le=1, allow_inf_nan=False)
    quote_review_required: bool
    _utc = field_validator("created_at")(utc)

    @field_validator("budget_assessed_at")
    @classmethod
    def assessment_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if not self.operation_id.int or not self.attempt_id.int:
            raise ValueError("Source operation identity is missing.")
        saved = self.receipt_sha256 is not None
        if saved != (self.verified_usd_nano is not None):
            raise ValueError("A verified amount requires its stored receipt.")
        if self.money_status == "posted":
            if (
                not saved
                or self.actual_usd_nano != self.verified_usd_nano
                or self.held_usd_nano != 0
            ):
                raise ValueError("Posted money differs from receipt custody.")
        elif self.actual_usd_nano is not None:
            raise ValueError("Unposted cost cannot be an actual ledger amount.")
        if self.money_status == "posting_pending" and not saved:
            raise ValueError("Pending posting requires a saved receipt.")
        if (
            self.money_status
            in {"not_dispatched", "released", "unknown", "budget_assessed"}
            and saved
        ):
            raise ValueError("A saved receipt cannot be relabelled unknown.")
        if self.money_status == "not_dispatched" and self.state != "reserved":
            raise ValueError("Unsent state differs.")
        if self.money_status == "released" and (
            self.state != "released" or self.held_usd_nano != 0
        ):
            raise ValueError("Released state differs.")
        if self.money_status in {
            "unknown",
            "budget_assessed",
            "posting_pending",
            "posted",
        } and self.state in {"reserved", "released"}:
            raise ValueError("Money requires a recorded dispatch.")
        assessed = self.budget_assessed_at is not None
        if assessed != (self.original_assessed_usd_nano is not None):
            raise ValueError("Budget assessment amount and time must be explicit.")
        if assessed and (
            self.state != "finished"
            or self.original_assessed_usd_nano != self.reserved_usd_nano
            or self.budget_assessed_at is None
            or self.budget_assessed_at < self.created_at
            or self.actual_credits is None
            or self.actual_credits > 1
            or self.money_status not in {"budget_assessed", "posting_pending", "posted"}
        ):
            raise ValueError("Budget assessment differs from finished usage.")
        if self.money_status == "budget_assessed" and not assessed:
            raise ValueError("Assessed status requires saved assessment evidence.")
        expected_assessed = (
            self.reserved_usd_nano if assessed and self.actual_usd_nano is None else 0
        )
        if self.assessed_usd_nano != expected_assessed:
            raise ValueError("Current budget consumption differs from assessment.")
        expected_hold = (
            0
            if assessed or self.money_status in {"posted", "released"}
            else self.reserved_usd_nano
        )
        if self.held_usd_nano != expected_hold:
            raise ValueError("Original money reservation differs.")
        expected_credits = (
            Decimal(0)
            if self.state == "released" or self.actual_credits is not None
            else Decimal(1)
        )
        if self.held_credits != expected_credits:
            raise ValueError("Credit reservation differs.")
        if self.quote_review_required and (
            self.actual_usd_nano is None
            or self.actual_usd_nano <= self.reserved_usd_nano
        ):
            raise ValueError("Quote review requires a posted overage.")
        return self


class WebAccountingPage(AdministrationRecord):
    owner_user_id: UUID
    after_operation_id: UUID | None
    items: tuple[WebAccountingItem, ...] = Field(max_length=20)
    next_operation_id: UUID | None

    @model_validator(mode="after")
    def ordered(self) -> Self:
        WebAccountingQuery(
            owner_user_id=self.owner_user_id,
            after_operation_id=self.after_operation_id,
        )
        ids = tuple(item.operation_id for item in self.items)
        if ids != tuple(sorted(set(ids))) or (
            self.after_operation_id is not None
            and any(value <= self.after_operation_id for value in ids)
        ):
            raise ValueError("Accounting page order/cursor differs.")
        if self.next_operation_id is not None and (
            len(ids) != 20 or self.next_operation_id != ids[-1]
        ):
            raise ValueError("Accounting continuation differs.")
        return self
