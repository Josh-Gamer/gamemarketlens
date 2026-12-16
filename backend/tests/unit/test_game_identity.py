from __future__ import annotations

import asyncio
import json
from functools import partial
from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError

from game_market_intel.identity.igdb import (
    IGDB_FIELDS,
    IGDB_INFORMATION_URL,
    IgdbProjectionError,
    build_igdb_query,
    candidate_selection_id,
)
from game_market_intel.identity.igdb import (
    project_igdb_candidates as _project_igdb_candidates,
)
from game_market_intel.identity.models import (
    IdentityProvenance,
    IdentityRelease,
    IdentityReleaseContext,
    IdentityResolveRequest,
    IgdbIdIdentityRequest,
    NameIdentityRequest,
    normalize_language_tag,
    validate_canonical_language_tag,
)
from game_market_intel.identity.service import (
    IdentityCredentials,
    IdentityServiceError,
)
from game_market_intel.identity.service import (
    IdentityResolverService as _IdentityResolverService,
)
from game_market_intel.identity.transport import (
    IdentityHttpResponse,
    IdentityTransportResponseInvalidError,
    IdentityTransportTimeoutError,
    IdentityTransportUpstreamError,
)

_REQUEST_ADAPTER: TypeAdapter[IdentityResolveRequest] = TypeAdapter(
    IdentityResolveRequest
)
_CREDENTIALS = IdentityCredentials(
    client_id="synthetic-client", client_secret="synthetic-secret"
)
_TOKEN = "synthetic-app-token"
_EVALUATION_INSTANT = 1_800_000_000.0
_RELEASED_STATUS_FALLBACK_NOTE = (
    "IGDB did not supply a recognized game-level status; a dated Full Release record "
    "at or before the resolve operation's frozen UTC evaluation instant supports "
    "released status."
)
project_igdb_candidates = partial(
    _project_igdb_candidates,
    evaluation_instant=_EVALUATION_INSTANT,
)
IdentityResolverService = partial(
    _IdentityResolverService,
    utc_clock=lambda: _EVALUATION_INSTANT,
)
_PROVIDER_TYPE_MISSING_NOTE = (
    "IGDB did not supply a game type; the product-facing class remains unknown."
)
_PROVIDER_TYPE_UNRECOGNIZED_NOTE = (
    "IGDB returned a game type not recognized by the current product taxonomy; "
    "no class was inferred."
)
_PROVIDER_TYPE_UNSUPPORTED_NOTE = (
    "The provider game type is intentionally unsupported by the current product "
    "taxonomy; the class remains unknown."
)
_PROVIDER_MAIN_UNVERIFIED_NOTE = (
    "IGDB labels this record as Main Game, but product-semantic base-game status "
    "is not independently established."
)
_PROVIDER_GAME_UNVERIFIED_NOTE = (
    "IGDB labels this record as Game, but product-semantic base-game status is not "
    "independently established."
)
_PROVIDER_METADATA_CONFLICT_NOTE = (
    "IGDB labels this record as Main Game, but provider-supplied version or parent "
    "metadata conflicts with publishing it as a base game."
)


def _json_response(payload: Any, status_code: int = 200) -> IdentityHttpResponse:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return IdentityHttpResponse(
        status_code=status_code,
        content_type="application/json; charset=utf-8",
        content_length=str(len(body)),
        body=body,
    )


def _revoke_response(status_code: int = 200) -> IdentityHttpResponse:
    return IdentityHttpResponse(
        status_code=status_code,
        content_type=None,
        content_length="0",
        body=b"",
    )


def _game(game_id: int = 1942, name: str = "Synthetic Quest") -> dict[str, Any]:
    return {
        "id": game_id,
        "name": name,
        "slug": "synthetic-quest",
        "alternative_names": [{"name": "Synthetic Adventure"}],
        "game_localizations": [
            {"name": "Quete Synthetique", "region": {"name": "Europe"}}
        ],
        "game_type": {"type": "Main Game"},
        "game_status": {"status": "Released"},
        "version_parent": None,
        "version_title": None,
        "parent_game": None,
        "involved_companies": [
            {"developer": True, "publisher": False, "company": {"name": "Dev One"}},
            {"developer": False, "publisher": True, "company": {"name": "Pub One"}},
        ],
        "platforms": [{"name": "PC"}],
        "first_release_date": 1_700_000_000,
        "release_dates": [
            {
                "date": 1_700_000_000,
                "human": "2023",
                "platform": {"name": "PC"},
                "release_region": {"region": "Worldwide"},
                "status": {"name": "Full Release"},
            }
        ],
        "external_games": [
            {
                "uid": "synthetic-1942",
                "name": "Synthetic Quest",
                "external_game_source": {"name": "Synthetic Store"},
            }
        ],
    }


def _external_games(count: int) -> list[dict[str, Any]]:
    return [
        {
            "id": 9_200_000 + index,
            "uid": f"synthetic-external-{index:02d}",
            "name": f"Synthetic External {index:02d}",
            "external_game_source": {
                "id": 9_300_001,
                "name": "Synthetic Registry",
            },
        }
        for index in range(count)
    ]


def _release_dates(count: int) -> list[dict[str, Any]]:
    return [
        {
            "id": 9_400_000 + index,
            "date": 1_700_000_000 + index,
            "human": f"Synthetic Release {index:02d}",
            "platform": {"id": 9_500_001, "name": "Synthetic Platform"},
            "release_region": {"id": 9_600_001, "region": "Worldwide"},
            "status": {"id": 9_700_001, "name": "Full Release"},
        }
        for index in range(count)
    ]


def _compatibility_games_shape() -> list[dict[str, Any]]:
    primary = _game(9_100_001, "Synthetic Atlas")
    primary["slug"] = "synthetic-atlas-unprojected"
    primary["game_type"] = {"id": 0, "type": "Main Game"}
    primary["game_status"] = {"id": 0, "status": "Released"}
    primary["external_games"] = _external_games(27)

    edition = _game(9_100_002, "Synthetic Atlas Edition")
    edition["game_type"] = {"id": 14, "type": "Edition"}
    edition["game_status"] = {"id": 3, "status": "Early Access"}

    remake = _game(9_100_003, "Synthetic Atlas Remake")
    remake["game_type"] = {"id": 8, "type": "Remake"}
    remake["game_status"] = {"id": 0, "status": "Released"}
    return [primary, edition, remake]


def _diagnostic_shape_games(*, external_games_count: int = 40) -> list[dict[str, Any]]:
    games = [
        _game(9_110_000 + index, f"Synthetic Orbit {index:02d}") for index in range(18)
    ]
    games[3]["external_games"] = _external_games(external_games_count)
    return games


