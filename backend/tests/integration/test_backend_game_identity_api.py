from __future__ import annotations

import json
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from pydantic import SecretStr

from game_market_intel.api.app import create_app
from game_market_intel.config import AppSettings
from game_market_intel.identity.igdb import IGDB_FIELDS
from game_market_intel.identity.service import (
    IdentityCredentials,
    IdentityResolverService,
)
from game_market_intel.identity.transport import IdentityHttpResponse

_IDENTITY_PATH = "/api/game-identities/resolve"
_CLIENT_ID = "synthetic-client"
_SECRET = "synthetic-private-secret"
_TOKEN = "synthetic-app-token"
_EVALUATION_INSTANT = 1_800_000_000.0
_RELEASED_STATUS_FALLBACK_NOTE = (
    "IGDB did not supply a recognized game-level status; a dated Full Release "
    "record at or before the resolve operation's frozen UTC evaluation instant "
    "supports released status."
)
_MAIN_GAME_NOTE = (
    "IGDB labels this record as Main Game, but product-semantic base-game status "
    "is not independently established."
)
_MAIN_GAME_CONFLICT_NOTE = (
    "IGDB labels this record as Main Game, but provider-supplied version or parent "
    "metadata conflicts with publishing it as a base game."
)


def _json_response(payload: Any, status_code: int = 200) -> IdentityHttpResponse:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return IdentityHttpResponse(
        status_code=status_code,
        content_type="application/json",
        content_length=str(len(body)),
        body=body,
    )


def _external_games(count: int) -> list[dict[str, Any]]:
    return [
        {
            "id": 9_500_000 + index,
            "uid": f"synthetic-api-external-{index:02d}",
            "name": f"Synthetic API External {index:02d}",
            "external_game_source": {
                "id": 9_600_001,
                "name": "Synthetic API Registry",
            },
        }
        for index in range(count)
    ]


def _compatibility_games_payload() -> list[dict[str, Any]]:
    return [
        {
            "id": 9_400_001,
            "name": "Synthetic Meridian",
            "slug": "synthetic-private-provider-slug",
            "game_type": {"id": 0, "type": "Main Game"},
            "game_status": {"id": 0, "status": "Released"},
            "external_games": _external_games(40),
        },
        {
            "id": 9_400_002,
            "name": "Synthetic Meridian Edition",
            "game_type": {"id": 14, "type": "Edition"},
            "game_status": {"id": 3, "status": "Early Access"},
        },
    ]


def _release_dates(count: int) -> list[dict[str, Any]]:
    return [
        {
            "id": 9_700_000 + index,
            "date": 1_700_000_000 + index,
            "human": f"Synthetic API Release {index:02d}",
            "platform": {"id": 9_710_001, "name": "Synthetic API Platform"},
            "release_region": {"id": 9_720_001, "region": "Worldwide"},
            "status": {"id": 9_730_001, "name": "Full Release"},
        }
        for index in range(count)
    ]


def _nested_compatibility_games_payload() -> list[dict[str, Any]]:
    return [
        {
            "id": 9_740_001,
            "name": "Synthetic Horizon",
            "slug": "synthetic-nested-provider-only-slug",
            "release_dates": _release_dates(13),
        },
        {
            "id": 9_740_002,
            "name": "Synthetic Sidetrack",
            "game_localizations": [{"id": 9_740_003}],
        },
    ]


