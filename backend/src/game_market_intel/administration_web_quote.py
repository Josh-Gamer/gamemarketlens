"""Exact reviewed price correction, never a new grant or a budget increase."""

from __future__ import annotations

from typing import Literal, Self
from uuid import UUID

from pydantic import model_validator

from game_market_intel.research_reports.official_web_quote import WebSupplierQuote
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_projection import Closed


class WebQuoteReview(Closed):
    actor_user_id: UUID
    authority_sha256: Hash
    reason: Literal["verified-price-correction"] = "verified-price-correction"
    receipt_sha256: Hash
    replacement_quote: WebSupplierQuote

    @model_validator(mode="after")
    def identified_correction(self) -> Self:
        if not self.actor_user_id.int or (
            self.replacement_quote.charge_basis != "bounded-incremental-charge"
        ):
            raise ValueError("An identified review and corrected price are required.")
        return self


class WebQuoteReviewRequest(Closed):
    owner_user_id: UUID
    operation_id: UUID
    authority_sha256: Hash
    receipt_sha256: Hash
    replacement_quote: WebSupplierQuote

    @model_validator(mode="after")
    def exact_target(self) -> Self:
        if (
            not self.owner_user_id.int
            or not self.operation_id.int
            or (self.replacement_quote.charge_basis != "bounded-incremental-charge")
        ):
            raise ValueError("A reviewed operation and corrected price are required.")
        return self

    def for_actor(self, actor: UUID) -> WebQuoteReview:
        return WebQuoteReview(
            actor_user_id=actor,
            authority_sha256=self.authority_sha256,
            receipt_sha256=self.receipt_sha256,
            replacement_quote=self.replacement_quote,
        )
