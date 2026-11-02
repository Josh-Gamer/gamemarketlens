"""Verified supplier price/quota quote, separate from use and execution authority."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.cost_policy import MAX_MONEY
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_projection import Closed


class WebSupplierQuote(Closed):
    """One request/one conservative credit bound, separate from money.

    Values require an independently verified account/pricing/allowance record.
    No public tariff, free tier or reported usage is inferred here. A quote
    reserves risk; it cannot settle a request or prove available supplier quota.
    """

    supplier: Literal["tavily"] = "tavily"
    account_sha256: Hash
    allowance_sha256: Hash
    pricing_evidence_sha256: Hash
    maximum_requests: Literal[1] = 1
    maximum_credits: Literal[1] = 1
    currency: Literal["USD"] = "USD"
    unit: Literal["usd_nano"] = "usd_nano"
    reserve_usd_nano: int = Field(ge=0, le=MAX_MONEY)
    charge_basis: Literal["bounded-incremental-charge", "verified-included-charge"]
    # Omitted on historical quotes: their journal/plan hashes stay unchanged.
    budget_accounting: Literal["matched-log-full-reservation-v1"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    synthetic: bool

    @model_validator(mode="after")
    def explicit_charge(self) -> Self:
        if (self.reserve_usd_nano == 0) != (
            self.charge_basis == "verified-included-charge"
        ):
            raise ValueError("Web monetary risk requires an explicit charge basis.")
        return self
