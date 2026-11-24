"""Conservative budget consumption, explicitly distinct from actual USD."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from game_market_intel.research_reports.cost_policy import MAX_MONEY
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash, fingerprint
from game_market_intel.sources.itad_projection import Closed


class WebBudgetAssessment(Closed):
    """A full reservation assessment with its accounting evidence and original basis.

    The historical variant references the financial administrator's disposition
    of an unidentified search. Only the regular variant verifies supplier credits.
    Actual dollars require separately attributable monetary evidence.
    """

    version: Literal[
        "matched-log-full-reservation-v1", "historical-single-search-v1"
    ] = "matched-log-full-reservation-v1"
    binding_sha256: Hash
    quote_sha256: Hash
    request_log_sha256: Hash
    log_response_sha256: Hash
    assessed_usd_nano: int = Field(ge=0, le=MAX_MONEY)
    assessed_at: datetime
    _utc = field_validator("assessed_at")(utc)

    @property
    def sha256(self) -> Hash:
        return fingerprint(self.model_dump(mode="json"))
