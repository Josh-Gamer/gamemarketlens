"""Server-prepared review of a posted overage against an adopted price quote."""

from __future__ import annotations

from typing import Self
from uuid import UUID

from pydantic import Field, model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.administration_web_quote import WebQuoteReviewRequest
from game_market_intel.research_reports.cost_policy import MAX_MONEY
from game_market_intel.research_reports.strategy_contract import fingerprint


class WebQuoteTarget(AdministrationRecord):
    owner_user_id: UUID
    operation_id: UUID
    receipt_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def identified(self) -> Self:
        if not self.owner_user_id.int or not self.operation_id.int:
            raise ValueError("An identified stored overage is required.")
        return self


class WebQuoteDecision(WebQuoteTarget):
    proposal_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class WebQuoteProposal(AdministrationRecord):
    request: WebQuoteReviewRequest
    proposal_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    original_reserved_usd_nano: int = Field(ge=0, le=MAX_MONEY)
    actual_usd_nano: int = Field(gt=0, le=MAX_MONEY)
    reviewed_by: UUID | None

    @model_validator(mode="after")
    def exact_proposal(self) -> Self:
        if (
            fingerprint(self.request.model_dump(mode="json")) != self.proposal_sha256
            or self.actual_usd_nano <= self.original_reserved_usd_nano
            or self.request.replacement_quote.reserve_usd_nano < self.actual_usd_nano
            or (self.reviewed_by is not None and not self.reviewed_by.int)
        ):
            raise ValueError(
                "A review must match the stored overage and adopted quote."
            )
        return self

    def matches(self, target: WebQuoteTarget) -> bool:
        return (
            self.request.owner_user_id == target.owner_user_id
            and self.request.operation_id == target.operation_id
            and self.request.receipt_sha256 == target.receipt_sha256
            and (
                not isinstance(target, WebQuoteDecision)
                or self.proposal_sha256 == target.proposal_sha256
            )
        )


class WebQuoteProposalResult(AdministrationRecord):
    # None is an unavailable proposal/readback, not successful clearance.
    proposal: WebQuoteProposal | None
