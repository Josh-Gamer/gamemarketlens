from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from typing import Any

import pytest

from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.identity.transport import IdentityHttpResponse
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
        "game_type": {"type": "Main Game"},
        "game_status": {"status": "Released"},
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

    profile = adapter.project([_game()], 1942, retrieved_at=_NOW)

    assert profile.source_game_id == 1942
    assert profile.title == "Synthetic Quest"
    assert profile.canonical_url == "https://www.igdb.com/games/synthetic-quest"
    content = json.loads(profile.content_text)
    assert content["developers"] == ["Dev"]
    assert content["publishers"] == ["Pub"]
    assert content["source_game_id"] == 1942
    assert len(profile.content_text) <= 8_000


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
