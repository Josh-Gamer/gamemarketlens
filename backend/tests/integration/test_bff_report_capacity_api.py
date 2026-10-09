"""Real BFF capacity admission and paid late-publication conflict coverage."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_direct_research_models import DirectFamily
from game_market_intel.research_reports.report_history_validation import (
    validate_active_report,
)
from game_market_intel.storage.report_history_records import (
    AutomaticReportCapacityFullError,
)
from tools.verification.postgresql_foundation import _report_fixture

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        selected_request,
    )
    from test_bff_report_continuation_api import (
        CREATE,
        FEEDBACK,
        PATHS,
        REGEN_FEEDBACK,
        REGEN_STORE,
        RUN,
        SAME_ORIGIN,
        STORE,
        ContinuationMemory,
        ProtocolTransport,
        begin_browser,
        continuation_client,
        direct_intent,
        initial_browser,
        signed_in,
        submit_body,
    )
    from test_bff_report_history_api import key as key
else:
    from tests.integration.test_bff_report_continuation_api import (
        CREATE,
        FEEDBACK,
        PATHS,
        REGEN_FEEDBACK,
        REGEN_STORE,
        RUN,
        SAME_ORIGIN,
        STORE,
        ContinuationMemory,
        ProtocolTransport,
        begin_browser,
        continuation_client,
        direct_intent,
        initial_browser,
        signed_in,
        submit_body,
    )
    from tests.integration.test_bff_report_history_api import key as key
    from tests.unit.test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        selected_request,
    )


def fill(memory: ContinuationMemory, owner: UUID, count: int = 5) -> None:
    for index in range(count - sum(o == owner for o, _ in memory.saved)):
        fixture = _report_fixture(
            owner,
            f"report-{1000 + index:012x}",
            "research_report_igdb_game_profile_run",
        )
        memory.add(owner, validate_active_report(fixture.row, fixture.artifacts, owner))


def business(
    memory: ContinuationMemory, sources: SyntheticSources, model: SyntheticModel
) -> tuple[Any, ...]:
    return (
        tuple(sources.calls),
        tuple(model.calls),
        len(model.costs.operations),
        model.costs.spent,
        model.costs.held,
        tuple(memory.publications),
        dict(memory.saved),
        set(memory.retired),
    )


def full(response: httpx.Response) -> None:
    assert response.status_code == 409, response.text
    assert response.json()["data"] is None
    assert response.json()["errors"][0]["code"] == "report_capacity_full"


@pytest.mark.parametrize(
    "family", ["igdb", "wikidata", "combined", "steam", "feedback"]
)
def test_direct_full_precedes_reserve_sources_and_model(
    key: rsa.RSAPrivateKey, family: DirectFamily
) -> None:
    async def run() -> None:
        memory, sources, model = (
            ContinuationMemory(),
            SyntheticSources(),
            SyntheticModel(),
        )
        provider = ProtocolTransport(key, memory)
        async with continuation_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            fill(memory, owner)
            fill(memory, uuid4())  # Other owner cannot add or release A's slots.
            headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            before = business(memory, sources, model)
            full(
                await client.post(
                    PATHS[family], headers=headers, json=selected_request(family)
                )
            )
            assert business(memory, sources, model) == before
            listing = await client.get("/api/v1/reports", headers=SAME_ORIGIN)
            assert len(listing.json()["data"]["reports"]) == 5
            identifier = listing.json()["data"]["reports"][0]["report_id"]
            path = "/api/v1/reports/" + identifier
            detail = await client.get(path, headers=SAME_ORIGIN)
            assert detail.status_code == 200
            artifact = detail.json()["data"]["artifacts"]["markdown"]
            downloaded = await client.get(
                artifact["download_path"], headers=SAME_ORIGIN
            )
            assert (
                downloaded.content
                == memory.saved[(owner, identifier)].report_markdown_bytes
            )
            search = await client.post(
                PATHS["search"], headers=headers, json={"game_name": "Synthetic Quest"}
            )
            assert search.status_code == 200
            assert model.calls == [] and model.costs.operations == {}
            deleted = await client.request("DELETE", path, headers=headers, json={})
            assert deleted.status_code == 200
            memory.report_runtime.reports.require_capacity(owner)  # type: ignore[union-attr]
            allowed = await client.post(
                PATHS[family], headers=headers, json=selected_request(family)
            )
            assert allowed.status_code == 200, allowed.text
            assert allowed.json()["data"]["history_capture"]["status"] == "saved"

    asyncio.run(run())


@pytest.mark.parametrize(
    "mode",
    [
        "intent",
        "run",
        "steam_begin",
        "feedback_begin",
        "steam_submit",
        "feedback_submit",
        "steam_cancel",
        "feedback_cancel",
        "steam_child_begin",
        "feedback_child_begin",
        "steam_child_submit",
        "feedback_child_submit",
    ],
)
def test_full_continuations_consume_only_existing_claim_and_allow_cancel(
    key: rsa.RSAPrivateKey, mode: str
) -> None:
    async def run() -> None:
        memory, sources, model = (
            ContinuationMemory(),
            SyntheticSources(),
            SyntheticModel(),
        )
        provider = ProtocolTransport(key, memory)
        async with continuation_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            entry_now = [100.0]
            assert memory.direct is not None
            memory.direct.admission._clock = lambda: entry_now[0]
            family: DirectFamily = (
                "feedback" if mode.startswith("feedback") else "steam"
            )
            path = STORE if family == "steam" else FEEDBACK
            if mode in {"intent", "run"}:
                parent, body = await direct_intent(client, headers)
                path = (
                    CREATE.replace("{report_id}", parent) if mode == "intent" else RUN
                )
                if mode == "intent":
                    body = {}
            elif "child" in mode:
                initial = await initial_browser(client, headers, sources, family)
                parent = initial.json()["data"]["history_capture"]["report_id"]
                intent = await client.post(
                    CREATE.replace("{report_id}", parent), headers=headers, json={}
                )
                assert intent.status_code == 200, intent.text
                path = REGEN_STORE if family == "steam" else REGEN_FEEDBACK
                body = {
                    "handoff_stage": "begin",
                    "regeneration_intent_id": intent.json()["data"][
                        "regeneration_intent_id"
                    ],
                }
                if mode.endswith("submit"):
                    paired = await client.post(path, headers=headers, json=body)
                    assert paired.status_code == 200, paired.text
                    body = submit_body(paired.json()["data"], sources)
            else:
                body = await begin_browser(client, headers, sources, family)
                if mode.endswith("begin"):
                    body = dict(selected_request(family), handoff_stage="begin")
                elif mode.endswith("cancel"):
                    body = {
                        k: v
                        for k, v in body.items()
                        if k
                        not in {
                            "capture_method",
                            "capture_protocol",
                            "page_url",
                            "page_html",
                        }
                    }
                    body.update(handoff_stage="cancel", cancel_reason="user_cancelled")
            # Capacity and consumed-claim checks start after setup entry debits expire.
            entry_now[0] += 60.0
            fill(memory, owner)
            before = business(memory, sources, model)
            result = await client.post(path, headers=headers, json=body)
            if mode.endswith("cancel"):
                assert result.status_code == 200, result.text
                assert result.json()["data"]["cancelled"] is True
            else:
                full(result)
            assert business(memory, sources, model) == before
            if mode.endswith("submit") or mode in {"run"}:
                replay = await client.post(path, headers=headers, json=body)
                assert replay.status_code == 409
                assert replay.json()["errors"][0]["code"] != "report_capacity_full"
                assert business(memory, sources, model) == before

    asyncio.run(run())


@pytest.mark.parametrize("invalid", ["unavailable", "invalid", "overfull"])
def test_unknown_capacity_never_starts_business(
    key: rsa.RSAPrivateKey, invalid: str
) -> None:
    async def run() -> None:
        memory, sources, model = (
            ContinuationMemory(),
            SyntheticSources(),
            SyntheticModel(),
        )
        provider = ProtocolTransport(key, memory)
        async with continuation_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            if invalid == "overfull":
                fill(memory, owner, 6)
            elif invalid == "invalid":
                memory.list_result = ("not-a-report",)
            else:

                def unavailable() -> None:
                    raise RuntimeError("Synthetic history read failure")

                memory.report_hook = unavailable
            before = business(memory, sources, model)
            result = await client.post(
                PATHS["igdb"],
                headers=dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf}),
                json=selected_request("igdb"),
            )
            assert result.status_code >= 400
            assert business(memory, sources, model) == before
            memory.report_hook = None

    asyncio.run(run())


@pytest.mark.parametrize("mode", ["direct", "child", "browser"])
def test_paid_capacity_conflict_keeps_generated_result_and_settles_cost(
    key: rsa.RSAPrivateKey, mode: str
) -> None:
    async def run() -> None:
        memory, sources, model = (
            ContinuationMemory(),
            SyntheticSources(),
            SyntheticModel(),
        )
        provider = ProtocolTransport(key, memory)
        async with continuation_client(memory, provider, sources, model) as client:
            owner, csrf = await signed_in(client, provider)
            headers = dict(SAME_ORIGIN, **{"X-GMI-CSRF": csrf})
            if mode == "child":
                _, body = await direct_intent(client, headers)
                path = RUN
            elif mode == "browser":
                body = await begin_browser(client, headers, sources, "steam")
                path = STORE
            else:
                body, path = selected_request("igdb"), PATHS["igdb"]
            fill(memory, owner, 4)
            before = dict(memory.saved), model.costs.spent, len(model.costs.operations)
            memory.publication_error = AutomaticReportCapacityFullError()
            result = await client.post(path, headers=headers, json=body)
            assert result.status_code == 200, result.text
            data = result.json()["data"]
            assert data["history_capture"]["status"] == "conflict"
            assert data["history_capture"]["detail_path"] is None
            assert data["result"]["rendered_markdown"]
            assert data["result"]["json_export"]
            warning = result.json()["warnings"][0]
            assert warning["code"] == "report_capacity_full"
            assert "usage still applies" in warning["message"]
            assert memory.saved == before[0]
            assert model.costs.spent == before[1] + 880
            assert len(model.costs.operations) == before[2] + 1
            assert model.costs.held == 0

    asyncio.run(run())
