"""Bounded mixed C/play material; detached fixtures do not prove SQL custody."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_language import (
    CompetitionLanguageProfile,
)
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_numeric_sources import (
    build_numeric_catalog,
)
from game_market_intel.research_reports.strategy_versions import parse_saved
from game_market_intel.sources.igdb_language_profile import (
    LanguageProfileRequest,
    LanguageProfileUse,
)
from game_market_intel.sources.igdb_multiplayer_modes import project_igdb_multiplayer

if TYPE_CHECKING:
    from test_play_semantics import dense_payload
    from test_strategy_capacity_runtime import bounded, expanded_plan
    from test_strategy_commercial_bundle import CommercialResponses
    from test_strategy_material_headroom import combined_language_material
else:
    from tests.unit.test_play_semantics import dense_payload
    from tests.unit.test_strategy_capacity_runtime import bounded, expanded_plan
    from tests.unit.test_strategy_commercial_bundle import CommercialResponses
    from tests.unit.test_strategy_material_headroom import combined_language_material


@pytest.mark.parametrize("rows", [1, 64])
def test_mixed_play_language_news_commercial_request_and_saved_reopen(
    monkeypatch: pytest.MonkeyPatch, record_property: Any, rows: int
) -> None:
    prior = combined_language_material(
        monkeypatch, count=192, label="語" * 72, distinct=False
    )
    assert isinstance(prior.base, CompetitionBundle)
    before = prior.model_dump_json()
    catalog_before = build_numeric_catalog(
        prior, now=prior.scope.as_of
    ).model_dump_json()
    languages = []
    for compact in prior.base.language_profiles or ():
        request = LanguageProfileRequest(
            version="igdb-language-profile-request-v2", igdb_id=compact.request.igdb_id
        )
        supplied = dense_payload()["multiplayer_modes"][:rows]
        for row in supplied:
            row["game"] = request.igdb_id
        multiplayer = project_igdb_multiplayer(
            {"multiplayer_modes": supplied},
            request.igdb_id,
            compact.coverage.retrieved_at,
        )
        assert multiplayer.state == "available" and len(multiplayer.rows) == rows
        content = {
            "request_sha256": request.sha256,
            "identity_sha256": compact.identity_sha256,
            "coverage": compact.coverage.model_dump(mode="json"),
            "multiplayer": multiplayer.model_dump(mode="json"),
        }
        languages.append(
            CompetitionLanguageProfile(
                request=request,
                identity_sha256=compact.identity_sha256,
                coverage=compact.coverage,
                use=LanguageProfileUse(
                    request_sha256=request.sha256,
                    profile_use=compact.use.profile_use,
                ),
                content_sha256=fingerprint(content),
                multiplayer=multiplayer,
            )
        )
    base = CompetitionBundle.model_validate(
        {
            **prior.base.model_dump(),
            "schema_version": "strategy_evidence_v7",
            "language_profiles": tuple(languages),
        }
    )
    data = prior.model_dump()
    data["base"] = base.model_dump()
    data["commercial"]["phases"][1]["binding"]["preview"]["bundle_sha256"] = base.sha256
    bundle = NewsStrategyBundle.model_validate(data)
    catalog = build_numeric_catalog(bundle, now=bundle.scope.as_of)
    assert catalog.version == "semantic-numeric-catalog-v4"
    assert sum(row.play_context is not None for row in catalog.facts) == (
        len(languages) * rows * 4
    )
    assert any(row.meaning.startswith("estimated_") for row in catalog.facts)
    policy = expanded_plan()
    client, transport, ledger = bounded(policy)
    transport.fake = CommercialResponses()
    result = generate_strategy(
        bundle,
        client=client,
        model=policy.cost.model,
        run_id=UUID(int=558),
        clock=lambda: bundle.scope.as_of,
        check=lambda: None,
        semantic=True,
        plan=policy,
    )
    assert len(transport.requests) == 2
    assert ledger.states == {"extraction": "settled", "synthesis": "settled"}
    assert parse_saved(result.model_dump_json().encode()) == result
    assert all(request["truncation"] == "disabled" for request in transport.requests)
    assert prior.model_dump_json() == before
    assert (
        build_numeric_catalog(prior, now=prior.scope.as_of).model_dump_json()
        == catalog_before
    )
    record_property(
        "material_bytes",
        json.dumps(
            {
                "profiles": len(languages),
                "play_rows_per_profile": rows,
                "play_numeric_facts": len(languages) * rows * 4,
                "saved_result": len(result.model_dump_json().encode()),
                "model_input": [
                    len(request["input"].encode()) for request in transport.requests
                ],
                "complete_request": [
                    len(json.dumps(request, ensure_ascii=True).encode())
                    for request in transport.requests
                ],
                "token_usage": "synthetic_only_not_measured",
            },
            sort_keys=True,
        ),
    )