class CountingTransport:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.token_response = _json_response(
            {"access_token": _TOKEN, "expires_in": 3600, "token_type": "bearer"}
        )
        self.games_payload: list[dict[str, Any]] = [
            {
                "id": 1942,
                "name": "Synthetic Quest",
                "slug": "synthetic-quest",
                "game_type": {"type": "Main Game"},
                "game_status": {"status": "Released"},
                "platforms": [{"name": "PC"}],
                "release_dates": [
                    {
                        "human": "2026",
                        "release_region": {"region": "Worldwide"},
                        "status": {"name": "Full Release"},
                    }
                ],
            }
        ]

    async def acquire_app_token(
        self,
        client_id: str,
        client_secret: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        assert client_id == _CLIENT_ID
        assert client_secret == _SECRET
        self.calls.append("token")
        return self.token_response

    async def validate_app_token(
        self,
        token: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        assert token == _TOKEN
        self.calls.append("validate")
        return _json_response(
            {"client_id": _CLIENT_ID, "scopes": None, "expires_in": 3600}
        )

    async def query_games(
        self,
        client_id: str,
        token: str,
        query: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        assert client_id == _CLIENT_ID
        assert token == _TOKEN
        assert query.count(f"fields {IGDB_FIELDS};") == 1
        assert query.count("release_dates.status.name") == 1
        self.calls.append("query")
        return _json_response(self.games_payload)

    async def revoke_app_token(
        self,
        client_id: str,
        token: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        assert client_id == _CLIENT_ID
        assert token == _TOKEN
        self.calls.append("revoke")
        return IdentityHttpResponse(200, None, "0", b"")


def _configured_client(transport: CountingTransport) -> TestClient:
    settings = AppSettings(
        provider="mock",
        igdb_client_id=_CLIENT_ID,
        igdb_client_secret=SecretStr(_SECRET),
    )
    identity_service = IdentityResolverService(
        transport,
        IdentityCredentials(client_id=_CLIENT_ID, client_secret=_SECRET),
        utc_clock=lambda: _EVALUATION_INSTANT,
    )
    return TestClient(
        create_app(
            settings=settings,
            identity_service=identity_service,
            surface="legacy_workbench",
        )
    )


def _assert_safe_envelope(response: Response) -> dict[str, Any]:
    payload = response.json()
    assert isinstance(payload, dict)
    assert set(payload) == {"data", "warnings", "errors"}
    serialized = response.text
    assert _CLIENT_ID not in serialized
    assert _SECRET not in serialized
    assert _TOKEN not in serialized
    return cast(dict[str, Any], payload)


@pytest.mark.parametrize(
    ("request_body", "request_mode"),
    [
        ({"mode": "name", "game_name": "Synthetic Fallback"}, "name"),
        ({"mode": "igdb_id", "igdb_id": 1942}, "igdb_id"),
    ],
)
def test_released_fallback_uses_fixed_service_clock_with_mode_parity(
    request_body: dict[str, Any],
    request_mode: str,
) -> None:
    transport = CountingTransport()
    transport.games_payload = [
        {
            "id": 1942,
            "name": "Synthetic Fallback",
            "game_type": {"type": "Main Game"},
            "release_dates": [
                {
                    "date": int(_EVALUATION_INSTANT),
                    "status": {"name": "Full Release"},
                }
            ],
        }
    ]

    with _configured_client(transport) as client:
        response = client.post(_IDENTITY_PATH, json=request_body)

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    payload = _assert_safe_envelope(response)
    assert payload["errors"] == []
    assert payload["warnings"] == []
    assert payload["data"]["request_mode"] == request_mode
    candidate = payload["data"]["candidates"][0]
    assert candidate["entity_status"] == "released"
    assert candidate["ambiguity_notes"][0] == _MAIN_GAME_NOTE
    assert candidate["ambiguity_notes"][1] == _RELEASED_STATUS_FALLBACK_NOTE
    assert candidate["ambiguity_notes"].count(_RELEASED_STATUS_FALLBACK_NOTE) == 1
    assert transport.calls == ["token", "validate", "query", "revoke"]


@pytest.mark.parametrize(
    ("game_status", "release_date"),
    [
        ({"status": "Synthetic Unknown Status"}, int(_EVALUATION_INSTANT)),
        (None, int(_EVALUATION_INSTANT) + 1),
    ],
)
def test_released_fallback_does_not_override_explicit_unknown_or_future_release(
    game_status: dict[str, str] | None,
    release_date: int,
) -> None:
    transport = CountingTransport()
    game: dict[str, Any] = {
        "id": 1942,
        "name": "Synthetic Nonqualifying",
        "game_type": {"type": "Main Game"},
        "release_dates": [
            {
                "date": release_date,
                "status": {"name": "Full Release"},
            }
        ],
    }
    if game_status is not None:
        game["game_status"] = game_status
    transport.games_payload = [game]

    with _configured_client(transport) as client:
        response = client.post(
            _IDENTITY_PATH,
            json={"mode": "name", "game_name": "Synthetic Nonqualifying"},
        )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    payload = _assert_safe_envelope(response)
    candidate = payload["data"]["candidates"][0]
    assert candidate["entity_status"] == "unknown"
    assert _RELEASED_STATUS_FALLBACK_NOTE not in candidate["ambiguity_notes"]
    assert transport.calls == ["token", "validate", "query", "revoke"]


def test_nullable_scopes_success_is_no_store_and_published_after_revoke() -> None:
    transport = CountingTransport()
    with _configured_client(transport) as client:
        response = client.post(
            _IDENTITY_PATH,
            json={
                "mode": "name",
                "game_name": "Synthetic Quest",
                "platform": "PC",
                "region": "Worldwide",
                "language": "en-US",
                "release_or_edition": "2026",
            },
        )
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert len(response.content) <= 192 * 1024
    payload = _assert_safe_envelope(response)
    assert payload["errors"] == []
    assert payload["warnings"] == []
    data = payload["data"]
    assert set(data) == {
        "operation",
        "provider",
        "request_mode",
        "candidates",
        "attribution",
    }
    assert data["operation"] == "game_identity_resolve"
    assert data["provider"] == "igdb"
    assert data["attribution"] == {
        "source": "IGDB",
        "information_url": "https://www.igdb.com/",
    }
    assert len(data["candidates"]) == 1
    candidate = data["candidates"][0]
    assert set(candidate) == {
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
    assert candidate["candidate_id"].startswith("idc-")
    assert candidate["entity_class"] == "unknown"
    assert candidate["ambiguity_notes"][0] == _MAIN_GAME_NOTE
    assert candidate["ambiguity_notes"].count(_MAIN_GAME_NOTE) == 1
    assert candidate["requires_confirmation"] is True
    assert candidate["release_context"]["releases"][0]["status"] == "Full Release"
    assert candidate["identity_provenance"] == {
        "provider": "igdb",
        "source_game_id": 1942,
        "information_url": "https://www.igdb.com/",
        "entity_url": "https://www.igdb.com/games/synthetic-quest",
    }
    assert transport.calls == ["token", "validate", "query", "revoke"]


def test_compatibility_shape_returns_bounded_safe_candidates_after_revoke() -> None:
    transport = CountingTransport()
    transport.games_payload = _compatibility_games_payload()

    with _configured_client(transport) as client:
        response = client.post(
            _IDENTITY_PATH,
            json={"mode": "name", "game_name": "Synthetic Meridian"},
        )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert len(response.content) <= 192 * 1024
    payload = _assert_safe_envelope(response)
    assert payload["warnings"] == []
    assert payload["errors"] == []
    candidates = payload["data"]["candidates"]
    assert len(candidates) == 2
    assert all(len(candidate["external_ids"]) <= 12 for candidate in candidates)
    primary = candidates[0]
    assert set(primary) == {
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
    assert primary["source_game_id"] == 9_400_001
    assert primary["entity_class"] == "unknown"
    assert primary["ambiguity_notes"][0] == _MAIN_GAME_NOTE
    assert primary["ambiguity_notes"].count(_MAIN_GAME_NOTE) == 1
    assert primary["entity_status"] == "released"
    assert len(primary["external_ids"]) == 12
    assert [external["uid"] for external in primary["external_ids"]] == [
        f"synthetic-api-external-{index:02d}" for index in range(12)
    ]
    assert primary["identity_provenance"]["entity_url"] == (
        "https://www.igdb.com/games/synthetic-private-provider-slug"
    )
    assert '"slug"' not in response.text
    assert "synthetic-api-external-39" not in response.text
    assert transport.calls == ["token", "validate", "query", "revoke"]
    assert transport.calls.count("query") == 1


def test_success_response_remains_capped_at_five_candidates() -> None:
    transport = CountingTransport()
    transport.games_payload = [
        {
            **transport.games_payload[0],
            "id": 9_450_000 + index,
            "name": f"Synthetic Capped Candidate {index}",
        }
        for index in range(6)
    ]

    with _configured_client(transport) as client:
        response = client.post(
            _IDENTITY_PATH,
            json={"mode": "name", "game_name": "Synthetic Capped Candidate"},
        )

    assert response.status_code == 200
    payload = _assert_safe_envelope(response)
    assert len(payload["data"]["candidates"]) == 5
    assert transport.calls == ["token", "validate", "query", "revoke"]


@pytest.mark.parametrize(
    "request_body",
    [
        {"mode": "name", "game_name": "Synthetic Quest"},
        {"mode": "igdb_id", "igdb_id": 1942},
    ],
)
def test_main_game_relation_conflict_is_unknown_with_mode_parity_after_revoke(
    request_body: dict[str, Any],
) -> None:
    transport = CountingTransport()
    transport.games_payload[0]["version_title"] = "Synthetic Conflict Edition"

    with _configured_client(transport) as client:
        response = client.post(_IDENTITY_PATH, json=request_body)

    assert response.status_code == 200
    payload = _assert_safe_envelope(response)
    assert payload["warnings"] == []
    assert payload["errors"] == []
    candidate = payload["data"]["candidates"][0]
    assert candidate["entity_class"] == "unknown"
    assert candidate["ambiguity_notes"][0] == _MAIN_GAME_CONFLICT_NOTE
    assert candidate["ambiguity_notes"].count(_MAIN_GAME_CONFLICT_NOTE) == 1
    assert candidate["version_or_parent_context"] == {
        "version_title": "Synthetic Conflict Edition",
        "version_parent": None,
        "parent_game": None,
    }
    assert transport.calls == ["token", "validate", "query", "revoke"]
    assert transport.calls.count("query") == 1


def test_late_malformed_external_item_returns_safe_error_after_revoke() -> None:
    transport = CountingTransport()
    transport.games_payload = _compatibility_games_payload()
    transport.games_payload[0]["external_games"][39].pop("uid")

    with _configured_client(transport) as client:
        response = client.post(
            _IDENTITY_PATH,
            json={"mode": "name", "game_name": "Synthetic Meridian"},
        )

    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"
    payload = _assert_safe_envelope(response)
    assert payload["data"] is None
    assert payload["warnings"] == []
    assert [error["category"] for error in payload["errors"]] == [
        "identity_response_invalid"
    ]
    assert "synthetic-api-external-39" not in response.text
    assert transport.calls == ["token", "validate", "query", "revoke"]
    assert transport.calls.count("query") == 1


def test_nested_compatibility_shape_publishes_after_revoke() -> None:
    transport = CountingTransport()
    transport.games_payload = _nested_compatibility_games_payload()

    with _configured_client(transport) as client:
        response = client.post(
            _IDENTITY_PATH,
            json={"mode": "name", "game_name": "Synthetic Horizon"},
        )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    payload = _assert_safe_envelope(response)
    assert payload["warnings"] == []
    assert payload["errors"] == []
    candidates = payload["data"]["candidates"]
    assert len(candidates) == 2
    assert candidates[0]["source_game_id"] == 9_740_001
    release_rows = candidates[0]["release_context"]["releases"]
    assert [release["human"] for release in release_rows] == [
        f"Synthetic API Release {index:02d}" for index in range(12)
    ]
    assert candidates[1]["source_game_id"] == 9_740_002
    assert candidates[1]["localized_titles"] == []
    assert all(candidate["requires_confirmation"] is True for candidate in candidates)
    assert candidates[0]["identity_provenance"]["entity_url"] == (
        "https://www.igdb.com/games/synthetic-nested-provider-only-slug"
    )
    assert '"slug"' not in response.text
    assert "Synthetic API Release 12" not in response.text
    assert transport.calls == ["token", "validate", "query", "revoke"]
    assert transport.calls.count("token") == 1
    assert transport.calls.count("validate") == 1
    assert transport.calls.count("query") == 1
    assert transport.calls.count("revoke") == 1


def test_malformed_thirteenth_release_returns_safe_error_after_revoke() -> None:
    transport = CountingTransport()
    transport.games_payload = _nested_compatibility_games_payload()
    transport.games_payload[0]["release_dates"][12]["unexpected"] = (
        "synthetic-late-invalid"
    )

    with _configured_client(transport) as client:
        response = client.post(
            _IDENTITY_PATH,
            json={"mode": "name", "game_name": "Synthetic Horizon"},
        )

    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"
    payload = _assert_safe_envelope(response)
    assert payload["data"] is None
    assert payload["warnings"] == []
    assert [error["category"] for error in payload["errors"]] == [
        "identity_response_invalid"
    ]
    assert "synthetic-late-invalid" not in response.text
    assert transport.calls == ["token", "validate", "query", "revoke"]
    assert transport.calls.count("query") == 1


def test_malformed_localization_returns_safe_error_after_revoke() -> None:
    transport = CountingTransport()
    transport.games_payload = _nested_compatibility_games_payload()
    transport.games_payload[1]["game_localizations"] = [
        {"id": 9_740_003, "unexpected": "synthetic-localization-invalid"}
    ]

    with _configured_client(transport) as client:
        response = client.post(
            _IDENTITY_PATH,
            json={"mode": "name", "game_name": "Synthetic Horizon"},
        )

    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"
    payload = _assert_safe_envelope(response)
    assert payload["data"] is None
    assert payload["warnings"] == []
    assert [error["category"] for error in payload["errors"]] == [
        "identity_response_invalid"
    ]
    assert "synthetic-localization-invalid" not in response.text
    assert transport.calls == ["token", "validate", "query", "revoke"]
    assert transport.calls.count("query") == 1


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"mode": "name", "game_name": 1942},
        {"mode": "name", "game_name": "Game", "extra": "forbidden"},
        {"mode": "igdb_id", "igdb_id": True},
        {"mode": "igdb_id", "igdb_id": "1942"},
        {"mode": "igdb_id", "igdb_id": 1942, "platform": "PC"},
    ],
)
def test_invalid_body_is_identity_input_no_store_with_zero_transport_calls(
    payload: dict[str, Any],
) -> None:
    transport = CountingTransport()
    with _configured_client(transport) as client:
        response = client.post(_IDENTITY_PATH, json=payload)
    assert response.status_code == 400
    assert response.headers["cache-control"] == "no-store"
    envelope = _assert_safe_envelope(response)
    assert envelope["data"] is None
    assert [error["category"] for error in envelope["errors"]] == ["identity_input"]
    assert transport.calls == []


def test_query_parameters_fail_before_transport_and_are_no_store() -> None:
    transport = CountingTransport()
    with _configured_client(transport) as client:
        response = client.post(
            _IDENTITY_PATH + "?fallback=true",
            json={"mode": "igdb_id", "igdb_id": 1942},
        )
    assert response.status_code == 400
    assert response.headers["cache-control"] == "no-store"
    payload = _assert_safe_envelope(response)
    assert payload["data"] is None
    assert payload["errors"][0]["category"] == "identity_input"
    assert transport.calls == []


def test_missing_credentials_affect_only_the_new_operation() -> None:
    transport = CountingTransport()
    with TestClient(
        create_app(
            surface="legacy_workbench",
            settings=AppSettings(
                provider="mock",
                igdb_client_id=None,
                igdb_client_secret=None,
            ),
            identity_transport=transport,
        )
    ) as client:
        identity_response = client.post(
            _IDENTITY_PATH,
            json={"mode": "igdb_id", "igdb_id": 1942},
        )
        health_response = client.get("/api/health")
        examples_response = client.get("/api/examples")
    assert identity_response.status_code == 503
    assert identity_response.headers["cache-control"] == "no-store"
    identity_payload = _assert_safe_envelope(identity_response)
    assert identity_payload["errors"][0]["category"] == "identity_configuration"
    assert health_response.status_code == 200
    assert examples_response.status_code == 200
    assert "game_identity_resolve" in health_response.json()["data"]["capabilities"]
    assert transport.calls == []


def test_http_200_token_shape_uncertainty_persists_for_one_app_process() -> None:
    transport = CountingTransport()
    transport.token_response = _json_response({"access_token": _TOKEN})
    with _configured_client(transport) as client:
        first = client.post(
            _IDENTITY_PATH,
            json={"mode": "igdb_id", "igdb_id": 1942},
        )
        second = client.post(
            _IDENTITY_PATH,
            json={"mode": "igdb_id", "igdb_id": 1942},
        )
    assert first.status_code == 502
    assert second.status_code == 503
    assert first.headers["cache-control"] == "no-store"
    assert second.headers["cache-control"] == "no-store"
    assert _assert_safe_envelope(first)["data"] is None
    second_payload = _assert_safe_envelope(second)
    assert second_payload["data"] is None
    assert second_payload["errors"][0]["category"] == "identity_cleanup_uncertain"
    assert transport.calls == ["token"]
