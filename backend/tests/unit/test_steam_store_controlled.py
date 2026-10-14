"""Retained Store transport evidence; entirely synthetic and offline."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime

import httpx
import pytest

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportRequest,
)
from game_market_intel.sources.steam_store_transport import (
    HttpxSteamStoreTransport,
    SteamStoreTransportResponseError,
    SteamStoreTransportTimeoutError,
    SteamStoreTransportUpstreamError,
)

START = datetime(2030, 1, 1, tzinfo=UTC)


def selected() -> SelectedIgdbSteamResearchReportRequest:
    return SelectedIgdbSteamResearchReportRequest(
        igdb_id=1942,
        selected_title="Synthetic Quest",
        steam_app_id=1145360,
        steam_expected_title="Synthetic Quest",
        research_object_revision=7,
    )


@pytest.mark.parametrize(
    "case", ["ok", "redirect", "429", "timeout", "invalid", "sink"]
)
def test_real_request_hook_and_independent_mock_arrivals(case: str) -> None:
    attempts: list[str] = []
    arrived: list[httpx.Request] = []

    def sink(line: str) -> None:
        if case == "sink":
            raise RuntimeError("private-url-token")
        attempts.append(line)

    observation = BffResearchObservation(sink)

    def handle(request: httpx.Request) -> httpx.Response:
        arrived.append(request)
        assert request.url == "https://store.steampowered.com/app/42/"
        assert (
            "cookie" not in request.headers and "authorization" not in request.headers
        )
        if case == "timeout":
            raise httpx.ReadTimeout("private-url-token")
        if case == "redirect":
            return httpx.Response(302, headers={"Location": "https://example.invalid"})
        if case == "429":
            return httpx.Response(429)
        return httpx.Response(
            200,
            headers={
                "Content-Type": "text/html" if case == "ok" else "application/json"
            },
            stream=httpx.ByteStream(b"<html></html>"),
        )

    transport = HttpxSteamStoreTransport(
        transport=httpx.MockTransport(handle),
        request_hook=observation.steam_store_request,
    )
    expected = {
        "timeout": SteamStoreTransportTimeoutError,
        "invalid": SteamStoreTransportResponseError,
        "sink": SteamStoreTransportUpstreamError,
    }
    if case in expected:
        with pytest.raises(expected[case]):
            asyncio.run(transport.fetch_product_page(42))
    else:
        asyncio.run(transport.fetch_product_page(42))
    assert len(arrived) == (0 if case == "sink" else 1)
    assert len(attempts) == (0 if case == "sink" else 1)
    for line in attempts:
        assert json.loads(line)["category"] == "steam.store.page"
        assert all(
            value not in line
            for value in ("https://", "AppID", "private-url-token", "cookie")
        )