class FakeIdentityTransport:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.token_response = _json_response(
            {"access_token": _TOKEN, "expires_in": 3600, "token_type": "bearer"}
        )
        self.validate_response = _json_response(
            {"client_id": _CREDENTIALS.client_id, "scopes": [], "expires_in": 3600}
        )
        self.games_response = _json_response([_game()])
        self.revoke_response = _revoke_response()
        self.token_error: BaseException | None = None
        self.query_error: BaseException | None = None
        self.revoke_error: BaseException | None = None
        self.stage_timeouts: list[tuple[str, float]] = []

    async def acquire_app_token(
        self,
        client_id: str,
        client_secret: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        assert client_id == _CREDENTIALS.client_id
        assert client_secret == _CREDENTIALS.client_secret
        assert 0 < timeout_seconds <= 4
        self.stage_timeouts.append(("token", timeout_seconds))
        self.calls.append("token")
        if self.token_error is not None:
            raise self.token_error
        return self.token_response

    async def validate_app_token(
        self,
        token: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        assert token == _TOKEN
        assert 0 < timeout_seconds <= 3
        self.stage_timeouts.append(("validate", timeout_seconds))
        self.calls.append("validate")
        return self.validate_response

    async def query_games(
        self,
        client_id: str,
        token: str,
        query: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        assert client_id == _CREDENTIALS.client_id
        assert token == _TOKEN
        assert "fields " + IGDB_FIELDS in query
        assert 0 < timeout_seconds <= 8
        self.stage_timeouts.append(("query", timeout_seconds))
        self.calls.append("query")
        if self.query_error is not None:
            raise self.query_error
        return self.games_response

    async def revoke_app_token(
        self,
        client_id: str,
        token: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        assert client_id == _CREDENTIALS.client_id
        assert token == _TOKEN
        assert 0 < timeout_seconds <= 4
        self.stage_timeouts.append(("revoke", timeout_seconds))
        self.calls.append("revoke")
        if self.revoke_error is not None:
            raise self.revoke_error
        return self.revoke_response


@pytest.mark.parametrize(
    "payload",
    [
        {"mode": "name", "game_name": 123},
        {"mode": "name", "game_name": ""},
        {"mode": "name", "game_name": "bad\u0000name"},
        {"mode": "name", "game_name": "Game", "unexpected": True},
        {"mode": "igdb_id", "igdb_id": True},
        {"mode": "igdb_id", "igdb_id": "1942"},
        {"mode": "igdb_id", "igdb_id": 0},
        {"mode": "igdb_id", "igdb_id": 1942, "game_name": "Game"},
        {"mode": "missing", "game_name": "Game"},
    ],
)
def test_strict_discriminated_request_rejects_invalid_input(
    payload: dict[str, Any],
) -> None:
    with pytest.raises(ValidationError):
        _REQUEST_ADAPTER.validate_python(payload)


def test_name_request_normalizes_unicode_and_language_without_coercion() -> None:
    request = _REQUEST_ADAPTER.validate_python(
        {
            "mode": "name",
            "game_name": "  Cafe\u0301  ",
            "platform": " PC ",
            "region": " EU ",
            "language": "zh-hans-cn",
            "release_or_edition": " Deluxe ",
        }
    )
    assert isinstance(request, NameIdentityRequest)
    assert request.game_name == "Café"
    assert request.platform == "PC"
    assert request.region == "EU"
    assert request.language == "zh-Hans-CN"
    assert request.release_or_edition == "Deluxe"


@pytest.mark.parametrize(
    "value",
    ("en", "en-US", "zh-Hans", "zh-Hant-TW", "sr-Latn-RS"),
)
def test_exact_canonical_language_validator_accepts_canonical_tags(
    value: str,
) -> None:
    assert validate_canonical_language_tag(value) == value


@pytest.mark.parametrize(
    "value",
    (
        "EN",
        "en-us",
        "zh-hans",
        "zh-HANS",
        "zh-hant-tw",
        "sr-latn-rs",
        " zh-Hans",
        "zh-Hans ",
        "",
        "a",
        "zh--Hans",
        "zh_Hans",
        "中文",
        "zh-\x00Hans",
        "en-abcdefgh-abcdefgh-abcdefgh-abcdef",
        123,
    ),
)
def test_exact_canonical_language_validator_rejects_noncanonical_or_malformed(
    value: Any,
) -> None:
    with pytest.raises(ValueError, match="^invalid normalized language$"):
        validate_canonical_language_tag(value)


@pytest.mark.parametrize(
    ("value", "canonical"),
    (
        ("EN", "en"),
        ("en-us", "en-US"),
        ("zh-hans", "zh-Hans"),
        ("zh-HANS", "zh-Hans"),
        ("zh-hant-tw", "zh-Hant-TW"),
        ("sr-latn-rs", "sr-Latn-RS"),
    ),
)
def test_language_normalization_behavior_remains_unchanged(
    value: str, canonical: str
) -> None:
    assert normalize_language_tag(value) == canonical


def test_queries_use_one_fixed_corrected_allowlist_and_escape_name() -> None:
    request = NameIdentityRequest(
        mode="name",
        game_name='A "quote" \\ game',
        platform="Platform Hint",
        region="Region Hint",
        language="zz-ZZ",
        release_or_edition="Edition Hint",
    )
    query = build_igdb_query(request)
    assert query.startswith('search "A \\"quote\\" \\\\ game";\n')
    assert query.endswith("\nlimit 20;")
    assert IGDB_FIELDS.split(",") == [
        "id",
        "name",
        "slug",
        "alternative_names.name",
        "game_localizations.name",
        "game_localizations.region.name",
        "game_type.type",
        "game_status.status",
        "version_parent.id",
        "version_parent.name",
        "version_title",
        "parent_game.id",
        "parent_game.name",
        "involved_companies.developer",
        "involved_companies.publisher",
        "involved_companies.company.name",
        "platforms.name",
        "first_release_date",
        "release_dates.date",
        "release_dates.human",
        "release_dates.platform.name",
        "release_dates.release_region.region",
        "release_dates.status.name",
        "external_games.uid",
        "external_games.name",
        "external_games.external_game_source.name",
    ]
    assert query.count("fields ") == 1
    assert all(
        hint not in query
        for hint in ("Platform Hint", "Region Hint", "zz-ZZ", "Edition Hint")
    )

    id_query = build_igdb_query(IgdbIdIdentityRequest(mode="igdb_id", igdb_id=1942))
    assert id_query.startswith("where id = 1942;\n")
    assert id_query.endswith("\nlimit 1;")
    assert "search " not in id_query


def test_projection_is_strict_bounded_attributed_and_never_auto_confirms() -> None:
    request = NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    candidates = project_igdb_candidates([_game()], request)
    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.candidate_id == candidate_selection_id(request, 1942)
    assert candidate.candidate_id.startswith("idc-")
    assert len(candidate.candidate_id) == 16
    assert candidate.source == "igdb"
    assert candidate.source_game_id == 1942
    assert candidate.entity_class == "unknown"
    assert candidate.ambiguity_notes[0] == _PROVIDER_MAIN_UNVERIFIED_NOTE
    assert candidate.entity_status == "released"
    assert candidate.release_context.releases[0].status == "Full Release"
    assert candidate.requires_confirmation is True
    assert candidate.identity_provenance.information_url == "https://www.igdb.com/"
    assert candidate.identity_provenance.entity_url == (
        "https://www.igdb.com/games/synthetic-quest"
    )
    assert "Exact canonical-title match." in candidate.match_reasons


def test_missing_slug_keeps_candidate_publishable_without_a_fake_record_link() -> None:
    game = _game()
    del game["slug"]

    candidates = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )

    assert [candidate.source_game_id for candidate in candidates] == [1942]
    assert candidates[0].identity_provenance.entity_url is None
    assert candidates[0].identity_provenance.information_url == IGDB_INFORMATION_URL


@pytest.mark.parametrize(
    "slug",
    [
        "synthetic/quest",
        "synthetic?quest",
        "synthetic#quest",
        "..",
        "synthetic quest",
        "Synthetic-Quest",
    ],
)
def test_safe_non_linkable_slug_keeps_candidate_without_emitting_a_url(
    slug: str,
) -> None:
    game = _game()
    game["slug"] = slug

    candidate = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]

    assert candidate.source_game_id == 1942
    assert candidate.identity_provenance.entity_url is None


@pytest.mark.parametrize("slug", ["unsafe\u0000slug", "unsafe\ud800slug"])
def test_unsafe_slug_retains_atomic_fail_closed_projection(slug: str) -> None:
    game = _game()
    game["slug"] = slug

    with pytest.raises(IgdbProjectionError) as captured:
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )

    assert captured.value.code == "slug"


@pytest.mark.parametrize(
    "entity_url",
    [
        "http://www.igdb.com/games/synthetic-quest",
        "https://igdb.com/games/synthetic-quest",
        "https://www.igdb.com/games/synthetic-quest/",
        "https://www.igdb.com/games/synthetic-quest?source=test",
        "https://www.igdb.com/games/synthetic-quest#record",
    ],
)
def test_provenance_model_rejects_noncanonical_candidate_urls(entity_url: str) -> None:
    with pytest.raises(ValidationError):
        IdentityProvenance(source_game_id=1942, entity_url=entity_url)


@pytest.mark.parametrize(
    ("provider_type", "expected_note"),
    [
        ("Main Game", _PROVIDER_MAIN_UNVERIFIED_NOTE),
        ("Game", _PROVIDER_GAME_UNVERIFIED_NOTE),
    ],
)
def test_base_like_provider_types_remain_unknown_with_one_exact_taxonomy_note(
    provider_type: str,
    expected_note: str,
) -> None:
    game = _game()
    game["game_type"] = {"type": provider_type}

    candidate = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]

    assert candidate.entity_class == "unknown"
    assert candidate.ambiguity_notes[0] == expected_note
    assert candidate.ambiguity_notes.count(expected_note) == 1
    assert candidate.requires_confirmation is True


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("version_parent", {"id": 3001, "name": "Synthetic Parent"}),
        ("version_title", "Synthetic Edition"),
        ("parent_game", {"id": 3002, "name": "Synthetic Parent Game"}),
    ],
)
def test_main_game_relation_conflicts_remain_available_without_child_guessing(
    field: str,
    value: Any,
) -> None:
    game = _game()
    game[field] = value

    candidate = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]

    assert candidate.entity_class == "unknown"
    assert candidate.ambiguity_notes[0] == _PROVIDER_METADATA_CONFLICT_NOTE
    assert candidate.ambiguity_notes.count(_PROVIDER_METADATA_CONFLICT_NOTE) == 1
    assert candidate.requires_confirmation is True


@pytest.mark.parametrize("explicit_null", [False, True])
def test_missing_and_null_provider_types_share_the_exact_missing_note(
    explicit_null: bool,
) -> None:
    game = _game()
    if explicit_null:
        game["game_type"] = None
    else:
        game.pop("game_type")

    candidate = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]

    assert candidate.entity_class == "unknown"
    assert candidate.ambiguity_notes[0] == _PROVIDER_TYPE_MISSING_NOTE
    assert candidate.ambiguity_notes.count(_PROVIDER_TYPE_MISSING_NOTE) == 1


