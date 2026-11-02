"""Language relations preserve evidence, legacy bytes and exact request authority."""

from __future__ import annotations

import copy
import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.sources.igdb_game_profile import IgdbGameProfileProjectionError
from game_market_intel.sources.igdb_language_profile import (
    LANGUAGE_FIELDS,
    IgdbLanguageProfileAdapter,
    LanguageProfileRequest,
    LanguageProfileUse,
    RetainedLanguageProfile,
)
from game_market_intel.sources.igdb_language_support import (
    LANGUAGE_PROJECTION_BYTES,
    LANGUAGE_RELATION_LIMIT,
    IgdbLanguageSupports,
    project_igdb_languages,
)
from game_market_intel.sources.igdb_news_identity import (
    IgdbNewsIdentityAdapter,
    RetainedNewsIdentity,
)

if TYPE_CHECKING:
    from test_igdb_competitive_profile import NOW, TARGET, profile
    from test_igdb_news_identity import edge, use
else:
    from tests.unit.test_igdb_competitive_profile import NOW, TARGET, profile
    from tests.unit.test_igdb_news_identity import edge, use


def row(index: int = 0) -> dict[str, Any]:
    return {
        "id": index + 1,
        "game": TARGET,
        "language": {
            "id": index + 10,
            "name": f"Language {index}",
            "native_name": f"Native {index}",
            "locale": "en-US",
        },
        "language_support_type": {"id": 9, "name": "Interface"},
        "updated_at": int((NOW - timedelta(days=1)).timestamp()),
    }


def project(rows: Any) -> IgdbLanguageSupports:
    return project_igdb_languages({"language_supports": rows}, TARGET, NOW)


def retained() -> RetainedLanguageProfile:
    projected = IgdbLanguageProfileAdapter().project(
        [{**profile(), "external_games": [edge()], "language_supports": [row()]}],
        TARGET,
        retrieved_at=NOW,
    )
    return RetainedLanguageProfile.retain(
        projected,
        LanguageProfileUse(
            request_sha256=LanguageProfileRequest(igdb_id=TARGET).sha256,
            profile_use=use(),
        ),
    )


def test_exact_rows_are_bound_and_missing_types_are_not_negative_claims() -> None:
    rows = [row(i) for i in range(4)]
    for index, name in enumerate(("Interface", "Subtitles", "Audio", "Sign language")):
        rows[index]["language_support_type"] = {"id": index + 1, "name": name}
    original = copy.deepcopy(rows)
    result = project(rows)
    assert rows == original
    assert result.state == "available" and result.returned_count == 4
    assert [r.language_support_type.kind for r in result.rows] == [
        "interface",
        "subtitles",
        "audio",
        "other",
    ]
    assert result.rows[3].language_support_type.name == "Sign language"
    assert result.rows[3].locator == "/language_supports/3"
    assert result.rows[0].updated_at == NOW - timedelta(days=1)
    assert result.platform_scope == "not_supplied"
    assert result.absence == "unknown_not_unsupported"
    assert IgdbLanguageSupports.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize(
    ("payload", "reason", "count"),
    [
        ({}, "not_returned", None),
        ({"language_supports": None}, "null", None),
        ({"language_supports": []}, "empty", 0),
        ({"language_supports": {}}, "invalid_shape", None),
        ({"language_supports": "English"}, "invalid_shape", None),
        (
            {"language_supports": [row()] * (LANGUAGE_RELATION_LIMIT + 1)},
            "too_many_relations",
            None,
        ),
    ],
)
def test_whole_field_gaps_do_not_become_no_language_support(
    payload: dict[str, Any],
    reason: str,
    count: int | None,
) -> None:
    result = project_igdb_languages(payload, TARGET, NOW)
    assert result.state == "unavailable" and result.reason == reason
    assert result.returned_count == count and not result.rows and not result.omissions


@pytest.mark.parametrize(
    "change",
    [
        {"game": TARGET + 1},
        {"game": True},
        {"id": "1"},
        {"id": -1},
        {"language": {"id": 10}},
        {"language": {"id": 10, "name": "bad\nlabel"}},
        {"language": {"id": 10, "name": "bad\u202elabel"}},
        {"language": {"id": 10, "locale": "en;fields *"}},
        {"language_support_type": {"id": 9}},
        {"language_support_type": {"id": 9, "name": " Interface"}},
        {"updated_at": True},
        {"updated_at": int(NOW.timestamp()) + 1},
        {"unrequested": "ignored?"},
        {"updated_at": 253_402_300_800},
    ],
)
def test_invalid_row_is_isolated_without_losing_valid_relation(
    change: dict[str, Any],
) -> None:
    result = project([{**row(), **change}, row(1)])
    assert result.state == "partial" and result.returned_count == 2
    assert [r.source_index for r in result.rows] == [1]
    assert result.omissions[0].source_index == 0
    assert result.omissions[0].reason == (
        "foreign_game" if change.get("game") == TARGET + 1 else "invalid_row"
    )


