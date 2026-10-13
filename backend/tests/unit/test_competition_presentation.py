"""No source rights are regained through labels, charts, discovery or readers."""

from __future__ import annotations

import json
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast
from uuid import UUID

import pytest

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_presentation import (
    CompetitionPresentation,
    present_strategy,
)

if TYPE_CHECKING:
    from test_competition_bundle import CompetitiveResponses, bundle, saved
    from test_strategy_core import NOW
else:
    from tests.unit.test_competition_bundle import CompetitiveResponses, bundle, saved
    from tests.unit.test_strategy_core import NOW


def test_reader_includes_history_evidence_and_selection_provenance() -> None:
    original, fake = saved()
    reader = present_strategy(original, now=NOW)
    assert reader.version == "strategy-reader-v2"
    assert reader.history_figures == original.history_figures
    assert reader.discovery is not None
    assert reader.discovery.decisions[2].role is None
    assert reader.discovery.candidates[2].igdb_id == 103
    assert reader.discovery.received_count == 3
    assert reader.history_figures[0].evidence_id in {
        row.evidence_id for row in reader.evidence
    }
    assert (
        CompetitionPresentation.model_validate_json(reader.model_dump_json()) == reader
    )
    assert len(fake.calls) == 2


@pytest.mark.parametrize("path", ["profile", "history", "discovery"])
def test_permission_withholding_closes_every_reader_projection(path: str) -> None:
    data = bundle().model_dump(mode="json")
    if path == "profile":
        data["profiles"][0]["use"]["export"] = False
    elif path == "history":
        data["histories"][0]["snapshot"]["use"]["export"] = False
    else:
        data["discovery"]["use"]["display"] = False
    selected = CompetitionBundle.model_validate_json(json.dumps(data))
    original = generate_strategy(
        selected,
        client=cast(OpenAIClient, SimpleNamespace(responses=CompetitiveResponses())),
        model="synthetic-model",
        run_id=UUID(int=903),
        clock=lambda: NOW,
        check=lambda: None,
    )
    reader = present_strategy(original, now=NOW)
    if path == "profile":
        assert reader.findings == () and reader.executive_finding_ids == ()
        assert reader.figures[0].rows[1].text is None
        assert reader.figures[0].rows[1].label == "IGDB:101"
        assert reader.scope.subjects[1].title == "IGDB:101"
        assert "e-profile-igdb-101-summary" not in reader.model_dump_json()
    elif path == "history":
        assert reader.history_figures == ()
        assert "e-history-subject-0" not in reader.model_dump_json()
    else:
        assert reader.discovery is None
        assert reader.scope.subjects[1].selection_reason == (
            "Discovery text is not permitted."
        )


def test_expired_reader_requires_new_custody_authority() -> None:
    original, _ = saved()
    with pytest.raises(ValueError, match="retention"):
        present_strategy(original, now=NOW + timedelta(days=1))
