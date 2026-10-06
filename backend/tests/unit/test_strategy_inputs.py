"""Immutable source reuse and purpose-specific permission rejection cases."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest

from game_market_intel.research_reports.joint_contract import Stream
from game_market_intel.research_reports.strategy_figures import figures
from game_market_intel.research_reports.strategy_inputs import (
    StrategySourceGrant,
    build_bundle,
)
from tools.verification.strategy_fixtures import originals, request_for

NOW = datetime(2026, 10, 5, 23, tzinfo=UTC)


def grants() -> tuple[StrategySourceGrant, ...]:
    streams: tuple[Stream, ...] = ("igdb", "itad")
    return tuple(
        StrategySourceGrant(
            stream=stream,
            original_use_version="synthetic:use-v1",
            authorization_reference="original-fictional-strategy",
            model_text=True,
            model_metrics=True,
            display=True,
            export=True,
            storage=True,
            synthetic=True,
            expires_at=NOW + timedelta(hours=1),
        )
        for stream in streams
    )


@pytest.mark.parametrize("prices", [True, False])
def test_original_projection_and_missing_prices(prices: bool) -> None:
    raw = originals(NOW, prices=prices)
    request = request_for(raw, NOW)
    selected = {json.loads(content)["report"]["report_id"]: content for content in raw}
    bundle = build_bundle(request, selected, grants(), now=NOW)
    assert [s.identity for s in bundle.scope.subjects] == [
        "IGDB:100",
        "IGDB:101",
        "IGDB:102",
    ]
    assert len(bundle.metrics) == (2 if prices else 0)
    charts = figures(bundle)
    assert [f.kind for f in charts] == (
        ["positioning_matrix", "price_bars"] if prices else ["positioning_matrix"]
    )
    if prices:
        assert [r.extent for r in charts[1].rows] == [667, 1000, None]
    assert all(
        e.original_sha256 in {s.original_sha256 for s in request.selections}
        for e in bundle.evidence
    )
    with pytest.raises(ValueError):
        build_bundle(request, selected, (), now=NOW)
    with pytest.raises(ValueError):
        build_bundle(request, selected, grants(), now=NOW + timedelta(hours=2))
    changed = dict(selected)
    changed[request.selections[0].report_id] += b" "
    with pytest.raises(ValueError):
        build_bundle(request, changed, grants(), now=NOW)