@pytest.mark.parametrize(
    ("provider_type", "expected_note"),
    [
        ("Synthetic Unknown Type", _PROVIDER_TYPE_UNRECOGNIZED_NOTE),
        ("Demo", _PROVIDER_TYPE_UNSUPPORTED_NOTE),
        ("Prologue", _PROVIDER_TYPE_UNSUPPORTED_NOTE),
        ("Playtest", _PROVIDER_TYPE_UNSUPPORTED_NOTE),
        ("Test Server", _PROVIDER_TYPE_UNSUPPORTED_NOTE),
        ("Dedicated Server", _PROVIDER_TYPE_UNSUPPORTED_NOTE),
        ("Tool", _PROVIDER_TYPE_UNSUPPORTED_NOTE),
        ("Soundtrack", _PROVIDER_TYPE_UNSUPPORTED_NOTE),
        ("Bonus Content", _PROVIDER_TYPE_UNSUPPORTED_NOTE),
    ],
)
def test_unrecognized_and_unsupported_types_use_exact_taxonomy_notes(
    provider_type: str,
    expected_note: str,
) -> None:
    game = _game()
    game["game_type"] = {"type": provider_type}

    candidate = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]

    assert candidate.entity_class == "unknown"
    assert candidate.ambiguity_notes[0] == expected_note
    assert candidate.ambiguity_notes.count(expected_note) == 1


@pytest.mark.parametrize(
    ("provider_type", "expected_class"),
    [
        ("DLC Addon", "DLC"),
        ("DLC", "DLC"),
        ("Expansion", "expansion"),
        ("Standalone Expansion", "standalone expansion"),
        ("Bundle", "bundle"),
        ("Mod", "mod"),
        ("Episode", "episode"),
        ("Season", "season"),
        ("Remake", "remake"),
        ("Remaster", "remaster"),
        ("Expanded Game", "expanded game"),
        ("Port", "port"),
        ("Fork", "fork"),
        ("Pack", "pack"),
        ("Update", "update"),
        ("Version", "version/edition"),
        ("Edition", "version/edition"),
    ],
)
def test_recognized_non_base_mappings_remain_frozen(
    provider_type: str,
    expected_class: str,
) -> None:
    game = _game()
    game["game_type"] = {"type": provider_type}

    candidate = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]

    assert candidate.entity_class == expected_class


def test_name_and_exact_id_modes_share_taxonomy_and_conflict_semantics() -> None:
    game = _game()
    game["version_title"] = "Synthetic Deluxe"
    game["game_status"] = {"status": "Beta"}
    game["release_dates"][0]["status"] = {"name": "Early Access"}
    name_candidate = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]
    exact_candidate = project_igdb_candidates(
        [game], IgdbIdIdentityRequest(mode="igdb_id", igdb_id=1942)
    )[0]

    assert name_candidate.entity_class == exact_candidate.entity_class == "unknown"
    assert (
        name_candidate.ambiguity_notes[0]
        == exact_candidate.ambiguity_notes[0]
        == _PROVIDER_METADATA_CONFLICT_NOTE
    )
    assert name_candidate.requires_confirmation is True
    assert exact_candidate.requires_confirmation is True


def test_private_provider_rank_preserves_base_like_then_non_base_then_unknown() -> None:
    games = [
        _game(300, "Synthetic Tie"),
        _game(200, "Synthetic Tie"),
        _game(100, "Synthetic Tie"),
        _game(50, "Synthetic Tie"),
        _game(10, "Synthetic Tie"),
    ]
    games[1]["game_type"] = {"type": "Game"}
    games[2]["version_title"] = "Synthetic Conflict"
    games[3]["game_type"] = {"type": "Remake"}
    games[4]["game_type"] = {"type": "Synthetic Unknown Type"}

    candidates = project_igdb_candidates(
        games, NameIdentityRequest(mode="name", game_name="Synthetic Tie")
    )

    assert [candidate.source_game_id for candidate in candidates] == [
        100,
        200,
        300,
        50,
        10,
    ]
    assert all(candidate.entity_class != "main/base game" for candidate in candidates)


def test_public_candidate_shape_has_no_private_taxonomy_signal() -> None:
    candidate = project_igdb_candidates(
        [_game()], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]
    payload = candidate.model_dump(mode="json")

    assert set(payload) == {
        "candidate_id",
        "source",
        "source_game_id",
        "canonical_title",
        "alternative_titles",
        "localized_titles",
        "entity_class",
        "entity_status",
        "version_or_parent_context",
        "developer_names",
        "publisher_names",
        "platforms",
        "release_context",
        "external_ids",
        "identity_provenance",
        "match_reasons",
        "ambiguity_notes",
        "requires_confirmation",
    }
    assert "game_type" not in json.dumps(payload)
    assert "provider_rank" not in json.dumps(payload)


@pytest.mark.parametrize(
    ("field", "label_field", "label", "candidate_field", "expected"),
    [
        ("game_type", "type", "Main Game", "entity_class", "unknown"),
        ("game_status", "status", "Released", "entity_status", "released"),
    ],
)
@pytest.mark.parametrize("reference_id", [0, 17])
def test_taxonomy_reference_ids_accept_strict_non_negative_integers(
    field: str,
    label_field: str,
    label: str,
    candidate_field: str,
    expected: str,
    reference_id: int,
) -> None:
    game = _game()
    game[field] = {"id": reference_id, label_field: label}

    candidate = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]

    assert getattr(candidate, candidate_field) == expected


@pytest.mark.parametrize(
    ("field", "label_field", "label"),
    [
        ("game_type", "type", "Main Game"),
        ("game_status", "status", "Released"),
    ],
)
@pytest.mark.parametrize("reference_id", [-1, True, 1.0, "1"])
def test_taxonomy_reference_ids_reject_negative_or_non_integer_values(
    field: str,
    label_field: str,
    label: str,
    reference_id: Any,
) -> None:
    game = _game()
    game[field] = {"id": reference_id, label_field: label}

    with pytest.raises(IgdbProjectionError):
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )


@pytest.mark.parametrize(
    "mutator",
    [
        pytest.param(
            lambda game: game.__setitem__("id", 0),
            id="top-level-game-id",
        ),
        pytest.param(
            lambda game: game.__setitem__(
                "version_parent", {"id": 0, "name": "Synthetic Parent"}
            ),
            id="version-parent-id",
        ),
        pytest.param(
            lambda game: game.__setitem__(
                "parent_game", {"id": 0, "name": "Synthetic Parent"}
            ),
            id="parent-game-id",
        ),
        pytest.param(
            lambda game: game["release_dates"][0].__setitem__(
                "status", {"id": 0, "name": "Full Release"}
            ),
            id="release-status-id",
        ),
        pytest.param(
            lambda game: game["release_dates"][0].__setitem__(
                "release_region", {"id": 0, "region": "Worldwide"}
            ),
            id="release-region-id",
        ),
        pytest.param(
            lambda game: game["external_games"][0].__setitem__("id", 0),
            id="external-game-id",
        ),
        pytest.param(
            lambda game: game["external_games"][0].__setitem__(
                "external_game_source", {"id": 0, "name": "Synthetic Store"}
            ),
            id="external-game-source-id",
        ),
    ],
)
def test_non_taxonomy_reference_ids_remain_positive_only(mutator: Any) -> None:
    game = _game()
    mutator(game)

    with pytest.raises(IgdbProjectionError):
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )


@pytest.mark.parametrize(
    ("alternative_names", "expected_code"),
    [
        pytest.param(
            [{"unexpected": "Synthetic Alias"}],
            "alternative_name_shape",
            id="shape",
        ),
        pytest.param(
            [{"id": 0, "name": "Synthetic Alias"}],
            "alternative_name_id",
            id="id",
        ),
        pytest.param(
            [{"id": 1}],
            "alternative_name_shape",
            id="missing-name",
        ),
    ],
)
def test_alternative_name_projection_reports_safe_stage_code(
    alternative_names: list[dict[str, Any]],
    expected_code: str,
) -> None:
    game = _game()
    game["alternative_names"] = alternative_names

    with pytest.raises(IgdbProjectionError) as captured:
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )

    assert captured.value.code == expected_code


@pytest.mark.parametrize(
    ("raw_count", "expected_public_count"),
    [(0, 0), (1, 1), (12, 12), (13, 12), (32, 12)],
)
def test_alternative_names_project_first_twelve_after_full_validation(
    raw_count: int,
    expected_public_count: int,
) -> None:
    game = _game()
    game["alternative_names"] = [
        {"id": 9_100_000 + index, "name": f"Synthetic Alias {index:02d}"}
        for index in range(raw_count)
    ]

    candidate = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]

    assert candidate.alternative_titles == tuple(
        f"Synthetic Alias {index:02d}" for index in range(expected_public_count)
    )


def test_alternative_names_deduplicate_case_insensitively_in_stable_order() -> None:
    game = _game()
    game["alternative_names"] = [
        {"id": 9_100_000, "name": "Synthetic Alias"},
        {"id": 9_100_001, "name": "SYNTHETIC ALIAS"},
        *[
            {"id": 9_100_002 + index, "name": f"Synthetic Alias {index:02d}"}
            for index in range(12)
        ],
    ]

    candidate = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]

    assert candidate.alternative_titles == (
        "Synthetic Alias",
        *(f"Synthetic Alias {index:02d}" for index in range(11)),
    )


