"""Check which saved price inputs affect the shared chart and synthesis evidence."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.research_reports.competition_bundle import (
    SubjectHistory,
    history_evidence,
)
from game_market_intel.research_reports.market_price_changes import (
    compare_price_history,
)
from game_market_intel.research_reports.market_price_chart import compared_chart
from game_market_intel.research_reports.strategy_history_figures import (
    HistoryFigure,
    history_figure,
)
from game_market_intel.sources.itad_history_contract import HistorySnapshot

if TYPE_CHECKING:
    from test_itad_history import REQUEST, event
    from test_market_price_changes import BASELINE, READ_AT, UPDATE, snapshot
else:
    from tests.unit.test_itad_history import REQUEST, event
    from tests.unit.test_market_price_changes import BASELINE, READ_AT, UPDATE, snapshot


def projected_outputs(
    saved: HistorySnapshot,
) -> tuple[HistoryFigure, dict[str, object]]:
    subject = SubjectHistory(subject_id="target", snapshot=saved)
    chart = history_figure(
        saved,
        subject_id=subject.subject_id,
        evidence_id=subject.evidence_id,
        now=READ_AT,
    )
    assert chart is not None
    evidence = history_evidence(subject)
    summary = json.loads(evidence.statement)
    return chart, {
        "plot": (
            chart.window_start,
            chart.window_end,
            chart.axis_max,
            [(p.x, p.y, p.annotate) for p in chart.points],
        ),
        "observations": [
            (p.observed_at, str(p.value) if p.value is not None else None)
            for p in chart.points
        ],
        "preceding": (
            chart.baseline_observed_at,
            str(chart.baseline_value) if chart.baseline_value is not None else None,
        ),
        "locators": (chart.baseline_locator, [p.locator for p in chart.points]),
        "extrema_locators": summary.pop("extrema_locators"),
        "summary": summary,
        "source_version": chart.snapshot_sha256,
        "dataset": chart.dataset_sha256,
        "specification": chart.specification_sha256,
    }


type Rows = list[dict[str, Any]]


def replace_price(rows: Rows, index: int, value: str) -> None:
    rows[index]["deal"]["price"]["amount"] = value


@pytest.mark.parametrize(
    ("change", "expected", "offer_changed"),
    [
        pytest.param(lambda rows: None, set(), False, id="new-retrieval-only"),
        pytest.param(
            lambda rows: rows[1]["deal"]["price"].update(amountInt=7000),
            set(),
            False,
            id="integer-encoding",
        ),
        pytest.param(
            lambda rows: rows[1]["deal"]["regular"].update(amount="25.00"),
            set(),
            True,
            id="regular-price",
        ),
        pytest.param(
            lambda rows: rows[1]["deal"].update(cut=44),
            set(),
            True,
            id="discount",
        ),
        pytest.param(
            lambda rows: replace_price(rows, 2, "6.25"),
            {"plot", "observations"},
            True,
            id="interior-offer-with-same-extrema",
        ),
        pytest.param(
            lambda rows: replace_price(rows, 2, "6.200001"),
            {"observations"},
            True,
            id="subpixel-offer-change",
        ),
        pytest.param(
            lambda rows: replace_price(rows, 0, "3.0000"),
            {"preceding"},
            False,
            id="preceding-price-printed-precision",
        ),
        pytest.param(
            lambda rows: replace_price(rows, 0, "4.00"),
            {"preceding"},
            False,
            id="preceding-offer",
        ),
        pytest.param(
            lambda rows: rows.insert(0, event("2025-12-12T00:00:00Z", "3")),
            {"locators", "extrema_locators"},
            False,
            id="earlier-lookback-shifts-references",
        ),
        pytest.param(
            lambda rows: rows[1].update(deal=None),
            {"plot", "observations", "summary", "extrema_locators"},
            False,
            id="free-offer-becomes-unknown",
        ),
    ],
)
def test_changed_offer_terms_and_chart_dependencies(
    change: Callable[[Rows], None], expected: set[str], offer_changed: bool
) -> None:
    rows = [
        event("2025-12-22T00:00:00Z", "3.00"),
        event("2026-01-05T00:00:00Z", "0.00"),
        event("2026-01-12T00:00:00Z", "6.20"),
        event("2026-01-19T00:00:00Z", "9.00"),
    ]
    first = snapshot(rows)
    change(rows)
    second = snapshot(rows, later=True)
    comparison = compare_price_history(BASELINE, UPDATE, first, second, now=READ_AT)
    assert comparison.status == "compared"
    assert (
        any(p.status == "value_changed" for p in comparison.observations)
        == offer_changed
    )
    old_chart, before = projected_outputs(first)
    new_chart, after = projected_outputs(second)
    result = compared_chart(comparison, old_chart, new_chart)
    assert result.figure is new_chart
    assert result.baseline_specification_sha256 == old_chart.specification_sha256
    assert result.changes is not None
    assert result.changes.model_dump() == {
        "geometry": "plot" in expected,
        "observations": "observations" in expected,
        "preceding_observation": "preceding" in expected,
        "source_rows": "locators" in expected,
    }
    assert {name for name in before if before[name] != after[name]} == expected | {
        "source_version",
        "dataset",
        "specification",
    }


def test_chart_window_changes_even_with_identical_in_window_observations() -> None:
    rows = [event("2026-01-05T00:00:00Z", "1.00")]
    shifted = REQUEST.model_copy(
        update={"window_start": REQUEST.window_start + timedelta(days=1)}
    )
    first, second = snapshot(rows), snapshot(rows, later=True, request=shifted)
    comparison = compare_price_history(BASELINE, UPDATE, first, second, now=READ_AT)
    assert [p.status for p in comparison.observations] == ["unchanged"]
    old_chart, before = projected_outputs(first)
    new_chart, after = projected_outputs(second)
    result = compared_chart(comparison, old_chart, new_chart)
    assert result.changes is not None and result.changes.geometry
    assert not result.changes.observations
    with pytest.raises(ValueError, match="does not match"):
        compared_chart(comparison, new_chart, old_chart)
    assert {name for name in before if before[name] != after[name]} == {
        "plot",
        "summary",
        "source_version",
        "dataset",
        "specification",
    }
