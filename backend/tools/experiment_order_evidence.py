"""Operator metadata sealed independently of the stored review and its ledger."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from game_market_intel.daily_product_usage import require_utc
from tools.database_plan import checksum


@dataclass(frozen=True, repr=False)
class ExpectedOrder:
    request_id: UUID
    authority: str
    actor: str
    expires: datetime

    def check(self) -> None:
        """Check the pins. Only the authoritative transaction can check liveness."""
        require_utc(self.expires)
        if (
            type(self.request_id) is not UUID
            or not self.request_id.int
            or type(self.authority) is not str
            or not checksum(self.authority)
            or type(self.actor) is not str
            or not checksum(self.actor)
            or self.actor == self.authority
        ):
            raise PermissionError("Invalid operator order evidence.")
