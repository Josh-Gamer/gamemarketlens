"""Synthetic C identity projection; no provider requests or runtime enablement."""

from __future__ import annotations

import copy
import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.sources.competitive_snapshots import (
    CompetitiveProfileUse,
    RetainedCompetitiveProfile,
)
from game_market_intel.sources.igdb_competitive_profile import (
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileProjectionError
from game_market_intel.sources.igdb_news_identity import (
    EXTERNAL_ID_LIMIT,
    NEWS_IDENTITY_FIELDS,
    IgdbNewsIdentityAdapter,
    RetainedNewsIdentity,
)

if TYPE_CHECKING:
    from test_igdb_competitive_profile import NOW, TARGET, profile
else:
    from tests.unit.test_igdb_competitive_profile import NOW, TARGET, profile


def use() -> CompetitiveProfileUse:
    return CompetitiveProfileUse(
        igdb_id=TARGET,
        authorization_reference="synthetic-news-identity-projection",
        expires_at=NOW + timedelta(hours=1),
        retention_until=NOW + timedelta(days=1),
        collection=True,
        storage=True,
        model_text=True,
        display=True,
        export=True,
        synthetic=True,
    )


def edge(uid: str = "1000", *, number: int = 1) -> dict[str, Any]:
    return {
        "id": number,
        "game": TARGET,
        "uid": uid,
        "external_game_source": {"id": 1, "name": "Steam"},
    }


def project(changes: dict[str, Any] | None = None) -> RetainedNewsIdentity:
    return RetainedNewsIdentity.retain(
        IgdbNewsIdentityAdapter().project(
            [{**profile(), "external_games": [edge()], **(changes or {})}],
            TARGET,
            retrieved_at=NOW,
        ),
        use(),
    )


def test_opt_in_query_and_projection_preserve_existing_b_bytes() -> None:
    payload = {**profile(), "external_games": [edge()]}
    before = copy.deepcopy(payload)
    result = RetainedNewsIdentity.retain(
        IgdbNewsIdentityAdapter().project([payload], TARGET, retrieved_at=NOW), use()
    )
    previous = RetainedCompetitiveProfile.retain(
        IgdbCompetitiveProfileAdapter().project([profile()], TARGET, retrieved_at=NOW),
        use(),
    )
    assert payload == before
    assert result.profile.model_dump_json() == previous.model_dump_json()
    assert "external_games" not in IgdbCompetitiveProfileAdapter().build_query(TARGET)
    assert IgdbNewsIdentityAdapter().build_query(TARGET) == (
        f"where id = {TARGET};\nfields {NEWS_IDENTITY_FIELDS};\nlimit 1;"
    )
    assert "category" not in NEWS_IDENTITY_FIELDS
    assert result.content.external_games[0].locator == "/external_games/0"
    assert result.content.profile_sha256 == previous.content_sha256
    assert result.content_sha256 == fingerprint(result.content.model_dump(mode="json"))
    assert RetainedNewsIdentity.model_validate_json(result.model_dump_json()) == result
    disposition = result.disposition(NOW)
    assert disposition.steam_app_id == 1000
    assert disposition.reason == "verified_direct_identity"
    assert disposition.identity_sha256 == result.sha256


@pytest.mark.parametrize("value", [True, "123", 0, -1, 2_147_483_648])
def test_query_rejects_non_exact_or_out_of_bound_identity(value: Any) -> None:
    with pytest.raises(IgdbGameProfileProjectionError):
        IgdbNewsIdentityAdapter().build_query(value)


@pytest.mark.parametrize(
    "uid", ["0", "01", "-1", "1.0", "１２３", "1e3", "4294967296", "1000 ", "a"]
)
def test_invalid_steam_app_id_is_not_coerced(uid: str) -> None:
    with pytest.raises(ValidationError):
        project({"external_games": [edge(uid)]})


@pytest.mark.parametrize(
    "changes",
    [
        {"external_games": None},
        {"external_games": "invalid"},
        {"external_games": [edge()] * (EXTERNAL_ID_LIMIT + 1)},
        {"external_games": [{**edge(), "game": TARGET + 1}]},
        {"external_games": [{**edge(), "game": True}]},
        {"external_games": [{**edge(), "id": "1"}]},
        {"external_games": [{**edge(), "uid": 1000}]},
        {"external_games": [{**edge(), "category": 1}]},
        {"external_games": [{**edge(), "external_game_source": {"name": "Steam "}}]},
        {"external_games": [{**edge(), "external_game_source": {"name": "Steam\n"}}]},
        {
            "external_games": [
                {**edge(), "external_game_source": {"name": "Steam", "id": True}}
            ]
        },
        {"external_games": [edge(), edge()]},
        {"id": TARGET + 1},
        {"unknown": "unrequested"},
    ],
)
def test_malformed_or_foreign_edges_rejected_without_partial_result(
    changes: dict[str, Any],
) -> None:
    with pytest.raises((IgdbGameProfileProjectionError, ValidationError)):
        project(changes)


def test_full_external_list_is_validated_and_late_conflict_preserved() -> None:
    rows = [
        {**edge(f"other-{i}", number=i + 1), "external_game_source": {"name": "Other"}}
        for i in range(EXTERNAL_ID_LIMIT)
    ]
    rows[0] = edge()
    rows[-1] = edge("2000", number=EXTERNAL_ID_LIMIT)
    result = project({"external_games": rows})
    assert len(result.content.external_games) == EXTERNAL_ID_LIMIT
    assert result.disposition(NOW).reason == "ambiguous_steam_identity"
    assert result.disposition(NOW).steam_app_id is None
    rows[-1]["game"] = TARGET + 1
    with pytest.raises(ValidationError):
        project({"external_games": rows})


def test_multiple_provider_rows_for_same_app_keep_both_locators() -> None:
    result = project({"external_games": [edge(), edge(number=2)]})
    assert result.disposition(NOW).steam_app_id == 1000
    assert len(result.content.external_games) == 2
    assert result.content.external_games[1].locator == "/external_games/1"


def test_missing_empty_and_unrelated_external_identity_do_not_guess_from_name() -> None:
    missing = RetainedNewsIdentity.retain(
        IgdbNewsIdentityAdapter().project([profile()], TARGET, retrieved_at=NOW), use()
    )
    empty = project({"external_games": []})
    unrelated = project(
        {
            "external_games": [
                {**edge("1000"), "external_game_source": {"name": "Other"}}
            ]
        }
    )
    assert missing.content.field_state == "not_returned"
    assert empty.content.field_state == "returned"
    assert missing.content_sha256 != empty.content_sha256
    for result in (missing, empty, unrelated):
        assert result.disposition(NOW).reason == "missing_steam_identity"
        assert result.disposition(NOW).steam_app_id is None


@pytest.mark.parametrize(
    "changes",
    [
        {"game_type": {"type": "DLC Addon"}},
        {"game_type": None},
        {"parent_game": {"id": TARGET + 1, "name": "Parent"}},
        {"version_parent": {"id": TARGET + 1, "name": "Parent"}},
        {"version_title": "Deluxe edition"},
    ],
)
def test_non_base_game_identity_is_a_gap_not_inherited_news(
    changes: dict[str, Any],
) -> None:
    disposition = project(changes).disposition(NOW)
    assert disposition.reason == "non_base_game_identity"
    assert disposition.steam_app_id is None


@pytest.mark.parametrize("kind", ["profile", "edge", "locator", "digest"])
def test_retained_snapshot_rejects_changed_binding(kind: str) -> None:
    value = project().model_dump(mode="json")
    if kind == "profile":
        value["content"]["profile_sha256"] = "0" * 64
    elif kind == "edge":
        value["content"]["external_games"][0]["uid"] = "2000"
    elif kind == "locator":
        value["content"]["external_games"][0]["locator"] = "/external_games/1"
    else:
        value["content_sha256"] = "0" * 64
    with pytest.raises(ValidationError):
        RetainedNewsIdentity.model_validate_json(json.dumps(value))


@pytest.mark.parametrize("field", ["collection", "storage", "igdb_id", "expires_at"])
def test_projection_requires_exact_current_collection_use(field: str) -> None:
    value = use().model_dump(mode="json")
    value[field] = (
        TARGET + 1
        if field == "igdb_id"
        else NOW.isoformat()
        if field == "expires_at"
        else False
    )
    changed = CompetitiveProfileUse.model_validate_json(json.dumps(value))
    with pytest.raises(ValueError):
        RetainedNewsIdentity.retain(
            IgdbNewsIdentityAdapter().project(
                [{**profile(), "external_games": [edge()]}],
                TARGET,
                retrieved_at=NOW,
            ),
            changed,
        )


def test_execution_expiry_does_not_extend_or_destroy_separate_retention() -> None:
    result = project()
    assert result.disposition(NOW + timedelta(hours=2)).steam_app_id == 1000
    with pytest.raises(ValueError):
        result.disposition(NOW + timedelta(days=1))
    with pytest.raises(ValueError):
        result.disposition(NOW - timedelta(seconds=1))
    continuing = use().model_dump(mode="json")
    continuing.update(version="strategic-igdb-profile-use-v2", retention_until=None)
    retained = RetainedNewsIdentity.retain(
        IgdbNewsIdentityAdapter().project(
            [{**profile(), "external_games": [edge()]}],
            TARGET,
            retrieved_at=NOW,
        ),
        CompetitiveProfileUse.model_validate_json(json.dumps(continuing)),
    )
    assert retained.disposition(NOW + timedelta(days=365)).steam_app_id == 1000
    assert retained.sha256 != result.sha256
