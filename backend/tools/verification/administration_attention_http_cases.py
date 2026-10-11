"""Attention acknowledgement through real session, CSRF and operator SQL."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx

from game_market_intel.administration_attention import (
    AttentionAcknowledgement,
    IncidentAttention,
)
from game_market_intel.api.bff_administration_incidents import INCIDENT_PATH
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
    SessionHmacKeyring,
)
from tools.verification import administration_http_cases as http
from tools.verification.administration_attention_cases import MARKERS, seed
from tools.verification.administration_incident_cases import incident
from tools.verification.administration_incident_read_cases import request
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.r6_browser_contract import ORIGIN


async def exercise(admin, app, tokens, item):
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=ORIGIN
        ) as client,
    ):
        headers = await http.headers(client, tokens[0])
        query = {"incident_id": str(item)}
        before = snapshot_data(admin)
        state = await request(client, headers, "attention", query, IncidentAttention)
        assert state.unread and state.attention_mask == 1
        assert state.cost_state == "records_missing"
        again = await request(client, headers, "attention", query, IncidentAttention)
        assert again.model_dump(exclude={"observed_at"}) == state.model_dump(
            exclude={"observed_at"}
        )
        assert snapshot_data(admin) == before

        proposal = {
            **query,
            "revision": state.revision,
            "attention_mask": state.attention_mask,
            "request_id": str(uuid4()),
        }
        # Concurrent delivery and a later retry replay the same audited receipt.
        receipts = await asyncio.gather(
            *(
                request(
                    client,
                    headers,
                    "acknowledge-attention",
                    proposal,
                    AttentionAcknowledgement,
                )
                for _ in range(2)
            )
        )
        assert receipts[0] == receipts[1]
        marked = snapshot_data(admin)
        assert (
            await request(
                client,
                headers,
                "acknowledge-attention",
                proposal,
                AttentionAcknowledgement,
            )
            == receipts[0]
        )
        current = await request(client, headers, "attention", query, IncidentAttention)
        assert not current.unread
        assert current.cost_state == state.cost_state
        assert current.pending_since == state.pending_since
        assert snapshot_data(admin) == marked
        assert {k: v for k, v in marked.items() if k not in MARKERS} == {
            k: v for k, v in before.items() if k not in MARKERS
        }

        for operation, payload, status in (
            ("acknowledge-attention", {**proposal, "attention_mask": 0}, 409),
            ("attention", {"incident_id": str(uuid4())}, 409),
            ("attention", {**query, "owner_user_id": str(uuid4())}, 400),
        ):
            response = await client.post(
                INCIDENT_PATH + "/" + operation, headers=headers, json=payload
            )
            assert response.status_code == status
            assert response.json()["data"] is None
            assert "set-cookie" not in response.headers
        assert snapshot_data(admin) == marked

        other_headers = await http.headers(client, tokens[1])
        other = await request(
            client, other_headers, "attention", query, IncidentAttention
        )
        assert other.unread and other.acknowledged_mask == 0
        ordinary_headers = await http.headers(client, tokens[2])
        before_refusal = snapshot_data(admin)
        for operation, payload in (
            ("attention", query),
            ("acknowledge-attention", proposal),
        ):
            response = await client.post(
                INCIDENT_PATH + "/" + operation, headers=ordinary_headers, json=payload
            )
            assert response.status_code == 403
            assert response.json()["data"] is None
            assert "set-cookie" not in response.headers
        assert snapshot_data(admin) == before_refusal


def verify(resources, elevated, ordinary):
    admin, *_ = resources
    with admin.begin() as c:
        product = seed(c, ordinary.owner, datetime.now(UTC) - timedelta(days=2))
    item, _ = incident(admin, ordinary.owner, "product", product)
    codec = ApplicationSessionTokenCodec(
        SessionHmacKeyring(active_key_id="adminsynthetic", active_key_bytes=b"S" * 32)
    )
    provider_calls = []
    with http.cookie_bindings(admin, (*elevated, ordinary), codec) as tokens:
        app = http.make_app(resources, codec, provider_calls)
        asyncio.run(exercise(admin, app, tokens, item))
    assert provider_calls == []
    return dict(
        attention_http_guarded_read_and_acknowledgement=True,
        attention_http_personal_unread_and_readonly_recovery=True,
        attention_http_concurrent_replay_and_conflict=True,
        attention_http_preserves_cost_execution_and_sessions=True,
        attention_http_missing_records_not_zero_cost=True,
        attention_http_provider_calls=0,
    )
