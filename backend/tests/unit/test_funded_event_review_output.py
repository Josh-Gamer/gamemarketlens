"""Simulated event review through the metered transport and semantic parser."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_reports.news_review import (
    NewsEventArtifact,
    NewsSemanticReview,
)

if TYPE_CHECKING:
    from test_event_payload_metering import setup
else:
    from tests.unit.test_event_payload_metering import setup


def test_expanded_output_parses_all_twenty_decisions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    case = setup(
        monkeypatch,
        expanded=True,
        semantic_output=16_384,
        fault="expanded_usage",
        stage=1,
    )
    original = case.sample.value.to_bytes()
    result = case.run()
    limits = [req["max_output_tokens"] for req in case.transport.requests]
    assert limits == [4096, 16384]
    assert result.schema_version == "news-event-artifact-v3"
    assert isinstance(result.review, NewsSemanticReview)
    returned = case.transport.raw[1]["output"][0]["content"][0]["text"]
    parsed = NewsSemanticReview.model_validate_json(returned)
    assert parsed == result.review
    assert len(parsed.decisions) == len(result.draft.events) == 20
    expected = {
        row.event_id: {quote.record_sha256 for quote in row.quotes}
        for row in result.draft.events
    }
    assert len(expected) == 20
    actual = {d.event_id: set(d.checked_record_sha256) for d in parsed.decisions}
    assert actual == expected
    assert set(parsed.checked_record_sha256) == {r.sha256 for r in result.records}
    assert case.transport.raw[1]["usage"]["output_tokens"] == 10_000
    assert case.ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert case.client.binding.cost.reserve("synthesis") == 242_788_000
    assert case.sample.value.to_bytes() == original

    # A syntactically complete response must still cover the exact draft.
    invalid = json.loads(result.model_dump_json())
    invalid["review"]["decisions"].pop()
    with pytest.raises(ValueError, match="exact supplied manifest"):
        NewsEventArtifact.model_validate_json(json.dumps(invalid))


@pytest.mark.parametrize(
    "cap, fault, state",
    [
        (8192, "expanded_usage", "dispatched"),
        (16_384, "output_usage", "dispatched"),
        (16_384, "incomplete", "settled"),
    ],
)
def test_partial_or_unfunded_return_cannot_publish_or_replay(
    monkeypatch: pytest.MonkeyPatch, cap: int, fault: str, state: str
) -> None:
    case = setup(monkeypatch, expanded=True, semantic_output=cap, fault=fault, stage=1)
    cost = case.client.binding.cost
    original = case.sample.value.to_bytes()
    assert cost.reserve("synthesis") == 236_644_000 + (cap - 8192) * 750
    with pytest.raises(ProviderExecutionError):
        case.run()
    assert case.ledger.states == {"extraction": "settled", "synthesis": state}
    with pytest.raises(ProviderExecutionError):
        case.run()
    assert len(case.transport.requests) == 2
    assert case.sample.value.to_bytes() == original
