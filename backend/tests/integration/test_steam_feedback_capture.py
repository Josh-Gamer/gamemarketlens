"""Reviews capture failures retain honest outcomes and never mint a root receipt."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
    ControlledResearchConfiguration,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError

if TYPE_CHECKING:
    import test_bff_direct_research_runtime as fixtures
    import test_bff_report_continuation_api as base
    from test_bff_report_continuation_api import key as key
    from test_steam_feedback_controlled_api import feedback_client
else:
    from tests.integration import test_bff_report_continuation_api as base
    from tests.integration.test_bff_report_continuation_api import key as key
    from tests.integration.test_steam_feedback_controlled_api import feedback_client
    from tests.unit import test_bff_direct_research_runtime as fixtures


@pytest.mark.parametrize("browser", [False, True])
@pytest.mark.parametrize(
    "point,status,durable",
    [
        ("operation", "save_unavailable", False),
        ("commit", "commit_uncertain", False),
        ("commit_after", "commit_uncertain", True),
        ("close", "committed_response_unavailable", True),
        ("conflict", "conflict", False),
    ],
)
def test_feedback_capture_truthfulness(
    key: rsa.RSAPrivateKey,
    monkeypatch: pytest.MonkeyPatch,
    browser: bool,
    point: str,
    status: str,
    durable: bool,
) -> None:
    async def run() -> None:
        async with feedback_client(key, monkeypatch) as values:
            client, memory, sources, model, _, headers, gate, _, probe, state = values
            body = fixtures.selected_request("feedback")
            path = base.PATHS["feedback"]
            if browser:
                state["case"] = "age"
                assert (
                    await client.post(path, headers=headers, json=body)
                ).status_code == 409
                issued = await client.post(
                    base.FEEDBACK,
                    headers=headers,
                    json=dict(body, handoff_stage="begin"),
                )
                assert issued.status_code == 200
                body = base.submit_body(issued.json()["data"], sources)
                path = base.FEEDBACK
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
            assert gate is None  # Generic local flow has no startup profile.
            assert sum(c[0] == "report_publish" for c in memory.report_calls) == 1
            assert model.calls == ["extraction", "selection"]
            assert probe.calls.count("settle") == 2
            assert probe.calls.count("close") == (2 if browser else 1)
            assert (
                len([call for call in sources.calls if call.startswith("review:")]) == 4
            )
            if browser:
                assert (
                    await client.post(path, headers=headers, json=body)
                ).status_code == 409

    asyncio.run(run())


@pytest.mark.parametrize("closed", [False, True])
def test_feedback_cancel_in_local_or_closed_profile_has_no_dispatch(
    key: rsa.RSAPrivateKey, monkeypatch: pytest.MonkeyPatch, closed: bool
) -> None:
    async def run() -> None:
        async with feedback_client(key, monkeypatch) as values:
            client, memory, sources, model, _, headers, gate, now, probe, state = values
            state["case"] = "age"
            request = fixtures.selected_request("feedback")
            assert (
                await client.post(base.PATHS["feedback"], headers=headers, json=request)
            ).status_code == 409
            paired = await client.post(
                base.FEEDBACK,
                headers=headers,
                json=dict(request, handoff_stage="begin"),
            )
            assert paired.status_code == 200
            issue = paired.json()["data"]
            if closed:
                assert memory.direct is not None
                object.__setattr__(
                    memory.direct,
                    "controlled_research",
                    ControlledResearchAdmission(
                        ControlledResearchConfiguration(), lambda: memory.now
                    ),
                )
            before = list(probe.calls), list(sources.calls), list(model.calls)
            cancel = dict(
                request,
                handoff_stage="cancel",
                cancel_reason="user_cancelled",
                **{
                    name: issue[name]
                    for name in ("pairing_id", "pairing_token", "bridge_nonce")
                },
            )
            cancelled = await client.post(base.FEEDBACK, headers=headers, json=cancel)
            # Closing a profile rejects its control surface; local cancellation
            # still consumes only the original owner/session-bound pairing.
            assert cancelled.status_code == (503 if closed else 200), cancelled.text
            if closed:
                assert cancelled.json()["errors"][0]["code"] == "service_unavailable"
            assert before == (probe.calls, sources.calls, model.calls)
            assert (
                await client.post(
                    base.FEEDBACK,
                    headers=headers,
                    json=base.submit_body(issue, sources),
                )
            ).status_code != 200

    asyncio.run(run())
