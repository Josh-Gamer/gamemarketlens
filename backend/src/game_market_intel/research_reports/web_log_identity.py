"""Financial fields needed to match a supplier log after a report has ended."""

from datetime import datetime
from decimal import Decimal
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.official_web_accounting import WebCreditEvidence
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_projection import Closed


class WebLogIdentity(Closed):
    binding_sha256: Hash
    account_sha256: Hash
    source_response_sha256: Hash
    supplier_request_id: str = Field(
        min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$"
    )
    endpoint: Literal["search", "extract"]
    synthetic: bool
    dispatched_at: datetime
    completed_at: datetime
    updated_at: datetime
    reported_credits: Decimal | None = Field(ge=0, allow_inf_nan=False)
    credits: WebCreditEvidence | None

    _times = field_validator("dispatched_at", "completed_at", "updated_at")(utc)

    @model_validator(mode="after")
    def check_binding(self) -> Self:
        if not self.dispatched_at <= self.completed_at <= self.updated_at:
            raise ValueError("Source receipt times differ from its dispatch.")
        if (
            self.credits is not None
            and self.credits.binding_sha256 != self.binding_sha256
        ):
            raise ValueError("Prior usage belongs to another operation.")
        return self