@pytest.mark.parametrize("malformed_index", [12, 31])
def test_invalid_alias_text_after_public_position_twelve_is_disclosed(
    malformed_index: int,
) -> None:
    game = _game()
    alternative_names = [
        {"id": 9_100_000 + index, "name": f"Synthetic Alias {index:02d}"}
        for index in range(32)
    ]
    alternative_names[malformed_index]["name"] = "unsafe\u0000alias"
    game["alternative_names"] = alternative_names

    candidate = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]

    assert candidate.alternative_titles == tuple(
        f"Synthetic Alias {index:02d}" for index in range(12)
    )
    assert (
        "Some IGDB alternative names were omitted because their text was invalid."
        in candidate.ambiguity_notes
    )
    assert "unsafe" not in candidate.model_dump_json()


@pytest.mark.parametrize("malformed_index", [12, 31])
@pytest.mark.parametrize("bad_field", ["id", "shape"])
def test_alias_structural_errors_after_public_limit_still_reject(
    malformed_index: int, bad_field: str
) -> None:
    game = _game()
    aliases = [
        {"id": index + 1, "name": f"Synthetic Alias {index:02d}"} for index in range(32)
    ]
    if bad_field == "id":
        aliases[malformed_index]["id"] = 0
    else:
        aliases[malformed_index]["unexpected"] = "unsupported"
    game["alternative_names"] = aliases

    with pytest.raises(IgdbProjectionError) as captured:
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )
    assert captured.value.code == f"alternative_name_{bad_field}"


def test_alternative_names_reject_more_than_thirty_two_raw_items() -> None:
    game = _game()
    game["alternative_names"] = [
        {"id": 9_100_000 + index, "name": f"Synthetic Alias {index:02d}"}
        for index in range(33)
    ]

    with pytest.raises(IgdbProjectionError) as captured:
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )

    assert captured.value.code == "alternative_names"


@pytest.mark.parametrize(
    ("raw_count", "expected_public_count"),
    [(0, 0), (1, 1), (12, 12), (27, 12), (32, 12), (40, 12), (64, 12)],
)
def test_external_games_receive_cap_projects_first_twelve_after_full_validation(
    raw_count: int,
    expected_public_count: int,
) -> None:
    game = _game()
    game["external_games"] = _external_games(raw_count)

    candidate = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]

    assert len(candidate.external_ids) == expected_public_count
    assert [external.uid for external in candidate.external_ids] == [
        f"synthetic-external-{index:02d}" for index in range(expected_public_count)
    ]


def test_external_games_deduplicate_case_insensitively_in_stable_order() -> None:
    game = _game()
    raw_items = _external_games(38)
    raw_items.insert(
        1,
        {
            "id": 9_299_999,
            "uid": "SYNTHETIC-EXTERNAL-00",
            "name": "Synthetic Duplicate Must Not Win",
            "external_game_source": {
                "id": 9_300_002,
                "name": "synthetic registry",
            },
        },
    )
    raw_items.append(
        {
            "id": 9_299_998,
            "uid": "SYNTHETIC-EXTERNAL-00",
            "name": "Synthetic Late Duplicate Must Not Win",
            "external_game_source": {
                "id": 9_300_003,
                "name": "SYNTHETIC REGISTRY",
            },
        }
    )
    game["external_games"] = raw_items

    candidate = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]

    assert len(candidate.external_ids) == 12
    assert [external.uid for external in candidate.external_ids] == [
        f"synthetic-external-{index:02d}" for index in range(12)
    ]
    assert candidate.external_ids[0].name == "Synthetic External 00"


def test_external_games_validate_late_duplicate_before_deduplication() -> None:
    game = _game()
    raw_items = _external_games(39)
    raw_items.append(
        {
            "id": 9_299_997,
            "uid": "SYNTHETIC-EXTERNAL-00",
            "name": 123,
            "external_game_source": {
                "id": 9_300_004,
                "name": "synthetic registry",
            },
        }
    )
    game["external_games"] = raw_items

    with pytest.raises(IgdbProjectionError):
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )


@pytest.mark.parametrize(
    ("raw_count", "malformed_index", "mutator"),
    [
        pytest.param(
            27,
            12,
            lambda item: item.__setitem__("unexpected", True),
            id="unknown-key",
        ),
        pytest.param(
            40,
            39,
            lambda item: item.__setitem__("name", "unsafe\u0000name"),
            id="fortieth-row-unsafe-name",
        ),
        pytest.param(
            64,
            63,
            lambda item: item.__setitem__(
                "external_game_source", {"id": 0, "name": "Synthetic Registry"}
            ),
            id="sixty-fourth-row-non-positive-source-id",
        ),
    ],
)
def test_external_games_invalid_item_after_public_position_twelve_fails_atomically(
    raw_count: int,
    malformed_index: int,
    mutator: Any,
) -> None:
    game = _game()
    external_games = _external_games(raw_count)
    mutator(external_games[malformed_index])
    game["external_games"] = external_games

    with pytest.raises(IgdbProjectionError):
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )


def test_external_games_reject_more_than_sixty_four_raw_items() -> None:
    game = _game()
    game["external_games"] = _external_games(65)

    with pytest.raises(IgdbProjectionError):
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )


def test_diagnostic_shape_eighteen_candidates_projects_atomically() -> None:
    candidates = project_igdb_candidates(
        _diagnostic_shape_games(),
        NameIdentityRequest(mode="name", game_name="Synthetic Orbit 03"),
    )

    assert len(candidates) == 5
    by_id = {candidate.source_game_id: candidate for candidate in candidates}
    diagnosed = by_id[9_110_003]
    assert len(diagnosed.external_ids) == 12
    assert [external.uid for external in diagnosed.external_ids] == [
        f"synthetic-external-{index:02d}" for index in range(12)
    ]


@pytest.mark.parametrize("raw_count", [12, 13, 32])
def test_release_dates_receive_cap_preserves_validated_rows_in_provider_order(
    raw_count: int,
) -> None:
    game = _game()
    game["release_dates"] = _release_dates(raw_count)

    candidate = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]

    assert len(candidate.release_context.releases) == raw_count
    assert [release.human for release in candidate.release_context.releases] == [
        f"Synthetic Release {index:02d}" for index in range(raw_count)
    ]


@pytest.mark.parametrize(("raw_count", "malformed_index"), [(13, 12), (32, 31)])
def test_release_dates_validate_unpublished_late_rows_atomically(
    raw_count: int,
    malformed_index: int,
) -> None:
    game = _game()
    release_dates = _release_dates(raw_count)
    release_dates[malformed_index]["unexpected"] = "synthetic-invalid"
    game["release_dates"] = release_dates

    with pytest.raises(IgdbProjectionError):
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )


def test_release_dates_reject_more_than_thirty_two_raw_rows() -> None:
    game = _game()
    game["release_dates"] = _release_dates(33)

    with pytest.raises(IgdbProjectionError) as captured:
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )

    assert captured.value.code == "release_dates"


def test_service_projection_error_observer_receives_safe_release_code() -> None:
    game = _game()
    game["release_dates"] = _release_dates(33)
    transport = FakeIdentityTransport()
    transport.games_response = _json_response([game])
    observed: list[str] = []
    service = IdentityResolverService(
        transport,
        _CREDENTIALS,
        projection_error_observer=observed.append,
    )

    with pytest.raises(IdentityServiceError):
        asyncio.run(
            service.resolve(
                NameIdentityRequest(mode="name", game_name="Synthetic Quest")
            )
        )

    assert observed == ["release_dates"]
    assert transport.calls == ["token", "validate", "query", "revoke"]


def test_public_release_context_model_still_rejects_more_than_twelve_rows() -> None:
    releases = tuple(
        IdentityRelease(human=f"Synthetic Release {index:02d}") for index in range(13)
    )

    with pytest.raises(ValidationError):
        IdentityReleaseContext(releases=releases)


def test_localization_id_only_is_valid_without_projecting_an_empty_title() -> None:
    game = _game()
    game["game_localizations"] = [{"id": 9_800_001}]

    candidate = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]

    assert candidate.localized_titles == ()


def test_localization_region_only_is_strictly_validated_without_a_title() -> None:
    game = _game()
    game["game_localizations"] = [
        {"region": {"id": 9_800_002, "name": "Synthetic Region"}}
    ]

    candidate = project_igdb_candidates(
        [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    )[0]

    assert candidate.localized_titles == ()


@pytest.mark.parametrize(
    "name",
    [
        pytest.param(None, id="null"),
        pytest.param(1942, id="wrong-type"),
        pytest.param("", id="empty"),
        pytest.param("   ", id="whitespace-only"),
        pytest.param("unsafe\u0000title", id="unsafe-text"),
        pytest.param("x" * 301, id="scalar-cap-overflow"),
    ],
)
def test_localization_present_invalid_name_remains_fail_closed(name: Any) -> None:
    game = _game()
    game["game_localizations"] = [{"id": 9_800_003, "name": name}]

    with pytest.raises(IgdbProjectionError):
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )


def test_empty_localization_object_fails_closed() -> None:
    game = _game()
    game["game_localizations"] = [{}]

    with pytest.raises(IgdbProjectionError):
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )


