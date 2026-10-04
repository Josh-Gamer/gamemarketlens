"""Chinese-only preparation retains Steam titles without merging IGDB conflicts."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest

from game_market_intel.api.bff_neutral_identity import prepare_neutral
from game_market_intel.identity.models import (
    IdentityCandidate,
    IdentityExternalId,
    IdentityNamedReference,
)
from game_market_intel.research_reports.joint_contract import JointScope
from game_market_intel.sources.steam_store_html import (
    SteamStoreHtmlProjectionError,
    project_steam_store_html,
)

if TYPE_CHECKING:
    import test_joint_steam_supplement as supplement
    import test_neutral_trial_entry as entry
    import test_research_trial_policy as fixtures
else:
    from tests.unit import test_joint_steam_supplement as supplement
    from tests.unit import test_neutral_trial_entry as entry
    from tests.unit import test_research_trial_policy as fixtures


@pytest.mark.parametrize(
    "mutation",
    ["none", "wrong_id", "wrong_app", "wrong_title", "edition", "parent", "multi_app"],
)
def test_shared_app_title_is_independent_of_excluded_igdb_metadata(
    monkeypatch: pytest.MonkeyPatch, mutation: str
) -> None:
    chosen = fixtures.candidate(
        external=(("Steam", "124"), ("Wikidata", "Q99"))
    ).model_copy(
        update={
            "entity_class": "remake",
            "alternative_titles": ("CLOCKWORK ORCHARD Δ",),
        }
    )
    if mutation == "wrong_id":
        chosen = chosen.model_copy(update={"source_game_id": 1951})
    elif mutation == "wrong_app":
        chosen = chosen.model_copy(
            update={"external_ids": (IdentityExternalId(source="Steam", uid="999"),)}
        )
    elif mutation == "wrong_title":
        chosen = chosen.model_copy(update={"canonical_title": "Other Game"})
    elif mutation == "edition":
        chosen = chosen.model_copy(update={"entity_class": "version/edition"})
    elif mutation == "parent":
        context = chosen.version_or_parent_context.model_copy(
            update={
                "parent_game": IdentityNamedReference(
                    source_game_id=7, name="Other parent"
                )
            }
        )
        chosen = chosen.model_copy(update={"version_or_parent_context": context})
    elif mutation == "multi_app":
        chosen = chosen.model_copy(
            update={
                "external_ids": (
                    *chosen.external_ids,
                    IdentityExternalId(source="Steam", uid="999"),
                )
            }
        )

    def candidate(*, external: tuple[tuple[str, str], ...] = ()) -> IdentityCandidate:
        return chosen

    monkeypatch.setattr(fixtures, "candidate", candidate)
    admission = entry.PreparedAdmission()
    result = asyncio.run(
        prepare_neutral(
            entry.runtime(admission, "both_conflict"),
            fixtures.OWNER,
            entry.selection(),
        )
    )
    assert result.bound_streams is not None
    assert all(stream != "igdb" for stream in result.bound_streams)
    assert ("igdb", "identity_conflict") in {
        (item.stream, item.reason) for item in result.binding_exclusions
    }
    steam = result.steam_candidate
    assert steam is not None and steam.binding.provider_id == "124"
    assert all(
        not item.verified_title_aliases
        for item in admission.scopes[-1].bindings
        if item.stream != "steam_store"
    )
    saved = admission.scopes[-1]
    assert (
        JointScope.model_validate_json(saved.model_dump_json()).sha256 == saved.sha256
    )
    page = supplement.PAGE.replace("123456", "124").replace(
        "Clockwork Orchard", "CLOCKWORK ORCHARD Δ"
    )
    if mutation == "none":
        assert "CLOCKWORK ORCHARD Δ" in steam.binding.verified_title_aliases
        assert steam.binding.evidence_references == (
            "wikidata:Q42/steam:124",
            "igdb:1950/steam:124",
        )
        value = project_steam_store_html(
            page,
            steam_app_id=124,
            expected_title=steam.title,
            retrieved_at=fixtures.NOW,
            allow_title_case_variants=True,
            verified_title_aliases=steam.binding.verified_title_aliases,
        )
        assert value.validated_title == "CLOCKWORK ORCHARD Δ"
    else:
        assert "CLOCKWORK ORCHARD Δ" not in steam.binding.verified_title_aliases
        assert steam.binding.evidence_references == ("wikidata:Q42/steam:124",)
        with pytest.raises(SteamStoreHtmlProjectionError):
            project_steam_store_html(
                page,
                steam_app_id=124,
                expected_title=steam.title,
                retrieved_at=fixtures.NOW,
                allow_title_case_variants=True,
                verified_title_aliases=steam.binding.verified_title_aliases,
            )
