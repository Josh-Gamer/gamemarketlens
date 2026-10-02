"""Repeated provider slug separators preserve exact identity, never foreign URLs."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.api.bff_selected_product_identity import (
    SelectedProductIdentityAdapter,
)
from game_market_intel.identity.game_match_models import IgdbRecordProvenance
from game_market_intel.identity.models import (
    IdentityProvenance,
    IgdbIdIdentityRequest,
    NameIdentityRequest,
)
from game_market_intel.research_reports.edition_base import EditionBase
from game_market_intel.research_reports.trial_policy import (
    ResearchTrialWindow,
    TrialSelection,
    trial_scope,
)

NOW = datetime(2026, 10, 2, tzinfo=UTC)


@pytest.mark.parametrize(
    "slug", ["synthetic-quest--1", "synthetic---quest", "a", "a" * 200]
)
def test_slug_survives_search_selection_and_scope(slug: str) -> None:
    row: dict[str, object] = {"id": 1950, "name": "Synthetic Quest", "slug": slug}
    row["game_type"] = {"type": "Main Game"}
    adapter = SelectedProductIdentityAdapter()
    exact = IgdbIdIdentityRequest(mode="igdb_id", igdb_id=1950)
    for request in (
        NameIdentityRequest(mode="name", game_name="Synthetic Quest"),
        exact,
    ):
        selected = adapter.project_candidates(
            [row], request, evaluation_instant=NOW.timestamp()
        )[0]
        url = f"https://www.igdb.com/games/{slug}"
        assert selected.identity_provenance.entity_url == url
        assert selected.entity_class == "unknown"
        assert IgdbRecordProvenance(entity_url=url).entity_url == url
        scope = trial_scope(
            TrialSelection(
                igdb_id=1950, selected_title="Synthetic Quest", language="en"
            ),
            selected,
            revision=1,
            window=ResearchTrialWindow(
                version="private-research-v2",
                trial_id=UUID(int=1),
                owner_user_id=UUID(int=2),
                starts_at=NOW,
                ends_at=NOW + timedelta(days=1),
                retention_until=None,
            ),
            now=NOW,
            use_versions=(),
        )
        assert str(scope.research_object.canonical_url) == url
        assert scope.research_object.canonical_source_id == "1950"
        assert scope.research_object.title == "Synthetic Quest"


@pytest.mark.parametrize(
    "suffix",
    [
        "-quest",
        "quest-",
        "quest/other",
        "quest?x=1",
        "quest#x",
        "quest%2fother",
        "../quest",
        "quest@evil.example",
        "Quest",
        "a" * 201,
    ],
)
def test_candidate_models_keep_strict_host_path_and_slug_bounds(suffix: str) -> None:
    url = f"https://www.igdb.com/games/{suffix}"
    with pytest.raises(ValidationError):
        IdentityProvenance(source_game_id=1950, entity_url=url)
    with pytest.raises(ValidationError):
        IgdbRecordProvenance(entity_url=url)


def test_version_parent_preserves_provider_suffix() -> None:
    adapter = SelectedProductIdentityAdapter()
    adapter.project_candidates(
        [
            {
                "id": 2000,
                "name": "Synthetic Quest Deluxe",
                "slug": "synthetic-deluxe--1",
                "game_type": {"type": "Version"},
                "version_title": "Deluxe",
                "version_parent": {
                    "id": 1950,
                    "name": "Synthetic Quest",
                    "slug": "synthetic-quest--1",
                    "game_type": {"type": "Main Game"},
                },
            }
        ],
        IgdbIdIdentityRequest(mode="igdb_id", igdb_id=2000),
        evaluation_instant=NOW.timestamp(),
    )
    assert adapter.edition_base is not None
    proof = EditionBase.model_validate_json(adapter.edition_base.model_dump_json())
    assert proof.igdb_id == 1950
    assert proof.canonical_url == "https://www.igdb.com/games/synthetic-quest--1"
