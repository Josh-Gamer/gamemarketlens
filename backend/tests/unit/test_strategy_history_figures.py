"""History charts preserve explicit gaps, exact values, custody and coordinates."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.strategy_history_figures import (
    HistoryFigure,
    history_figure,
)
from game_market_intel.sources.itad_history import project_history
from game_market_intel.sources.itad_history_contract import (
    HistoryRequest,
    HistorySnapshot,
    HistoryUse,
)
from game_market_intel.sources.joint_native_bindings import NativePriceBinding

NOW = datetime(2026, 2, 2, tzinfo=UTC)
START = datetime(2026, 1, 1, tzinfo=UTC)
END = datetime(2026, 2, 1, tzinfo=UTC)


def snapshot(
    rows: Sequence[tuple[datetime, str | None]],
    *,
    display: bool = True,
    export: bool = True,
) -> HistorySnapshot:
    request = HistoryRequest(
        binding=NativePriceBinding(
            steam_app_id=900001,
            itad_id="00000000-0000-4000-8000-000000000061",
            selection_revision=1,
        ),
        window_start=START,
        window_end=END,
    )
    use = HistoryUse(
        request_sha256=request.sha256,
        authorization_reference="original-history-chart-fixture",
        expires_at=NOW + timedelta(hours=1),
        retention_until=NOW + timedelta(days=1),
        collection=True,
        storage=True,
        model_metrics=False,
        display=display,
        export=export,
        synthetic=True,
    )
    body = json.dumps(
        [
            {
                "timestamp": time.isoformat(),
                "shop": {"id": 61, "name": "Steam"},
                "deal": None
                if value is None
                else {
                    "price": {"amount": value, "amountInt": 0, "currency": "USD"},
                    "regular": {"amount": value, "amountInt": 0, "currency": "USD"},
                    "cut": 0,
                },
            }
            for time, value in rows
        ]
    ).encode()
    return project_history(body, request, use, NOW)


def figure(source: HistorySnapshot, *, now: datetime = NOW) -> HistoryFigure:
    result = history_figure(
        source,
        subject_id="subject-0",
        evidence_id="e-history-0",
        now=now,
    )
    assert result is not None
    return result


def test_baseline_null_zero_exact_amounts_and_window_do_not_create_a_line() -> None:
    source = snapshot(
        [
            (START - timedelta(days=1), "30"),
            (START, "20"),
            (START + timedelta(days=10), None),
            (START + timedelta(days=20), "0"),
            (END, "19.999999"),
            (END + timedelta(hours=1), "99"),
        ]
    )
    result = figure(source)
    assert result.baseline_value == Decimal("30")
    assert result.baseline_locator == "/events/0"
    assert result.baseline_observed_at == START - timedelta(days=1)
    assert [p.locator for p in result.points] == [
        "/events/1",
        "/events/2",
        "/events/3",
        "/events/4",
    ]
    assert [p.x for p in result.points] == [0, 323, 645, 1000]
    assert [p.y for p in result.points] == [909, None, 0, 909]
    assert result.points[-1].value == Decimal("19.999999")
    assert result.axis_max == Decimal("22.00")
    assert result.observed_minimum == 0 and result.observed_maximum == 20
    assert result.missing_count == 1
    assert result.method == "dated-change-log-points-v1"
    assert (
        "segments" not in result.model_dump() and "average" not in result.model_dump()
    )
    assert HistoryFigure.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize("rows", [[], [(START, None)], [(START, "0")]])
def test_empty_missing_and_all_zero_keep_a_valid_axis(
    rows: list[tuple[datetime, str | None]],
) -> None:
    result = figure(snapshot(rows))
    assert result.axis_max > 0
    assert result.baseline_observed_at is None
    assert len(result.points) == len(rows)
    assert result.missing_count == sum(value is None for _, value in rows)


def test_dense_logs_keep_every_point_but_bound_numeric_annotations() -> None:
    rows = [(START + timedelta(hours=i), str(i % 37)) for i in range(512)]
    result = figure(snapshot(rows))
    assert len(result.points) == 512
    assert sum(point.annotate for point in result.points) <= 12
    assert result.observed_minimum == 0 and result.observed_maximum == 36
    assert result.points[-1].observed_at == rows[-1][0]


@pytest.mark.parametrize(
    "display,export", [(False, True), (True, False), (False, False)]
)
def test_shared_web_pdf_projection_cannot_exceed_either_permission(
    display: bool,
    export: bool,
) -> None:
    result = history_figure(
        snapshot([(START, "1")], display=display, export=export),
        subject_id="subject-0",
        evidence_id="e-history-0",
        now=NOW,
    )
    assert result is None


@pytest.mark.parametrize("now", [NOW + timedelta(days=1), NOW - timedelta(seconds=1)])
def test_retention_expiry_and_backdated_read_are_rejected(now: datetime) -> None:
    with pytest.raises(ValueError, match="retention"):
        figure(snapshot([(START, "1")]), now=now)


@pytest.mark.parametrize(
    "change",
    [
        {"axis_max": "1"},
        {"observed_minimum": "5"},
        {"missing_count": 1},
        {"dataset_sha256": "f" * 64},
        {"specification_sha256": "f" * 64},
    ],
)
def test_modified_summary_axis_or_fingerprint_is_rejected(
    change: dict[str, Any],
) -> None:
    data = figure(snapshot([(START, "20"), (END, "10")])).model_dump(mode="json")
    data.update(change)
    with pytest.raises(ValidationError):
        HistoryFigure.model_validate_json(json.dumps(data))


def test_changed_coordinate_cannot_survive_reopen() -> None:
    data = figure(snapshot([(START, "20")])).model_dump(mode="json")
    data["points"][0]["x"] = 1
    with pytest.raises(ValidationError, match="geometry"):
        HistoryFigure.model_validate_json(json.dumps(data))


def test_microsecond_observation_never_rounds_a_source_price() -> None:
    result = figure(snapshot([(START + timedelta(microseconds=1), "0.000000000001")]))
    assert result.points[0].x == 0
    value = result.points[0].value
    assert value is not None and value == Decimal("0.000000000001")
    assert result.axis_max >= value
