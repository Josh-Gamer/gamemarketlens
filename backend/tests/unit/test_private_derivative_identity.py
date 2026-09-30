"""Exact derivative identities remain distinct throughout preparation and collection."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Literal

import pytest
from pydantic import ValidationError

from game_market_intel.api.bff_direct_research_http import _service_failure
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.identity.igdb import project_igdb_candidates
from game_market_intel.identity.models import IdentityCandidate, IgdbIdIdentityRequest
from game_market_intel.research_reports.joint_contract import (
    JointBinding,
    JointScope,
    JointStop,
    SourceUseVersion,
)
from game_market_intel.research_reports.joint_projection import project_joint_source
from game_market_intel.research_reports.trial_policy import (
    TrialSelection,
    TrialSelectionUnsupported,
    trial_scope,
)
from game_market_intel.sources.igdb_game_profile import project_igdb_game_profile
from game_market_intel.sources.joint_igdb_identity import JointIgdbIdentityAdapter

if TYPE_CHECKING:
    import test_research_trial_policy as fixtures
else:
    from tests.unit import test_research_trial_policy as fixtures


def identity(kind: str, **relations: Any) -> IdentityCandidate:
    return project_igdb_candidates(
        [
            {
                "id": 1950,
                "name": "Clockwork Orchard",
                "slug": "synthetic-quest",
                "game_type": {"type": kind},
                **relations,
            }
        ],
        IgdbIdIdentityRequest(mode="igdb_id", igdb_id=1950),
        evaluation_instant=fixtures.NOW.timestamp(),
    )[0]


def selected(candidate: IdentityCandidate, *, private: bool = True) -> JointScope:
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
    )


def permission() -> SourceUseVersion:
    return SourceUseVersion(
        stream="igdb",
        version="synthetic:use",
        storage=True,
        model_text=True,
        model_metrics=True,
        display=True,
        export=True,
        retention_until=None,
    )


@pytest.mark.parametrize(
    "kind,expected",
    [
        ("Remake", "remake"),
        ("Remaster", "remaster"),
        ("Port", "port"),
        ("Expanded Game", "expanded_game"),
        ("Standalone Expansion", "standalone_expansion"),
        ("DLC Addon", "dlc"),
        ("Expansion", "expansion"),
        ("Episode", "episode"),
    ],
)
@pytest.mark.parametrize("parent", [False, True])
def test_private_derivative_keeps_own_id_type_and_substantive_evidence(
    kind: str, expected: str, parent: bool
) -> None:
    relations = {"parent_game": {"id": 99, "name": "Original Game"}} if parent else {}
    scope = selected(identity(kind, **relations))
    assert scope.research_object.canonical_source_id == "1950"
    assert scope.bindings[0].game_type == expected
    assert [b.provider_id for b in scope.bindings] == ["1950"]
    assert JointScope.model_validate_json(scope.model_dump_json()) == scope
    profile = JointIgdbIdentityAdapter(scope, auxiliary_conflicts=True).project(
        [
            {
                "id": 1950,
                "name": "Clockwork Orchard",
                "url": "https://www.igdb.com/games/synthetic-quest",
                "game_type": {"type": kind},
                "summary": "A separately developed synthetic game with its own combat.",
                **relations,
            }
        ],
        1950,
        retrieved_at=fixtures.NOW,
    )
    result = project_joint_source(scope, "igdb", profile, permission(), synthetic=True)
    assert result.facts
    assert result.source.provider_source_id == "1950"
    assert result.igdb and result.igdb.game_type == kind
    assert all("Original Game" not in f.statement for f in result.facts)


@pytest.mark.parametrize("kind", ["Remake", "Remaster"])
def test_historical_trial_does_not_gain_derivative_admission(kind: str) -> None:
    with pytest.raises(TrialSelectionUnsupported) as error:
        selected(identity(kind), private=False)
    assert error.value.check == "game_type"


@pytest.mark.parametrize("kind", ["Bundle", "Pack", "Mod", "Update"])
def test_unsupported_scope_has_a_specific_refusal(kind: str) -> None:
    with pytest.raises(TrialSelectionUnsupported) as error:
        selected(identity(kind))
    assert error.value.check == "game_type"
    response = _service_failure(error.value)
    assert response.status_code == 409
    assert (
        json.loads(bytes(response.body))["errors"][0]["code"]
        == "selection_not_supported"
    )


@pytest.mark.parametrize("relation", ["version_parent", "version_title"])
def test_selected_edition_keeps_own_identity_and_edition_scope(relation: str) -> None:
    value: Any = (
        "Deluxe" if relation == "version_title" else {"id": 99, "name": "Other"}
    )
    scope = selected(identity("Main Game", **{relation: value}))
    assert scope.bindings[0].game_type == "version"
    assert scope.bindings[0].edition == "selected_edition"
    assert scope.research_object.canonical_source_id == "1950"
    profile = JointIgdbIdentityAdapter(scope, auxiliary_conflicts=True).project(
        [
            {
                "id": 1950,
                "name": "Clockwork Orchard",
                "url": "https://www.igdb.com/games/synthetic-quest",
                "game_type": {"type": "Main Game"},
                "summary": "Own edition content.",
                relation: value,
            }
        ],
        1950,
        retrieved_at=fixtures.NOW,
    )
    assert project_joint_source(
        scope, "igdb", profile, permission(), synthetic=True
    ).facts


@pytest.mark.parametrize("changed", ["id", "title", "type", "missing_type", "edition"])
def test_collection_refuses_changed_canonical_identity(changed: str) -> None:
    scope = selected(identity("Remake"))
    row: dict[str, Any] = {
        "id": 1950,
        "name": "Clockwork Orchard",
        "url": "https://www.igdb.com/games/synthetic-quest",
        "game_type": {"type": "Remake"},
        "summary": "Synthetic material.",
    }
    if changed == "id":
        row["id"] = 99
    elif changed == "title":
        row["name"] = "Original Game"
    elif changed == "type":
        row["game_type"] = {"type": "Main Game"}
    elif changed == "missing_type":
        del row["game_type"]
    else:
        row["version_parent"] = {"id": 99, "name": "Original Game"}
    profile = project_igdb_game_profile([row], row["id"], retrieved_at=fixtures.NOW)
    with pytest.raises(JointStop, match="identity_conflict"):
        project_joint_source(scope, "igdb", profile, permission(), synthetic=True)


def test_auxiliary_binding_cannot_claim_derivative_authority() -> None:
    with pytest.raises(ValidationError, match="canonical IGDB"):
        JointBinding(
            stream="steam_store",
            provider_id="123",
            method="official_cross_id",
            evidence_references=("synthetic:binding",),
            game_type="remake",
            platform="Windows",
            region="US",
        )


@pytest.mark.parametrize("check", ["game_type", "edition_context"])
def test_diagnostic_check_is_finite_and_http_conflict_is_not_service_outage(
    check: Literal["game_type", "edition_context"],
) -> None:
    receipts: list[str] = []
    observation = BffResearchObservation(receipts.append)
    observation.trial_preparation_stop("scope", "identity_conflict", check=check)
    assert json.loads(receipts[0])["check"] == check
    with pytest.raises(ValueError, match="Invalid trial preparation check"):
        observation.trial_preparation_stop(
            "scope", "identity_conflict", check="PRIVATE"
        )
    assert len(receipts) == 1 and "PRIVATE" not in receipts[0]
    response = _service_failure(JointStop("identity_conflict"))
    assert response.status_code == 409
    assert (
        json.loads(bytes(response.body))["errors"][0]["code"]
        == "source_identity_mismatch"
    )
