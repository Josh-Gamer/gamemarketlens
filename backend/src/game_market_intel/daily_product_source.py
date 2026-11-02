"""Product-day source risk, separate from model stages and supplier credits.

Only an owning transaction may project an acknowledged source journal here.
These values do not authorize collection, settle supplier usage or grant a slot.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.cost_policy import MAX_MONEY
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.official_web_budget import WebBudgetAssessment
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_projection import Closed

type ProductSource = Literal["official_web_search", "official_web_extract"]


class ProductSourceReservation(Closed):
    source: ProductSource
    quote_sha256: Hash
    reserved_units: int = Field(ge=0, le=MAX_MONEY)


class ProductSourceMoney(Closed):
    actual_units: int = Field(ge=0, le=MAX_MONEY)
    evidence_sha256: Hash
    verified_at: datetime
    _utc = field_validator("verified_at")(utc)


class ProductSourceReceipt(Closed):
    """Small exact journal projection. Required nulls are not missing fields."""

    operation_id: UUID
    binding_sha256: Hash
    journal_sha256: Hash
    revision: int = Field(ge=1, le=8)
    state: Literal["reserved", "dispatched", "returned", "finished", "released"]
    created_at: datetime
    updated_at: datetime
    dispatched_at: datetime | None
    completed_at: datetime | None
    money: ProductSourceMoney | None
    budget_assessment: WebBudgetAssessment | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    _utc = field_validator("created_at", "updated_at")(utc)

    @field_validator("dispatched_at", "completed_at")
    @classmethod
    def optional_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None

    @model_validator(mode="after")
    def coherent(self) -> Self:
        sent = self.state in {"dispatched", "returned", "finished"}
        ended = self.state in {"finished", "released"}
        if (
            not self.operation_id.int
            or self.updated_at < self.created_at
            or sent != (self.dispatched_at is not None)
            or ended != (self.completed_at is not None)
            or (self.money is not None and not sent)
            or (
                self.dispatched_at is not None
                and not self.created_at <= self.dispatched_at <= self.updated_at
            )
            or (
                self.completed_at is not None
                and not (self.dispatched_at or self.created_at)
                <= self.completed_at
                <= self.updated_at
            )
            or (
                self.money is not None
                and not (self.dispatched_at or self.created_at)
                <= self.money.verified_at
                <= self.updated_at
            )
        ):
            raise ValueError("Source cost receipt has inconsistent events.")
        assessment = self.budget_assessment
        if assessment is not None and (
            self.state != "finished"
            or self.completed_at is None
            or assessment.binding_sha256 != self.binding_sha256
            or not self.completed_at <= assessment.assessed_at <= self.updated_at
        ):
            raise ValueError("Source budget assessment has inconsistent events.")
        return self


class ProductSourceCharge(Closed):
    reservation: ProductSourceReservation
    receipt: ProductSourceReceipt | None = None
    cancelled_at: datetime | None = None

    @field_validator("cancelled_at")
    @classmethod
    def cancellation_utc(cls, value: datetime | None) -> datetime | None:
        return utc(value) if value is not None else None

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if self.receipt is not None and self.cancelled_at is not None:
            raise ValueError("Registered source requires its journal release receipt.")
        assessment = (
            self.receipt.budget_assessment if self.receipt is not None else None
        )
        if assessment is not None and (
            assessment.quote_sha256 != self.reservation.quote_sha256
            or assessment.assessed_usd_nano != self.reservation.reserved_units
        ):
            raise ValueError("Source assessment differs from its admitted quote.")
        return self

    @property
    def held_units(self) -> int:
        if self.cancelled_at is not None or (
            self.receipt is not None
            and (
                self.receipt.state == "released"
                or self.receipt.money is not None
                or self.receipt.budget_assessment is not None
            )
        ):
            return 0
        return self.reservation.reserved_units

    @property
    def spent_units(self) -> int:
        money = self.receipt.money if self.receipt is not None else None
        return money.actual_units if money is not None else 0

    @property
    def assessed_units(self) -> int:
        receipt = self.receipt
        if receipt is None or receipt.money is not None:
            return 0
        assessment = receipt.budget_assessment
        return assessment.assessed_usd_nano if assessment is not None else 0

    @property
    def dispatched(self) -> bool:
        return self.receipt is not None and self.receipt.dispatched_at is not None

    @property
    def resolved(self) -> bool:
        return self.cancelled_at is not None or (
            self.receipt is not None
            and (
                self.receipt.state == "released"
                or (
                    self.receipt.state == "finished"
                    and (
                        self.receipt.money is not None
                        or self.receipt.budget_assessment is not None
                    )
                )
            )
        )

    def observe(self, receipt: ProductSourceReceipt) -> Self:
        if self.cancelled_at is not None:
            raise ValueError("Unused cancelled source cannot acquire a journal.")
        old = self.receipt
        if old == receipt:
            return self
        if old is None:
            if receipt.revision != 1 or receipt.state != "reserved":
                raise ValueError("Source projection must start at registration.")
        elif (
            receipt.revision != old.revision + 1
            or receipt.operation_id != old.operation_id
            or receipt.binding_sha256 != old.binding_sha256
            or receipt.created_at != old.created_at
            or receipt.updated_at < old.updated_at
            or receipt.journal_sha256 == old.journal_sha256
            or any(
                getattr(old, name) is not None
                and getattr(old, name) != getattr(receipt, name)
                for name in (
                    "dispatched_at",
                    "completed_at",
                    "money",
                    "budget_assessment",
                )
            )
            or (old.state in {"finished", "released"} and receipt.state != old.state)
            or (old.state != "reserved" and receipt.state == "reserved")
            or (old.state == "returned" and receipt.state == "dispatched")
            or (old.state != "reserved" and receipt.state == "released")
        ):
            raise ValueError("Source projection conflicts with its retained journal.")
        return self.model_validate({**self.model_dump(), "receipt": receipt})

    def cancel_unused(self, now: datetime) -> Self:
        if self.receipt is not None or self.cancelled_at is not None:
            return self
        return self.model_validate({**self.model_dump(), "cancelled_at": now})
