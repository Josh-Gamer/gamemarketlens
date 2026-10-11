"""Native protected incident reads, pagination, privacy and acknowledgement."""

from __future__ import annotations

import asyncio
import json
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.administration_incidents import (
    IncidentAcknowledgement,
    IncidentPage,
    IncidentTimeline,
)
from game_market_intel.api.bff_administration_incidents import INCIDENT_PATH
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
    SessionHmacKeyring,
)
from tools.verification import administration_http_cases as http
from tools.verification.administration_incident_cases import isolate
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.r6_browser_contract import ORIGIN


async def request(client, headers, operation, payload, model):
    response = await client.post(
        INCIDENT_PATH + "/" + operation, headers=headers, json=payload
    )
    assert response.status_code == 200, (operation, response.status_code)
    assert response.headers["cache-control"] == "no-store"
    assert "set-cookie" not in response.headers and len(response.content) <= 16384
    assert "DO_NOT_PROJECT" not in response.text
    return model.model_validate_json(json.dumps(response.json()["data"]))


def append_pagination_event(c, owner, product):
    # Synthetic journal revisions exercise paging only, not recovery semantics.
    # Keep the real one-operation-per-kind binding constraint intact.
    assert (
        c.execute(
            text(
                "INSERT INTO gmi.daily_product_events "
                "(owner_user_id,attempt_id,revision,action,state,occurred_at) "
                "SELECT owner_user_id,attempt_id,revision+1,'reconcile',state,"
                "clock_timestamp() FROM gmi.daily_product_events "
                "WHERE owner_user_id=:o AND attempt_id=:p "
                "ORDER BY revision DESC LIMIT 1"
            ),
            dict(o=owner, p=product),
        ).rowcount
        == 1
    )


