"""Whole-history unread badge over real guarded HTTP and a restricted principal."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.administration_attention import (
    AttentionAcknowledgement,
    AttentionSummary,
    IncidentAttention,
)
from game_market_intel.administration_incidents import IncidentPage
from game_market_intel.api.bff_administration_incidents import INCIDENT_PATH
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
    SessionHmacKeyring,
)
from tools.verification import administration_http_cases as http
from tools.verification import administration_identity_cases as identity
from tools.verification.administration_attention_cases import (
    acknowledge,
    read,
    seed,
)
from tools.verification.administration_incident_cases import incident
from tools.verification.administration_incident_read_cases import request
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.r6_browser_contract import ORIGIN

SUMMARY = text("SELECT gmi.read_administration_attention_summary(:owner)")


def empty(resources, actor):
    admin, runtime, *_ = resources
    before = snapshot_data(admin)
    assert before["administration_incidents"] == []
    value = identity.invoke(
        runtime.operator_engine, actor, SUMMARY, dict(owner=actor.owner)
    )
    assert value["has_unread"] is False
    assert snapshot_data(admin) == before


async def exercise(resources, app, tokens, actor, other, target, product):
    admin, runtime, *_ = resources
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=ORIGIN
        ) as client,
    ):
        headers = await http.headers(client, tokens[0])
        before = snapshot_data(admin)
        page = await request(client, headers, "read", {}, IncidentPage)
        assert page.next_cursor is not None
        assert target not in {item.incident_id for item in page.items}
        assert all(i.revision == i.acknowledged_revision for i in page.items)
        # Every journal revision is read; only an old unseen priority remains.
        assert (
            await request(client, headers, "summary", {}, AttentionSummary)
        ).has_unread
        assert snapshot_data(admin) == before

        state = await request(
            client,
            headers,
            "attention",
            {"incident_id": str(target)},
            IncidentAttention,
        )
        assert state.revision == state.acknowledged_revision
        assert state.attention_mask == 1 and state.acknowledged_mask == 0
        proposal = dict(
            incident_id=str(target),
            revision=state.revision,
            attention_mask=state.attention_mask,
            request_id=str(uuid4()),
        )
        await request(
            client, headers, "acknowledge-attention", proposal, AttentionAcknowledgement
        )
        marked = snapshot_data(admin)
        # Target execution locks cannot block the read-only badge.
        with admin.connect() as held:
            transaction = held.begin()
            for table in ("users", "model_risk_isolations", "administration_incidents"):
                column = "user_id" if table == "users" else "owner_user_id"
                held.execute(
                    text(
                        f"SELECT 1 FROM gmi.{table} WHERE {column}=:o FOR NO KEY UPDATE"
                    ),
                    dict(o=other.owner),
                )
            assert not (
                await request(client, headers, "summary", {}, AttentionSummary)
            ).has_unread
            transaction.rollback()
        assert snapshot_data(admin) == marked

        other_headers = await http.headers(client, tokens[1])
        assert (
            await request(client, other_headers, "summary", {}, AttentionSummary)
        ).has_unread
        ordinary_headers = await http.headers(client, tokens[2])
        response = await client.post(
            INCIDENT_PATH + "/summary", headers=ordinary_headers, json={}
        )
        assert response.status_code == 403 and response.json()["data"] is None
        assert "set-cookie" not in response.headers
        headers = await http.headers(client, tokens[0])

        # A new stage in the old product reopens journal unread, not a new incident.
        with admin.begin() as c:
            seed(c, other.owner, datetime.now(UTC), product=product, kind="translation")
        assert (
            await request(client, headers, "summary", {}, AttentionSummary)
        ).has_unread
        latest = await request(
            client,
            headers,
            "attention",
            {"incident_id": str(target)},
            IncidentAttention,
        )
        assert latest.revision > state.revision
        await request(
            client,
            headers,
            "acknowledge-attention",
            dict(
                incident_id=str(target),
                revision=latest.revision,
                attention_mask=latest.attention_mask,
                request_id=str(uuid4()),
            ),
            AttentionAcknowledgement,
        )
        settled_marker = snapshot_data(admin)
        assert not (
            await request(client, headers, "summary", {}, AttentionSummary)
        ).has_unread
        assert snapshot_data(admin) == settled_marker


def verify(resources, elevated, ordinary):
    admin, runtime, *_ = resources
    actor, other = elevated
    with admin.begin() as c:
        product = seed(c, other.owner, datetime.now(UTC) - timedelta(days=2))
        for _ in range(21):
            seed(c, other.owner, datetime.now(UTC) - timedelta(days=2))
    target, _ = incident(admin, other.owner, "product", product)
    with admin.connect() as c:
        items = c.scalars(
            text("SELECT incident_id FROM gmi.administration_incidents")
        ).all()
    # Explicitly mark all observed revisions, but leave target's priority unseen.
    for item in items:
        state = read(runtime.operator_engine, actor, item)
        acknowledge(
            runtime.operator_engine,
            actor,
            state,
            mask=0 if item == target else state.attention_mask,
        )
    codec = ApplicationSessionTokenCodec(
        SessionHmacKeyring(active_key_id="adminsynthetic", active_key_bytes=b"S" * 32)
    )
    provider_calls = []
    with http.cookie_bindings(admin, (*elevated, ordinary), codec) as tokens:
        app = http.make_app(resources, codec, provider_calls)
        asyncio.run(exercise(resources, app, tokens, actor, other, target, product))
    assert provider_calls == []
    return dict(
        attention_summary_empty_and_fully_read_false=True,
        attention_summary_old_priority_outside_first_page=True,
        attention_summary_new_revision_after_acknowledgement=True,
        attention_summary_personal_guarded_http=True,
        attention_summary_no_target_lock_wait_or_source_write=True,
        attention_summary_provider_calls=0,
    )
