"""Known C aggregate-input gap; guarded rejection is not full C acceptance."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_semantic_artifact import semantic_input

if TYPE_CHECKING:
    from test_strategy_material_headroom import combined_language_material
    from test_strategy_semantic_generation import execute
else:
    from tests.unit.test_strategy_material_headroom import combined_language_material
    from tests.unit.test_strategy_semantic_generation import execute


def test_distinct_full_inventory_retains_facts_and_refuses_before_dispatch(
    monkeypatch: pytest.MonkeyPatch, record_property: Any
) -> None:
    bundle = combined_language_material(
        monkeypatch, count=192, label="語" * 70, distinct=True
    )
    assert isinstance(bundle.base, CompetitionBundle)
    materials = bundle.base.language_materials()
    assert len(materials) == 4
    assert all(len(item.source.coverage.rows) == 192 for item in materials)
    assert all(
        sum(
            len(entry[0])
            for evidence in item.evidence
            for entry in json.loads(evidence.statement)["listed_relations"]
        )
        == 192
        for item in materials
    )
    visible = semantic_input(bundle, now=bundle.scope.as_of)
    payload = json.dumps(visible, ensure_ascii=False, separators=(",", ":"))
    record_property(
        "remaining_boundary",
        json.dumps(
            {
                "profiles": len(materials),
                "relations_per_profile": 192,
                "bundle_bytes": len(bundle.model_dump_json().encode()),
                "input_utf8_bytes": len(payload.encode()),
                "evidence_count": len(bundle.evidence),
                "existing_synthesis_input_limit": 262144,
                "outcome": "known_plan_gap_not_full_material_acceptance",
            },
            sort_keys=True,
        ),
    )
    assert len(payload.encode()) > 262144
    client, transport, ledger, policy = execute()
    reserved_before = dict(ledger.states)
    with pytest.raises(ValueError, match="input exceeds the bounded plan"):
        generate_strategy(
            bundle,
            client=client,
            model=policy.cost.model,
            run_id=UUID(int=557),
            clock=lambda: bundle.scope.as_of,
            check=lambda: None,
            semantic=True,
        )
    assert not transport.requests and not ledger.events and ledger.spent == 0
    assert ledger.states == reserved_before
    assert set(ledger.states.values()) == {"reserved"}
