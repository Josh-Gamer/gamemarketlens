"""A logged-in acknowledgement has no source, target or authorization inputs."""

from typing import Literal

from pydantic import Field, field_validator

from game_market_intel.research_reports.quality_pair.claim_graph import Frozen
from game_market_intel.research_reports.strategy_contract import Hash


class DeliveryConfirmed(Frozen):
    action: Literal["confirm_delivery"]
    challenge: Hash = Field(repr=False)

    @field_validator("challenge", "receipt", check_fields=False)
    @classmethod
    def nonzero(cls, value: str) -> str:
        if value == "0" * 64:
            raise ValueError("Invalid delivery proof.")
        return value


class ConfirmDelivery(DeliveryConfirmed):
    receipt: Hash = Field(repr=False)
