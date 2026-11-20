"""Bounded management view of shared monetary reservations."""

from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.research_reports.cost_policy import MAX_MONEY

type RiskKind = Literal["research", "news", "strategy", "translation", "web"]
type RiskStage = Literal[
    "extraction", "synthesis", "translation", "review", "search", "extract"
]
type Amount = Annotated[int, Field(ge=0, le=MAX_MONEY)]
type RiskReason = Literal[
    "operation_active",
    "dispatch_evidence_needed",
    "model_usage_needed",
    "verified_money_unposted",
    "source_log_needed",
    "source_assessment_needed",
    "source_invoice_needed",
    "source_evidence_conflict",
    "missing_response_id",
    "identity_conflict",
    "release_evidence_missing",
    "unknown_risk_bound",
    "check_interrupted",
    "usage_missing",
    "response_pending",
    "lookup_unavailable",
    "awaiting_receipt",
]


class ReservationKey(AdministrationRecord):
    kind: RiskKind
    operation_id: UUID
    stage: RiskStage

    @model_validator(mode="after")
    def valid_stage(self) -> Self:
        stages = {
            "research": {"extraction", "synthesis"},
            "news": {"extraction", "synthesis"},
            "strategy": {"synthesis", "review"},
            "translation": {"translation"},
            "web": {"search", "extract"},
        }
        if self.operation_id.int == 0 or self.stage not in stages[self.kind]:
            raise ValueError("Invalid reservation identity.")
        return self

    def sort_key(self) -> tuple[str, UUID, str]:
        return self.kind, self.operation_id, self.stage


class RiskInventoryQuery(AdministrationRecord):
    after: ReservationKey | None = None


class ReservationItem(ReservationKey):
    owner_user_id: UUID
    attempt_id: UUID | None
    provider: Literal["openai", "tavily"]
    units: Annotated[int, Field(gt=0, le=MAX_MONEY)]
    observed_from: datetime | None
    date_basis: Literal["reservation", "product_binding", "unknown"]
    case_id: UUID | None
    ended: bool
    reason: RiskReason
    review_at: datetime | None

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if (
            self.owner_user_id.int == 0
            or (self.kind == "web") != (self.provider == "tavily")
            or (self.date_basis == "unknown") != (self.observed_from is None)
        ):
            raise ValueError("Inconsistent reservation item.")
        return self


class RiskInventory(AdministrationRecord):
    observed_at: datetime
    cap: Amount
    held: Amount
    available: Amount
    count: Annotated[int, Field(ge=0)]
    item_total: Annotated[int, Field(ge=0)]
    balanced: bool
    oldest_observed: datetime | None
    undated: Annotated[int, Field(ge=0)]
    proxy_dates: Annotated[int, Field(ge=0)]
    items: tuple[ReservationItem, ...] = Field(max_length=20)
    has_more: bool

    @model_validator(mode="after")
    def verify_totals(self) -> Self:
        keys = tuple(i.sort_key() for i in self.items)
        if (
            keys != tuple(sorted(set(keys)))
            or self.count < len(keys)
            or (self.count == 0 and self.item_total != 0)
            or self.undated + self.proxy_dates > self.count
            or (self.oldest_observed is None) != (self.count == self.undated)
            or self.available != max(0, self.cap - self.held)
            or (self.balanced and self.item_total != self.held)
            or sum(i.units for i in self.items) > self.item_total
            or (self.has_more and len(keys) != 20)
        ):
            raise ValueError("Inconsistent reservation inventory.")
        return self