@pytest.mark.parametrize("localization_id", [0, -1, True, 1.0, "1"])
def test_localization_invalid_id_fails_closed(localization_id: Any) -> None:
    game = _game()
    game["game_localizations"] = [{"id": localization_id}]

    with pytest.raises(IgdbProjectionError):
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )


@pytest.mark.parametrize(
    "region",
    [
        pytest.param(None, id="null-only"),
        pytest.param({}, id="missing-name"),
        pytest.param({"name": None}, id="invalid-name"),
        pytest.param({"unexpected": "synthetic"}, id="unexpected-key"),
    ],
)
def test_localization_malformed_region_fails_closed(region: Any) -> None:
    game = _game()
    game["game_localizations"] = [{"region": region}]

    with pytest.raises(IgdbProjectionError):
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )


def test_localization_unexpected_key_fails_closed() -> None:
    game = _game()
    game["game_localizations"] = [{"id": 9_800_004, "unexpected": "synthetic-invalid"}]

    with pytest.raises(IgdbProjectionError):
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )


def test_localizations_reject_more_than_thirty_two_raw_rows() -> None:
    game = _game()
    game["game_localizations"] = [{"id": 9_810_000 + index} for index in range(33)]

    with pytest.raises(IgdbProjectionError):
        project_igdb_candidates(
            [game], NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        )


def test_name_mode_accepts_non_target_localization_without_name() -> None:
    intended = _game(9_820_001, "Synthetic Anchor")
    non_target = _game(9_820_002, "Synthetic Detour")
    non_target["game_localizations"] = [{"id": 9_820_003}]

    candidates = project_igdb_candidates(
        [intended, non_target],
        NameIdentityRequest(mode="name", game_name="Synthetic Anchor"),
    )

    assert len(candidates) == 2
    assert [candidate.source_game_id for candidate in candidates] == [
        9_820_001,
        9_820_002,
    ]
    assert candidates[0].canonical_title == "Synthetic Anchor"
    assert candidates[1].localized_titles == ()
    assert all(candidate.requires_confirmation is True for candidate in candidates)


def test_projection_keeps_maximum_five_public_candidates() -> None:
    games = [
        _game(9_110_000 + index, f"Synthetic Candidate {index}") for index in range(6)
    ]

    candidates = project_igdb_candidates(
        games, NameIdentityRequest(mode="name", game_name="Synthetic Candidate")
    )

    assert len(candidates) == 5


def test_empty_release_metadata_never_matches_an_edition_hint() -> None:
    request = NameIdentityRequest(
        mode="name",
        game_name="Synthetic Quest",
        release_or_edition="Deluxe",
    )
    ordinary = _game(100)
    ordinary["release_dates"] = []
    deluxe = _game(200)
    deluxe["version_title"] = "Deluxe"
    deluxe["release_dates"] = []

    candidates = project_igdb_candidates([ordinary, deluxe], request)

    assert [candidate.source_game_id for candidate in candidates] == [200, 100]
    release_reason = "Release or edition hint matches provider identity metadata."
    assert release_reason in candidates[0].match_reasons
    assert release_reason not in candidates[1].match_reasons


@pytest.mark.parametrize(
    "mutator",
    [
        lambda payload: [payload[0], payload[0]],
        lambda payload: [{**payload[0], "summary": "forbidden"}],
        lambda payload: [{**payload[0], "name": "unsafe\u0000title"}],
        lambda payload: [
            {**payload[0], "release_dates": [{"status": {"status": "old"}}]}
        ],
    ],
)
def test_projection_fails_atomically_for_duplicate_forbidden_or_unsafe_items(
    mutator: Any,
) -> None:
    request = NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    with pytest.raises(IgdbProjectionError):
        project_igdb_candidates(mutator([_game()]), request)


def _request_for_mode(mode: str, game_id: int = 1942) -> IdentityResolveRequest:
    if mode == "name":
        return NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    return IgdbIdIdentityRequest(mode="igdb_id", igdb_id=game_id)


@pytest.mark.parametrize(
    ("provider_status", "expected_status"),
    [
        ("Released", "released"),
        ("Alpha", "alpha"),
        ("Beta", "beta"),
        ("Early Access", "Early Access"),
        ("Offline", "offline"),
        ("Cancelled", "cancelled"),
        ("Rumored", "rumored"),
        ("Delisted", "delisted"),
    ],
)
@pytest.mark.parametrize("mode", ["name", "igdb_id"])
def test_explicit_status_allowlist_is_exact_and_mode_invariant(
    provider_status: str,
    expected_status: str,
    mode: str,
) -> None:
    game = _game()
    game["game_status"] = {"status": provider_status}

    candidate = project_igdb_candidates(
        [game],
        _request_for_mode(mode),
    )[0]

    assert candidate.entity_status == expected_status
    assert _RELEASED_STATUS_FALLBACK_NOTE not in candidate.ambiguity_notes


@pytest.mark.parametrize(
    "provider_status",
    [
        "released",
        "RELEASED",
        "Released ",
        "early access",
        "CANCELED",
        "Canceled",
        "cancelled",
        "Cancelled ",
        "Synthetic Unknown Status",
    ],
)
def test_safe_noncanonical_or_unrecognized_explicit_status_stays_unknown(
    provider_status: str,
) -> None:
    game = _game()
    game["game_status"] = {"status": provider_status}

    candidate = project_igdb_candidates(
        [game],
        NameIdentityRequest(mode="name", game_name="Synthetic Quest"),
    )[0]

    assert candidate.entity_status == "unknown"
    assert _RELEASED_STATUS_FALLBACK_NOTE not in candidate.ambiguity_notes
    assert "Provider release status is missing or unrecognized." in (
        candidate.ambiguity_notes
    )


@pytest.mark.parametrize(
    "game_status",
    [
        {},
        {"status": None},
        {"status": 7},
        {"status": "unsafe\u0000status"},
        {"status": "Released", "unexpected": True},
        [],
    ],
)
def test_malformed_explicit_status_fails_closed_without_fallback(
    game_status: Any,
) -> None:
    valid = _game(1941, "Synthetic Valid")
    malformed = _game()
    malformed["game_status"] = game_status

    with pytest.raises(IgdbProjectionError):
        project_igdb_candidates(
            [valid, malformed],
            NameIdentityRequest(mode="name", game_name="Synthetic Quest"),
        )


@pytest.mark.parametrize("status_state", ["absent", "null"])
@pytest.mark.parametrize("mode", ["name", "igdb_id"])
def test_absent_and_null_status_use_same_bounded_fallback_with_exact_note_order(
    status_state: str,
    mode: str,
) -> None:
    game = _game()
    if status_state == "absent":
        game.pop("game_status")
    else:
        game["game_status"] = None

    candidate = project_igdb_candidates(
        [game],
        _request_for_mode(mode),
    )[0]

    assert candidate.entity_status == "released"
    assert candidate.ambiguity_notes[:3] == (
        _PROVIDER_MAIN_UNVERIFIED_NOTE,
        _RELEASED_STATUS_FALLBACK_NOTE,
        "Explicit confirmation is required before using this identity.",
    )
    assert candidate.ambiguity_notes.count(_RELEASED_STATUS_FALLBACK_NOTE) == 1
    assert "Provider release status is missing or unrecognized." not in (
        candidate.ambiguity_notes
    )


@pytest.mark.parametrize(
    ("release_dates", "first_release_date"),
    [
        (
            [
                {
                    "date": int(_EVALUATION_INSTANT) + 1,
                    "status": {"name": "Full Release"},
                }
            ],
            None,
        ),
        ([{"status": {"name": "Full Release"}, "human": "Past"}], None),
        ([{"date": 1_700_000_000, "status": {"name": "full release"}}], None),
        ([{"date": 1_700_000_000, "status": {"name": "Full Release "}}], None),
        ([{"date": 1_700_000_000, "human": "Past"}], None),
        ([], None),
        ([], 1_700_000_000),
        ([{"human": "Past"}], None),
    ],
)
def test_nonqualifying_release_history_never_infers_status(
    release_dates: list[dict[str, Any]],
    first_release_date: int | None,
) -> None:
    game = _game()
    game.pop("game_status")
    game["release_dates"] = release_dates
    game["first_release_date"] = first_release_date

    candidate = project_igdb_candidates(
        [game],
        NameIdentityRequest(mode="name", game_name="Synthetic Quest"),
    )[0]

    assert candidate.entity_status == "unknown"
    assert _RELEASED_STATUS_FALLBACK_NOTE not in candidate.ambiguity_notes


def test_release_date_equal_to_frozen_instant_qualifies() -> None:
    game = _game()
    game.pop("game_status")
    game["release_dates"] = [
        {"date": int(_EVALUATION_INSTANT), "status": {"name": "Full Release"}}
    ]

    candidate = project_igdb_candidates(
        [game],
        NameIdentityRequest(mode="name", game_name="Synthetic Quest"),
    )[0]

    assert candidate.entity_status == "released"
    assert candidate.ambiguity_notes.count(_RELEASED_STATUS_FALLBACK_NOTE) == 1


