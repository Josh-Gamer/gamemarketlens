"""Compare dated observations from two selected, owner-read strategic originals."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.market_selection import MarketObservationOrder
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_versions import SavedResearch
from game_market_intel.sources.itad_history_contract import (
    HISTORY_EVENTS,
    HistoryDeal,
    HistorySnapshot,
)
from game_market_intel.sources.itad_projection import Closed, ItadBinding


class SavedAnalysisRef(Closed):
    report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    run_id: UUID


class SavedAnalysisVersion(Closed):
    selection: SavedAnalysisRef
    original_sha256: Hash
    artifact_sha256: Hash


class PriceHistorySource(Closed):
    snapshot_sha256: Hash
    response_sha256: Hash
    retrieved_at: datetime
    window_start: datetime
    window_end: datetime
    itad_id: str
    country: str
    currency: str
    platform: str
    shop: int


class PriceObservation(Closed):
    locator: str = Field(pattern=r"^/events/[0-9]{1,3}$")
    deal: HistoryDeal | None


type ObservationStatus = Literal[
    "added", "unchanged", "value_changed", "unknown", "outside_comparison_window"
]
type HistoryStatus = Literal[
    "compared", "same_snapshot", "no_observations", "missing_history", "incomparable"
]


class PriceChange(Closed):
    observed_at: datetime
    status: ObservationStatus
    before: PriceObservation | None
    after: PriceObservation | None


class PriceComparisonScope(Closed):
    baseline: SavedAnalysisVersion
    update: SavedAnalysisVersion
    before: PriceHistorySource | None
    after: PriceHistorySource | None
    status: HistoryStatus


class SavedPriceComparison(PriceComparisonScope):
    method: Literal["itad-observed-change-log-v1"] = "itad-observed-change-log-v1"
    observations: tuple[PriceChange, ...] = Field(max_length=2 * HISTORY_EVENTS)


def target_history(saved: SavedResearch) -> HistorySnapshot | None:
    bundle = saved.artifact.bundle
    if isinstance(bundle, NewsStrategyBundle):
        bundle = bundle.base
    if isinstance(bundle, CompetitionBundle):
        target = bundle.scope.subjects[0]
        return next(
            (
                row.snapshot
                for row in bundle.histories
                if row.subject_id == target.subject_id
            ),
            None,
        )
    return None


def price_history_source(
    snapshot: HistorySnapshot | None, now: datetime
) -> PriceHistorySource | None:
    if snapshot is None:
        return None
    use = snapshot.use
    if (
        not use.storage
        or not use.display
        or not use.export
        or now < snapshot.retrieved_at
        or (use.retention_until is not None and use.retention_until <= now)
    ):
        raise ValueError("Saved history is unavailable for this reader.")
    request = snapshot.request
    return PriceHistorySource(
        snapshot_sha256=snapshot.sha256,
        response_sha256=snapshot.response_sha256,
        retrieved_at=snapshot.retrieved_at,
        window_start=request.window_start,
        window_end=request.window_end,
        itad_id=request.binding.itad_id,
        country=request.country,
        currency=request.currency,
        platform=request.platform,
        shop=request.shop,
    )


def _observations(snapshot: HistorySnapshot) -> dict[datetime, PriceObservation]:
    request = snapshot.request
    return {
        event.timestamp: PriceObservation(locator=f"/events/{index}", deal=event.deal)
        for index, event in enumerate(snapshot.events)
        if request.window_start <= event.timestamp <= request.window_end
    }


def _compare_point(
    moment: datetime,
    before: PriceObservation | None,
    after: PriceObservation | None,
    baseline: HistorySnapshot,
    update: HistorySnapshot,
) -> PriceChange:
    status: ObservationStatus
    if moment < baseline.request.window_start or not (
        update.request.window_start <= moment <= update.request.window_end
    ):
        status = "outside_comparison_window"
    elif after is None or after.deal is None:
        status = "unknown"
    elif before is None:
        status = "added"
    elif before.deal is None:
        status = "unknown"
    else:
        # Supplier integer encodings have no guaranteed monetary scale. Preserve
        # them in both citations, but compare the exact denominated figures.
        old, new = before.deal, after.deal
        unchanged = (old.price.amount, old.regular.amount, old.cut) == (
            new.price.amount,
            new.regular.amount,
            new.cut,
        )
        status = "unchanged" if unchanged else "value_changed"
    return PriceChange(observed_at=moment, status=status, before=before, after=after)


def price_comparison_scope(
    baseline: SavedAnalysisVersion,
    update: SavedAnalysisVersion,
    before: HistorySnapshot | None,
    after: HistorySnapshot | None,
    *,
    now: datetime,
) -> PriceComparisonScope:
    """Resolve reader rights, observation order and comparability for both views."""
    utc(now)
    if baseline.selection == update.selection:
        raise ValueError("Select two distinct saved versions.")
    left = price_history_source(before, now)
    right = price_history_source(after, now)
    status: HistoryStatus
    if before is None or after is None:
        status = "missing_history"
    elif left == right:
        status = "same_snapshot"
    else:
        first, second = before.request, after.request
        a, b = first.binding, second.binding
        if (
            a.itad_id != b.itad_id
            or (first.shop, first.currency, first.country, first.platform)
            != (second.shop, second.currency, second.country, second.platform)
            or (
                a.steam_app_id is not None
                and b.steam_app_id is not None
                and a.steam_app_id != b.steam_app_id
            )
            or (
                isinstance(a, ItadBinding)
                and isinstance(b, ItadBinding)
                and a.igdb_id != b.igdb_id
            )
            or before.use.synthetic != after.use.synthetic
        ):
            status = "incomparable"
        elif after.retrieved_at <= before.retrieved_at:
            raise MarketObservationOrder(
                "Select a later history observation as the update."
            )
        else:
            status = (
                "compared"
                if before.observations or after.observations
                else "no_observations"
            )
    return PriceComparisonScope(
        baseline=baseline,
        update=update,
        before=left,
        after=right,
        status=status,
    )


def compare_price_history(
    baseline: SavedAnalysisVersion,
    update: SavedAnalysisVersion,
    before: HistorySnapshot | None,
    after: HistorySnapshot | None,
    *,
    now: datetime,
) -> SavedPriceComparison:
    """Project change-log entries. Missing rows never establish withdrawal."""
    scope = price_comparison_scope(baseline, update, before, after, now=now)
    rows: tuple[PriceChange, ...] = ()
    if scope.status == "compared" and before is not None and after is not None:
        old, new = _observations(before), _observations(after)
        rows = tuple(
            _compare_point(moment, old.get(moment), new.get(moment), before, after)
            for moment in sorted(old.keys() | new.keys())
        )
    return SavedPriceComparison(**scope.model_dump(), observations=rows)