@pytest.mark.parametrize(
    "kind", ["duplicate_id", "conflicting_language", "conflicting_support_type"]
)
def test_conflicts_exclude_both_sides_and_preserve_independent_row(kind: str) -> None:
    rows = [row(i) for i in range(3)]
    rows[2]["language_support_type"] = {"id": 80, "name": "Audio"}
    if kind == "duplicate_id":
        rows[1]["id"] = rows[0]["id"]
    elif kind == "conflicting_language":
        rows[1]["language"]["id"] = rows[0]["language"]["id"]
    else:
        rows[1]["language_support_type"]["name"] = "Subtitles"
    result = project(rows)
    assert [r.source_index for r in result.rows] == [2]
    assert [(r.source_index, r.reason) for r in result.omissions] == [
        (0, kind),
        (1, kind),
    ]


def test_unknown_type_and_optional_labels_remain_unknown() -> None:
    source = row()
    source["language"] = {"id": 10, "locale": "zh-Hant"}
    source["language_support_type"] = {"id": 1, "name": "Other supplied type"}
    source.pop("updated_at")
    result = project([source])
    assert result.rows[0].language.name is None
    assert result.rows[0].language.native_name is None
    assert result.rows[0].updated_at is None
    assert result.rows[0].language_support_type.kind == "other"


def test_all_invalid_is_an_explicit_gap_not_empty_success() -> None:
    result = project([None, True, 42, {"id": 1}])
    assert result.state == "unavailable" and result.reason == "no_valid_rows"
    assert result.returned_count == len(result.omissions) == 4
    assert not result.rows


def test_full_receive_limit_is_retained_without_hidden_truncation() -> None:
    result = project([row(i) for i in range(LANGUAGE_RELATION_LIMIT)])
    assert len(result.rows) == LANGUAGE_RELATION_LIMIT and not result.omissions
    assert result.rows[-1].locator == "/language_supports/191"
    assert len(result.model_dump_json().encode()) < LANGUAGE_PROJECTION_BYTES


def test_large_valid_projection_is_a_disclosed_field_gap() -> None:
    rows = [row(i) for i in range(LANGUAGE_RELATION_LIMIT)]
    for item in rows:
        item["language"]["name"] = "字" * 96
        item["language"]["native_name"] = "語" * 96
        item["language_support_type"]["name"] = "文" * 96
    assert len(json.dumps(rows, ensure_ascii=False).encode()) < 262_144
    result = project(rows)
    assert result.state == "unavailable" and result.reason == "projection_too_large"
    assert result.returned_count == LANGUAGE_RELATION_LIMIT and not result.rows


@pytest.mark.parametrize(
    "kind",
    ["game", "index", "count", "absence", "platform", "future", "duplicate"],
)
def test_serialized_outcome_cannot_invent_scope_or_drop_coverage(kind: str) -> None:
    value = project([row(), row(1)]).model_dump(mode="json")
    if kind == "game":
        value["rows"][0]["game"] = TARGET + 1
    elif kind == "index":
        value["rows"][0]["source_index"] = 1
    elif kind == "count":
        value["returned_count"] = 1
    elif kind == "absence":
        value["absence"] = "unsupported"
    elif kind == "platform":
        value["platform_scope"] = "all_platforms"
    elif kind == "future":
        value["rows"][0]["updated_at"] = (NOW + timedelta(days=1)).isoformat()
    else:
        value["rows"][0]["id"] = value["rows"][1]["id"]
    with pytest.raises(ValidationError):
        IgdbLanguageSupports.model_validate_json(json.dumps(value))


def test_opt_in_adapter_preserves_identity_bytes_and_exact_query() -> None:
    source = {**profile(), "external_games": [edge()]}
    old = RetainedNewsIdentity.retain(
        IgdbNewsIdentityAdapter().project([source], TARGET, retrieved_at=NOW), use()
    )
    current = retained()
    assert current.identity.model_dump_json() == old.model_dump_json()
    assert current.identity.profile.content.profile.summary == profile()["summary"]
    assert (
        current.request.query
        == f"where id = {TARGET};\nfields {LANGUAGE_FIELDS};\nlimit 1;"
    )
    assert "language_supports" not in IgdbNewsIdentityAdapter().build_query(TARGET)
    assert current.use.request_sha256 == current.request.sha256
    assert (
        RetainedLanguageProfile.model_validate_json(current.model_dump_json())
        == current
    )