def test_explicit_status_always_wins_over_qualifying_release_history() -> None:
    unknown_game = _game(100, "Synthetic Tie")
    unknown_game["game_status"] = {"status": "Synthetic Unknown Status"}
    beta_game = _game(200, "Synthetic Tie")
    beta_game["game_status"] = {"status": "Beta"}

    candidates = project_igdb_candidates(
        [unknown_game, beta_game],
        NameIdentityRequest(mode="name", game_name="Synthetic Tie"),
    )
    by_id = {candidate.source_game_id: candidate for candidate in candidates}

    assert by_id[100].entity_status == "unknown"
    assert by_id[200].entity_status == "beta"
    assert all(
        _RELEASED_STATUS_FALLBACK_NOTE not in candidate.ambiguity_notes
        for candidate in candidates
    )


@pytest.mark.parametrize(("raw_count", "qualifying_index"), [(13, 12), (32, 31)])
def test_fallback_uses_all_validated_received_rows_beyond_old_cap(
    raw_count: int,
    qualifying_index: int,
) -> None:
    game = _game()
    game.pop("game_status")
    releases = _release_dates(raw_count)
    for release in releases:
        release["status"] = {"id": 9_700_001, "name": "Early Access"}
    releases[qualifying_index]["status"] = {
        "id": 9_700_001,
        "name": "Full Release",
    }
    game["release_dates"] = releases

    candidate = project_igdb_candidates(
        [game],
        NameIdentityRequest(mode="name", game_name="Synthetic Quest"),
    )[0]

    assert candidate.entity_status == "released"
    assert len(candidate.release_context.releases) == raw_count
    assert [release.human for release in candidate.release_context.releases] == [
        f"Synthetic Release {index:02d}" for index in range(raw_count)
    ]
    assert [r.status for r in candidate.release_context.releases] == [
        "Full Release" if i == qualifying_index else "Early Access"
        for i in range(raw_count)
    ]
    assessment = candidate.release_context.assessment
    assert assessment and assessment.windows_full == 0
    assert assessment.verdict != "supported"


def test_status_only_differences_do_not_affect_backend_ordering() -> None:
    released = _game(300, "Synthetic Tie")
    released["game_status"] = {"status": "Released"}
    beta = _game(200, "Synthetic Tie")
    beta["game_status"] = {"status": "Beta"}
    unknown = _game(100, "Synthetic Tie")
    unknown["game_status"] = {"status": "Synthetic Unknown Status"}

    candidates = project_igdb_candidates(
        [released, beta, unknown],
        NameIdentityRequest(mode="name", game_name="Synthetic Tie"),
    )

    assert [candidate.source_game_id for candidate in candidates] == [100, 200, 300]
    assert [candidate.entity_status for candidate in candidates] == [
        "unknown",
        "beta",
        "released",
    ]


@pytest.mark.parametrize("request_mode", ["name", "igdb_id"])
def test_service_freezes_utc_once_before_token_for_name_and_exact_id_modes(
    request_mode: str,
) -> None:
    events: list[str] = []

    class EventTransport(FakeIdentityTransport):
        async def acquire_app_token(
            self,
            client_id: str,
            client_secret: str,
            *,
            timeout_seconds: float,
        ) -> IdentityHttpResponse:
            events.append("token")
            return await super().acquire_app_token(
                client_id,
                client_secret,
                timeout_seconds=timeout_seconds,
            )

    def utc_clock() -> float:
        events.append("utc")
        return _EVALUATION_INSTANT

    game = _game()
    game.pop("game_status")
    transport = EventTransport()
    transport.games_response = _json_response([game])
    service = _IdentityResolverService(
        transport,
        _CREDENTIALS,
        utc_clock=utc_clock,
    )

    result = asyncio.run(service.resolve(_request_for_mode(request_mode)))

    assert events == ["utc", "token"]
    assert result.data.candidates[0].entity_status == "released"
    assert transport.calls == ["token", "validate", "query", "revoke"]


def test_service_reuses_one_frozen_utc_instant_across_candidates_and_release_rows() -> (
    None
):
    utc_calls = 0

    def utc_clock() -> float:
        nonlocal utc_calls
        utc_calls += 1
        if utc_calls > 1:
            raise AssertionError("UTC clock was read more than once")
        return _EVALUATION_INSTANT

    released = _game(100, "Synthetic Quest")
    released.pop("game_status")
    released["release_dates"] = [
        {"date": int(_EVALUATION_INSTANT) + 1, "status": {"name": "Full Release"}},
        {"date": int(_EVALUATION_INSTANT), "status": {"name": "Full Release"}},
    ]
    future = _game(200, "Synthetic Quest")
    future.pop("game_status")
    future["release_dates"] = [
        {"date": int(_EVALUATION_INSTANT) + 1, "status": {"name": "Full Release"}},
        {"date": int(_EVALUATION_INSTANT) + 2, "status": {"name": "Full Release"}},
    ]
    transport = FakeIdentityTransport()
    transport.games_response = _json_response([future, released])
    service = _IdentityResolverService(
        transport,
        _CREDENTIALS,
        utc_clock=utc_clock,
    )

    result = asyncio.run(
        service.resolve(NameIdentityRequest(mode="name", game_name="Synthetic Quest"))
    )
    by_id = {
        candidate.source_game_id: candidate for candidate in result.data.candidates
    }

    assert utc_calls == 1
    assert by_id[100].entity_status == "released"
    assert by_id[200].entity_status == "unknown"
    assert transport.calls == ["token", "validate", "query", "revoke"]


def test_service_publishes_only_after_exact_model_d_order() -> None:
    transport = FakeIdentityTransport()
    service = IdentityResolverService(transport, _CREDENTIALS)
    result = asyncio.run(
        service.resolve(NameIdentityRequest(mode="name", game_name="Synthetic Quest"))
    )
    assert transport.calls == ["token", "validate", "query", "revoke"]
    assert [candidate.source_game_id for candidate in result.data.candidates] == [1942]
    assert result.warnings == ()


def test_service_accepts_reconstructed_compatibility_shape_only_after_revoke() -> None:
    transport = FakeIdentityTransport()
    transport.games_response = _json_response(_diagnostic_shape_games())
    service = IdentityResolverService(transport, _CREDENTIALS)

    result = asyncio.run(
        service.resolve(
            NameIdentityRequest(mode="name", game_name="Synthetic Orbit 03")
        )
    )

    assert transport.calls == ["token", "validate", "query", "revoke"]
    assert transport.calls.count("query") == 1
    assert len(result.data.candidates) == 5
    by_id = {
        candidate.source_game_id: candidate for candidate in result.data.candidates
    }
    diagnosed = by_id[9_110_003]
    assert len(diagnosed.external_ids) == 12
    assert [external.uid for external in diagnosed.external_ids] == [
        f"synthetic-external-{index:02d}" for index in range(12)
    ]


def test_service_rejects_late_malformed_external_item_and_still_revokes_once() -> None:
    games = _diagnostic_shape_games()
    games[3]["external_games"][39].pop("uid")
    transport = FakeIdentityTransport()
    transport.games_response = _json_response(games)
    service = IdentityResolverService(transport, _CREDENTIALS)

    with pytest.raises(IdentityServiceError) as captured:
        asyncio.run(
            service.resolve(
                NameIdentityRequest(mode="name", game_name="Synthetic Orbit 03")
            )
        )

    assert captured.value.category == "identity_response_invalid"
    assert transport.calls == ["token", "validate", "query", "revoke"]
    assert transport.calls.count("query") == 1


@pytest.mark.parametrize(
    "scopes",
    [
        pytest.param(None, id="null"),
        pytest.param([], id="empty-array"),
        pytest.param(["synthetic:scope"], id="bounded-string-array"),
    ],
)
def test_validation_accepts_nullable_and_bounded_scope_shapes(scopes: Any) -> None:
    transport = FakeIdentityTransport()
    transport.validate_response = _json_response(
        {
            "client_id": _CREDENTIALS.client_id,
            "scopes": scopes,
            "expires_in": 3600,
        }
    )
    service = IdentityResolverService(transport, _CREDENTIALS)

    result = asyncio.run(
        service.resolve(NameIdentityRequest(mode="name", game_name="Synthetic Quest"))
    )

    assert [candidate.source_game_id for candidate in result.data.candidates] == [1942]
    assert transport.calls == ["token", "validate", "query", "revoke"]


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param(
            {"client_id": _CREDENTIALS.client_id, "expires_in": 3600},
            id="scopes-missing",
        ),
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": "",
                "expires_in": 3600,
            },
            id="scopes-empty-string",
        ),
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": "synthetic:scope",
                "expires_in": 3600,
            },
            id="scopes-string",
        ),
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": {},
                "expires_in": 3600,
            },
            id="scopes-object",
        ),
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": 0,
                "expires_in": 3600,
            },
            id="scopes-integer",
        ),
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": 1.5,
                "expires_in": 3600,
            },
            id="scopes-number",
        ),
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": True,
                "expires_in": 3600,
            },
            id="scopes-boolean",
        ),
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": [None],
                "expires_in": 3600,
            },
            id="scope-null-item",
        ),
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": [1],
                "expires_in": 3600,
            },
            id="scope-integer-item",
        ),
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": [True],
                "expires_in": 3600,
            },
            id="scope-boolean-item",
        ),
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": ["synthetic:scope"] * 33,
                "expires_in": 3600,
            },
            id="too-many-scopes",
        ),
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": [""],
                "expires_in": 3600,
            },
            id="empty-scope",
        ),
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": ["unsafe\u0000scope"],
                "expires_in": 3600,
            },
            id="unsafe-scope-control",
        ),
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": ["x" * 129],
                "expires_in": 3600,
            },
            id="scope-beyond-bound",
        ),
    ],
)
def test_validation_rejects_missing_or_malformed_scope_shapes(payload: Any) -> None:
    transport = FakeIdentityTransport()
    transport.validate_response = _json_response(payload)
    service = IdentityResolverService(transport, _CREDENTIALS)

    with pytest.raises(IdentityServiceError) as captured:
        asyncio.run(
            service.resolve(
                NameIdentityRequest(mode="name", game_name="Synthetic Quest")
            )
        )

    assert captured.value.category == "identity_response_invalid"
    assert transport.calls == ["token", "validate", "revoke"]


