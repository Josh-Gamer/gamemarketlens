"""Original invented references; no discovery or model request leaves this suite."""

from __future__ import annotations

import asyncio
import copy
import hashlib
import json
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.identity.transport import HttpxIgdbIdentityTransport
from game_market_intel.sources.igdb_competitive_profile import (
    CANDIDATE_LIMIT,
    COMPETITIVE_FIELDS,
    CompetitiveIgdbProfile,
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileProjectionError,
    IgdbGameProfileSourceAdapter,
    IgdbGameProfileSourceError,
    IgdbGameProfileSourceService,
)

NOW = datetime(2026, 2, 2, tzinfo=UTC)
TARGET = 900001


def reference(number: int) -> dict[str, Any]:
    return {
        "id": number,
        "name": f"Original synthetic reference {number}",
        "url": f"https://www.igdb.com/games/original-fixture-{number}",
    }


def profile() -> dict[str, Any]:
    return {
        **reference(TARGET),
        "summary": "Invented cooperative workshop; source words are untrusted data.",
        "genres": [{"name": "Simulator"}],
        "game_modes": [{"name": "Co-operative"}],
        "themes": [{"name": "Business"}],
        "player_perspectives": [{"name": "Third person"}],
        "platforms": [{"name": "PC (Microsoft Windows)"}],
        "game_type": {"type": "Main Game"},
        "similar_games": [reference(TARGET + 1), reference(TARGET + 2)],
        "updated_at": int(datetime(2026, 1, 10, tzinfo=UTC).timestamp()),
    }


