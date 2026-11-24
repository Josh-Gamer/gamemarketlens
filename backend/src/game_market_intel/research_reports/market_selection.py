"""Selections for an on-demand comparison of two owned saved reports."""

from typing import Literal, Self

from pydantic import model_validator

from game_market_intel.research_reports.models import ReportId
from game_market_intel.sources.itad_projection import Closed


class MarketObservationOrder(ValueError):
    """The update has no later comparable observation."""


class SavedMarketSelection(Closed):
    baseline_id: ReportId
    update_id: ReportId
    scope: Literal["prices", "events", "price_chart"]

    @model_validator(mode="after")
    def distinct_reports(self) -> Self:
        if self.baseline_id == self.update_id:
            raise ValueError("Choose two distinct saved reports.")
        return self