@pytest.mark.parametrize(
    ("payload", "expected_category"),
    [
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": [],
                "expires_in": 3600,
                "unexpected": "rejected",
            },
            "identity_response_invalid",
            id="unknown-key",
        ),
        pytest.param(
            {"client_id": _CREDENTIALS.client_id, "scopes": [], "expires_in": 0},
            "identity_authentication",
            id="zero-expiry",
        ),
        pytest.param(
            {"client_id": _CREDENTIALS.client_id, "scopes": [], "expires_in": -1},
            "identity_authentication",
            id="negative-expiry",
        ),
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": [],
                "expires_in": 1.5,
            },
            "identity_authentication",
            id="non-integer-expiry",
        ),
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": [],
                "expires_in": 3600,
                "login": "synthetic-login",
            },
            "identity_authentication",
            id="non-null-login",
        ),
        pytest.param(
            {
                "client_id": _CREDENTIALS.client_id,
                "scopes": [],
                "expires_in": 3600,
                "user_id": "synthetic-user",
            },
            "identity_authentication",
            id="non-null-user-id",
        ),
        pytest.param([], "identity_response_invalid", id="top-level-array"),
    ],
)
def test_validation_preserves_existing_fail_closed_checks(
    payload: Any,
    expected_category: str,
) -> None:
    transport = FakeIdentityTransport()
    transport.validate_response = _json_response(payload)
    service = IdentityResolverService(transport, _CREDENTIALS)

    with pytest.raises(IdentityServiceError) as captured:
        asyncio.run(
            service.resolve(
                NameIdentityRequest(mode="name", game_name="Synthetic Quest")
            )
        )

    assert captured.value.category == expected_category
    assert transport.calls == ["token", "validate", "revoke"]


def test_validation_failure_skips_query_and_revokes_once() -> None:
    transport = FakeIdentityTransport()
    transport.validate_response = _json_response(
        {"client_id": "different-client", "scopes": [], "expires_in": 3600}
    )
    service = IdentityResolverService(transport, _CREDENTIALS)
    with pytest.raises(IdentityServiceError, match="validated app token") as captured:
        asyncio.run(
            service.resolve(
                NameIdentityRequest(mode="name", game_name="Synthetic Quest")
            )
        )
    assert captured.value.category == "identity_authentication"
    assert transport.calls == ["token", "validate", "revoke"]


def test_query_failure_revokes_once_and_publishes_nothing() -> None:
    transport = FakeIdentityTransport()
    transport.games_response = _json_response([], status_code=500)
    service = IdentityResolverService(transport, _CREDENTIALS)
    with pytest.raises(IdentityServiceError) as captured:
        asyncio.run(
            service.resolve(
                NameIdentityRequest(mode="name", game_name="Synthetic Quest")
            )
        )
    assert captured.value.category == "identity_upstream"
    assert transport.calls == ["token", "validate", "query", "revoke"]


def test_malformed_http_200_token_latches_and_later_calls_are_zero() -> None:
    transport = FakeIdentityTransport()
    transport.token_response = _json_response({"access_token": _TOKEN})
    service = IdentityResolverService(transport, _CREDENTIALS)
    request = NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    with pytest.raises(IdentityServiceError) as first:
        asyncio.run(service.resolve(request))
    assert first.value.category == "identity_response_invalid"
    assert "invalid bounded token-stage response" in first.value.message
    assert "No retry was attempted" in first.value.message
    assert "Restart the backend process before another lookup" in first.value.message
    assert transport.calls == ["token"]
    with pytest.raises(IdentityServiceError) as captured:
        asyncio.run(service.resolve(request))
    assert captured.value.category == "identity_cleanup_uncertain"
    assert "token issuance or cleanup" in captured.value.message
    assert "Restart the backend process before another lookup" in captured.value.message
    assert "Restart does not prove" in captured.value.message
    assert transport.calls == ["token"]


@pytest.mark.parametrize("status_code", [400, 401, 403])
def test_definitive_token_rejection_does_not_latch_or_retry(
    status_code: int,
) -> None:
    transport = FakeIdentityTransport()
    transport.token_response = _json_response({}, status_code=status_code)
    service = IdentityResolverService(transport, _CREDENTIALS)
    request = NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    for expected_calls in (1, 2):
        with pytest.raises(IdentityServiceError) as captured:
            asyncio.run(service.resolve(request))
        assert captured.value.category == "identity_authentication"
        assert "rejected" in captured.value.message
        assert "network" not in captured.value.message.casefold()
        assert transport.calls == ["token"] * expected_calls


def test_revoke_failure_latches_and_discards_successful_query() -> None:
    transport = FakeIdentityTransport()
    transport.revoke_response = _revoke_response(status_code=503)
    service = IdentityResolverService(transport, _CREDENTIALS)
    request = NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    with pytest.raises(IdentityServiceError) as captured:
        asyncio.run(service.resolve(request))
    assert captured.value.category == "identity_cleanup_uncertain"
    assert transport.calls == ["token", "validate", "query", "revoke"]
    with pytest.raises(IdentityServiceError):
        asyncio.run(service.resolve(request))
    assert transport.calls == ["token", "validate", "query", "revoke"]


def test_cancellation_after_token_attempts_one_revoke_and_re_raises() -> None:
    transport = FakeIdentityTransport()
    transport.query_error = asyncio.CancelledError()
    service = IdentityResolverService(transport, _CREDENTIALS)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(
            service.resolve(
                NameIdentityRequest(mode="name", game_name="Synthetic Quest")
            )
        )
    assert transport.calls == ["token", "validate", "query", "revoke"]


def test_cancellation_during_revoke_shields_one_cleanup_before_re_raising() -> None:
    class BlockingRevokeTransport(FakeIdentityTransport):
        def __init__(self) -> None:
            super().__init__()
            self.revoke_started = asyncio.Event()
            self.allow_revoke = asyncio.Event()

        async def revoke_app_token(
            self,
            client_id: str,
            token: str,
            *,
            timeout_seconds: float,
        ) -> IdentityHttpResponse:
            assert client_id == _CREDENTIALS.client_id
            assert token == _TOKEN
            assert 0 < timeout_seconds <= 4
            self.calls.append("revoke")
            self.revoke_started.set()
            await self.allow_revoke.wait()
            return self.revoke_response

    async def scenario() -> None:
        transport = BlockingRevokeTransport()
        service = IdentityResolverService(transport, _CREDENTIALS)
        request = NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        task = asyncio.create_task(service.resolve(request))
        await transport.revoke_started.wait()
        task.cancel()
        await asyncio.sleep(0)
        transport.allow_revoke.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert transport.calls == ["token", "validate", "query", "revoke"]

        result = await service.resolve(request)
        assert result.data.candidates[0].source_game_id == 1942
        assert transport.calls == [
            "token",
            "validate",
            "query",
            "revoke",
            "token",
            "validate",
            "query",
            "revoke",
        ]

    asyncio.run(scenario())


def test_projection_failure_revokes_once_and_publishes_nothing() -> None:
    transport = FakeIdentityTransport()
    transport.games_response = _json_response([{**_game(), "summary": "forbidden"}])
    service = IdentityResolverService(transport, _CREDENTIALS)
    with pytest.raises(IdentityServiceError) as captured:
        asyncio.run(
            service.resolve(
                NameIdentityRequest(mode="name", game_name="Synthetic Quest")
            )
        )
    assert captured.value.category == "identity_response_invalid"
    assert transport.calls == ["token", "validate", "query", "revoke"]


def test_token_timeout_latches_and_later_lookup_makes_zero_calls() -> None:
    transport = FakeIdentityTransport()
    transport.token_error = IdentityTransportTimeoutError()
    service = IdentityResolverService(transport, _CREDENTIALS)
    request = NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    with pytest.raises(IdentityServiceError) as captured:
        asyncio.run(service.resolve(request))
    assert captured.value.category == "identity_timeout"
    assert "trusted token issuance result" in captured.value.message
    assert "No retry was attempted" in captured.value.message
    assert "Restart the backend process before another lookup" in captured.value.message
    assert "Restart does not prove" in captured.value.message
    assert transport.calls == ["token"]
    with pytest.raises(IdentityServiceError) as latched:
        asyncio.run(service.resolve(request))
    assert latched.value.category == "identity_cleanup_uncertain"
    assert "token issuance or cleanup" in latched.value.message
    assert transport.calls == ["token"]


