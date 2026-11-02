"""An authenticated recovery may post only one already-retained USD receipt."""

from __future__ import annotations

from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.administration_access import AdministrationRecord
from game_market_intel.research_reports.cost_policy import MAX_MONEY
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash


class WebMoneyRecoveryRequest(AdministrationRecord):
    request_id: UUID
    owner_user_id: UUID
    operation_id: UUID
    receipt_sha256: Hash

    @model_validator(mode="after")
    def identified_target(self) -> Self:
        if not all(
            value.int
            for value in (self.request_id, self.owner_user_id, self.operation_id)
        ):
            raise ValueError("An exact saved receipt and request are required.")
        return self


class WebMoneyRecoveryReceipt(WebMoneyRecoveryRequest):
    actor_user_id: UUID
    binding_sha256: Hash
    before_journal_sha256: Hash
    after_journal_sha256: Hash
    actual_usd_nano: int = Field(ge=0, le=MAX_MONEY)
    posted_at: datetime
    _utc = field_validator("posted_at")(utc)

    @model_validator(mode="after")
    def identified_actor(self) -> Self:
        if (
            not self.actor_user_id.int
            or self.before_journal_sha256 == self.after_journal_sha256
        ):
            raise ValueError("Recovery must identify its actor and ledger transition.")
        return self

    def matches(self, request: WebMoneyRecoveryRequest, actor: UUID) -> bool:
        return (
            self.actor_user_id == actor
            and self.request_id == request.request_id
            and self.owner_user_id == request.owner_user_id
            and self.receipt_sha256 == request.receipt_sha256
            and self.operation_id == request.operation_id
        )


class WebMoneyRecoveryStatus(AdministrationRecord):
    """A successful read can have no committed audit yet; it is not a failed write."""

    receipt: WebMoneyRecoveryReceipt | None
