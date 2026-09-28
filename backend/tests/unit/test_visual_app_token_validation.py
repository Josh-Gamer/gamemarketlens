"""App-token compatibility without widening the presentation identity boundary."""

import threading
from uuid import UUID

import httpx
import pytest

from game_market_intel.publication.assets import AssetBundle
from tools.verification.publication_asset_scenario import VisualScenario


@pytest.mark.parametrize("scopes", [None, []])
def test_empty_app_scopes_reach_exact_game(scopes: object) -> None:
    result, scenario = prepare(
        {
            "client_id": "synthetic-client",
            "scopes": scopes,
            "expires_in": 3600,
            "login": None,
            "user_id": None,
        }
    )
    assert len(result.images) == 3
    assert scenario.calls == [
        "token",
        "validate",
        "metadata",
        "cdn",
        "cdn",
        "cdn",
        "revoke",
    ]
    assert result.cleanup == "confirmed"


@pytest.mark.parametrize(
    "change",
    [
        {"scopes": ["user:read:email"]},
        {"scopes": {}},
        {"scopes": ""},
        {"client_id": "another-client"},
        {"login": "someone"},
        {"user_id": "1"},
        {"expires_in": True},
        {"expires_in": 0},
        {"unexpected": None},
    ],
)
def test_invalid_app_identity_stops_and_revokes(change: dict[str, object]) -> None:
    result, scenario = prepare(
        {
            "client_id": "synthetic-client",
            "scopes": None,
            "expires_in": 3600,
            **change,
        }
    )
    assert not result.images
    assert scenario.calls == ["token", "validate", "revoke"]
    assert result.cleanup == "confirmed"


@pytest.mark.parametrize(
    "payload", [None, [], {}, {"client_id": "synthetic-client", "expires_in": 3600}]
)
def test_missing_or_wrong_shape_is_not_empty_scope_permission(payload: object) -> None:
    result, scenario = prepare(payload)
    assert not result.images
    assert scenario.calls == ["token", "validate", "revoke"]
    assert result.cleanup == "confirmed"


def prepare(payload: object) -> tuple[AssetBundle, VisualScenario]:
    scenario = VisualScenario()
    provider = scenario.provider("a" * 64, UUID(int=1))

    def wire(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth2/validate":
            scenario.calls.append("validate")
            return (
                httpx.Response(200, json=payload)
                if payload is not None
                else httpx.Response(200, content=b"null")
            )
        return scenario.wire(request)

    provider.transport = httpx.MockTransport(wire)
    return (
        provider.prepare(14593, "a" * 64, threading.Event(), owner_user_id=UUID(int=1)),
        scenario,
    )