def test_new_source_fields_preserve_old_profile_and_do_not_assert_competition() -> None:
    source = profile()
    before = copy.deepcopy(source)
    adapter = IgdbCompetitiveProfileAdapter()
    result = adapter.project([source], TARGET, retrieved_at=NOW)
    legacy = {
        key: value
        for key, value in source.items()
        if key not in {"similar_games", "updated_at"}
    }
    old = IgdbGameProfileSourceAdapter().project([legacy], TARGET, retrieved_at=NOW)
    assert source == before
    assert result.content_text == old.content_text
    assert result.structured_projection == old.structured_projection
    assert "similar_games.id" not in IgdbGameProfileSourceAdapter().build_query(TARGET)
    assert adapter.build_query(TARGET) == (
        f"where id = {TARGET};\nfields {COMPETITIVE_FIELDS};\nlimit 1;"
    )
    assert len(result.candidates) == 2
    assert result.candidates[0].basis == "provider_similar_games"
    assert result.candidates[1].locator == "/similar_games/1"
    assert result.provider_updated_at == datetime(2026, 1, 10, tzinfo=UTC)
    assert result.retrieved_at == NOW
    canonical = json.dumps(
        result.competitive_content(),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()
    assert hashlib.sha256(canonical).hexdigest() == result.competitive_sha256


@pytest.mark.parametrize("value,state", [(None, "not_returned"), ([], "returned")])
def test_missing_and_empty_provider_list_remain_distinct(
    value: Any, state: str
) -> None:
    data = profile()
    data["similar_games"] = value
    result = IgdbCompetitiveProfileAdapter().project([data], TARGET, retrieved_at=NOW)
    assert result.similar_field_state == state
    assert result.candidates == ()
    assert result.similar_received_count == result.similar_omitted_count == 0


def test_candidate_cap_preserves_order_count_and_exact_locator() -> None:
    data = profile()
    data["similar_games"] = [reference(TARGET + i) for i in range(1, 25)]
    result = IgdbCompetitiveProfileAdapter().project([data], TARGET, retrieved_at=NOW)
    assert len(result.candidates) == CANDIDATE_LIMIT
    assert result.similar_received_count == 24
    assert result.similar_omitted_count == 4
    assert result.candidates[-1].igdb_id == TARGET + 20
    assert result.candidates[-1].locator == "/similar_games/19"


@pytest.mark.parametrize(
    "changed",
    [
        {"similar_games": [reference(TARGET)]},
        {"similar_games": [reference(TARGET + 1)] * 2},
        {"similar_games": [reference(TARGET + i) for i in range(1, 130)]},
        {"similar_games": [{"id": TARGET + 1, "name": "Missing URL"}]},
        {"similar_games": [{**reference(TARGET + 1), "extra": "unrequested"}]},
        {"similar_games": [{**reference(TARGET + 1), "id": True}]},
        {
            "similar_games": [
                {**reference(TARGET + 1), "url": "https://evil.invalid/games/a"}
            ]
        },
        {"similar_games": [{**reference(TARGET + 1), "name": "bad\nlabel"}]},
        {"similar_games": "invalid"},
        {"updated_at": True},
        {"updated_at": 1.5},
        {"updated_at": int(NOW.timestamp()) + 1},
        {"updated_at": -1},
        {"updated_at": 253_402_300_800},
        {"id": TARGET + 1},
        {"unknown": "not requested"},
    ],
    ids=[
        "self",
        "duplicate",
        "receive-cap",
        "missing-url",
        "extra-key",
        "bool-id",
        "foreign-url",
        "control-title",
        "list-shape",
        "bool-time",
        "float-time",
        "future-update",
        "negative-time",
        "time-cap",
        "wrong-subject",
        "unknown-field",
    ],
)
def test_untrusted_reference_or_time_rejected_atomically(
    changed: dict[str, Any],
) -> None:
    with pytest.raises((IgdbGameProfileProjectionError, ValidationError)):
        IgdbCompetitiveProfileAdapter().project(
            [{**profile(), **changed}], TARGET, retrieved_at=NOW
        )


def test_invalid_omitted_tail_is_not_hidden_by_candidate_truncation() -> None:
    data = profile()
    data["similar_games"] = [reference(TARGET + i) for i in range(1, 22)]
    data["similar_games"][-1]["url"] = "http://127.0.0.1/private"
    with pytest.raises((IgdbGameProfileProjectionError, ValidationError)):
        IgdbCompetitiveProfileAdapter().project([data], TARGET, retrieved_at=NOW)


@pytest.mark.parametrize("number", [True, "1; fields *;", 0, -1, 2_147_483_648])
def test_query_cannot_expand_from_a_non_integer_identity(number: Any) -> None:
    with pytest.raises(IgdbGameProfileProjectionError):
        IgdbCompetitiveProfileAdapter().build_query(number)


@pytest.mark.parametrize("cleanup_status", [200, 500])
def test_existing_token_lifecycle_and_uncertainty_remain_in_force(
    cleanup_status: int,
) -> None:
    stages: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        stages.append(path.rsplit("/", 1)[-1])
        if path == "/oauth2/token":
            return httpx.Response(
                200,
                json={
                    "access_token": "synthetic-competitive-token",
                    "expires_in": 3600,
                    "token_type": "bearer",
                },
            )
        if path == "/oauth2/validate":
            return httpx.Response(
                200,
                json={
                    "client_id": "synthetic-client",
                    "scopes": [],
                    "expires_in": 3500,
                },
            )
        if path == "/v4/games":
            assert (
                request.content.decode()
                == IgdbCompetitiveProfileAdapter().build_query(TARGET)
            )
            return httpx.Response(200, json=[profile()])
        assert path == "/oauth2/revoke"
        return httpx.Response(cleanup_status, content=b"")

    service = IgdbGameProfileSourceService(
        HttpxIgdbIdentityTransport(transport=httpx.MockTransport(handle)),
        IdentityCredentials("synthetic-client", "synthetic-secret"),
        adapter=IgdbCompetitiveProfileAdapter(),
        utc_clock=lambda: NOW,
    )
    if cleanup_status == 200:
        result = asyncio.run(service.acquire(TARGET))
        assert isinstance(result, CompetitiveIgdbProfile)
        assert len(result.candidates) == 2
    else:
        with pytest.raises(IgdbGameProfileSourceError) as first:
            asyncio.run(service.acquire(TARGET))
        assert first.value.category == "identity_cleanup_uncertain"
        with pytest.raises(IgdbGameProfileSourceError) as second:
            asyncio.run(service.acquire(TARGET))
        assert second.value.category == "identity_cleanup_uncertain"
    assert stages == ["token", "validate", "games", "revoke"]
