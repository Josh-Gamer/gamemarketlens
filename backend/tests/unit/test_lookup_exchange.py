"""Exact lookup response rules. No current identity, session or provider."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from game_market_intel import igdb_maintenance
from game_market_intel.api.bff_lookup_exchange import grant, matched, validated
from game_market_intel.identity.service import IdentityServiceError
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.services.experiment_turn import Unconfirmed


def reply(data: object, code: int = 200) -> IdentityHttpResponse:
    return IdentityHttpResponse(
        code, "application/json", None, json.dumps(data).encode()
    )


def test_hold_must_be_installed_and_match_the_independent_reference() -> None:
    hold = igdb_maintenance.IssuanceHold()
    assert not hold.matches("a" * 64)
    receipt = json.loads(hold.bind("a" * 64))
    assert not hold.matches("a" * 64)
    assert hold.matches(receipt["reference"]) and hold.held()


def test_scoped_grant_and_same_application_only() -> None:
    data = {"token_type": "bearer", "expires_in": 91, "access_token": "synthetic"}
    value = grant(reply(data))
    assert value.lifetime == 91 and value.value == b"synthetic"
    assert "synthetic" not in repr(value)
    with pytest.raises(Unconfirmed):
        grant(reply(data, 302))
    check = {"client_id": "fixture", "expires_in": 84, "scopes": None}
    assert validated(reply(check), "fixture") == 84
    with pytest.raises(IdentityServiceError):
        validated(reply(check), "other")
    with pytest.raises(Unconfirmed):
        validated(reply({**check, "scopes": ["extra"]}), "fixture")
    with pytest.raises(IdentityServiceError):
        validated(reply({**check, "user_id": "foreign"}), "fixture")


@pytest.mark.parametrize(
    "change",
    [
        {"platforms": []},
        {"platforms": [{"name": "Mac"}]},
        {"game_type": {"type": "Expansion"}},
        {"game_type": {"type": "Game"}},
        {"version_title": "Demo"},
        {"parent_game": {"id": 23, "name": "Parent"}},
        {"name": "Synthetic Meadow 2"},
    ],
)
def test_only_one_exact_windows_base_game(change: dict[str, object]) -> None:
    base = {
        "id": 27,
        "name": "Synthetic Meadow",
        "game_type": {"type": "Main Game"},
        "platforms": [{"name": "PC (Microsoft Windows)"}],
    }
    now = datetime(2026, 1, 1, tzinfo=UTC)
    assert matched(reply([base]), 27, "Synthetic Meadow", now)
    assert not matched(reply([{**base, **change}]), 27, "Synthetic Meadow", now)
    assert not matched(reply([]), 27, "Synthetic Meadow", now)
