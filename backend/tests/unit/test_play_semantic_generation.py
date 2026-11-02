"""Synthetic two-role play analysis and exact saved-source numeric rebinding."""

from __future__ import annotations

import json
from decimal import Decimal
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_numeric_sources import (
    build_numeric_catalog,
    validate_numeric_catalog,
)
from game_market_intel.research_reports.strategy_semantic_units import DraftSynthesis
from game_market_intel.research_reports.strategy_versions import parse_saved

if TYPE_CHECKING:
    import test_language_collection as language
    from test_play_collection import PlayUpstream, play_plan
    from test_strategy_semantic_generation import SemanticResponses
    from test_strategy_semantic_units import word
else:
    from tests.unit import test_language_collection as language
    from tests.unit.test_play_collection import PlayUpstream, play_plan
    from tests.unit.test_strategy_semantic_generation import SemanticResponses
    from tests.unit.test_strategy_semantic_units import word


@pytest.fixture
def play_graph(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(language, "language_plan", play_plan)
    monkeypatch.setattr(language, "LanguageUpstream", PlayUpstream)


class PlayResponses(SemanticResponses):
    def parse(self, **kwargs: Any) -> SimpleNamespace:
        result = super().parse(**kwargs)
        if kwargs["text_format"] is DraftSynthesis:
            data = result.output_parsed.model_dump()
            fact = next(
                item
                for item in json.loads(kwargs["input"])["numeric_catalog"]["facts"]
                if item["meaning"] == "offline_coop_player_ceiling"
                and item["subject_id"] == "subject-0"
            )
            data["findings"][0].update(
                section="core_experience_and_differentiation",
                text=word(
                    f"The source lists {fact['marker']}. "
                    "Current service availability and demand remain unverified."
                ),
                supports=(fact["evidence_id"],),
                subject_ids=(fact["subject_id"],),
                counterevidence=(),
            )
            return SimpleNamespace(output_parsed=DraftSynthesis.model_validate(data))
        return result


@pytest.mark.usefixtures("play_graph")
@pytest.mark.parametrize("source_state", ["available", "unavailable"])
@pytest.mark.parametrize("review_fault", [None, "review_reject"])
def test_play_analysis_review_save_reopen_with_local_exclusion(
    source_state: str, review_fault: str | None
) -> None:
    bundle, _, originals, upstream = language.graph(source_state)
    before = bundle.model_dump_json()
    calls_before = list(upstream.games)
    responses = PlayResponses(review_fault)
    result = generate_strategy(
        bundle,
        client=cast(OpenAIClient, SimpleNamespace(responses=responses)),
        model="synthetic-model",
        run_id=UUID(int=557),
        clock=lambda: bundle.scope.as_of,
        check=lambda: None,
        semantic=True,
    )
    assert len(responses.calls) == 2
    first, review = (json.loads(call["input"]) for call in responses.calls)
    assert first["play_coverage"] == review["play_coverage"]
    assert result.artifact.partial == (review_fault is not None)
    assert result.artifact.accepted
    if review_fault is None:
        assert any(
            "e-play-subject-0-" in json.dumps(item.model_dump(mode="json"))
            for item in result.artifact.accepted
        )
    assert parse_saved(result.model_dump_json().encode()) == result
    assert bundle.model_dump_json() == before
    assert upstream.games == calls_before and originals


@pytest.mark.usefixtures("play_graph")
@pytest.mark.parametrize("field", ["value", "meaning", "platform", "source_index"])
def test_readback_recomputes_player_value_role_platform_and_source_position(
    field: str,
) -> None:
    bundle, _, _, _ = language.graph()
    catalog = build_numeric_catalog(bundle, now=bundle.scope.as_of)
    assert catalog.version == "semantic-numeric-catalog-v4"
    index = next(
        i for i, row in enumerate(catalog.facts) if row.play_context is not None
    )
    fact = catalog.facts[index]
    data = fact.model_dump()
    if field == "value":
        data[field] = Decimal(3)
    elif field == "meaning":
        data[field] = "online_coop_player_ceiling"
    else:
        data["play_context"][field] = (
            {"id": 48, "name": "PS4"} if field == "platform" else 1
        )
    mutated = fact.model_validate(data)
    facts = list(catalog.facts)
    facts[index] = mutated
    replaced = catalog.model_validate({**catalog.model_dump(), "facts": tuple(facts)})
    with pytest.raises(ValueError, match="exact retained source"):
        validate_numeric_catalog(replaced, bundle, now=bundle.scope.as_of)
    validate_numeric_catalog(catalog, bundle, now=bundle.scope.as_of)


@pytest.mark.usefixtures("play_graph")
@pytest.mark.parametrize("scenario", ["missing", "malformed", "too-many"])
def test_play_absence_keeps_independent_evidence_and_version(scenario: str) -> None:
    bundle, _, _, _ = language.graph(scenario)
    catalog = build_numeric_catalog(bundle, now=bundle.scope.as_of)
    assert catalog.version == "semantic-numeric-catalog-v4"
    assert catalog.facts and bundle.base.evidence and bundle.histories
    assert not any(row.play_context is not None for row in catalog.facts)
    assert not any(row.evidence_id.startswith("e-play-") for row in bundle.evidence)
    statuses = cast(list[dict[str, Any]], bundle.model_input()["play_coverage"])
    assert all(row["state"] == "unavailable" for row in statuses)
    # Invalid legacy labeling must not acquire this projection.
    with pytest.raises(ValidationError):
        bundle.model_validate(
            {**bundle.model_dump(), "schema_version": "strategy_evidence_v6"}
        )
