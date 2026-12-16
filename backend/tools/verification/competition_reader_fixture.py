"""Shared fictional B reader fixture; no live providers, database or credentials."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast
from uuid import UUID

from game_market_intel.research_reports.competition_artifact import SavedCompetition
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_inputs import build_bundle
from tools.verification.strategy_fixtures import originals, request_for

if TYPE_CHECKING:
    from test_competition_bundle import bundle
    from test_owned_competition_models import Responses
    from test_strategy_core import NOW
    from test_strategy_inputs import grants
else:
    from tests.unit.test_competition_bundle import bundle
    from tests.unit.test_owned_competition_models import Responses
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_inputs import grants


def reader_fixture(original: bytes | None = None) -> tuple[bytes, SavedCompetition]:
    if original is None:
        original = originals(NOW)[0]
    request = request_for((original,), NOW)
    base = build_bundle(
        request, {request.selections[0].report_id: original}, grants(), now=NOW
    )
    captured = bundle()
    data = captured.model_dump(mode="json")
    if b'"extractor_prompt_version":"joint-game-evidence-extraction-v3"' in original:
        # Replay the actual v3 reader material with pre-assessment profile
        # fingerprints. Fresh fixtures retain every new assessment.
        rows = (data["discovery"], *data["profiles"])
        for row, profile in zip(rows, captured.all_profiles, strict=True):
            evidence = profile.content.release_assessment
            assert evidence is not None and evidence.coverage == "missing"
            legacy = profile.content.model_copy(update={"release_assessment": None})
            row["content"] = legacy.model_dump(mode="json")
            row["content_sha256"] = legacy.sha256
    data["base"] = base.model_dump(mode="json")
    source = CompetitionBundle.model_validate_json(json.dumps(data))
    responses = Responses()
    saved = generate_strategy(
        source,
        client=cast(OpenAIClient, SimpleNamespace(responses=responses)),
        model="synthetic-model",
        run_id=UUID(int=904),
        clock=lambda: NOW,
        check=lambda: None,
    )
    assert len(responses.calls) == 2
    return original, saved
