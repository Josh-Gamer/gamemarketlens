"""Immutable source reuse and purpose-specific permission rejection cases."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta, timezone

import pytest

from game_market_intel.research_reports.joint_contract import Stream
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.strategy_contract import StrategyBundle
from game_market_intel.research_reports.strategy_figures import figures
from game_market_intel.research_reports.strategy_inputs import (
    StrategySourceGrant,
    build_bundle,
)
from tools.verification.strategy_fixtures import originals, request_for

NOW = datetime(2026, 10, 5, 23, tzinfo=UTC)


@pytest.mark.parametrize("offset_minutes", [0, 120, -420, 330])
def test_price_offset_preserves_original_and_normalizes_strategy(
    offset_minutes: int,
) -> None:
    source_zone = timezone(timedelta(minutes=offset_minutes))
    raw = originals(NOW, offer_timezone=source_zone)
    request = request_for(raw, NOW)
    selected = {json.loads(content)["report"]["report_id"]: content for content in raw}
    before = dict(selected)
    bundle = build_bundle(request, selected, grants(), now=NOW)
    assert len(bundle.metrics) == 2
    by_id = {row.evidence_id: row for row in bundle.evidence}
    for metric in bundle.metrics:
        evidence = by_id[metric.evidence_id]
        assert metric.observed_at == evidence.observed_at == NOW
        assert metric.observed_at.utcoffset() == timedelta(0)
        assert evidence.observed_at.utcoffset() == timedelta(0)
        retained = json.loads(evidence.statement)["timestamp"]
        assert datetime.fromisoformat(retained).utcoffset() == timedelta(
            minutes=offset_minutes
        )
        assert datetime.fromisoformat(retained) == metric.observed_at
    # Source bytes, price/market bindings and the saved strategic graph survive.
    assert selected == before
    assert StrategyBundle.model_validate_json(bundle.model_dump_json()) == bundle
    for body in raw[:2]:
        saved = JointReportExport.model_validate_json(body)
        assert saved.pricing is not None
        assert saved.pricing.offers[0].timestamp.utcoffset() == timedelta(
            minutes=offset_minutes
        )
    changed = bundle.model_dump(mode="json")
    changed["metrics"][0]["observed_at"] = (NOW + timedelta(seconds=1)).isoformat()
    with pytest.raises(ValueError, match="Metric provenance mismatch"):
        StrategyBundle.model_validate_json(json.dumps(changed))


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
