"""Actor-bound status of one local review over the shared monetary ledger."""

from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.administration_risk import Amount
from game_market_intel.daily_product_usage import require_utc


class RiskReviewQuery(AdministrationRecord):
    request_id: UUID | None = None

    @field_validator("request_id")
    @classmethod
    def valid_request(cls, value: UUID | None) -> UUID | None:
        if value is not None and value.int == 0:
            raise ValueError("Invalid reservation review.")
        return value


class RiskReviewPage(AdministrationRecord):
    request_id: UUID
    page: Annotated[int, Field(ge=1, le=2_147_483_647)]

    @model_validator(mode="after")
    def identified(self) -> Self:
        if not self.request_id.int:
            raise ValueError("Reservation review must have an identity.")
        return self


class RiskReviewReceipt(RiskReviewPage):
    state: Literal["continue", "complete", "ledger_conflict"]
    started_at: datetime
    observed_at: datetime
    reviewed: Annotated[int, Field(ge=0)]
    posted: Annotated[int, Field(ge=0)]
    exceptions: Annotated[int, Field(ge=0)]
    released: Annotated[int, Field(ge=0)]
    held: Amount
    evaluation_assessed: Amount | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    available: Amount
    cap: Amount
    remaining: Annotated[int, Field(ge=0)]

    @model_validator(mode="after")
    def reconciled(self) -> Self:
        require_utc(self.started_at)
        require_utc(self.observed_at)
        protected = self.evaluation_assessed or 0
        if (
            self.observed_at < self.started_at
            or self.reviewed > self.page * 20
            or self.posted + self.exceptions > self.reviewed
            or self.posted > self.page
            or (self.posted == 0) != (self.released == 0)
            or (
                "evaluation_assessed" in self.model_fields_set
                and self.evaluation_assessed is None
            )
            or self.available != max(0, self.cap - self.held - protected)
            or (self.state == "continue" and self.reviewed == 0)
        ):
            raise ValueError("Reservation review accounting differs.")
        return self


class RiskReviewStatus(AdministrationRecord):
    receipt: RiskReviewReceipt | None
