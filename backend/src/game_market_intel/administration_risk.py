"""Bounded management view of shared monetary reservations."""

from datetime import datetime, time
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.cost_policy import MAX_MONEY

type RiskKind = Literal[
    "research", "news", "strategy", "translation", "web", "evaluation"
]
type RiskStage = Literal[
    "extraction",
    "synthesis",
    "translation",
    "review",
    "search",
    "extract",
    "reservation",
]
type Amount = Annotated[int, Field(ge=0, le=MAX_MONEY)]
type RiskReason = Literal[
    "evaluation_held",
    "evaluation_assessed",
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
            "evaluation": {"reservation"},
        }
        if (
            self.operation_id.int == 0
            or self.stage not in stages[self.kind]
            or (
                self.kind == "evaluation"
                and not self.operation_id.hex.startswith("ea17")
            )
        ):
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
    date_basis: Literal["reservation", "product_binding", "unknown", "account_day"]
    case_id: UUID | None
    ended: bool | None
    reason: RiskReason
    review_at: datetime | None

    @model_validator(mode="after")
    def consistent(self) -> Self:
        experiment = self.kind == "evaluation"
        if (
            self.owner_user_id.int == 0
            or (self.kind == "web") != (self.provider == "tavily")
            or (self.date_basis == "unknown") != (self.observed_from is None)
            or experiment != (self.date_basis == "account_day")
            or experiment != (self.reason in {"evaluation_held", "evaluation_assessed"})
            or experiment != (self.ended is None)
        ):
            raise ValueError("Inconsistent reservation item.")
        if experiment:
            if (
                self.attempt_id is not None
                or self.case_id is not None
                or self.review_at is not None
                or self.observed_from is None
                or self.observed_from.time() != time.min
            ):
                raise ValueError("Invalid experiment projection.")
            require_utc(self.observed_from)
        return self


class RiskInventory(AdministrationRecord):
    observed_at: datetime
    cap: Amount
    held: Amount
    evaluation_assessed: Amount | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    available: Amount
    count: Annotated[int, Field(ge=0)]
    item_total: Annotated[int, Field(ge=0)]
    balanced: bool
    oldest_observed: datetime | None
    undated: Annotated[int, Field(ge=0)]
    proxy_dates: Annotated[int, Field(ge=0)]
    items: tuple[ReservationItem, ...] = Field(max_length=20)
    has_more: bool

    @property
    def page_assessed(self) -> int:
        return sum(i.units for i in self.items if i.reason == "evaluation_assessed")

    @property
    def page_held(self) -> int:
        return sum(i.units for i in self.items if i.reason != "evaluation_assessed")

    @model_validator(mode="after")
    def verify_totals(self) -> Self:
        keys = tuple(i.sort_key() for i in self.items)
        protected = self.evaluation_assessed or 0
        if (
            keys != tuple(sorted(set(keys)))
            or self.count < len(keys)
            or (self.count == 0 and self.item_total != 0)
            or self.undated + self.proxy_dates > self.count
            or (self.oldest_observed is None) != (self.count == self.undated)
            or self.available != max(0, self.cap - self.held - protected)
            or (self.balanced and self.item_total != self.held)
            or self.page_held > self.item_total
            or self.page_assessed > protected
            or (
                self.evaluation_assessed is None
                and (
                    "evaluation_assessed" in self.model_fields_set
                    or any(i.kind == "evaluation" for i in self.items)
                )
            )
            or (self.has_more and (len(keys) != 20 or self.count <= 20))
        ):
            raise ValueError("Inconsistent reservation inventory.")
        return self