async def exercise(resources, app, tokens, item, product, owner):
    admin, *_ = resources
    # Additional unchanged snapshots are pagination fixtures, not new recovery.
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=ORIGIN
        ) as client,
    ):
        headers = await http.headers(client, tokens[0])
        before = snapshot_data(admin)
        first = await request(client, headers, "read", {}, IncidentPage)
        repeated = await request(client, headers, "read", {}, IncidentPage)
        assert repeated.items == first.items
        assert len(first.items) == 10 and first.next_cursor is not None

        # Stable creation keys: a later journal event cannot move an old item.
        listing = list(first.items)
        cursor = first.next_cursor
        while cursor is not None:
            page = await request(
                client,
                headers,
                "read",
                {"cursor": cursor.model_dump(mode="json")},
                IncidentPage,
            )
            listing.extend(page.items)
            cursor = page.next_cursor
        assert len(listing) == 25 and len({i.incident_id for i in listing}) == 25
        assert snapshot_data(admin) == before

        # Reads must not acquire target execution/fee/incident row locks.
        with admin.connect() as c:
            tx = c.begin()
            c.execute(text("SELECT 1 FROM gmi.research_cost_control FOR UPDATE"))
            c.execute(
                text("SELECT user_id FROM gmi.users WHERE user_id=:o FOR UPDATE"),
                dict(o=owner),
            )
            c.execute(
                text(
                    "SELECT 1 FROM gmi.administration_incidents "
                    "WHERE incident_id=:id FOR UPDATE"
                ),
                dict(id=item),
            )
            async with asyncio.timeout(3):
                timeline = await request(
                    client,
                    headers,
                    "timeline",
                    {"incident_id": str(item)},
                    IncidentTimeline,
                )
            tx.rollback()
        assert timeline.through_revision == 21
        assert timeline.next_after_revision == 10
        events = list(timeline.events)
        # Real source trigger appends while the administrator pages old history.
        with admin.begin() as c:
            append_pagination_event(c, owner, product)
        cursor = timeline.next_after_revision
        while cursor is not None:
            page = await request(
                client,
                headers,
                "timeline",
                {
                    "incident_id": str(item),
                    "after_revision": cursor,
                    "through_revision": timeline.through_revision,
                },
                IncidentTimeline,
            )
            assert page.incident.revision == 22
            events.extend(page.events)
            cursor = page.next_after_revision
        assert [e.revision for e in events] == list(range(1, 22))
        assert any(e.event == "cost_settled" for e in events)
        assert any(e.event == "remote_status_known" for e in events)
        assert any(e.event == "recovery_provisioned" for e in events)

        before_ack = snapshot_data(admin)
        proposal = {
            "incident_id": str(item),
            "acknowledged_revision": 21,
            "request_id": str(uuid4()),
        }
        ack = await request(
            client, headers, "acknowledge", proposal, IncidentAcknowledgement
        )
        assert (
            await request(
                client, headers, "acknowledge", proposal, IncidentAcknowledgement
            )
            == ack
        )
        latest = await request(
            client, headers, "timeline", {"incident_id": str(item)}, IncidentTimeline
        )
        assert latest.incident.revision == 22
        assert latest.incident.acknowledged_revision == 21
        after_ack = snapshot_data(admin)
        changed = {"administration_incident_reads", "administration_audit"}
        assert {k: v for k, v in before_ack.items() if k not in changed} == {
            k: v for k, v in after_ack.items() if k not in changed
        }
        with admin.connect() as c:
            assert (
                c.scalar(
                    text(
                        "SELECT revision FROM gmi.administration_incident_reads "
                        "WHERE incident_id=:id AND actor_user_id=:actor"
                    ),
                    dict(id=item, actor=resources[-1][0]),
                )
                == 21
            )

        other_headers = await http.headers(client, tokens[1])
        other = await request(
            client,
            other_headers,
            "timeline",
            {"incident_id": str(item)},
            IncidentTimeline,
        )
        assert other.incident.acknowledged_revision == 2
        ordinary_headers = await http.headers(client, tokens[2])
        before_refusal = snapshot_data(admin)
        for operation, payload in (
            ("read", {}),
            ("timeline", {"incident_id": str(item)}),
            ("timeline", {"incident_id": str(uuid4())}),
            ("acknowledge", proposal),
        ):
            response = await client.post(
                INCIDENT_PATH + "/" + operation,
                headers=ordinary_headers,
                json=payload,
            )
            assert response.status_code == 403
            assert "set-cookie" not in response.headers
            assert response.json()["data"] is None
        assert snapshot_data(admin) == before_refusal


def verify(resources, elevated, ordinary):
    admin, *_ = resources
    with admin.begin() as c:
        item, product = c.execute(
            text(
                "SELECT incident_id,subject_id FROM gmi.administration_incidents "
                "WHERE owner_user_id=:o AND scope='product'"
            ),
            dict(o=ordinary.owner),
        ).one()
        for _ in range(23):
            isolate(c, ordinary.owner, "strategy", uuid4())
        for _ in range(13):
            append_pagination_event(c, ordinary.owner, product)
    codec = ApplicationSessionTokenCodec(
        SessionHmacKeyring(active_key_id="adminsynthetic", active_key_bytes=b"S" * 32)
    )
    provider_calls = []
    with http.cookie_bindings(admin, (*elevated, ordinary), codec) as tokens:
        app = http.make_app(resources, codec, provider_calls)
        asyncio.run(exercise(resources, app, tokens, item, product, ordinary.owner))
    assert provider_calls == []
    return dict(
        incident_http_guarded_read_and_timeline=True,
        incident_http_25_item_keyset_listing=True,
        incident_http_fixed_revision_pagination_during_append=True,
        incident_http_ack_is_personal_and_new_revision_unread=True,
        incident_http_reads_and_ack_preserve_money_execution_sessions=True,
        incident_http_read_independent_of_target_execution_locks=True,
        incident_http_ordinary_and_foreign_refused=True,
        incident_http_provider_calls=0,
    )
