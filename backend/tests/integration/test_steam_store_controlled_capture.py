"""Store capture truthfulness and cleanup with controlled execution still active."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.storage.persistence_errors import PersistenceConflictError

if TYPE_CHECKING:
    import test_bff_direct_research_runtime as fixtures
    import test_bff_report_continuation_api as base
    from test_bff_report_continuation_api import key as key
    from test_steam_store_controlled_api import store_client
else:
    from tests.integration import test_bff_report_continuation_api as base
    from tests.integration.test_bff_report_continuation_api import key as key
    from tests.integration.test_steam_store_controlled_api import store_client
    from tests.unit import test_bff_direct_research_runtime as fixtures


@pytest.mark.parametrize("browser", [False, True])
@pytest.mark.parametrize(
    ("point", "status", "durable"),
    [
        ("operation", "save_unavailable", False),
        ("commit", "commit_uncertain", False),
        ("commit_after", "commit_uncertain", True),
        ("close", "committed_response_unavailable", True),
        ("conflict", "conflict", False),
    ],
)
def test_controlled_capture_truthfulness(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    browser: bool,
    point: str,
    status: str,
    durable: bool,
) -> None:
    async def run() -> None:
        async with store_client(key, monkeypatch) as values:
            client, memory, sources, model, _, headers, _, _, probe, state = values
            body = fixtures.selected_request("steam")
            path = base.PATHS["steam"]
            if browser:
                state["case"] = "age"
                assert (
                    await client.post(path, headers=headers, json=body)
                ).status_code == 409
                issued = await client.post(
                    base.STORE, headers=headers, json=dict(body, handoff_stage="begin")
                )
                assert issued.status_code == 200
                body = base.submit_body(issued.json()["data"], sources)
                path = base.STORE
            if point == "conflict":
                memory.publication_error = PersistenceConflictError()
            else:
                memory.fault = ("report_publish", point)
            response = await client.post(path, headers=headers, json=body)
            if point == "operation":
                assert response.status_code == 503, response.text
                assert response.json()["data"] is None
                assert (
                    response.json()["errors"][0]["code"] == "report_result_unavailable"
                )
            else:
                assert response.status_code == 200, response.text
                capture = response.json()["data"]["history_capture"]
                assert capture["status"] == status and capture["detail_path"] is None
            assert bool(memory.saved) is durable
            assert sum(c[0] == "report_publish" for c in memory.report_calls) == 1
            assert model.calls == ["extraction", "selection"]
            assert probe.calls.count("settle") == 2
            assert probe.calls.count("close") == (2 if browser else 1)
            if browser:
                assert (
                    await client.post(path, headers=headers, json=body)
                ).status_code == 409

    asyncio.run(run())


def test_cancel_after_window_expiry_only_cleans_flow(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def run() -> None:
        async with store_client(key, monkeypatch) as values:
            client, _, sources, model, _, headers, gate, now, probe, state = values
            state["case"] = "age"
            request = fixtures.selected_request("steam")
            assert (
                await client.post(base.PATHS["steam"], headers=headers, json=request)
            ).status_code == 409
            paired = await client.post(
                base.STORE, headers=headers, json=dict(request, handoff_stage="begin")
            )
            assert paired.status_code == 200
            issue = paired.json()["data"]
            now[0] = gate.config.ends_at
            before = (
                list(probe.calls),
                list(sources.calls),
                list(model.calls),
                state["arrivals"],
            )
            cancel = dict(
                request,
                handoff_stage="cancel",
                cancel_reason="user_cancelled",
                **{
                    name: issue[name]
                    for name in ("pairing_id", "pairing_token", "bridge_nonce")
                },
            )
            assert (
                await client.post(base.STORE, headers=headers, json=cancel)
            ).status_code == 200
            assert before == (
                probe.calls,
                sources.calls,
                model.calls,
                state["arrivals"],
            )
            assert (
                await client.post(
                    base.STORE, headers=headers, json=base.submit_body(issue, sources)
                )
            ).status_code != 200

    asyncio.run(run())