@pytest.mark.parametrize(
    ("transport_error", "expected_category", "message_fragment"),
    [
        (
            IdentityTransportUpstreamError(),
            "identity_upstream",
            "trusted upstream token issuance response",
        ),
        (
            IdentityTransportResponseInvalidError(),
            "identity_response_invalid",
            "invalid bounded token-stage response",
        ),
    ],
)
def test_token_transport_uncertainty_is_typed_latched_and_restart_scoped(
    transport_error: BaseException,
    expected_category: str,
    message_fragment: str,
) -> None:
    transport = FakeIdentityTransport()
    transport.token_error = transport_error
    service = IdentityResolverService(transport, _CREDENTIALS)
    request = NameIdentityRequest(mode="name", game_name="Synthetic Quest")

    with pytest.raises(IdentityServiceError) as first:
        asyncio.run(service.resolve(request))
    assert first.value.category == expected_category
    assert message_fragment in first.value.message
    assert "No retry was attempted" in first.value.message
    assert "Restart the backend process before another lookup" in first.value.message
    assert "Restart does not prove" in first.value.message
    assert "synthetic-secret" not in str(first.value)
    assert _TOKEN not in str(first.value)
    assert transport.calls == ["token"]

    with pytest.raises(IdentityServiceError) as latched:
        asyncio.run(service.resolve(request))
    assert latched.value.category == "identity_cleanup_uncertain"
    assert "token issuance or cleanup" in latched.value.message
    assert transport.calls == ["token"]

    restarted_transport = FakeIdentityTransport()
    restarted_service = IdentityResolverService(restarted_transport, _CREDENTIALS)
    restarted = asyncio.run(restarted_service.resolve(request))
    assert restarted.data.candidates
    assert restarted_transport.calls == ["token", "validate", "query", "revoke"]


def test_revoke_timeout_discards_candidates_and_latches() -> None:
    transport = FakeIdentityTransport()
    transport.revoke_error = IdentityTransportTimeoutError()
    service = IdentityResolverService(transport, _CREDENTIALS)
    request = NameIdentityRequest(mode="name", game_name="Synthetic Quest")
    with pytest.raises(IdentityServiceError) as captured:
        asyncio.run(service.resolve(request))
    assert captured.value.category == "identity_cleanup_uncertain"
    assert transport.calls == ["token", "validate", "query", "revoke"]
    with pytest.raises(IdentityServiceError):
        asyncio.run(service.resolve(request))
    assert transport.calls == ["token", "validate", "query", "revoke"]


def test_unexpected_token_transport_failure_latches_and_blocks_later_calls() -> None:
    transport = FakeIdentityTransport()
    transport.token_error = RuntimeError("synthetic transport detail")
    service = IdentityResolverService(transport, _CREDENTIALS)
    request = NameIdentityRequest(mode="name", game_name="Synthetic Quest")

    with pytest.raises(IdentityServiceError) as captured:
        asyncio.run(service.resolve(request))

    assert captured.value.category == "identity_upstream"
    assert "No retry was attempted" in captured.value.message
    assert "Restart the backend process before another lookup" in captured.value.message
    assert "synthetic transport detail" not in str(captured.value)
    assert transport.calls == ["token"]
    with pytest.raises(IdentityServiceError) as latched:
        asyncio.run(service.resolve(request))
    assert latched.value.category == "identity_cleanup_uncertain"
    assert transport.calls == ["token"]


def test_unexpected_revoke_transport_failure_latches_and_discards_candidates() -> None:
    transport = FakeIdentityTransport()
    transport.revoke_error = RuntimeError("synthetic cleanup detail")
    service = IdentityResolverService(transport, _CREDENTIALS)
    request = NameIdentityRequest(mode="name", game_name="Synthetic Quest")

    with pytest.raises(IdentityServiceError) as captured:
        asyncio.run(service.resolve(request))

    assert captured.value.category == "identity_cleanup_uncertain"
    assert "synthetic cleanup detail" not in str(captured.value)
    assert transport.calls == ["token", "validate", "query", "revoke"]
    with pytest.raises(IdentityServiceError):
        asyncio.run(service.resolve(request))
    assert transport.calls == ["token", "validate", "query", "revoke"]


def test_busy_lookup_fails_immediately_with_zero_additional_calls() -> None:
    class BlockingTokenTransport(FakeIdentityTransport):
        def __init__(self) -> None:
            super().__init__()
            self.token_started = asyncio.Event()
            self.allow_token = asyncio.Event()

        async def acquire_app_token(
            self,
            client_id: str,
            client_secret: str,
            *,
            timeout_seconds: float,
        ) -> IdentityHttpResponse:
            assert client_id == _CREDENTIALS.client_id
            assert client_secret == _CREDENTIALS.client_secret
            self.stage_timeouts.append(("token", timeout_seconds))
            self.calls.append("token")
            self.token_started.set()
            await self.allow_token.wait()
            return self.token_response

    async def scenario() -> None:
        transport = BlockingTokenTransport()
        service = IdentityResolverService(transport, _CREDENTIALS)
        request = NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        active = asyncio.create_task(service.resolve(request))
        await transport.token_started.wait()
        with pytest.raises(IdentityServiceError) as captured:
            await service.resolve(request)
        assert captured.value.category == "identity_busy"
        assert transport.calls == ["token"]
        transport.allow_token.set()
        result = await active
        assert result.data.candidates[0].source_game_id == 1942
        assert transport.calls == ["token", "validate", "query", "revoke"]

    asyncio.run(scenario())


def test_cancellation_before_coroutine_start_makes_zero_calls() -> None:
    async def scenario() -> None:
        transport = FakeIdentityTransport()
        service = IdentityResolverService(transport, _CREDENTIALS)
        task = asyncio.create_task(
            service.resolve(
                NameIdentityRequest(mode="name", game_name="Synthetic Quest")
            )
        )
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert transport.calls == []

    asyncio.run(scenario())


def test_cancellation_during_token_acquisition_latches_uncertainty() -> None:
    class BlockingTokenTransport(FakeIdentityTransport):
        def __init__(self) -> None:
            super().__init__()
            self.token_started = asyncio.Event()
            self.never_complete = asyncio.Event()

        async def acquire_app_token(
            self,
            client_id: str,
            client_secret: str,
            *,
            timeout_seconds: float,
        ) -> IdentityHttpResponse:
            assert client_id == _CREDENTIALS.client_id
            assert client_secret == _CREDENTIALS.client_secret
            self.calls.append("token")
            self.token_started.set()
            await self.never_complete.wait()
            return self.token_response

    async def scenario() -> None:
        transport = BlockingTokenTransport()
        service = IdentityResolverService(transport, _CREDENTIALS)
        request = NameIdentityRequest(mode="name", game_name="Synthetic Quest")
        task = asyncio.create_task(service.resolve(request))
        await transport.token_started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert transport.calls == ["token"]
        with pytest.raises(IdentityServiceError) as captured:
            await service.resolve(request)
        assert captured.value.category == "identity_cleanup_uncertain"
        assert transport.calls == ["token"]

    asyncio.run(scenario())


def test_monotonic_overall_deadline_reduces_later_stage_timeouts() -> None:
    transport = FakeIdentityTransport()
    game = _game()
    game.pop("game_status")
    transport.games_response = _json_response([game])
    clock_values = iter((0.0, 0.0, 17.0, 17.5, 18.0))
    service = IdentityResolverService(
        transport,
        _CREDENTIALS,
        clock=lambda: next(clock_values),
    )
    result = asyncio.run(
        service.resolve(NameIdentityRequest(mode="name", game_name="Synthetic Quest"))
    )
    assert result.data.candidates[0].entity_status == "released"
    assert transport.stage_timeouts == [
        ("token", 4.0),
        ("validate", 3.0),
        ("query", 2.5),
        ("revoke", 2.0),
    ]


def test_clean_no_match_is_a_success_warning_after_revoke() -> None:
    transport = FakeIdentityTransport()
    transport.games_response = _json_response([])
    service = IdentityResolverService(transport, _CREDENTIALS)
    result = asyncio.run(
        service.resolve(NameIdentityRequest(mode="name", game_name="Nothing Here"))
    )
    assert transport.calls == ["token", "validate", "query", "revoke"]
    assert result.data.candidates == ()
    assert [warning.category for warning in result.warnings] == ["identity_no_matches"]


def test_credentials_and_token_are_not_exposed_by_repr_or_errors() -> None:
    credentials = IdentityCredentials(
        client_id="visible-client-id",
        client_secret="do-not-display-secret",
    )
    assert "do-not-display-secret" not in repr(credentials)
    error = IdentityServiceError("identity_authentication", "safe", 502)
    assert "do-not-display-secret" not in repr(error)
    assert _TOKEN not in repr(error)
