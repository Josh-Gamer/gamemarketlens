from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import UTC, datetime
from typing import Any

import pytest

from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.research_reports.joint_metadata_originals import _igdb_original
from game_market_intel.sources.competitive_snapshots import CompetitiveProfileContent
from game_market_intel.sources.igdb_competitive_profile import (
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.sources.igdb_game_profile import (
    IGDB_GAME_PROFILE_FIELDS,
    IgdbGameProfileProjectionError,
    IgdbGameProfileSourceAdapter,
    IgdbGameProfileSourceError,
    IgdbGameProfileSourceService,
    project_igdb_game_profile,
)

_NOW = datetime(2026, 8, 2, 0, 0, tzinfo=UTC)
_CREDENTIALS = IdentityCredentials("synthetic-client", "synthetic-secret")


def _response(payload: Any, status: int = 200) -> IdentityHttpResponse:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return IdentityHttpResponse(status, "application/json", str(len(body)), body)


def _revoke(status: int = 200) -> IdentityHttpResponse:
    return IdentityHttpResponse(status, None, "0", b"")


def _game() -> dict[str, Any]:
    return {
        "id": 1942,
        "name": "Synthetic Quest",
        "url": "https://www.igdb.com/games/synthetic-quest",
        "summary": "A bounded synthetic profile.",
        "storyline": "A synthetic storyline.",
        "genres": [{"id": 1, "name": "Adventure"}],
        "game_modes": [{"name": "Single player"}],
        "themes": [{"name": "Fantasy"}],
        "player_perspectives": [{"name": "Third person"}],
        "game_type": {"id": 0, "type": "Main Game"},
        "game_status": {"id": 0, "status": "Released"},
        "version_parent": None,
        "version_title": None,
        "parent_game": None,
        "involved_companies": [
            {"developer": True, "publisher": False, "company": {"name": "Dev"}},
            {"developer": False, "publisher": True, "company": {"name": "Pub"}},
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
    }


class FakeTransport:
    def __init__(self, game_payload: Any, *, revoke_status: int = 200) -> None:
        self.game_payload = game_payload
        self.revoke_status = revoke_status
        self.calls: list[tuple[str, object]] = []

    async def acquire_app_token(
        self,
        client_id: str,
        client_secret: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        self.calls.append(("token", (client_id, client_secret, timeout_seconds)))
        return _response(
            {
                "access_token": "synthetic-token",
                "expires_in": 3600,
                "token_type": "bearer",
            }
        )

    async def validate_app_token(
        self,
        token: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        self.calls.append(("validate", (token, timeout_seconds)))
        return _response(
            {"client_id": "synthetic-client", "scopes": [], "expires_in": 3500}
        )

    async def query_games(
        self,
        client_id: str,
        token: str,
        query: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        self.calls.append(("games", query))
        return _response(self.game_payload)

    async def revoke_app_token(
        self,
        client_id: str,
        token: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        self.calls.append(("revoke", (client_id, token, timeout_seconds)))
        return _revoke(self.revoke_status)


def test_adapter_uses_the_exact_one_game_query_and_projects_one_bounded_source() -> (
    None
):
    adapter = IgdbGameProfileSourceAdapter()
    assert adapter.build_query(1942) == (
        f"where id = 1942;\nfields {IGDB_GAME_PROFILE_FIELDS};\nlimit 1;"
    )
    assert hashlib.sha256(IGDB_GAME_PROFILE_FIELDS.encode("utf-8")).hexdigest() == (
        "067045386a9b970d95a4edad6809573470bfebb6d291382e9d5267e5ef756af4"
    )

    profile = adapter.project([_game()], 1942, retrieved_at=_NOW)

    assert profile.source_game_id == 1942
    assert profile.title == "Synthetic Quest"
    assert profile.canonical_url == "https://www.igdb.com/games/synthetic-quest"
    content = json.loads(profile.content_text)
    assert content["developers"] == ["Dev"]
    assert content["publishers"] == ["Pub"]
    assert content["source_game_id"] == 1942
    assert len(profile.content_text) <= 8_000
    assert "release_assessment" not in content


def test_size_limited_original_preserves_decisive_rows_and_compact_readback() -> None:
    game = _game()
    pc = {"name": "PC (Microsoft Windows)"}
    game.update(platforms=[pc], summary="界" * 2000, storyline="語" * 2000)
    rows = [
        {"date": 1_700_000_000 + i, "platform": {"name": "Linux"}, "human": "x" * 50}
        for i in range(32)
    ]
    rows[19] = dict(rows[19], platform=pc, status={"name": "Full Release"})
    rows[31] = dict(rows[31], platform=pc, status={"name": "Early Access"})
    game["release_dates"] = rows
    profile = project_igdb_game_profile([game], 1942, retrieved_at=_NOW)
    result = profile.release_assessment
    assert result is not None and result.coverage == "limited"
    assert result.verdict == "conflict" and result.conflicts == result.windows_full == 1
    assert 12 < result.retained < result.checked == 32
    saved = profile.structured_projection
    assert len(saved.release_dates) == result.retained
    assert [row[4] for row in saved.release_dates if row[2] == pc["name"]] == [
        "Full Release",
        "Early Access",
    ]
    assert [row[0] for row in saved.release_dates] == sorted(
        row[0] for row in saved.release_dates if row[0] is not None
    )
    assert len(profile.content_text) <= 8000
    assert len(profile.content_text.encode()) <= 32000
    assert len(json.dumps(saved.canonical_dict(), ensure_ascii=False)) > 8000
    assert _igdb_original(saved, _NOW).content_text == profile.content_text
    assert "conflicts 1" in saved.projection_limitations[-1]


@pytest.mark.parametrize("count", [32, 33])
def test_release_rows_validate_late_and_over_limit_inputs(count: int) -> None:
    game = _game()
    rows = [{"date": 1_700_000_000} for _ in range(count)]
    if count == 32:
        rows[-1]["unexpected"] = 1
    game["release_dates"] = rows
    with pytest.raises(IgdbGameProfileProjectionError):
        project_igdb_game_profile([game], 1942, retrieved_at=_NOW)


@pytest.mark.parametrize("count", [12, 32])
def test_retained_competitive_profile_binds_assessment_and_legacy_limit(
    count: int,
) -> None:
    game = _game()
    game["release_dates"] = game["release_dates"] * count
    profile = IgdbCompetitiveProfileAdapter().project([game], 1942, retrieved_at=_NOW)
    body = profile.competitive_content()
    assert "release_assessment" in body
    saved = CompetitiveProfileContent.model_validate_json(json.dumps(body))
    assert saved.release_assessment == profile.release_assessment
    assert len(saved.profile.release_dates) == count
    assert saved.sha256 == profile.competitive_sha256

    altered = json.loads(saved.model_dump_json())
    altered["profile"]["release_dates"].pop()
    with pytest.raises(ValueError, match="Mismatched release"):
        CompetitiveProfileContent.model_validate_json(json.dumps(altered))

    del body["release_assessment"]
    if count == 32:
        with pytest.raises(ValueError, match="Legacy profile"):
            CompetitiveProfileContent.model_validate_json(json.dumps(body))
    else:
        old = CompetitiveProfileContent.model_validate_json(json.dumps(body))
        assert "release_assessment" not in old.model_dump()
        wire = json.dumps(
            body, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        assert old.sha256 == hashlib.sha256(wire.encode()).hexdigest()


@pytest.mark.parametrize("field", ["summary", "storyline"])
@pytest.mark.parametrize(
    ("received", "projected"),
    [
        ("First paragraph.\nSecond paragraph.", "First paragraph.\nSecond paragraph."),
        (
            "First paragraph.\r\nSecond paragraph.",
            "First paragraph.\nSecond paragraph.",
        ),
        ("First paragraph.\rSecond paragraph.", "First paragraph.\nSecond paragraph."),
        ("Cafe\u0301.\nSecond paragraph.", "Caf\u00e9.\nSecond paragraph."),
    ],
)
def test_long_text_accepts_and_canonicalizes_paragraph_line_breaks(
    field: str,
    received: str,
    projected: str,
) -> None:
    game = _game()
    game[field] = received

    profile = project_igdb_game_profile([game], 1942, retrieved_at=_NOW)

    assert getattr(profile.structured_projection, field) == projected
    assert json.loads(profile.content_text)[field] == projected
    assert "\r" not in profile.content_text
    assert "\\n" in profile.content_text
    assert "\n" not in profile.content_text


@pytest.mark.parametrize("field", ["summary", "storyline"])
@pytest.mark.parametrize(
    "unsafe",
    ["\x00", "\t", "\x01", "\x1f", "\x7f", "\ud800"],
)
def test_long_text_still_rejects_non_line_break_controls_and_surrogates(
    field: str,
    unsafe: str,
) -> None:
    game = _game()
    game[field] = f"First paragraph.{unsafe}Second paragraph."

    with pytest.raises(IgdbGameProfileProjectionError):
        project_igdb_game_profile([game], 1942, retrieved_at=_NOW)


@pytest.mark.parametrize("field", ["summary", "storyline"])
def test_long_text_rejects_empty_content_after_line_break_normalization(
    field: str,
) -> None:
    game = _game()
    game[field] = "\r\n\r\n"

    with pytest.raises(IgdbGameProfileProjectionError):
        project_igdb_game_profile([game], 1942, retrieved_at=_NOW)


@pytest.mark.parametrize("field", ["summary", "storyline"])
def test_long_text_retains_receive_and_projection_bounds(field: str) -> None:
    game = _game()
    game[field] = "\U0001f600" * 6_000

    profile = project_igdb_game_profile([game], 1942, retrieved_at=_NOW)

    assert getattr(profile.structured_projection, field) == "\U0001f600" * 2_000
    event = next(
        item
        for item in profile.limitation_events
        if item.kind == "long_text_truncated" and item.field == field
    )
    assert event.received_scalars == 6_000
    assert event.projected_scalars == 2_000

    game[field] = "x" * 6_001
    with pytest.raises(IgdbGameProfileProjectionError):
        project_igdb_game_profile([game], 1942, retrieved_at=_NOW)


@pytest.mark.parametrize(
    ("field", "label_field", "label"),
    [
        ("game_type", "type", "Main Game"),
        ("game_status", "status", "Released"),
    ],
)
def test_taxonomy_reference_id_accepts_zero_positive_absent_and_null_without_projection(
    field: str,
    label_field: str,
    label: str,
) -> None:
    projected_contents: list[str] = []
    for taxonomy in (
        {label_field: label},
        {"id": 0, label_field: label},
        {"id": 27, label_field: label},
    ):
        game = _game()
        game[field] = taxonomy
        content_text = project_igdb_game_profile(
            [game], 1942, retrieved_at=_NOW
        ).content_text
        content = json.loads(content_text)
        assert content[field] == label
        assert content_text == json.dumps(
            content,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
            sort_keys=True,
        )
        assert len(content_text) <= 8_000
        assert len(content_text.encode("utf-8")) <= 32_000
        projected_contents.append(content_text)

    assert len(set(projected_contents)) == 1

    game = _game()
    game[field] = None
    content = json.loads(
        project_igdb_game_profile([game], 1942, retrieved_at=_NOW).content_text
    )
    assert content[field] is None


@pytest.mark.parametrize(
    ("field", "label_field", "label"),
    [
        ("game_type", "type", "Main Game"),
        ("game_status", "status", "Released"),
    ],
)
@pytest.mark.parametrize("reference_id", [-1, True, False, 1.0, "0", "1"])
def test_taxonomy_reference_id_rejects_non_integer_or_negative_values(
    field: str,
    label_field: str,
    label: str,
    reference_id: Any,
) -> None:
    game = _game()
    game[field] = {"id": reference_id, label_field: label}

    with pytest.raises(IgdbGameProfileProjectionError):
        project_igdb_game_profile([game], 1942, retrieved_at=_NOW)


@pytest.mark.parametrize(
    ("field", "label_field", "label"),
    [
        ("game_type", "type", "Main Game"),
        ("game_status", "status", "Released"),
    ],
)
@pytest.mark.parametrize(
    "invalid_kind",
    [
        "missing_text",
        "unknown_key",
        "non_mapping",
        "empty_text",
        "whitespace_text",
        "unsafe_control",
        "scalar_bound",
        "utf8_bound",
    ],
)
def test_taxonomy_reference_rejects_malformed_shape_or_text(
    field: str,
    label_field: str,
    label: str,
    invalid_kind: str,
) -> None:
    invalid_taxonomies: dict[str, Any] = {
        "missing_text": {"id": 0},
        "unknown_key": {"id": 0, label_field: label, "unexpected": "value"},
        "non_mapping": label,
        "empty_text": {"id": 0, label_field: ""},
        "whitespace_text": {"id": 0, label_field: "   "},
        "unsafe_control": {"id": 0, label_field: f"{label}\x00"},
        "scalar_bound": {"id": 0, label_field: "x" * 201},
        "utf8_bound": {"id": 0, label_field: "\U0001f600" * 201},
    }
    game = _game()
    game[field] = invalid_taxonomies[invalid_kind]

    with pytest.raises(IgdbGameProfileProjectionError):
        project_igdb_game_profile([game], 1942, retrieved_at=_NOW)


@pytest.mark.parametrize(
    "ordinary_id_location",
    [
        "version_parent",
        "list_resource",
        "involved_company_row",
        "release_row",
        "release_platform",
        "release_region",
        "release_status",
    ],
)
def test_zero_remains_invalid_for_every_ordinary_id_family(
    ordinary_id_location: str,
) -> None:
    game = _game()
    if ordinary_id_location == "version_parent":
        game["version_parent"] = {"id": 0, "name": "Synthetic Parent"}
    elif ordinary_id_location == "list_resource":
        game["genres"][0]["id"] = 0
    elif ordinary_id_location == "involved_company_row":
        game["involved_companies"][0]["id"] = 0
    elif ordinary_id_location == "release_row":
        game["release_dates"][0]["id"] = 0
    elif ordinary_id_location == "release_platform":
        game["release_dates"][0]["platform"]["id"] = 0
    elif ordinary_id_location == "release_region":
        game["release_dates"][0]["release_region"]["id"] = 0
    elif ordinary_id_location == "release_status":
        game["release_dates"][0]["status"]["id"] = 0
    else:
        raise AssertionError("unknown ordinary ID test location")

    with pytest.raises(IgdbGameProfileProjectionError):
        project_igdb_game_profile([game], 1942, retrieved_at=_NOW)


@pytest.mark.parametrize(
    "payload",
    [
        [],
        [_game(), _game()],
        [{**_game(), "id": 1943}],
        [{**_game(), "unexpected": "value"}],
        [{**_game(), "url": "http://www.igdb.com/games/synthetic-quest"}],
        [{**_game(), "url": "https://igdb.com/games/synthetic-quest"}],
        [{**_game(), "url": "https://www.igdb.com/games/synthetic-quest?q=1"}],
        [{**_game(), "genres": [{"name": str(index)} for index in range(33)]}],
    ],
)
def test_projection_fails_closed_for_wrong_count_id_shape_url_or_nested_bound(
    payload: Any,
) -> None:
    with pytest.raises(IgdbGameProfileProjectionError):
        project_igdb_game_profile(payload, 1942, retrieved_at=_NOW)


def test_source_service_calls_token_validate_one_games_and_revoke_in_order() -> None:
    transport = FakeTransport([_game()])
    service = IgdbGameProfileSourceService(
        transport,
        _CREDENTIALS,
        utc_clock=lambda: _NOW,
    )

    profile = asyncio.run(service.acquire(1942))

    assert profile.source_game_id == 1942
    assert [stage for stage, _ in transport.calls] == [
        "token",
        "validate",
        "games",
        "revoke",
    ]
    assert transport.calls[2][1] == (
        f"where id = 1942;\nfields {IGDB_GAME_PROFILE_FIELDS};\nlimit 1;"
    )


def test_cleanup_failure_suppresses_source_publication_and_latches_service() -> None:
    transport = FakeTransport([_game()], revoke_status=500)
    service = IgdbGameProfileSourceService(transport, _CREDENTIALS)

    with pytest.raises(IgdbGameProfileSourceError) as first:
        asyncio.run(service.acquire(1942))
    assert first.value.category == "identity_cleanup_uncertain"
    assert [stage for stage, _ in transport.calls] == [
        "token",
        "validate",
        "games",
        "revoke",
    ]

    with pytest.raises(IgdbGameProfileSourceError) as second:
        asyncio.run(service.acquire(1942))
    assert second.value.category == "identity_cleanup_uncertain"
    assert len(transport.calls) == 4
