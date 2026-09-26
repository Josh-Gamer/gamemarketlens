"""Real committed failures, late responses and credential races on task PG."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from threading import Event
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.password_revalidation import (
    PasswordRevalidationUnavailable,
)
from tools.verification.password_absence_oidc import SAME


async def verify(
    admin,
    gateway,
    browser,
    variants,
    hooks,
    calls,
    passed,
    enter,
    age,
    notify,
    scalar,
    unavailable,
):
    original = gateway._command
    for seed, phase, reads in (
        (1510, "claim_password", 0),
        (1511, "permit_password", 0),
        (1512, "confirm_password", 1),
    ):
        lost = []

        async def lose_reply(sql, values):
            result = await original(sql, values)
            if phase in sql and not lost:
                lost.append(values[0])
                raise PasswordRevalidationUnavailable()
            return result

        before = calls.count("GET")
        gateway._command = lose_reply
        try:
            target = await enter(seed, expected=503)
        finally:
            gateway._command = original
        assert len(lost) == 1 and target is not None
        assert calls.count("GET") == before + reads
        assert (
            scalar(
                "SELECT count(*) FROM gmi.application_sessions WHERE user_id=:o",
                o=target,
            )
            == 0
        )
        with admin.connect() as c:
            request = c.execute(
                text(
                    "SELECT request_id,user_permitted,confirmed_at "
                    "FROM gmi.password_revalidation_requests "
                    "WHERE owner_user_id=:o"
                ),
                dict(o=target),
            ).one()
        if phase == "permit_password":
            assert request.user_permitted
        if phase == "confirm_password":
            assert request.confirmed_at is not None
            await asyncio.to_thread(gateway.ensure, target)
            assert calls.count("GET") == before + 1
        passed(phase + "_commit_unknown_no_cookie_no_blind_dispatch")

    def late_get():
        target = scalar(
            "SELECT user_id FROM gmi.external_identities WHERE subject=:s",
            s="auth0|new-1513",
        )
        age(target)

    hooks["auth0|new-1513"] = late_get
    late = await enter(1513, expected=503)
    assert (
        scalar(
            "SELECT count(*) FROM gmi.password_revalidation_requests "
            "WHERE owner_user_id=:o AND outcome='observed'",
            o=late,
        )
        == 0
    )
    passed("late_GET_cannot_complete_or_extend_original_deadline")

    async def late_confirmation(sql, values):
        result = await original(sql, values)
        if "complete_password" in sql and result is True:
            target = scalar(
                "SELECT owner_user_id FROM gmi.password_revalidation_requests "
                "WHERE request_id=:r",
                r=values[0],
            )
            age(target)
        return result

    gateway._command = late_confirmation
    try:
        late = await enter(1514, expected=503)
    finally:
        gateway._command = original
    assert (
        scalar(
            "SELECT count(*) FROM gmi.password_revalidation_requests "
            "WHERE owner_user_id=:o AND confirmed_at IS NOT NULL",
            o=late,
        )
        == 0
    )
    passed("expired_confirmation_does_not_refresh_original_lease")

    pending = await enter(1515)
    age(pending)

    def pending_owner():
        with admin.begin() as c:
            c.execute(
                text("UPDATE gmi.users SET status='deletion_pending' WHERE user_id=:o"),
                dict(o=pending),
            )

    hooks["auth0|new-1515"] = pending_owner
    await unavailable(pending)
    assert (
        scalar("SELECT status FROM gmi.users WHERE user_id=:o", o=pending)
        == "deletion_pending"
    )
    passed("pending_owner_not_reactivated_by_absent_GET")

    rotated = await enter(1516)
    age(rotated)
    before = calls.count("GET")

    def rotate():
        with admin.begin() as c:
            c.execute(
                text(
                    "UPDATE gmi.application_sessions SET session_token_hash=:h "
                    "WHERE user_id=:o AND revoked_at IS NULL"
                ),
                dict(h=uuid4().bytes + uuid4().bytes, o=rotated),
            )

    hooks["auth0|new-1516"] = rotate
    result = await browser.get("/api/v1/sessions", headers=SAME)
    assert result.status_code == 401
    assert calls.count("GET") == before + 1
    passed("credential_rotated_during_GET_cannot_authorize_old_browser")

    converted = await enter(1517)
    age(converted)
    reset = datetime.now(UTC)
    variants["auth0|new-1517"] = reset.isoformat().replace("+00:00", "Z")
    entered, release = Event(), Event()

    def barrier():
        entered.set()
        assert release.wait(5)

    hooks["auth0|new-1517"] = barrier
    before = calls.count("GET")
    first = asyncio.create_task(asyncio.to_thread(gateway.ensure, converted))
    assert await asyncio.to_thread(entered.wait, 5)
    second = asyncio.create_task(asyncio.to_thread(gateway.ensure, converted))
    await asyncio.sleep(0.15)
    release.set()
    await asyncio.gather(first, second)
    assert calls.count("GET") == before + 1
    cutoff = scalar(
        "SELECT cutoff_second FROM gmi.owner_password_security WHERE owner_user_id=:o",
        o=converted,
    )
    # A fresh real authentication must be strictly after the conservative cutoff.
    await asyncio.sleep(2)
    assert await enter(1517, "sign-in") == converted
    notify(1517, reset)
    assert (
        scalar(
            "SELECT cutoff_second FROM gmi.owner_password_security "
            "WHERE owner_user_id=:o",
            o=converted,
        )
        == cutoff
    )
    result = await browser.get("/api/v1/session", headers=SAME)
    assert result.status_code == 200 and result.json()["data"]["authenticated"] is True
    passed("concurrent_first_time_one_GET_old_event_preserves_new_session")
