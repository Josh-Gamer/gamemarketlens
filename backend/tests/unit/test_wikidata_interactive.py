"""Interactive identity requests retain the same transport safety bounds."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest

from game_market_intel.identity.wikidata import (
    WikidataIdentityService,
    WikidataIdentityServiceError,
)
from game_market_intel.identity.wikidata_models import WikidataIdentityResolveRequest
from game_market_intel.identity.wikidata_transport import HttpxWikidataIdentityClient


@pytest.mark.parametrize("interactive", [False, True])
@pytest.mark.parametrize("title", ["Synthetic Orchard", "合成游戏"])
def test_interactive_wire_keeps_bounded_search_and_exact_enrichment(
    monkeypatch: pytest.MonkeyPatch, interactive: bool, title: str
) -> None:
    original = httpx.AsyncClient
    requests: list[httpx.Request] = []

    def reply(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.url.host == "www.wikidata.org"
        assert "Authorization" not in request.headers
        assert "Cookie" not in request.headers
        assert "GameMarketIntelligenceAgent" in request.headers["User-Agent"]
        return httpx.Response(200, json={})

    def client(**kwargs: Any) -> httpx.AsyncClient:
        assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False
        return original(transport=httpx.MockTransport(reply), **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", client)

    async def scenario() -> None:
        source = HttpxWikidataIdentityClient(title_search=True, interactive=interactive)
        await source.search_entities(title, "zh-CN", timeout_seconds=5)
        await source.get_match_entities(("Q42",), "zh-CN", timeout_seconds=8)

    asyncio.run(scenario())
    assert len(requests) == 2
    assert all(
        request.url.params.get("maxlag") == (None if interactive else "5")
        for request in requests
    )
    assert (
        requests[0].url.params.get("limit", requests[0].url.params.get("srlimit"))
        == "5"
    )
    assert requests[1].url.params["ids"] == "Q42"
    assert requests[1].url.params["languages"] == "zh-cn|en|mul"
    assert [request.extensions["timeout"]["read"] for request in requests] == [5, 8]


@pytest.mark.parametrize(
    ("status", "payload", "category", "reason"),
    [
        (429, {}, "identity_rate_limited", "http_429"),
        (200, {"error": {"code": "maxlag"}}, "identity_upstream", "api_maxlag"),
        (503, {"error": {"code": "maxlag"}}, "identity_upstream", "api_maxlag"),
        (503, {}, "identity_upstream", "retry_after"),
        (
            200,
            {"error": {"code": "ratelimited"}},
            "identity_rate_limited",
            "api_ratelimited",
        ),
        (200, {"error": {"code": ["PRIVATE_TEST"]}}, "identity_upstream", "upstream"),
    ],
)
def test_interactive_lookup_respects_provider_stop_without_retry(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    status: int,
    payload: dict[str, Any],
    category: str,
    reason: str,
) -> None:
    original = httpx.AsyncClient
    calls: list[httpx.Request] = []

    def reply(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(status, json=payload, headers={"Retry-After": "60"})

    def client(**kwargs: Any) -> httpx.AsyncClient:
        return original(transport=httpx.MockTransport(reply), **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", client)
    with pytest.raises(WikidataIdentityServiceError) as caught:
        asyncio.run(
            WikidataIdentityService(
                HttpxWikidataIdentityClient(interactive=True)
            ).resolve(WikidataIdentityResolveRequest(game_name="Synthetic Orchard"))
        )
    assert caught.value.category == category
    assert f"reason={reason} " in caplog.text
    assert "PRIVATE_TEST" not in caplog.text
    assert len(calls) == 1
    assert "maxlag" not in calls[0].url.params
