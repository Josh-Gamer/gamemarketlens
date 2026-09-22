"""Store profiles and transport evidence; entirely synthetic and offline."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID

import httpx
import pytest

from game_market_intel.api.bff_application_config import load_controlled_research
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.research_reports.controlled_research import (
    CURRENT_POLICY_VERSION,
    ControlledResearchAdmission,
    ControlledResearchConfiguration,
    current_cost_policy,
)
from game_market_intel.research_reports.cost_policy import (
    LUNA_MODEL,
    ResearchCostUnavailable,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportRequest,
)
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserResearchComposite,
)
from game_market_intel.sources.steam_store_transport import (
    HttpxSteamStoreTransport,
    SteamStoreTransportResponseError,
    SteamStoreTransportTimeoutError,
    SteamStoreTransportUpstreamError,
)

START = datetime(2030, 1, 1, tzinfo=UTC)
OWNER = UUID(int=123)
KEY = "GMI_BFF_RESEARCH_STEAM_STORE"


def inputs(browser: bool = True) -> dict[str, str]:
    return {
        "GMI_BFF_RESEARCH_MODE": "steam_store_selected",
        "GMI_BFF_REPORT_MODEL": LUNA_MODEL,
        KEY: json.dumps(
            {
                "owner": str(OWNER),
                "start": "2030-01-01T00:00:00Z",
                "end": "2030-01-01T01:00:00Z",
                "policy": CURRENT_POLICY_VERSION,
                "query": "Synthetic Quest",
                "language": "en",
                "families": ["steam", "steam_browser"] if browser else ["steam"],
                "igdb": {"id": "1942", "title": "Synthetic Quest"},
                "steam": {"app_id": "1145360", "title": "Synthetic Quest"},
            }
        ),
    }


def configuration(browser: bool = True) -> ControlledResearchConfiguration:
    config = load_controlled_research(inputs(browser))
    assert config is not None
    return config


def selected() -> SelectedIgdbSteamResearchReportRequest:
    return SelectedIgdbSteamResearchReportRequest(
        igdb_id=1942,
        selected_title="Synthetic Quest",
        steam_app_id=1145360,
        steam_expected_title="Synthetic Quest",
        research_object_revision=7,
    )


@pytest.mark.parametrize("browser", [False, True])
def test_complete_selection_and_window_binding(browser: bool) -> None:
    now = [START]
    gate = ControlledResearchAdmission(configuration(browser), lambda: now[0])
    request = selected()
    execution = gate.select(OWNER, "steam", request)
    gate.check(execution, OWNER, current_cost_policy(synthetic=True))
    gate.check_selection(execution, "steam", request)
    for field, bad in (
        ("igdb_id", 1943),
        ("selected_title", "Other"),
        ("steam_app_id", 42),
        ("steam_expected_title", "Other"),
        ("research_object_revision", 8),
    ):
        with pytest.raises(ResearchCostUnavailable):
            gate.check_selection(
                execution, "steam", request.model_copy(update={field: bad})
            )
    composite = SteamBrowserResearchComposite(**request.model_dump())
    if browser:
        permit = gate.select(OWNER, "steam_browser", composite)
        gate.check_selection(permit, "steam_browser", composite)
        with pytest.raises(ResearchCostUnavailable):
            gate.check_selection(execution, "steam_browser", composite)
    else:
        with pytest.raises(ResearchCostUnavailable):
            gate.select(OWNER, "steam_browser", composite)
    for family in ("igdb", "wikidata", "combined", "feedback", "feedback_browser"):
        with pytest.raises(ResearchCostUnavailable):
            gate.select(OWNER, family, request)
    with pytest.raises(ResearchCostUnavailable):
        gate.check(execution, UUID(int=456))
    other = ControlledResearchAdmission(configuration(browser), lambda: now[0])
    with pytest.raises(ResearchCostUnavailable):
        other.check(execution, OWNER)
    now[0] = START + timedelta(hours=1)
    with pytest.raises(ResearchCostUnavailable):
        gate.select(OWNER, "steam", request)


@pytest.mark.parametrize(
    "bad",
    [
        True,
        1145360,
        "0",
        "-1",
        "01",
        "4294967296",
        "1.0",
        "https://store.steampowered.com/app/1/",
    ],
)
def test_canonical_uint32_configuration(bad: Any) -> None:
    source = inputs()
    data = json.loads(source[KEY])
    data["steam"]["app_id"] = bad
    source[KEY] = json.dumps(data)
    with pytest.raises(ValueError):
        load_controlled_research(source)


@pytest.mark.parametrize(
    "field,bad",
    [
        ("families", []),
        ("families", ["steam_browser"]),
        ("families", ["steam", "steam"]),
        ("families", ["steam_browser", "steam"]),
        ("families", ["steam", "feedback"]),
        ("families", True),
        ("owner", "*"),
        ("query", ""),
        ("language", "zh"),
        ("end", "2030-01-01T01:00:01Z"),
        ("unknown", "x"),
        ("igdb", {"id": "01", "title": "Synthetic Quest"}),
        ("steam", {"app_id": "42", "title": "x" * 181}),
    ],
)
def test_invalid_profile_fails_closed(field: str, bad: Any) -> None:
    source = inputs()
    data = json.loads(source[KEY])
    data[field] = bad
    with pytest.raises(ValueError):
        load_controlled_research({**source, KEY: json.dumps(data)})


def test_json_and_profile_isolation() -> None:
    source = inputs()
    for raw in (
        source[KEY][:-1] + ',"language":"en"}',
        " " * 4097,
        '{"x":NaN}',
        '{"x":' + "[" * 5 + '"x"' + "]" * 5 + "}",
        json.dumps({"x": ["x"] * 129}),
    ):
        with pytest.raises(ValueError):
            load_controlled_research({**source, KEY: raw})
    for extra in ("GMI_BFF_RESEARCH_METADATA", "GMI_BFF_RESEARCH_OWNER"):
        with pytest.raises(ValueError):
            load_controlled_research({**source, extra: "mixed"})
    closed = load_controlled_research({**source, "GMI_BFF_RESEARCH_MODE": "closed"})
    assert closed is not None and closed.mode == "closed"
    with pytest.raises(ResearchCostUnavailable):
        replace(configuration(), mode="metadata_selected")
    with pytest.raises(ValueError):
        load_controlled_research({**source, "GMI_BFF_RESEARCH_MODE": "metadata_search"})


@pytest.mark.parametrize("browser", [False, True])
def test_ingress_exact_routes(browser: bool) -> None:
    async def child(*args: Any) -> None:
        raise AssertionError("Not invoked")

    ingress = RenderFreeIngress(
        child,
        host="test.invalid",
        research_mode="steam_store_selected",
        research_families=configuration(browser).families,
    )
    store = "/api/v1/research-reports/igdb-steam-store-profile"
    allowed = {
        store,
        "/api/v1/game-identities/matches/resolve",
        "/api/v1/research-reports/regeneration-intents/run",
        "/api/v1/reports/report-012345abcdef/regeneration-intents",
    }
    if browser:
        allowed |= {
            store + "/user-page",
            "/api/v1/research-reports/regeneration-intents/igdb-steam-store-profile/user-page",
        }
    for path in allowed | {
        "/api/v1/research-reports/igdb-steam-store-player-feedback",
        "/api/v1/research-reports/igdb-steam-store-player-feedback/user-page",
        "/api/v1/research-reports/igdb-game-profile",
        store + "/user-page",
    }:
        scope: dict[str, Any] = {
            "path": path,
            "raw_path": path.encode(),
            "method": "POST",
        }
        assert ingress._allows_research(cast(Any, scope)) == (path in allowed)
        for override in (
            {"method": "GET"},
            {"query_string": b"x"},
            {"root_path": "/x"},
            {"raw_path": path.encode().replace(b"api", b"%61pi")},
        ):
            assert not ingress._allows_research(cast(Any, {**scope, **override}))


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
