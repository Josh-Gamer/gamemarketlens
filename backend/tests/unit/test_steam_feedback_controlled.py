"""Finite Reviews profile isolation and exact ingress, with synthetic configuration."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import httpx
import pytest

from game_market_intel.api.bff_application_config import (
    BFF_CONFIGURATION_KEYS,
    load_controlled_research,
)
from game_market_intel.api.render_entry import RenderFreeIngress
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
    ControlledResearchConfiguration,
    current_cost_policy,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserResearchComposite,
)

if TYPE_CHECKING:
    from test_steam_store_controlled import OWNER, START, inputs, selected
else:
    from tests.unit.test_steam_store_controlled import OWNER, START, inputs, selected

KEY = "GMI_BFF_RESEARCH_STEAM_FEEDBACK"
DIRECT = "/api/v1/research-reports/igdb-steam-store-player-feedback"
BROWSER = DIRECT + "/user-page"
CHILD = (
    "/api/v1/research-reports/regeneration-intents/"
    "igdb-steam-store-player-feedback/user-page"
)


def feedback_inputs(browser: bool = True) -> dict[str, str]:
    source = inputs(browser)
    data = json.loads(source.pop("GMI_BFF_RESEARCH_STEAM_STORE"))
    data["families"] = ["feedback", "feedback_browser"] if browser else ["feedback"]
    source["GMI_BFF_RESEARCH_MODE"] = "steam_feedback_selected"
    source[KEY] = json.dumps(data)
    return source


def configuration(browser: bool = True) -> ControlledResearchConfiguration:
    value = load_controlled_research(feedback_inputs(browser))
    assert value is not None
    return value


@pytest.mark.parametrize("browser", [False, True])
def test_bound_permits_and_separate_store_profile(browser: bool) -> None:
    now = [START]
    config = configuration(browser)
    gate = ControlledResearchAdmission(config, lambda: now[0])
    request = selected()
    permit = gate.select(OWNER, "feedback", request)
    gate.check(permit, OWNER, current_cost_policy(synthetic=True))
    gate.check_selection(permit, "feedback", request)
    for field, value in (
        ("igdb_id", 42),
        ("selected_title", "Other"),
        ("steam_app_id", 43),
        ("steam_expected_title", "Other"),
        ("research_object_revision", 99),
    ):
        with pytest.raises(ResearchCostUnavailable):
            gate.check_selection(
                permit, "feedback", request.model_copy(update={field: value})
            )
    for family in ("igdb", "wikidata", "combined", "steam", "steam_browser"):
        with pytest.raises(ResearchCostUnavailable):
            gate.select(OWNER, family, request)
    composite = SteamBrowserResearchComposite(**request.model_dump())
    if browser:
        browser_permit = gate.select(OWNER, "feedback_browser", composite)
        gate.check_selection(browser_permit, "feedback_browser", composite)
        with pytest.raises(ResearchCostUnavailable):
            gate.check_selection(permit, "feedback_browser", composite)
    else:
        with pytest.raises(ResearchCostUnavailable):
            gate.select(OWNER, "feedback_browser", composite)
    with pytest.raises(ResearchCostUnavailable):
        gate.check(permit, UUID(int=321))
    other = ControlledResearchAdmission(config, lambda: now[0])
    with pytest.raises(ResearchCostUnavailable):
        other.check(permit, OWNER)
    gate.config = replace(config)
    with pytest.raises(ResearchCostUnavailable):
        gate.check(permit, OWNER)
    gate.config = config
    now[0] = START - timedelta(microseconds=1)
    with pytest.raises(ResearchCostUnavailable):
        gate.select(OWNER, "feedback", request)
    now[0] = START + timedelta(hours=1)
    with pytest.raises(ResearchCostUnavailable):
        gate.check(permit, OWNER)


@pytest.mark.parametrize(
    "field,bad",
    [
        ("families", []),
        ("families", ["feedback_browser"]),
        ("families", ["feedback_browser", "feedback"]),
        ("families", ["feedback", "feedback"]),
        ("families", ["feedback", "steam_browser"]),
        ("families", ["steam"]),
        ("families", ["feedback", "igdb"]),
        ("families", True),
        ("owner", str(UUID(int=0))),
        ("owner", "NOT-AN-OWNER"),
        ("language", "zh"),
        ("query", ""),
        ("start", "2030-01-01T00:00:00+00:00"),
        ("end", "2030-01-01T00:00:00Z"),
        ("end", "2030-01-01T01:00:01Z"),
        ("unknown", "synthetic"),
        ("igdb", {"id": "01", "title": "Synthetic Quest"}),
        ("igdb", {"id": 1942, "title": "Synthetic Quest"}),
        ("steam", {"app_id": "4294967296", "title": "Synthetic Quest"}),
        ("steam", {"app_id": "0", "title": "Synthetic Quest"}),
        ("steam", {"app_id": True, "title": "Synthetic Quest"}),
        ("steam", {"app_id": "1", "title": "x" * 181}),
    ],
)
def test_profile_rejects_malformed_fields(field: str, bad: Any) -> None:
    values = feedback_inputs()
    payload = json.loads(values[KEY])
    payload[field] = bad
    with pytest.raises(ValueError):
        load_controlled_research({**values, KEY: json.dumps(payload)})


def test_bounded_json_mixing_missing_fields_and_closed_priority() -> None:
    values = feedback_inputs()
    for raw in (
        values[KEY][:-1] + ',"language":"en"}',
        " " * 4097,
        '{"x":NaN}',
        '{"x":' + "[" * 5 + '"x"' + "]" * 5 + "}",
        json.dumps({"x": ["x"] * 129}),
    ):
        with pytest.raises(ValueError):
            load_controlled_research({**values, KEY: raw})
    for field in json.loads(values[KEY]):
        payload = json.loads(values[KEY])
        del payload[field]
        with pytest.raises(ValueError):
            load_controlled_research({**values, KEY: json.dumps(payload)})
    for mode in (
        "igdb_only",
        "metadata_search",
        "metadata_selected",
        "steam_store_selected",
    ):
        with pytest.raises(ValueError):
            load_controlled_research({**values, "GMI_BFF_RESEARCH_MODE": mode})
    for key in (
        "GMI_BFF_RESEARCH_METADATA",
        "GMI_BFF_RESEARCH_STEAM_STORE",
        "GMI_BFF_RESEARCH_OWNER",
    ):
        mixed = {**values, key: "residual"}
        with pytest.raises(ValueError):
            load_controlled_research(mixed)
        closed = load_controlled_research({**mixed, "GMI_BFF_RESEARCH_MODE": "closed"})
        assert closed is not None and closed.mode == "closed"
    with pytest.raises(ValueError):
        load_controlled_research({**inputs(), KEY: values[KEY]})
    assert KEY in BFF_CONFIGURATION_KEYS


@pytest.mark.parametrize("browser", [False, True])
def test_asgi_exact_routes_and_rejections_before_body_read(browser: bool) -> None:
    reached: list[str] = []

    async def app(scope: Any, receive: Any, send: Any) -> None:
        reached.append(scope["path"])
        assert scope["scheme"] == "https"
        await send({"type": "http.response.start", "status": 204, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    ingress = RenderFreeIngress(
        app,
        host="test.invalid",
        research_mode="steam_feedback_selected",
        research_families=configuration(browser).families,
    )
    allowed = {
        DIRECT,
        "/api/v1/game-identities/matches/resolve",
        "/api/v1/research-reports/regeneration-intents/run",
        "/api/v1/reports/report-012345abcdef/regeneration-intents",
    }
    if browser:
        allowed |= {BROWSER, CHILD}

    async def run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(ingress), base_url="http://test.invalid"
        ) as client:
            for path in allowed:
                assert (await client.post(path)).status_code == 204
            for path in {
                BROWSER,
                CHILD,
                DIRECT + "/",
                DIRECT + "?x=1",
                "/api/v1/research-reports/igdb-steam-store-profile",
                "/api/v1/research-reports/igdb-steam-store-profile/user-page",
                "/api/v1/research-reports/igdb-game-profile",
                "/api/v1/research-reports/%69gdb-steam-store-player-feedback",
            } - allowed:
                before = len(reached)
                assert (await client.post(path)).status_code == 503
                assert len(reached) == before
            assert (await client.get(DIRECT)).status_code == 503

    asyncio.run(run())
    scope = {
        "path": DIRECT,
        "raw_path": DIRECT.encode(),
        "method": "POST",
        "query_string": b"",
        "root_path": "",
    }
    for changes in (
        {"root_path": "/mounted"},
        {"query_string": b"x"},
        {"raw_path": b"/encoded"},
        {"method": "PUT"},
    ):
        assert not ingress._allows_research(cast(Any, {**scope, **changes}))
