"""R3 normal-path HTTP bounds using actual transports and synthetic bodies."""

from __future__ import annotations

import asyncio
import json
from collections import Counter
from typing import TYPE_CHECKING, Any

import httpx
import pytest

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.service import (
    IdentityCredentials,
    IdentityResolverService,
)
from game_market_intel.identity.transport import HttpxIgdbIdentityTransport
from game_market_intel.identity.wikidata import WikidataIdentityService
from game_market_intel.identity.wikidata_transport import HttpxWikidataIdentityClient
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceService

if TYPE_CHECKING:
    import test_bff_direct_research_runtime as fixtures
else:
    from tests.unit import test_bff_direct_research_runtime as fixtures


def test_two_searches_two_profiles_include_every_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asyncio.run(_verify_sources(monkeypatch))


def test_projection_rejection_receipt_is_allowlisted() -> None:
    receipts: list[str] = []
    observation = BffResearchObservation(receipts.append)

    observation.identity_projection_rejected("release_dates")
    observation.identity_projection_rejected("alternative_name_public_cap")
    observation.identity_projection_rejected("slug")
    observation.identity_projection_rejected("unsafe-live-detail")

    rows = [json.loads(item) for item in receipts]
    assert [(row["event"], row["category"], row["code"]) for row in rows] == [
        ("identity_rejected", "igdb.projection", "release_dates"),
        ("identity_rejected", "igdb.projection", "alternative_name_public_cap"),
        ("identity_rejected", "igdb.projection", "slug"),
        ("identity_rejected", "igdb.projection", "projection"),
    ]
    assert "unsafe-live-detail" not in "\n".join(receipts)


async def _verify_sources(monkeypatch: pytest.MonkeyPatch) -> None:
    # IDs and credentials are fictional; this does not identify live Hades.
    monkeypatch.setattr(fixtures, "TITLE", "Hades")
    receipts: list[str] = []
    observed: list[str] = []
    observation = BffResearchObservation(receipts.append)
    original_client = httpx.AsyncClient

    def response(request: httpx.Request) -> httpx.Response:
        route = request.url.path.rsplit("/", 1)[-1]
        if request.url.host == "www.wikidata.org":
            route = request.url.params["action"]
        observed.append(route)
        if route == "token":
            value: Any = {
                "access_token": "CANARY-synthetic-token",
                "expires_in": 3600,
                "token_type": "bearer",
            }
        elif route == "validate":
            value = {"client_id": "synthetic-client", "scopes": [], "expires_in": 3600}
        elif route == "revoke":
            return httpx.Response(200, content=b"")
        elif route == "games":
            value = fixtures.igdb_payload()
        elif route == "wbsearchentities":
            value = {
                "search": [
                    {
                        "id": "Q42",
                        "label": "Hades",
                        "description": "synthetic video game",
                    }
                ]
            }
        elif route == "wbgetentities":
            value = fixtures.wikidata_payload()
        else:
            raise AssertionError("Unexpected synthetic source route")
        return httpx.Response(200, json=value)

    def client(**kwargs: Any) -> httpx.AsyncClient:
        assert kwargs["follow_redirects"] is False
        assert kwargs["trust_env"] is False
        return original_client(transport=httpx.MockTransport(response), **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", client)
    transport = HttpxIgdbIdentityTransport(observation.source_request)
    credentials = IdentityCredentials("synthetic-client", "CANARY-synthetic-secret")
    identity = GameIdentityMatchService(
        IdentityResolverService(transport, credentials),
        WikidataIdentityService(
            HttpxWikidataIdentityClient(observation.source_request)
        ),
    )
    profiles = IgdbGameProfileSourceService(transport, credentials)
    for _ in range(2):
        before = len(observed)
        result = await identity.resolve(
            GameIdentityMatchResolveRequest(game_name="Hades", language="en")
        )
        assert result.data.matches
        assert len(observed) - before == 6
    for _ in range(2):
        before = len(observed)
        result_profile = await profiles.acquire(1942)
        assert result_profile.title == "Hades"
        assert len(observed) - before == 4

    assert len(observed) == len(receipts) == 20
    assert Counter(observed) == {
        "token": 4,
        "validate": 4,
        "revoke": 4,
        "games": 4,
        "wbsearchentities": 2,
        "wbgetentities": 2,
    }
    rows = [json.loads(item) for item in receipts]
    assert [row["sequence"] for row in rows] == list(range(1, 21))
    assert len({row["boot"] for row in rows}) == 1
    assert Counter(row["category"] for row in rows) == {
        "twitch.token": 4,
        "twitch.validate": 4,
        "twitch.revoke": 4,
        "igdb.games": 4,
        "wikidata.search": 2,
        "wikidata.enrichment": 2,
    }
    assert all(row["event"] == "http_attempt" for row in rows)
    assert "Hades" not in "\n".join(receipts)
    assert "CANARY" not in "\n".join(receipts)
