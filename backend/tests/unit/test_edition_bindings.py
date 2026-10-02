"""Shared base identities must not relabel a distinct edition's store product."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from game_market_intel.api.bff_selected_product_identity import (
    SelectedProductIdentityAdapter,
)
from game_market_intel.identity.models import IgdbIdIdentityRequest
from game_market_intel.research_reports.edition_bindings import (
    inherit_subject,
    source_ids,
)
from game_market_intel.research_reports.joint_contract import (
    JointBinding,
    JointScope,
    JointStop,
)
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialWindow,
    TrialSelection,
    trial_scope,
)

if TYPE_CHECKING:
    import test_edition_base as fixtures
else:
    from tests.unit import test_edition_base as fixtures


def scoped(row: dict[str, Any]) -> JointScope:
    adapter = SelectedProductIdentityAdapter()
    selected = adapter.project_candidates(
        [row],
        IgdbIdIdentityRequest(mode="igdb_id", igdb_id=200),
        evaluation_instant=fixtures.NOW.timestamp(),
    )[0]
    return trial_scope(
        TrialSelection(
            igdb_id=200, selected_title=selected.canonical_title, language="en"
        ),
        selected,
        revision=1,
        window=ResearchTrialWindow(
            version="private-research-v2",
            trial_id=UUID("20000000-0000-4000-8000-000000000002"),
            owner_user_id=UUID("10000000-0000-4000-8000-000000000001"),
            starts_at=fixtures.NOW,
            ends_at=fixtures.NOW + timedelta(days=1),
            retention_until=None,
        ),
        now=fixtures.NOW,
        use_versions=(),
        edition_base=adapter.edition_base,
        base_candidate=adapter.version_base,
    )


def test_parent_steam_id_keeps_base_title_and_explicit_edge() -> None:
    scope = scoped(fixtures.identity_row())
    assert scope.research_object.canonical_source_id == "200"
    assert scope.research_object.title.endswith("Deluxe Edition")
    assert scope.edition_base
    assert scope.edition_base.inherited_streams == ("steam_store", "steam_reviews")
    assert scope.subject_igdb_id("steam_store") == "100"
    assert scope.subject_igdb_id("igdb") == "200"
    for binding in scope.bindings[1:]:
        assert binding.provider_id == "123456"
        assert binding.selected_title == "Clockwork Orchard"
        assert binding.evidence_references == (
            "igdb:200/version_parent:100",
            "igdb:100",
            "igdb:100/steam:123456",
        )


@pytest.mark.parametrize("identity,shared", [("123456", True), ("654321", False)])
def test_repeated_base_app_id_and_distinct_edition_app_id(
    identity: str, shared: bool
) -> None:
    row = fixtures.identity_row()
    row["external_games"] = [
        {"uid": identity, "external_game_source": {"name": "Steam"}}
    ]
    scope = scoped(row)
    steam = next(b for b in scope.bindings if b.stream == "steam_store")
    assert steam.provider_id == identity
    assert (scope.base_for("steam_store") is not None) is shared
    assert steam.selected_title == ("Clockwork Orchard" if shared else None)


@pytest.mark.parametrize("where", ["edition", "parent"])
def test_ambiguous_ids_stay_excluded_without_parent_fallback(where: str) -> None:
    row = fixtures.identity_row()
    owner = row if where == "edition" else row["version_parent"]
    owner["external_games"] = [
        {"uid": uid, "external_game_source": {"name": "Steam"}}
        for uid in ("123456", "654321")
    ]
    scope = scoped(row)
    assert {b.stream for b in scope.bindings} == {"igdb"}
    assert {e.stream for e in scope.binding_exclusions} == {
        "steam_store",
        "steam_reviews",
    }
    assert all(e.reason == "identity_conflict" for e in scope.binding_exclusions)


def test_derived_price_binding_names_base_not_deluxe() -> None:
    scope = scoped(fixtures.identity_row())
    price = JointBinding(
        stream="itad",
        provider_id="00000000-0000-4000-8000-000000000001",
        method="official_cross_id",
        evidence_references=("steam:123456/itad:00000000-0000-4000-8000-000000000001",),
        game_type="base_game",
        platform="provider_native",
        region="US",
    )
    inherited = inherit_subject(scope, price, "steam_store")
    assert inherited.selected_title == "Clockwork Orchard"
    assert scope.edition_base
    assert set(scope.edition_base.evidence_references).issubset(
        inherited.evidence_references
    )
    assert inherit_subject(scope, price, "wikidata") == price


def test_undeclared_inherited_subject_is_rejected() -> None:
    value = scoped(fixtures.identity_row()).model_dump()
    value["edition_base"]["inherited_streams"] = ()
    with pytest.raises(ValueError, match="subjects"):
        JointScope.model_validate(value)


def test_parent_candidate_requires_the_selected_proof() -> None:
    row = fixtures.identity_row()
    adapter = SelectedProductIdentityAdapter()
    selected = adapter.project_candidates(
        [row],
        IgdbIdIdentityRequest(mode="igdb_id", igdb_id=200),
        evaluation_instant=fixtures.NOW.timestamp(),
    )[0]
    assert adapter.version_base
    with pytest.raises(JointStop, match="identity_conflict"):
        source_ids(selected, adapter.version_base, None, "steam")
