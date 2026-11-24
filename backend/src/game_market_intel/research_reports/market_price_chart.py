"""Compare the target price figures already validated in two saved analyses."""

from __future__ import annotations

from typing import Literal

from game_market_intel.research_reports.market_price_changes import (
    PriceComparisonScope,
)
from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.research_reports.strategy_figures import SavedStrategy
from game_market_intel.research_reports.strategy_history_figures import HistoryFigure
from game_market_intel.research_reports.strategy_versions import (
    SavedResearch,
    original_bundle,
)
from game_market_intel.sources.itad_projection import Closed


class ChartChanges(Closed):
    geometry: bool
    observations: bool
    preceding_observation: bool
    source_rows: bool


class SavedChartComparison(PriceComparisonScope):
    method: Literal["saved-price-chart-v1"] = "saved-price-chart-v1"
    baseline_specification_sha256: Hash | None
    figure: HistoryFigure | None
    changes: ChartChanges | None


def target_price_figure(saved: SavedResearch) -> HistoryFigure | None:
    if isinstance(saved, SavedStrategy):
        return None
    target = original_bundle(saved).scope.subjects[0]
    return next(
        (f for f in saved.history_figures if f.subject_id == target.subject_id), None
    )


def chart_changes(old: HistoryFigure, new: HistoryFigure) -> ChartChanges:
    def geometry(f: HistoryFigure) -> tuple[object, ...]:
        return (
            f.window_start,
            f.window_end,
            f.axis_max,
            [(p.x, p.y, p.annotate) for p in f.points],
        )

    def amounts(f: HistoryFigure) -> list[tuple[object, str | None]]:
        return [
            (p.observed_at, str(p.value) if p.value is not None else None)
            for p in f.points
        ]

    return ChartChanges(
        geometry=geometry(old) != geometry(new),
        observations=amounts(old) != amounts(new),
        preceding_observation=(
            old.baseline_observed_at != new.baseline_observed_at
            or str(old.baseline_value) != str(new.baseline_value)
        ),
        source_rows=(
            old.baseline_locator != new.baseline_locator
            or [p.locator for p in old.points] != [p.locator for p in new.points]
        ),
    )


def compared_chart(
    comparison: PriceComparisonScope,
    previous: HistoryFigure | None,
    current: HistoryFigure | None,
) -> SavedChartComparison:
    changes = None
    if comparison.status in {"missing_history", "incomparable"}:
        previous = current = None
    else:
        if (
            comparison.before is None
            or comparison.after is None
            or previous is None
            or current is None
            or previous.snapshot_sha256 != comparison.before.snapshot_sha256
            or current.snapshot_sha256 != comparison.after.snapshot_sha256
        ):
            raise ValueError("Target figure does not match the saved price history.")
        changes = chart_changes(previous, current)
    return SavedChartComparison(
        baseline=comparison.baseline,
        update=comparison.update,
        status=comparison.status,
        before=comparison.before,
        after=comparison.after,
        baseline_specification_sha256=previous.specification_sha256
        if previous is not None
        else None,
        figure=current,
        changes=changes,
    )
