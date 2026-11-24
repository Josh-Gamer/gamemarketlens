"""Linked market versions contain immutable references and a result digest only."""

from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from game_market_intel.research_reports.joint_contract import digest, utc
from game_market_intel.research_reports.market_event_changes import (
    EventComparison,
    EventVersionRef,
)
from game_market_intel.research_reports.market_price_changes import (
    SavedAnalysisVersion,
    SavedPriceComparison,
)
from game_market_intel.research_reports.market_price_chart import SavedChartComparison
from game_market_intel.research_reports.market_selection import SavedMarketSelection
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_projection import Closed

type MarketComparison = SavedPriceComparison | SavedChartComparison | EventComparison


class PriceDifferenceVersion(Closed):
    method: Literal["itad-observed-change-log-v1", "saved-price-chart-v1"]
    baseline: SavedAnalysisVersion
    update: SavedAnalysisVersion
    result_sha256: Hash

    @property
    def selection(self) -> SavedMarketSelection:
        return SavedMarketSelection(
            scope="price_chart" if self.method == "saved-price-chart-v1" else "prices",
            baseline_id=self.baseline.selection.report_id,
            update_id=self.update.selection.report_id,
        )

    @model_validator(mode="after")
    def distinct_originals(self) -> Self:
        if self.baseline.selection.report_id == self.update.selection.report_id:
            raise ValueError("A difference version requires two original reports.")
        return self


class EventDifferenceVersion(Closed):
    method: Literal["reviewed-target-statements-v1"]
    baseline: EventVersionRef
    update: EventVersionRef
    result_sha256: Hash

    @property
    def selection(self) -> SavedMarketSelection:
        return SavedMarketSelection(
            scope="events",
            baseline_id=self.baseline.report_id,
            update_id=self.update.report_id,
        )

    @model_validator(mode="after")
    def distinct_originals(self) -> Self:
        if self.baseline.report_id == self.update.report_id:
            raise ValueError("A difference version requires two original reports.")
        return self


type MarketVersion = Annotated[
    PriceDifferenceVersion | EventDifferenceVersion, Field(discriminator="method")
]


class LinkedMarketRecord(Closed):
    version: MarketVersion
    saved_at: datetime
    event_runs: tuple[UUID | None, UUID | None] | None = None

    @field_validator("saved_at")
    @classmethod
    def saved_utc(cls, value: datetime) -> datetime:
        return utc(value)


def describe_version(result: MarketComparison) -> MarketVersion:
    result_sha256 = digest(result.model_dump(mode="json"))
    if isinstance(result, EventComparison):
        if result.channel != "web":
            raise ValueError("A library version requires Web publication permission.")
        return EventDifferenceVersion(
            method=result.method,
            baseline=result.baseline.version,
            update=result.update.version,
            result_sha256=result_sha256,
        )
    return PriceDifferenceVersion(
        method=result.method,
        baseline=result.baseline,
        update=result.update,
        result_sha256=result_sha256,
    )
