"""Single Steam products need a complete one-base-plus-own-DLC membership proof."""

from __future__ import annotations

from copy import deepcopy
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.api.bff_bundle_identity import SingleGameBundleAdapter
from game_market_intel.identity.models import IgdbIdIdentityRequest
from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.research_reports.product_bundle import SingleGameBundleProof
from game_market_intel.research_reports.trial_policy import (
    TrialSelection,
    TrialSelectionUnsupported,
    trial_scope,
)

if TYPE_CHECKING:
    import test_research_trial_policy as fixtures
else:
    from tests.unit import test_research_trial_policy as fixtures


def members() -> list[dict[str, Any]]:
    return [
        {
            "id": 99,
            "name": "One base game",
            "game_type": {"type": "Remake"},
            "bundles": [1950],
        },
        {
            "id": 100,
            "name": "Its episode",
            "game_type": {"type": "DLC Addon"},
            "parent_game": {"id": 99, "name": "One base game"},
            "bundles": [1950],
        },
    ]


def project(rows: Any) -> SingleGameBundleProof:
    adapter = SingleGameBundleAdapter(1950, 123)
    request = IgdbIdIdentityRequest(mode="igdb_id", igdb_id=1950)
    query = adapter.build_query(request)
    assert "where bundles = (1950); limit 6;" in query
    found = adapter.project_candidates(
        rows, request, evaluation_instant=fixtures.NOW.timestamp()
    )
    assert len(found) == 2 and adapter.proof is not None
    return adapter.proof


def scope(
    proof: SingleGameBundleProof, *, private: bool = True, steam: str = "123"
) -> JointScope:
    candidate = fixtures.candidate(external=(("Steam", steam),)).model_copy(
        update={"entity_class": "bundle"}
    )
    window = fixtures.window()
    if private:
        window = window.model_copy(
            update={"version": "private-research-v2", "retention_until": None}
        )
    return trial_scope(
        TrialSelection(igdb_id=1950, selected_title="Clockwork Orchard", language="en"),
        candidate,
        revision=1,
        window=window,
        now=fixtures.NOW,
        use_versions=(),
        bundle_proof=proof,
    )


def test_verified_package_keeps_own_identity_and_immutable_membership() -> None:
    proof = project(members())
    assert proof == SingleGameBundleProof(1950, 123, 99, (100,))
    value = scope(proof)
    assert value.research_object.canonical_source_id == "1950"
    assert value.bindings[0].game_type == "single_game_bundle"
    assert value.bindings[0].edition == "selected_edition"
    assert value.bindings[0].evidence_references == proof.references
    assert JointScope.model_validate_json(value.model_dump_json()) == value
    raw = value.model_dump()
    raw["bindings"][0]["evidence_references"] = ("igdb:1950",)
    with pytest.raises(ValidationError):
        JointScope.model_validate(raw)


@pytest.mark.parametrize(
    "case",
    [
        "two_games",
        "wrong_parent",
        "missing_parent",
        "no_membership",
        "overflow",
        "duplicate",
        "nested",
        "only_base",
        "unknown",
    ],
)
def test_ambiguous_or_multi_game_package_is_not_admitted(case: str) -> None:
    rows = deepcopy(members())
    if case == "two_games":
        rows[1]["game_type"] = {"type": "Main Game"}
    elif case == "wrong_parent":
        rows[1]["parent_game"]["id"] = 88
    elif case == "missing_parent":
        del rows[1]["parent_game"]
    elif case == "no_membership":
        rows[0]["bundles"] = [999]
    elif case == "overflow":
        rows *= 3
    elif case == "duplicate":
        rows.append(deepcopy(rows[1]))
    elif case == "nested":
        rows[1]["game_type"] = {"type": "Bundle"}
    elif case == "only_base":
        rows = rows[:1]
    else:
        rows[0]["game_type"] = {"type": "Mystery"}
    with pytest.raises(TrialSelectionUnsupported):
        project(rows)


def test_proof_cannot_change_game_steam_or_old_trial_boundary() -> None:
    proof = project(members())
    with pytest.raises(TrialSelectionUnsupported):
        scope(proof, private=False)
    with pytest.raises(TrialSelectionUnsupported):
        scope(proof, steam="124")
    with pytest.raises(TrialSelectionUnsupported):
        scope(SingleGameBundleProof(1951, 123, 99, (100,)))
