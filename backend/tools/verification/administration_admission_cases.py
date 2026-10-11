"""Native passive admission facts under target locks; synthetic records only."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
from sqlalchemy import text

from game_market_intel.administration_admission_state import IncidentAdmissionState
from game_market_intel.api.bff_administration_incidents import INCIDENT_PATH
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
    SessionHmacKeyring,
)
from tests.unit.test_daily_product_usage import attempt
from tools.verification import administration_http_cases as http
from tools.verification import public_product_risk_pg as products
from tools.verification.administration_incident_read_cases import request
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.r6_browser_contract import ORIGIN


async def read_only(admin, client, headers, item):
    before = snapshot_data(admin)
    state = await request(
        client, headers, "admission", {"incident_id": str(item)}, IncidentAdmissionState
    )
    assert state.dispatch_authorized is False
    assert snapshot_data(admin) == before
    return state


def seed_short_isolations(admin, owner):
    operations = [uuid4() for _ in range(3)]
    now = datetime.now(UTC)
    with admin.begin() as c:
        for operation, age in zip(
            operations,
            (timedelta(minutes=20), timedelta(minutes=10), timedelta(seconds=30)),
            strict=True,
        ):
            c.execute(
                text(
                    "INSERT INTO gmi.model_risk_isolations(kind,operation_id,"
                    "owner_user_id,stages,prior_state_sha256,held_units,isolated_at) "
                    "VALUES('research',:op,:o,ARRAY['extraction'],:hash,100,:stamp)"
                ),
                dict(stamp=now - age, op=operation, o=owner, hash="b" * 64),
            )
        # Independent synthetic held-risk control. Reading/cooldown expiry must
        # not settle it or infer free capacity from the released execution slot.
        c.execute(text("UPDATE gmi.research_cost_control SET held_units=500"))
        c.execute(
            text(
                "UPDATE gmi.research_cost_owners SET held_units=500 "
                "WHERE owner_user_id=:o"
            ),
            dict(o=owner),
        )
    return now - timedelta(seconds=30) + timedelta(hours=3)


async def cooldown_cases(admin, client, headers, item, owner):
    legacy_until = seed_short_isolations(admin, owner)
    public = await read_only(admin, client, headers, item)
    assert public.cooldown.short_isolation_until is not None
    assert public.cooldown.personal_until is None
    assert public.cooldown.personal_basis == "public_product_failures"
    with admin.begin() as c:
        version = c.scalar(text("SELECT active_version FROM gmi.daily_product_control"))
        c.execute(text("UPDATE gmi.daily_product_control SET active_version=NULL"))
    legacy = await read_only(admin, client, headers, item)
    assert legacy.daily.policy is None and legacy.daily.allowance is None
    assert legacy.cooldown.personal_basis == "legacy_operation_isolations"
    assert legacy.cooldown.personal_until == legacy_until
    assert legacy.daily.usage == public.daily.usage
    with admin.begin() as c:
        c.execute(
            text("UPDATE gmi.daily_product_control SET active_version=:v"),
            dict(v=version),
        )
    now = datetime.now(UTC)
    failed = []
    with admin.begin() as c:
        for index in range(3):
            closed = now - timedelta(minutes=10 - index)
            value = attempt(uuid4().int, owner=owner, now=closed - timedelta(seconds=1))
            value = value.dispatch("extraction", value.created_at).fail_after_fencing(
                closed
            )
            products.insert(c, value)
            failed.append(value)
    cooling = await read_only(admin, client, headers, item)
    assert cooling.cooldown.personal_until == failed[-1].closed_at + timedelta(hours=3)
    assert cooling.cooldown.personal_basis == "public_product_failures"
    with admin.begin() as c:
        c.execute(
            text(
                "INSERT INTO gmi.designated_test_accounts "
                "(slot,owner_user_id,external_identity_id,issuer,subject,enabled) "
                "SELECT 8,user_id,external_identity_id,issuer,subject,true "
                "FROM gmi.external_identities WHERE user_id=:o"
            ),
            dict(o=owner),
        )
    exempt = await read_only(admin, client, headers, item)
    assert exempt.long_term_exempt and exempt.cooldown.personal_until is None
    with admin.begin() as c:
        c.execute(
            text(
                "DELETE FROM gmi.designated_test_accounts "
                "WHERE slot=8 AND owner_user_id=:o"
            ),
            dict(o=owner),
        )
        products.update(c, failed[-1].reconcile("extraction", 2, datetime.now(UTC)))
    recovered = await read_only(admin, client, headers, item)
    assert recovered.cooldown.personal_until is None
    assert (
        recovered.owner_budget.held_units == recovered.platform_budget.held_units == 500
    )
    assert recovered.owner_budget.active == 0
    assert recovered.daily.usage == public.daily.usage


async def exercise(resources, app, tokens, item, ordinary):
    admin, *_ = resources
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=ORIGIN
        ) as client,
    ):
        headers = await http.headers(client, tokens[0])
        before = snapshot_data(admin)
        with admin.connect() as c:
            tx = c.begin()
            for table in (
                "research_cost_control",
                "model_risk_control",
                "daily_product_control",
            ):
                c.execute(text(f"SELECT 1 FROM gmi.{table} FOR UPDATE"))
            c.execute(
                text("SELECT 1 FROM gmi.users WHERE user_id=:o FOR UPDATE"),
                dict(o=ordinary.owner),
            )
            for table in (
                "research_cost_owners",
                "daily_product_days",
                "administration_allowances",
                "model_risk_isolations",
                "model_queue",
                "administration_incidents",
            ):
                c.execute(
                    text(
                        f"SELECT 1 FROM gmi.{table} WHERE owner_user_id=:o FOR UPDATE"
                    ),
                    dict(o=ordinary.owner),
                )
            # Bounded lock-independence proof, not an absolute deployment SLA.
            async with asyncio.timeout(3):
                state = await read_only(admin, client, headers, item)
            tx.rollback()
        assert snapshot_data(admin) == before
        assert state.owner_user_id == ordinary.owner and state.account_active
        assert state.daily.policy.version == "public-five-stage-2026-10-10-v1"
        assert state.daily.allowance is not None and state.daily.usage is not None
        assert state.platform_budget.enabled is False and state.risk.enabled
        with admin.connect() as c:
            values = c.execute(
                text(
                    "SELECT revision,limits FROM gmi.administration_allowances "
                    "WHERE owner_user_id=:o AND day=:day"
                ),
                dict(o=ordinary.owner, day=state.daily.window.day),
            ).one()
        assert state.daily.allowance.revision == values.revision
        assert state.daily.allowance.values.model_dump(mode="json") == values.limits
        await cooldown_cases(admin, client, headers, item, ordinary.owner)
        ordinary_headers = await http.headers(client, tokens[2])
        before = snapshot_data(admin)
        for identifier in (item, uuid4()):
            refused = await client.post(
                INCIDENT_PATH + "/admission",
                headers=ordinary_headers,
                json={"incident_id": str(identifier)},
            )
            assert refused.status_code == 403 and refused.json()["data"] is None
        mismatched = await client.post(
            INCIDENT_PATH + "/admission",
            headers=headers,
            json={"incident_id": str(uuid4())},
        )
        assert mismatched.status_code == 403 and mismatched.json()["data"] is None
        assert snapshot_data(admin) == before
        headers = await http.headers(client, tokens[0])
        before = snapshot_data(admin)
        missing = await client.post(
            INCIDENT_PATH + "/admission",
            headers=headers,
            json={"incident_id": str(uuid4())},
        )
        assert missing.status_code == 409 and missing.json()["data"] is None
        assert snapshot_data(admin) == before


def verify(resources, elevated, ordinary):
    admin, *_ = resources
    with admin.connect() as c:
        item = c.execute(
            text(
                "SELECT incident_id FROM gmi.administration_incidents "
                "WHERE owner_user_id=:o AND scope='product'"
            ),
            dict(o=ordinary.owner),
        ).scalar_one()
    codec = ApplicationSessionTokenCodec(
        SessionHmacKeyring(active_key_id="adminsynthetic", active_key_bytes=b"S" * 32)
    )
    provider_calls = []
    with http.cookie_bindings(admin, (*elevated, ordinary), codec) as tokens:
        app = http.make_app(resources, codec, provider_calls)
        asyncio.run(exercise(resources, app, tokens, item, ordinary))
    assert provider_calls == []
    return dict(
        admission_snapshot_guarded_http=True,
        admission_snapshot_no_target_locks_or_writes=True,
        admission_snapshot_allowance_usage_limits_distinct=True,
        admission_snapshot_public_and_legacy_cooldown_basis=True,
        admission_snapshot_exemption_preserves_held_risk=True,
        admission_snapshot_reconciliation_recovers_without_releasing_unknown_fees=True,
        admission_snapshot_never_authorizes_dispatch=True,
        admission_snapshot_provider_calls=0,
    )
