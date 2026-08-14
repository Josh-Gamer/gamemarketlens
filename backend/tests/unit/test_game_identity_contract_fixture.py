from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any, cast

from pydantic import TypeAdapter

from game_market_intel.identity.igdb import project_igdb_candidates
from game_market_intel.identity.models import IdentityResolveRequest

BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPOSITORY_ROOT = BACKEND_ROOT.parent
_FIXTURE = REPOSITORY_ROOT / "frontend" / "src" / "fixtures" / "igdbIdentityCases.json"
_ADAPTER: TypeAdapter[IdentityResolveRequest] = TypeAdapter(IdentityResolveRequest)
_EVALUATION_INSTANT = 1_800_000_000.0
_EXPECTED_COUNTS = {
    "exact_canonical_title": 6,
    "localized_or_alternative_title": 5,
    "same_name_games": 5,
    "sequel_original_ambiguity": 4,
    "remake_remaster": 4,
    "edition_version": 5,
    "dlc_expansion": 5,
    "demo_prologue": 3,
    "tool_server_playtest": 3,
    "soundtrack_bonus_content": 2,
    "regional_platform_listing": 3,
    "delisted_early_access": 3,
}


def _fixture() -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(_FIXTURE.read_text(encoding="utf-8")))


def test_frozen_synthetic_fixture_has_exactly_48_declared_cases() -> None:
    fixture = _fixture()
    assert fixture["schema"] == "synthetic_identity_ordering_v1"
    assert fixture["notice"] == (
        "Fully synthetic cross-language contract data; not captured production or "
        "live IGDB data."
    )
    cases = cast(list[dict[str, Any]], fixture["cases"])
    assert len(cases) == 48
    assert fixture["category_counts"] == _EXPECTED_COUNTS
    assert Counter(case["category"] for case in cases) == _EXPECTED_COUNTS
    assert len({case["case_id"] for case in cases}) == 48


def test_python_projection_and_ordering_match_all_48_frozen_cases() -> None:
    cases = cast(list[dict[str, Any]], _fixture()["cases"])
    successes = 0
    for case in cases:
        request = _ADAPTER.validate_python(case["request"])
        candidates = project_igdb_candidates(
            case["games"],
            request,
            evaluation_instant=_EVALUATION_INSTANT,
        )
        actual_order = [candidate.source_game_id for candidate in candidates]
        assert actual_order == case["expected_order"], case["case_id"]
        assert len(actual_order) <= 5
        assert all(candidate.requires_confirmation is True for candidate in candidates)
        assert all(
            candidate.entity_class != "main/base game" for candidate in candidates
        )
        assert all(
            candidate.identity_provenance.information_url == "https://www.igdb.com/"
            for candidate in candidates
        )
        assert len({candidate.candidate_id for candidate in candidates}) == len(
            candidates
        )
        if case["intended_source_game_id"] in actual_order[:5]:
            successes += 1
    assert successes / len(cases) >= 0.95


def test_unknown_taxonomy_cases_never_silently_become_base_games() -> None:
    unknown_categories = {
        "demo_prologue",
        "tool_server_playtest",
        "soundtrack_bonus_content",
    }
    for case in cast(list[dict[str, Any]], _fixture()["cases"]):
        if case["category"] not in unknown_categories:
            continue
        request = _ADAPTER.validate_python(case["request"])
        candidates = project_igdb_candidates(
            case["games"],
            request,
            evaluation_instant=_EVALUATION_INSTANT,
        )
        intended = next(
            candidate
            for candidate in candidates
            if candidate.source_game_id == case["intended_source_game_id"]
        )
        assert intended.entity_class == "unknown", case["case_id"]


def test_frozen_provider_shape_uses_only_corrected_release_status_name() -> None:
    serialized = json.dumps(_fixture(), ensure_ascii=False)
    assert '"status": {"name":' in serialized
    assert '"status": {"status":' not in serialized
