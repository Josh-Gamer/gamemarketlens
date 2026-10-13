"""Numeric disagreements never replace observations or disclose forbidden inputs."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from typing import TYPE_CHECKING, Literal

import pytest

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_conflicts import price_disagreements
from game_market_intel.research_reports.strategy_presentation import present_strategy

if TYPE_CHECKING:
    from test_competition_bundle import bundle, saved
    from test_strategy_core import NOW
else:
    from tests.unit.test_competition_bundle import bundle, saved
    from tests.unit.test_strategy_core import NOW


def test_same_time_disagreement_retains_both_source_values_and_references() -> None:
    source = bundle()
    rows = price_disagreements(source, "reader")
    assert len(rows) == 1
    row = rows[0]
    assert row.quote_value == Decimal("20")
    assert row.history_value == Decimal("30")
    assert row.observed_at == NOW
    assert row.evidence_ids == ("e-0-price", "e-history-subject-0")
    assert row.history_locator == "/events/3"
    assert "mappings may differ" in row.note.en
    assert "no value supersedes" in row.note.en
    assert source.model_input()["conflicts"] == [
        item.model_dump(mode="json") for item in rows
    ]
    result, _ = saved()
    reader = present_strategy(result, now=NOW)
    assert reader.conflicts == rows
    assert set(row.evidence_ids) <= {e.evidence_id for e in reader.evidence}


@pytest.mark.parametrize("side", ["quote", "history"])
@pytest.mark.parametrize("channel", ["model", "reader"])
def test_disagreement_requires_both_source_permissions(
    side: str, channel: Literal["model", "reader"]
) -> None:
    data = bundle().model_dump(mode="json")
    if side == "quote":
        source = next(
            e for e in data["base"]["evidence"] if e["evidence_id"] == "e-0-price"
        )
        source["model_allowed" if channel == "model" else "pdf_allowed"] = False
    else:
        data["histories"][0]["snapshot"]["use"][
            "model_metrics" if channel == "model" else "export"
        ] = False
    source_bundle = CompetitionBundle.model_validate_json(json.dumps(data))
    assert price_disagreements(source_bundle, channel) == ()


@pytest.mark.parametrize("change", ["same_value", "different_time", "different_shop"])
def test_matching_or_incomparable_observations_are_not_disagreements(
    change: str,
) -> None:
    data = bundle().model_dump(mode="json")
    quote = data["base"]["metrics"][0]
    evidence = next(
        e for e in data["base"]["evidence"] if e["evidence_id"] == "e-0-price"
    )
    payload = json.loads(evidence["statement"])
    if change == "same_value":
        quote["value"] = payload["price"]["amount"] = "30"
    elif change == "different_time":
        time = "2026-10-04T18:00:00Z"
        quote["observed_at"] = evidence["observed_at"] = payload["timestamp"] = time
    else:
        quote["shop"] = "itad-shop-35"
        payload["shop"] = {"id": 35, "name": "Separate shop"}
    evidence["statement"] = json.dumps(payload)
    evidence["content_sha256"] = hashlib.sha256(
        evidence["statement"].encode()
    ).hexdigest()
    source = CompetitionBundle.model_validate_json(json.dumps(data))
    assert price_disagreements(source, "reader") == ()
