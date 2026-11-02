"""Offline material headroom: real bounded projections, never provider calls."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import httpx
import pytest

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_language import (
    CompetitionLanguageProfile,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_semantic_artifact import semantic_input
from game_market_intel.research_reports.strategy_versions import parse_saved
from game_market_intel.sources.igdb_language_support import project_igdb_languages
from game_market_intel.sources.igdb_news_identity import (
    NewsIdentityContent,
    RetainedNewsIdentity,
)

if TYPE_CHECKING:
    from test_automatic_language_profile import language_custody
    from test_igdb_language_support import row
    from test_language_collection import LanguageUpstream, graph
    from test_strategy_commercial_bundle import CommercialResponses, commercial_bundle
    from test_strategy_semantic_generation import SemanticResponses, execute
else:
    from tests.unit.test_automatic_language_profile import language_custody
    from tests.unit.test_igdb_language_support import row
    from tests.unit.test_language_collection import LanguageUpstream, graph
    from tests.unit.test_strategy_commercial_bundle import (
        CommercialResponses,
        commercial_bundle,
    )
    from tests.unit.test_strategy_semantic_generation import SemanticResponses, execute


def combined_language_material(
    monkeypatch: pytest.MonkeyPatch,
    *,
    count: int,
    label: str,
    distinct: bool = False,
) -> NewsStrategyBundle:
    """Detached size fixture; not SQL custody, execution or collection proof."""
    prior = commercial_bundle(monkeypatch, competition=True)
    assert isinstance(prior.base, CompetitionBundle)
    identities = []
    languages = []
    for profile in prior.base.all_profiles:
        number = profile.content.profile.source_game_id
        content = NewsIdentityContent(
            profile_sha256=profile.content_sha256,
            igdb_id=number,
            field_state="not_returned",
            external_games=(),
        )
        identity = RetainedNewsIdentity(
            profile=profile,
            content=content,
            content_sha256=fingerprint(content.model_dump(mode="json")),
        )
        identities.append(identity)
        relations = []
        for index in range(count):
            relation = row(index)
            relation["game"] = number
            value = label + str(index) if distinct else label
            relation["language"].update(name=value, native_name=value)
            relations.append(relation)
        coverage = project_igdb_languages(
            {"language_supports": relations}, number, profile.content.retrieved_at
        )
        retained = language_custody(identity)
        compact = retained.model_dump()
        compact.update(
            coverage=coverage.model_dump(),
            content_sha256=fingerprint(
                {
                    "request_sha256": retained.request.sha256,
                    "identity_sha256": identity.sha256,
                    "coverage": coverage.model_dump(mode="json"),
                }
            ),
        )
        languages.append(CompetitionLanguageProfile.model_validate(compact))
    base = CompetitionBundle.model_validate(
        {
            **prior.base.model_dump(),
            "schema_version": "strategy_evidence_v6",
            "news_identities": tuple(identities),
            "language_profiles": tuple(languages),
        }
    )
    data = prior.model_dump()
    data["base"] = base.model_dump()
    # Bind the detached comparison fixture to these exact new B bytes. No saved
    # journal, original report, policy or collection receipt is edited.
    data["commercial"]["phases"][1]["binding"]["preview"]["bundle_sha256"] = base.sha256
    result = NewsStrategyBundle.model_validate(data)
    assert isinstance(result.base, CompetitionBundle)
    assert result.base.base == prior.base.base
    assert result.news == prior.news
    return result


@pytest.mark.parametrize("label", ["Language", "語" * 72], ids=["full", "multibyte"])
def test_combined_material_and_complete_metered_request(
    monkeypatch: pytest.MonkeyPatch, record_property: Any, label: str
) -> None:
    bundle = combined_language_material(monkeypatch, count=192, label=label)
    assert isinstance(bundle.base, CompetitionBundle)
    assert bundle.base.language_profiles is not None
    assert all(
        item.coverage.state == "available" for item in bundle.base.language_profiles
    )
    client, transport, ledger, policy = execute()
    transport.fake = CommercialResponses()
    result = generate_strategy(
        bundle,
        client=client,
        model=policy.cost.model,
        run_id=UUID(int=555),
        clock=lambda: bundle.scope.as_of,
        check=lambda: None,
        semantic=True,
    )
    assert len(transport.requests) == 2
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert parse_saved(result.model_dump_json().encode()) == result
    assert all(request["truncation"] == "disabled" for request in transport.requests)
    record_property(
        "material_bytes",
        json.dumps(
            {
                "language_profiles": len(bundle.base.language_profiles),
                "rows_per_profile": 192,
                "bundle": len(bundle.model_dump_json().encode()),
                "saved_result": len(result.model_dump_json().encode()),
                "model_input": [
                    len(request["input"].encode()) for request in transport.requests
                ],
                "complete_request": [
                    len(
                        json.dumps(request, ensure_ascii=True, allow_nan=False).encode()
                    )
                    for request in transport.requests
                ],
                "token_usage": "synthetic_only_not_measured",
            },
            sort_keys=True,
        ),
    )


@pytest.mark.parametrize(
    ("count", "label"),
    [(1, "English"), (192, "Language"), (192, "語" * 48), (192, "語" * 96)],
    ids=["small", "full-list", "large-multibyte", "field-overflow"],
)
def test_language_projection_preserves_report_and_measures_headroom(
    monkeypatch: pytest.MonkeyPatch,
    record_property: Any,
    count: int,
    label: str,
) -> None:
    class LargeLanguages(LanguageUpstream):
        def handle(self, request: httpx.Request) -> httpx.Response:
            response = super().handle(request)
            if not request.url.path.endswith("/games"):
                return response
            payload = response.json()[0]
            relations = []
            for index in range(count):
                relation = row(index)
                relation["game"] = payload["id"]
                relation["language"].update(name=label, native_name=label)
                relations.append(relation)
            payload["language_supports"] = relations
            return httpx.Response(200, json=[payload])

    monkeypatch.setattr(
        "tests.unit.test_language_collection.LanguageUpstream", LargeLanguages
    )
    bundle, _, _, upstream = graph()
    before = bundle.model_dump_json()
    assert bundle.language_profiles is not None
    state = "unavailable" if len(label) == 96 else "available"
    assert all(item.coverage.state == state for item in bundle.language_profiles)
    assert all(
        item.coverage.reason
        == ("projection_too_large" if state == "unavailable" else None)
        and item.coverage.returned_count == count
        and len(item.coverage.rows) == (0 if state == "unavailable" else count)
        for item in bundle.language_profiles
    )
    assert len(bundle.all_profiles) == len(upstream.games) == 3
    visible = semantic_input(bundle, now=bundle.scope.as_of)
    responses = SemanticResponses()
    result = generate_strategy(
        bundle,
        client=cast(OpenAIClient, SimpleNamespace(responses=responses)),
        model="synthetic-model",
        run_id=UUID(int=553),
        clock=lambda: bundle.scope.as_of,
        check=lambda: None,
        semantic=True,
    )
    assert len(responses.calls) == 2
    assert not result.artifact.partial and len(result.artifact.accepted) == 2
    assert parse_saved(result.model_dump_json().encode()) == result
    assert bundle.model_dump_json() == before
    record_property(
        "material_bytes",
        json.dumps(
            {
                "rows_per_profile": count,
                "language_state": state,
                "language_profiles": len(bundle.language_profiles),
                "bundle": len(before.encode()),
                "languages": sum(
                    len(item.model_dump_json().encode())
                    for item in bundle.language_profiles
                ),
                "semantic_input": len(
                    json.dumps(
                        visible, ensure_ascii=False, separators=(",", ":")
                    ).encode()
                ),
                "saved_result": len(result.model_dump_json().encode()),
            },
            sort_keys=True,
        ),
    )


def test_commercial_news_baseline_material_headroom(
    monkeypatch: pytest.MonkeyPatch, record_property: Any
) -> None:
    bundle = commercial_bundle(monkeypatch, competition=True)
    responses = CommercialResponses()
    result = generate_strategy(
        bundle,
        client=cast(OpenAIClient, SimpleNamespace(responses=responses)),
        model="synthetic-model",
        run_id=UUID(int=554),
        clock=lambda: bundle.scope.as_of,
        check=lambda: None,
        semantic=True,
    )
    assert len(responses.calls) == 2
    assert parse_saved(result.model_dump_json().encode()) == result
    record_property(
        "material_bytes",
        json.dumps(
            {
                "bundle": len(bundle.model_dump_json().encode()),
                "base": len(bundle.base.model_dump_json().encode()),
                "news": len(bundle.news.model_dump_json().encode()),
                "commercial": len(bundle.commercial.model_dump_json().encode())
                if bundle.commercial is not None
                else 0,
                "synthesis_input": len(responses.calls[0]["input"].encode()),
                "review_input": len(responses.calls[1]["input"].encode()),
                "saved_result": len(result.model_dump_json().encode()),
            },
            sort_keys=True,
        ),
    )
