"""Manual verification HTTP with real session/RLS and one synthetic timeout."""

from __future__ import annotations

import asyncio
import json
from threading import Event
from uuid import uuid4

import httpx

from game_market_intel.administration_recovery import ManualRecoveryPreview
from game_market_intel.administration_recovery_execution import ManualRecoveryStatus
from game_market_intel.api.bff_administration_incidents import INCIDENT_PATH
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
    SessionHmacKeyring,
)
from tools.verification import administration_http_cases as http
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.r6_browser_contract import ORIGIN


class Lookup:
    def __init__(self):
        self.started, self.release = Event(), Event()
        self.calls = 0
        self.closed = 0

    def retrieve(self, identifier, request_id, timeout):
        self.calls += 1
        assert identifier == "resp_synthetic_manual"
        assert request_id.startswith("gml-recovery-") and 0 < timeout <= 20
        self.started.set()
        assert self.release.wait(5), "Synthetic response was not released."
        raise TimeoutError("Synthetic transport failure")

    def close(self):
        self.closed += 1


async def post(client, headers, operation, payload):
    return await client.post(
        INCIDENT_PATH + "/" + operation, headers=headers, json=payload
    )


async def exercise(admin, app, tokens, target, lookup):
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=ORIGIN
        ) as client,
    ):
        ordinary = await http.headers(client, tokens[2])
        refused = await post(
            client, ordinary, "recovery-preview", target.model_dump(mode="json")
        )
        assert refused.status_code == 403 and lookup.calls == 0
        headers = await http.headers(client, tokens[0])
        before = snapshot_data(admin)
        preview = await post(
            client, headers, "recovery-preview", target.model_dump(mode="json")
        )
        assert preview.status_code == 200, ("preview", preview.status_code)
        state = ManualRecoveryPreview.model_validate_json(
            json.dumps(preview.json()["data"])
        )
        assert state.refusal is None and snapshot_data(admin) == before
        proposal = dict(
            request_id=str(uuid4()),
            target=target.model_dump(mode="json"),
            snapshot_sha256=state.snapshot_sha256,
            reason="support_review",
        )
        wrong = await post(
            client,
            headers,
            "recovery-check",
            {**proposal, "snapshot_sha256": "0" * 64},
        )
        assert wrong.status_code == 409 and lookup.calls == 0
        assert wrong.json()["errors"] == [{"code": "recovery_conflict"}]
        assert snapshot_data(admin) == before
        no_csrf = await post(client, http.SAME, "recovery-check", proposal)
        assert no_csrf.status_code == 403 and snapshot_data(admin) == before

        pending = asyncio.create_task(post(client, headers, "recovery-check", proposal))
        try:
            assert await asyncio.to_thread(lookup.started.wait, 3)
            # Simulate the client's task disconnect after committed dispatch.
            pending.cancel()
            await asyncio.sleep(0)
        finally:
            lookup.release.set()
        try:
            await asyncio.wait_for(pending, 5)
        except asyncio.CancelledError:
            pass
        else:
            raise AssertionError(
                "Cancelled client task did not propagate cancellation."
            )
        assert lookup.calls == 1 and lookup.closed == 1
        after = snapshot_data(admin)
        allowed = {"administration_recovery_requests", "administration_recovery_checks"}
        assert {k: v for k, v in before.items() if k not in allowed} == {
            k: v for k, v in after.items() if k not in allowed
        }
        status_query = {"request_id": proposal["request_id"]}
        for operation, payload in (
            ("recovery-status", status_query),
            ("recovery-check", proposal),
            ("recovery-status", status_query),
        ):
            response = await post(client, headers, operation, payload)
            assert response.status_code == 200, (operation, response.status_code)
            assert response.headers["cache-control"] == "no-store"
            assert "set-cookie" not in response.headers
            value = ManualRecoveryStatus.model_validate_json(
                json.dumps(response.json()["data"])
            )
            assert (
                value.state == "finished" and value.outcome == "transport_unavailable"
            )
            assert value.receipt.held_units == 300
            assert (
                "resp_" not in response.text and "DO_NOT_PROJECT" not in response.text
            )
        assert lookup.calls == 1 and lookup.closed == 1
        assert snapshot_data(admin) == after

        other = await http.headers(client, tokens[1])
        result = await post(client, other, "recovery-check", proposal)
        assert result.status_code == 409 and lookup.calls == 1
        public = await http.headers(client, tokens[2])
        for operation, payload in (
            ("recovery-status", status_query),
            ("recovery-check", proposal),
        ):
            result = await post(client, public, operation, payload)
            assert result.status_code == 403 and result.json()["data"] is None
        assert snapshot_data(admin) == after


def verify(resources, actors, ordinary, target):
    admin, *_ = resources
    codec = ApplicationSessionTokenCodec(
        SessionHmacKeyring(active_key_id="adminsynthetic", active_key_bytes=b"S" * 32)
    )
    lookup, identity_calls = Lookup(), []
    with http.cookie_bindings(admin, (*actors, ordinary), codec) as tokens:
        app = http.make_app(
            resources,
            codec,
            identity_calls,
            recovery_lookup=lambda: (lookup, lookup.close),
        )
        asyncio.run(exercise(admin, app, tokens, target, lookup))
    assert identity_calls == []
    return dict(
        manual_http_real_session_csrf_and_web_principal=True,
        manual_http_preview_and_status_readonly=True,
        manual_http_cancel_drains_settlement=True,
        manual_http_replay_one_lookup=True,
        manual_http_unknown_fees_and_sessions_preserved=True,
        manual_http_other_actor_and_ordinary_refused=True,
        manual_http_synthetic_lookups=lookup.calls,
        manual_http_live_provider_calls=0,
    )
