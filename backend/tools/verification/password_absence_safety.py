"""Observed barriers and monotonic task-PG state; no production clock override."""

from __future__ import annotations

import asyncio
import hashlib
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from threading import Event
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.password_revalidation import (
    PasswordRevalidationUnavailable,
)
from tools.verification.password_absence_oidc import NAV, SAME
from tools.verification.password_revalidation_cases import CONFIG
from tools.verification.password_session_scenarios import APPLY


async def exercise(
    admin,
    runtime,
    receiver,
    checker,
    browser,
    provider,
    owner,
    gateway,
    variants,
    hooks,
    calls,
    passed,
):
    def scalar(sql, **values):
        with admin.connect() as c:
            return c.scalar(text(sql), values)

    def age_observations(target):
        # Age only synthetic observations, preserving their exact 10s/600s spans.
        # Session I/D, cutoffs, histories and constraints remain unchanged.
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.password_revalidation_observations "
                    "SET valid_until=valid_until-interval '601 seconds' "
                    "WHERE external_identity_id IN (SELECT external_identity_id "
                    "FROM gmi.external_identities WHERE user_id=:o)"
                ),
                dict(o=target),
            )
            c.execute(
                text(
                    "UPDATE gmi.password_revalidation_requests SET "
                    "started_at=started_at-interval '601 seconds',"
                    "deadline=deadline-interval '601 seconds',"
                    "valid_until=valid_until-interval '601 seconds',"
                    "received_at=received_at-interval '601 seconds',"
                    "decision_at=decision_at-interval '601 seconds',"
                    "confirmed_at=confirmed_at-interval '601 seconds' "
                    "WHERE owner_user_id=:o"
                ),
                dict(o=target),
            )

    def notify(seed, value=None):
        stamp = datetime.now(UTC)
        numeric = Decimal(str(value.timestamp())) if value else None
        with receiver.begin() as c:
            return c.scalar(
                APPLY,
                dict(
                    delivery=uuid4(),
                    digest=hashlib.sha256(uuid4().bytes).digest(),
                    issuer=CONFIG.issuer,
                    tenant=CONFIG.tenant,
                    connection=CONFIG.connection_id,
                    target=CONFIG.target_origin,
                    subject=f"auth0|new-{seed}",
                    reset=value.isoformat().replace("+00:00", "Z") if value else None,
                    value=numeric,
                    cutoff=int(numeric.to_integral_value(rounding="ROUND_CEILING"))
                    if numeric is not None
                    else None,
                    sent=stamp,
                    received=stamp,
                ),
            )

    async def enter(seed, route="sign-up", expected=303):
        browser.cookies.clear()
        started = await browser.post("/api/v1/auth/" + route, headers=SAME, json={})
        query = provider.authorize(started, seed=seed)
        result = await browser.get("/api/v1/auth/callback?" + query, headers=NAV)
        assert result.status_code == expected, (
            seed,
            route,
            result.status_code,
            expected,
        )
        if expected != 303:
            assert not any(
                "__Host-gmi_session=" in h and "Max-Age=0" not in h
                for h in result.headers.get_list("set-cookie")
            )
        return scalar(
            "SELECT user_id FROM gmi.external_identities WHERE subject=:s",
            s=f"auth0|new-{seed}",
        )

    async def unavailable(target):
        try:
            await asyncio.to_thread(gateway.ensure, target)
        except (PasswordRevalidationUnavailable, SessionAuthorizationRequired):
            return
        raise AssertionError("Unsafe observation succeeded.")

    # Same owner signs in; ordinary intent reads retain their exact empty result.
    assert await enter(1501, "sign-in") == owner
    session = await browser.get("/api/v1/session", headers=SAME)
    assert (
        session.status_code == 200 and session.json()["data"]["authenticated"] is True
    )
    intent = await browser.post(
        "/api/v1/sessions/revocation-intent",
        headers={**SAME, "X-GMI-CSRF": session.json()["data"]["csrf_token"]},
        json={"action": "read"},
    )
    assert intent.status_code == 200
    assert intent.json()["data"] == {"outcome": "empty", "intent": None}
    with admin.connect() as c:
        bounds = c.execute(
            text(
                "SELECT session_id,idle_expires_at,absolute_expires_at "
                "FROM gmi.application_sessions WHERE user_id=:o ORDER BY session_id"
            ),
            dict(o=owner),
        ).all()
    age_observations(owner)
    before = calls.count("GET")
    await asyncio.to_thread(gateway.ensure, owner)
    assert calls.count("GET") == before + 1 and calls.count("POST") == 1
    with admin.connect() as c:
        assert (
            bounds
            == c.execute(
                text(
                    "SELECT session_id,idle_expires_at,absolute_expires_at "
                    "FROM gmi.application_sessions WHERE user_id=:o ORDER BY session_id"
                ),
                dict(o=owner),
            ).all()
        )
    passed("same_owner_signin_empty_intent_expired_B_real_GET_no_session_extension")

    # Both workers overlap one response, but only one GET is dispatched.
    age_observations(owner)
    entered, released = Event(), Event()

    def held_get():
        entered.set()
        assert released.wait(5)

    hooks["auth0|new-1501"] = held_get
    before = calls.count("GET")
    first = asyncio.create_task(asyncio.to_thread(gateway.ensure, owner))
    assert await asyncio.to_thread(entered.wait, 5)
    second = asyncio.create_task(asyncio.to_thread(gateway.ensure, owner))
    await asyncio.sleep(0.15)
    released.set()
    await asyncio.gather(first, second)
    assert calls.count("GET") == before + 1
    passed("two_workers_observed_barrier_one_identity_one_GET")

    from tools.verification.password_absence_cutoff import exercise as first_cutoff

    reset = await asyncio.to_thread(
        first_cutoff, admin, runtime, gateway, owner, variants, calls, passed
    )
    cutoff = scalar(
        "SELECT cutoff_second FROM gmi.owner_password_security WHERE owner_user_id=:o",
        o=owner,
    )
    assert cutoff == int(
        Decimal(str(reset.timestamp())).to_integral_value(rounding="ROUND_CEILING")
    )
    assert (
        scalar(
            "SELECT observation_kind FROM gmi.password_revalidation_observations "
            "WHERE external_identity_id=(SELECT "
            "external_identity_id FROM gmi.external_identities "
            "WHERE user_id=:o)",
            o=owner,
        )
        == "present"
    )
    # The first timestamp blocks the old browser credentials.
    expired_session = await browser.get("/api/v1/session", headers=SAME)
    assert expired_session.status_code in {200, 401}
    if expired_session.status_code == 200:
        assert expired_session.json()["data"]["authenticated"] is False
    passed("B_to_A_monotonic_cutoff_rejects_old_session")

    for mode in ("missing", "null", "regressed"):
        age_observations(owner)
        if mode == "missing":
            variants.pop("auth0|new-1501", None)
        elif mode == "null":
            variants["auth0|new-1501"] = None
        else:
            variants["auth0|new-1501"] = (
                (reset - timedelta(days=1)).isoformat().replace("+00:00", "Z")
            )
        await unavailable(owner)
        assert (
            scalar(
                "SELECT cutoff_second FROM gmi.owner_password_security "
                "WHERE owner_user_id=:o",
                o=owner,
            )
            == cutoff
        )
        assert (
            scalar(
                "SELECT count(*) FROM gmi.password_revalidation_observations "
                "WHERE observation_kind='absent' AND external_identity_id=(SELECT "
                "external_identity_id FROM gmi.external_identities WHERE user_id=:o)",
                o=owner,
            )
            == 0
        )
    passed("A_missing_null_regression_never_downgrade_or_refresh")

    # A visible barrier orders the notification before GET completion.
    a = await enter(1502)
    age_observations(a)
    entered, released = Event(), Event()
    hooks["auth0|new-1502"] = held_get
    checking = asyncio.create_task(unavailable(a))
    assert await asyncio.to_thread(entered.wait, 5)
    result = await asyncio.to_thread(notify, 1502)
    assert result["outcome"] == "unorderable"
    released.set()
    await checking
    assert (
        scalar(
            "SELECT count(*) FROM gmi.owner_password_security WHERE owner_user_id=:o",
            o=a,
        )
        == 0
    )
    passed("GET_inflight_unorderable_Action_commits_first_B_rejected_without_cutoff")

    b = await enter(1503)
    age_observations(b)
    original = gateway._command
    completed = []

    async def action_between_complete_confirm(sql, values):
        result = await original(sql, values)
        if "complete_password_revalidation" in sql and result is True:
            completed.append(values[0])
            assert (await asyncio.to_thread(notify, 1503))["outcome"] == "unorderable"
        return result

    gateway._command = action_between_complete_confirm
    try:
        await unavailable(b)
    finally:
        gateway._command = original
    assert len(completed) == 1
    assert (
        scalar(
            "SELECT confirmed_at FROM "
            "gmi.password_revalidation_requests WHERE request_id=:r",
            r=completed[0],
        )
        is None
    )
    passed("B_complete_then_Action_before_confirm_never_returns_success")

    # Even an Action received before the first local binding has a durable signal.
    assert notify(1504)["outcome"] == "unknown_identity"
    c = await enter(1504, expected=503)
    assert c is not None
    assert (
        scalar("SELECT count(*) FROM gmi.application_sessions WHERE user_id=:o", o=c)
        == 0
    )
    passed("unknown_identity_Action_before_signup_remains_sticky_without_fake_receipt")

    # The complete transaction commits; its reply is lost. Reconcile the same request.
    lost = []

    async def lose_complete(sql, values):
        result = await original(sql, values)
        if "complete_password_revalidation" in sql and result is True and not lost:
            lost.append(values[0])
            raise PasswordRevalidationUnavailable()
        return result

    gateway._command = lose_complete
    try:
        d = await enter(1505, expected=503)
    finally:
        gateway._command = original
    assert len(lost) == 1 and d is not None
    until = scalar(
        "SELECT valid_until FROM "
        "gmi.password_revalidation_requests WHERE request_id=:r",
        r=lost[0],
    )
    before = calls.count("GET")
    await asyncio.to_thread(gateway.ensure, d)
    assert calls.count("GET") == before
    assert (
        scalar(
            "SELECT valid_until FROM "
            "gmi.password_revalidation_requests WHERE request_id=:r",
            r=lost[0],
        )
        == until
    )
    assert scalar(
        "SELECT confirmed_at IS NOT NULL FROM "
        "gmi.password_revalidation_requests WHERE request_id=:r",
        r=lost[0],
    )
    assert await enter(1505, "sign-in") == d
    passed("lost_complete_reply_same_request_confirm_no_extra_GET_or_expiry_extension")

    # Terminal owner states and identity changes are rechecked after I/O.
    for seed, state in ((1506, "disabled"), (1507, "deleted"), (1508, "unbound")):
        target = await enter(seed)
        age_observations(target)

        def change_owner():
            with admin.begin() as connection:
                if state == "unbound":
                    connection.execute(
                        text(
                            "UPDATE gmi.external_identities "
                            "SET subject=subject||'-changed' "
                            "WHERE user_id=:o"
                        ),
                        dict(o=target),
                    )
                elif state == "deleted":
                    connection.execute(
                        text(
                            "UPDATE gmi.users SET status='deleted',"
                            "deleted_at=clock_timestamp() "
                            "WHERE user_id=:o"
                        ),
                        dict(o=target),
                    )
                else:
                    connection.execute(
                        text("UPDATE gmi.users SET status='disabled' WHERE user_id=:o"),
                        dict(o=target),
                    )

        hooks[f"auth0|new-{seed}"] = change_owner
        await unavailable(target)
        assert (
            scalar(
                "SELECT count(*) FROM gmi.password_revalidation_requests "
                "WHERE owner_user_id=:o "
                "AND valid_until>clock_timestamp() AND confirmed_at IS NOT NULL",
                o=target,
            )
            == 0
        )
    passed("owner_disabled_deleted_identity_changed_after_GET_fail_closed")
    from tools.verification.password_absence_edges import verify

    # Respect the unchanged ten-initiation/minute admission across fixture phases.
    await asyncio.sleep(60)
    await verify(
        admin,
        gateway,
        browser,
        variants,
        hooks,
        calls,
        passed,
        enter,
        age_observations,
        notify,
        scalar,
        unavailable,
    )
