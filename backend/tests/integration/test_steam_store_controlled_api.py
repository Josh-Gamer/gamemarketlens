"""Controlled Store through actual HTTPX classification, session and cost seams."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
)
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageService,
)
from game_market_intel.sources.steam_store_transport import HttpxSteamStoreTransport
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission

if TYPE_CHECKING:
    import test_bff_direct_research_runtime as fixtures
    import test_bff_report_continuation_api as base
    from test_bff_report_continuation_api import key as key
    from test_controlled_research_api import controlled_client
else:
    from tests.integration import test_bff_report_continuation_api as base
    from tests.integration.test_bff_report_continuation_api import key as key
    from tests.integration.test_controlled_research_api import controlled_client
    from tests.unit import test_bff_direct_research_runtime as fixtures


@asynccontextmanager
async def store_client(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, browser: bool = True
) -> AsyncIterator[tuple[Any, ...]]:
    async with controlled_client(key, monkeypatch) as values:
        client, memory, sources, model, owner, headers, old, now, probe = values
        monkeypatch.setattr(fixtures, "TITLE", "Synthetic Quest")
        gate = ControlledResearchAdmission(
            replace(
                old.config,
                mode="steam_store_selected",
                query="Synthetic Quest",
                igdb_title="Synthetic Quest",
                steam_app_id=1145360,
                steam_title="Synthetic Quest",
                families=("steam", "steam_browser") if browser else ("steam",),
            ),
            lambda: now[0],
        )
        direct = memory.direct
        assert direct is not None
        object.__setattr__(direct, "controlled_research", gate)
        object.__setattr__(
            direct,
            "_cost_admission",
            ResearchCostAdmission(cast(Any, lambda owner: probe), controlled=gate),
        )
        state: dict[str, Any] = {"case": "ok", "arrivals": 0}

        def handle(request: httpx.Request) -> httpx.Response:
            state["arrivals"] += 1
            assert request.url == "https://store.steampowered.com/app/1145360/"
            if state["case"] in ("age", "redirect"):
                return httpx.Response(
                    302,
                    headers={
                        "Location": "https://store.steampowered.com/agecheck/app/1145360/"
                        if state["case"] == "age"
                        else "https://example.invalid/"
                    },
                )
            if state["case"] == "429":
                return httpx.Response(429)
            return httpx.Response(
                200,
                headers={"Content-Type": "text/html"},
                stream=httpx.ByteStream(
                    (
                        sources.steam_html if state["case"] == "ok" else "<html></html>"
                    ).encode()
                ),
            )

        transport = HttpxSteamStoreTransport(transport=httpx.MockTransport(handle))
        object.__setattr__(
            direct,
            "_steam",
            SteamStoreProductPageService(transport, utc_clock=lambda: memory.now),
        )
        yield (*values[:6], gate, now, probe, state)


def test_direct_browser_roots_and_children(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def run() -> None:
        async with store_client(key, monkeypatch) as values:
            client, memory, sources, model, owner, headers, _, _, probe, state = values
            entry_now = [100.0]
            assert memory.direct is not None
            memory.direct.admission._clock = lambda: entry_now[0]
            request = fixtures.selected_request("steam")
            begin = dict(request, handoff_stage="begin")
            assert (
                await client.post(base.STORE, headers=headers, json=begin)
            ).status_code == 409
            assert sources.calls == model.calls == probe.calls == []

            async def saved(response: httpx.Response) -> str:
                assert response.status_code == 200, response.text
                capture = response.json()["data"]["history_capture"]
                assert capture["status"] == "saved"
                report = memory.saved[(owner, capture["report_id"])]
                detail = await client.get(capture["detail_path"], headers=headers)
                assert detail.status_code == 200
                for kind, raw in (
                    ("json", report.report_json_bytes),
                    ("markdown", report.report_markdown_bytes),
                ):
                    artifact = detail.json()["data"]["artifacts"][kind]
                    download = await client.get(
                        artifact["download_path"], headers=headers
                    )
                    assert download.content == raw
                report_id = capture["report_id"]
                assert isinstance(report_id, str)
                return report_id

            direct_parent = await saved(
                await client.post(base.PATHS["steam"], headers=headers, json=request)
            )
            intent = await client.post(
                base.CREATE.replace("{report_id}", direct_parent),
                headers=headers,
                json={},
            )
            assert intent.status_code == 200, intent.text
            body = {
                "regeneration_intent_id": intent.json()["data"][
                    "regeneration_intent_id"
                ]
            }
            direct_child = await saved(
                await client.post(base.RUN, headers=headers, json=body)
            )
            assert (
                memory.saved[(owner, direct_child)].report.parent_report_id
                == direct_parent
            )
            # Separate direct and browser phases without advancing pairing TTLs.
            entry_now[0] += 60.0
            state["case"] = "age"
            calls = len(model.calls)
            gated = await client.post(
                base.PATHS["steam"], headers=headers, json=request
            )
            assert (
                gated.status_code == 409
                and gated.json()["errors"][0]["code"] == "source_age_gate_required"
            )
            assert len(model.calls) == calls and probe.calls[-4:] == [
                "reserve",
                "commit",
                "close",
                "commit",
            ]
            paired = await client.post(base.STORE, headers=headers, json=begin)
            assert paired.status_code == 200, paired.text
            submit = base.submit_body(paired.json()["data"], sources)
            arrived = state["arrivals"]
            parent = await saved(
                await client.post(base.STORE, headers=headers, json=submit)
            )
            assert state["arrivals"] == arrived
            assert (
                await client.post(base.STORE, headers=headers, json=submit)
            ).status_code == 409
            # Old-pairing rejection and the valid child share a fresh entry window.
            entry_now[0] += 60.0
            intent = await client.post(
                base.CREATE.replace("{report_id}", parent), headers=headers, json={}
            )
            assert intent.status_code == 200, intent.text
            paired2 = await client.post(
                base.REGEN_STORE,
                headers=headers,
                json={
                    "handoff_stage": "begin",
                    "regeneration_intent_id": intent.json()["data"][
                        "regeneration_intent_id"
                    ],
                },
            )
            assert paired2.status_code == 200, paired2.text
            assert (
                paired2.json()["data"]["pairing_id"]
                != paired.json()["data"]["pairing_id"]
            )
            assert (
                await client.post(base.REGEN_STORE, headers=headers, json=submit)
            ).status_code == 409
            child = await saved(
                await client.post(
                    base.REGEN_STORE,
                    headers=headers,
                    json=base.submit_body(paired2.json()["data"], sources),
                )
            )
            stored = memory.saved[(owner, child)]
            assert (
                stored.report.parent_report_id == stored.report.root_report_id == parent
            )
            assert stored.report.generation_number == 1
            assert (
                stored.regeneration_descriptor_json
                == memory.saved[(owner, parent)].regeneration_descriptor_json
            )
            assert state["arrivals"] == arrived
            assert probe.calls.count("reserve") == 5
            assert probe.calls.count("dispatch") == probe.calls.count("settle") == 8
            assert probe.calls.count("close") == 5

    asyncio.run(run())


@pytest.mark.parametrize("case", ["redirect", "429", "content", "direct_only"])
def test_no_false_eligibility(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    async def run() -> None:
        async with store_client(key, monkeypatch, case != "direct_only") as values:
            client, _, sources, model, _, headers, _, _, probe, state = values
            state["case"] = "age" if case == "direct_only" else case
            request = fixtures.selected_request("steam")
            response = await client.post(
                base.PATHS["steam"], headers=headers, json=request
            )
            assert response.status_code != 200
            assert not response.json().get("data")
            assert model.calls == []
            assert probe.calls == ["reserve", "commit", "close", "commit"]
            before = len(sources.calls), state["arrivals"]
            begin = await client.post(
                base.STORE, headers=headers, json=dict(request, handoff_stage="begin")
            )
            assert begin.status_code != 200
            assert before == (len(sources.calls), state["arrivals"])

    asyncio.run(run())
