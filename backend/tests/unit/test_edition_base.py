"""Edition identity is not replaced, and parent evidence needs an exact relation."""

from __future__ import annotations

import copy
from datetime import UTC, datetime
from typing import Any

import pytest

from game_market_intel.api.bff_selected_product_identity import (
    SelectedProductIdentityAdapter,
)
from game_market_intel.identity.models import IgdbIdIdentityRequest
from game_market_intel.research_reports.edition_base import EditionBase
from game_market_intel.sources.igdb_edition_profile import split_edition_profile
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileProjectionError,
    project_igdb_game_profile,
)

NOW = datetime(2026, 10, 1, tzinfo=UTC)


def identity_row() -> dict[str, Any]:
    return {
        "id": 200,
        "name": "Clockwork Orchard: Deluxe Edition",
        "slug": "clockwork-orchard-deluxe-edition",
        "game_type": {"type": "Version"},
        "version_title": "Deluxe Edition",
        "version_parent": {
            "id": 100,
            "name": "Clockwork Orchard",
            "slug": "clockwork-orchard",
            "game_type": {"type": "Main Game"},
            "external_games": [
                {"uid": "123456", "external_game_source": {"name": "Steam"}}
            ],
        },
    }


def proof() -> EditionBase:
    adapter = SelectedProductIdentityAdapter()
    adapter.project_candidates(
        [identity_row()],
        IgdbIdIdentityRequest(mode="igdb_id", igdb_id=200),
        evaluation_instant=NOW.timestamp(),
    )
    assert adapter.version_base is not None
    assert adapter.edition_base is not None
    return adapter.edition_base


def profile_row() -> dict[str, Any]:
    value = identity_row()
    value["url"] = "https://www.igdb.com/games/clockwork-orchard-deluxe-edition"
    value.pop("slug")
    parent = value["version_parent"]
    parent["url"] = "https://www.igdb.com/games/clockwork-orchard"
    parent.pop("slug")
    parent["summary"] = "Explore a clockwork orchard and restore its machines."
    parent["platforms"] = [{"name": "PC (Microsoft Windows)"}]
    value["summary"] = "The Deluxe Edition includes a cosmetic pack."
    return value


def test_exact_parent_discovery_keeps_both_identities_without_mutating_input() -> None:
    row = identity_row()
    original = copy.deepcopy(row)
    adapter = SelectedProductIdentityAdapter()
    request = IgdbIdIdentityRequest(mode="igdb_id", igdb_id=200)
    query = adapter.build_query(request)
    assert "version_parent.game_type.type" in query
    assert query.count("where id = 200") == 1
    selected = adapter.project_candidates(
        [row], request, evaluation_instant=NOW.timestamp()
    )[0]
    assert row == original
    assert selected.source_game_id == 200
    assert selected.canonical_title == original["name"]
    assert selected.external_ids == ()
    assert adapter.version_base is not None
    assert adapter.version_base.source_game_id == 100
    assert adapter.version_base.external_ids[0].uid == "123456"
    assert proof().evidence_references == (
        "igdb:200/version_parent:100",
        "igdb:100",
    )
    assert proof().inherited_streams == ()


@pytest.mark.parametrize(
    "case", ["missing_type", "bundle", "nested", "self", "bad_url"]
)
def test_unverified_parent_does_not_replace_or_remove_selected_edition(
    case: str,
) -> None:
    row = identity_row()
    parent = row["version_parent"]
    if case == "missing_type":
        parent.pop("game_type")
    elif case == "bundle":
        parent["game_type"] = {"type": "Bundle"}
    elif case == "nested":
        parent["version_parent"] = {"id": 50, "name": "Earlier game"}
    elif case == "self":
        parent["id"] = 200
    else:
        parent["slug"] = "invalid/slug"
    adapter = SelectedProductIdentityAdapter()
    selected = adapter.project_candidates(
        [row],
        IgdbIdIdentityRequest(mode="igdb_id", igdb_id=200),
        evaluation_instant=NOW.timestamp(),
    )
    assert len(selected) == 1
    assert selected[0].source_game_id == 200
    assert adapter.version_base is None


def test_adapter_clears_parent_between_exact_resolutions() -> None:
    adapter = SelectedProductIdentityAdapter()
    request = IgdbIdIdentityRequest(mode="igdb_id", igdb_id=200)
    adapter.project_candidates(
        [identity_row()], request, evaluation_instant=NOW.timestamp()
    )
    assert adapter.version_base is not None
    row = identity_row()
    row.pop("version_parent")
    adapter.project_candidates([row], request, evaluation_instant=NOW.timestamp())
    assert adapter.version_base is None


def test_nested_profile_keeps_both_typed_originals_and_exact_steam_id() -> None:
    row = profile_row()
    original = copy.deepcopy(row)
    selected_payload, parent = split_edition_profile(
        [row], 200, proof(), retrieved_at=NOW
    )
    selected = project_igdb_game_profile(selected_payload, 200, retrieved_at=NOW)
    assert row == original
    assert selected.source_game_id == 200
    assert selected.structured_projection.summary == original["summary"]
    assert selected.structured_projection.version_parent == (100, "Clockwork Orchard")
    assert parent.source_game_id == 100
    assert parent.steam_app_id == 123456
    assert parent.structured_projection.summary == original["version_parent"]["summary"]
    assert parent.canonical_url == proof().canonical_url


@pytest.mark.parametrize(
    "field,value",
    [
        ("id", 101),
        ("id", True),
        ("name", "Different Game"),
        ("url", "https://www.igdb.com/games/different-game"),
        ("game_type", {"type": "Bundle"}),
        ("version_parent", {"id": 50, "name": "Different Base"}),
        ("parent_game", {"id": 50, "name": "Different Base"}),
        ("version_title", "Earlier Edition"),
        ("summary", "x" * 6_001),
        (
            "external_games",
            [{"uid": "1", "external_game_source": {"name": "Steam"}}] * 65,
        ),
    ],
)
def test_parent_profile_conflicts_and_bounds_are_rejected(
    field: str, value: Any
) -> None:
    row = profile_row()
    row["version_parent"][field] = value
    with pytest.raises(IgdbGameProfileProjectionError):
        split_edition_profile([row], 200, proof(), retrieved_at=NOW)


def test_schema_cannot_claim_self_parent_or_duplicate_inherited_streams() -> None:
    value = proof().model_dump()
    for changes in (
        {"igdb_id": 200},
        {"inherited_streams": ["steam_store", "steam_store"]},
        {"inherited_streams": ["itad", "wikidata"]},
        {"canonical_url": "https://www.igdb.com/games/base?secret=1"},
        {"title": "\nUntrusted"},
    ):
        with pytest.raises(ValueError):
            EditionBase.model_validate(value | changes)
