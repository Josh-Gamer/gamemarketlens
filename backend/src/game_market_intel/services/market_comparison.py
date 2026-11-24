"""Reopen exact, owner-readable market observations without executing research."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.market_selection import SavedMarketSelection
from game_market_intel.research_reports.market_version import (
    EventDifferenceVersion,
    MarketComparison,
    MarketVersion,
    PriceDifferenceVersion,
    describe_version,
)

if TYPE_CHECKING:
    from game_market_intel.services.owned_news import OwnedNewsService
    from game_market_intel.services.owned_strategy import OwnedStrategyService


class MarketVersionUnavailable(ValueError):
    """The currently authorized projection does not match the saved version."""


def compare_owned_reports(
    owner: UUID,
    selection: SavedMarketSelection | MarketVersion,
    *,
    strategy: OwnedStrategyService,
    news: OwnedNewsService | None,
    check: Callable[[], None],
    event_runs: tuple[UUID | None, UUID | None] | None = None,
) -> MarketComparison | None:
    chosen = (
        selection
        if isinstance(selection, SavedMarketSelection)
        else selection.selection
    )
    result: MarketComparison | None
    if chosen.scope == "events":
        if news is None:
            raise ResearchCostUnavailable()
        result = news.compare_saved_events(
            owner,
            selection.baseline
            if isinstance(selection, EventDifferenceVersion)
            else chosen.baseline_id,
            selection.update
            if isinstance(selection, EventDifferenceVersion)
            else chosen.update_id,
            channel="web",
            archived_runs=(
                dict(
                    zip((chosen.baseline_id, chosen.update_id), event_runs, strict=True)
                )
                if event_runs is not None
                else None
            ),
            check=lambda _: check(),
        )
    elif isinstance(selection, PriceDifferenceVersion):
        first, second = selection.baseline.selection, selection.update.selection
        if chosen.scope == "prices":
            result = strategy.compare_saved_prices(owner, first, second)
        else:
            result = strategy.compare_saved_price_charts(owner, first, second)
    elif chosen.scope == "prices":
        result = strategy.compare_saved_prices(
            owner, chosen.baseline_id, chosen.update_id
        )
    else:
        result = strategy.compare_saved_price_charts(
            owner, chosen.baseline_id, chosen.update_id
        )
    if not isinstance(selection, SavedMarketSelection):
        if result is None or describe_version(result) != selection:
            raise MarketVersionUnavailable()
        check()
    return result
