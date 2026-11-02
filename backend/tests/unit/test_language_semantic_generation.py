"""Synthetic role/reopen proof for new language facts; no live calls or writes."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_language import (
    CompetitionLanguageProfile,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.strategy_semantic_units import DraftSynthesis
from game_market_intel.research_reports.strategy_versions import parse_saved
from game_market_intel.sources.igdb_language_profile import (
    LanguageProfileUse,
    RetainedLanguageProfile,
)

if TYPE_CHECKING:
    from test_language_collection import graph
    from test_strategy_semantic_generation import SemanticResponses
    from test_strategy_semantic_units import word
else:
    from tests.unit.test_language_collection import graph
    from tests.unit.test_strategy_semantic_generation import SemanticResponses
    from tests.unit.test_strategy_semantic_units import word


class LanguageResponses(SemanticResponses):
    def parse(self, **kwargs: Any) -> SimpleNamespace:
        result = super().parse(**kwargs)
        if kwargs["text_format"] is DraftSynthesis:
            data = result.output_parsed.model_dump()
            evidence = next(
                item
                for item in json.loads(kwargs["input"])["evidence"]
                if item["evidence_id"].startswith("e-language-subject-0-")
            )
            finding = data["findings"][0]
            finding.update(
                section="game_profile",
                text=word(
                    "The saved game record lists interface language support. "
                    "Platform availability and localization demand remain unknown."
                ),
                supports=(evidence["evidence_id"],),
                subject_ids=(evidence["subject_id"],),
                counterevidence=(),
            )
            return SimpleNamespace(output_parsed=DraftSynthesis.model_validate(data))
        return result


def test_language_fact_is_reviewed_saved_and_reopened_without_recollection() -> None:
    bundle, _, originals, upstream = graph()
    before = bundle.model_dump_json()
    calls_before = list(upstream.games)
    responses = LanguageResponses()
    result = generate_strategy(
        bundle,
        client=cast(OpenAIClient, SimpleNamespace(responses=responses)),
        model="synthetic-model",
        run_id=UUID(int=556),
        clock=lambda: bundle.scope.as_of,
        check=lambda: None,
        semantic=True,
    )
    assert len(responses.calls) == 2 and not result.artifact.partial
    first, review = (json.loads(call["input"]) for call in responses.calls)
    assert first["language_coverage"] == review["language_coverage"]
    assert any(
        "e-language-subject-0-" in json.dumps(item.model_dump(mode="json"))
        for item in result.artifact.accepted
    )
    assert parse_saved(result.model_dump_json().encode()) == result
    assert bundle.model_dump_json() == before
    assert upstream.games == calls_before and originals


def test_model_denial_removes_language_values_and_private_gap_details() -> None:
    bundle, _, _, _ = graph()
    # Rebuild an exact, permitted synthetic source with model use denied. This
    # changes fixture custody and binds its new hash, never a stored report.
    identities = []
    languages = []
    originals = {item.sha256: item for item in bundle.news_identities or ()}
    for compact in bundle.language_profiles or ():
        original = originals[compact.identity_sha256]
        use = original.profile.use.model_copy(update={"model_text": False})
        identity = original.model_validate(
            {
                **original.model_dump(),
                "profile": {**original.profile.model_dump(), "use": use},
            }
        )
        source = RetainedLanguageProfile(
            request=compact.request,
            identity=identity,
            coverage=compact.coverage,
            use=LanguageProfileUse(
                request_sha256=compact.request.sha256,
                profile_use=use,
            ),
            content_sha256=fingerprint(
                {
                    "request_sha256": compact.request.sha256,
                    "identity_sha256": identity.sha256,
                    "coverage": compact.coverage.model_dump(mode="json"),
                }
            ),
        )
        identities.append(source.identity)
        languages.append(CompetitionLanguageProfile.from_retained(source))
    data = bundle.model_dump()
    data["news_identities"] = tuple(identities)
    data["language_profiles"] = tuple(languages)
    data["discovery"] = identities[0].profile
    data["profiles"] = tuple(item.profile for item in identities[1:])
    denied = CompetitionBundle.model_validate(data)
    visible = denied.model_input()
    assert all(
        item == {"subject_id": material.subject_id, "state": "purpose_not_permitted"}
        for item, material in zip(
            cast(list[dict[str, Any]], visible["language_coverage"]),
            denied.language_materials(),
            strict=True,
        )
    )
    assert not any(
        item["evidence_id"].startswith("e-language-")
        for item in cast(list[dict[str, Any]], visible["evidence"])
    )