@pytest.mark.parametrize("kind", ["request", "grant", "coverage", "purpose", "hash"])
def test_retained_language_binding_refuses_changes(kind: str) -> None:
    value = retained().model_dump(mode="json")
    if kind == "request":
        value["request"]["igdb_id"] = TARGET + 1
    elif kind == "grant":
        value["use"]["request_sha256"] = "0" * 64
    elif kind == "coverage":
        value["coverage"]["igdb_id"] = TARGET + 1
    elif kind == "purpose":
        value["use"]["profile_use"]["export"] = False
    else:
        value["content_sha256"] = "0" * 64
    with pytest.raises(ValidationError):
        RetainedLanguageProfile.model_validate_json(json.dumps(value))


@pytest.mark.parametrize("field", ["collection", "storage", "expires_at", "igdb_id"])
def test_retention_creation_requires_exact_current_authority(field: str) -> None:
    payload = use().model_dump(mode="json")
    payload[field] = (
        TARGET + 1
        if field == "igdb_id"
        else (NOW.isoformat() if field == "expires_at" else False)
    )
    changed = type(use()).model_validate_json(json.dumps(payload))
    projected = IgdbLanguageProfileAdapter().project(
        [{**profile(), "language_supports": [row()]}], TARGET, retrieved_at=NOW
    )
    with pytest.raises(ValueError):
        RetainedLanguageProfile.retain(
            projected,
            LanguageProfileUse(
                request_sha256=LanguageProfileRequest(igdb_id=TARGET).sha256,
                profile_use=changed,
            ),
        )


def test_old_finite_retention_does_not_extend_with_execution() -> None:
    saved = retained()
    saved.require_retained(NOW + timedelta(hours=2))
    with pytest.raises(ValueError):
        saved.require_retained(NOW + timedelta(days=1))


def test_same_language_can_have_three_independent_support_types() -> None:
    rows = [row() for _ in range(3)]
    for index, name in enumerate(("Interface", "Subtitles", "Audio")):
        rows[index]["id"] = index + 1
        rows[index]["language_support_type"] = {"id": index + 1, "name": name}
    result = project(rows)
    assert result.state == "available" and not result.omissions
    assert {item.language.id for item in result.rows} == {10}
    assert [item.language_support_type.kind for item in result.rows] == [
        "interface",
        "subtitles",
        "audio",
    ]


@pytest.mark.parametrize("kind", ["old_grant", "old_projection"])
def test_old_profile_authority_cannot_silently_collect_languages(kind: str) -> None:
    saved = retained()
    adapter: Any = (
        IgdbNewsIdentityAdapter()
        if kind == "old_projection"
        else IgdbLanguageProfileAdapter()
    )
    projected = adapter.project([profile()], TARGET, retrieved_at=NOW)
    grant: Any = use() if kind == "old_grant" else saved.use
    with pytest.raises(ValueError, match="Explicit language"):
        RetainedLanguageProfile.retain(projected, grant)


def test_report_bound_retention_keeps_purpose_restrictions() -> None:
    raw = use().model_dump(mode="json")
    raw.update(
        version="strategic-igdb-profile-use-v2",
        retention_until=None,
        model_text=False,
        display=False,
        export=False,
    )
    grant = type(use()).model_validate_json(json.dumps(raw))
    projected = IgdbLanguageProfileAdapter().project(
        [{**profile(), "language_supports": [row()]}], TARGET, retrieved_at=NOW
    )
    saved = RetainedLanguageProfile.retain(
        projected,
        LanguageProfileUse(
            request_sha256=projected.language_request.sha256,
            profile_use=grant,
        ),
    )
    saved.require_retained(NOW + timedelta(days=365))
    assert saved.use.profile_use.retention_until is None
    assert not saved.use.profile_use.display
    assert not saved.use.profile_use.export
    assert not saved.use.profile_use.model_text
    assert saved.identity.profile.use == grant
    with pytest.raises(ValueError):
        saved.use.profile_use.authorize(TARGET, NOW + timedelta(hours=2))


def test_bad_optional_field_preserves_base_but_wrong_game_remains_hard_stop() -> None:
    source = {**profile(), "language_supports": [False]}
    before = copy.deepcopy(source)
    value = IgdbLanguageProfileAdapter().project([source], TARGET, retrieved_at=NOW)
    assert source == before
    assert value.language_coverage.reason == "no_valid_rows"
    assert value.structured_projection.summary == profile()["summary"]
    source["id"] = TARGET + 1
    with pytest.raises(IgdbGameProfileProjectionError):
        IgdbLanguageProfileAdapter().project([source], TARGET, retrieved_at=NOW)
