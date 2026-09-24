"""Ordering, concurrency and cancellation on the exclusive synthetic PG cluster."""

from __future__ import annotations

import asyncio
import hashlib
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from time import monotonic, sleep
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.password_revalidation import (
    PasswordRevalidationUnavailable,
)
from game_market_intel.authentication.password_revalidation_scope import (
    execution_budget,
    protected_session,
)
from tools.verification.password_session_scenarios import APPLY, rejected


def verify(
    admin,
    runtime,
    receiver,
    checker,
    gateway,
    second,
    owner,
    request,
    session,
    mode,
    calls,
    expire,
    issue_new,
    configuration,
    passed,
):
    def current_state():
        with runtime.auth_engine.begin() as connection:
            return connection.scalar(
                text(
                    "SELECT gmi.research_session_state("
                    ":owner,:session,:digest,0,false,:event,:correlation)"
                ),
                dict(
                    owner=owner,
                    session=session.session_id,
                    digest=request.session_token_hash,
                    event=uuid4(),
                    correlation=uuid4(),
                ),
            )

    def notify(value):
        stamp = datetime.now(UTC)
        numeric = Decimal(str(value.timestamp()))
        with receiver.begin() as connection:
            return connection.scalar(
                APPLY,
                dict(
                    delivery=uuid4(),
                    digest=hashlib.sha256(uuid4().bytes).digest(),
                    issuer=configuration.issuer,
                    tenant=configuration.tenant,
                    connection=configuration.connection_id,
                    target=configuration.target_origin,
                    subject="auth0|independent-930",
                    reset=value.isoformat().replace("+00:00", "Z"),
                    value=numeric,
                    cutoff=int(numeric.to_integral_value(rounding="ROUND_CEILING")),
                    sent=stamp,
                    received=stamp,
                ),
            )

    # No Action has run. A successful exact GET alone advances the real cutoff.
    expire()
    reset = datetime.now(UTC)
    mode["reset"] = reset.isoformat().replace("+00:00", "Z")
    gateway.ensure(owner)
    assert current_state()["outcome"] == "unavailable"
    with admin.connect() as connection:
        assert (
            connection.scalar(text("SELECT count(*) FROM gmi.password_change_receipts"))
            == 0
        )
        assert connection.scalar(
            text(
                "SELECT reset_value FROM gmi.owner_password_security "
                "WHERE owner_user_id=:o"
            ),
            {"o": owner},
        ) == Decimal(str(reset.timestamp()))
    passed("no_notification_exact_read_advances_cutoff_rejects_old_session")

    # Duplicate notification cannot regress independently learned state.
    notify(reset)
    notify(reset - timedelta(seconds=1))
    assert current_state()["outcome"] == "unavailable"
    passed("independent_then_action_duplicate_and_older_monotonic")

    # Fresh post-reset authentication must be strictly after ceil(reset).
    target = (
        int(Decimal(str(reset.timestamp())).to_integral_value(rounding="ROUND_CEILING"))
        + 2
    )
    wait = max(0, target - datetime.now(UTC).timestamp())
    assert wait < 4
    sleep(wait + 0.02)
    request, session = issue_new()
    assert current_state()["outcome"] == "available"

    # Action wins while a stale provider response is in flight.
    expire()
    later = datetime.now(UTC)

    async def action_during_get():
        mode.pop("hook")
        notify(later)

    mode["hook"] = action_during_get
    rejected(lambda: gateway.ensure(owner), (PasswordRevalidationUnavailable,))
    with admin.connect() as connection:
        assert connection.scalar(
            text(
                "SELECT reset_value FROM gmi.owner_password_security "
                "WHERE owner_user_id=:o"
            ),
            {"o": owner},
        ) == Decimal(str(later.timestamp()))
    assert current_state()["outcome"] == "unavailable"
    passed("action_then_old_inflight_response_cannot_rollback_or_grant_lease")

    expire()
    mode["reset"] = later.isoformat().replace("+00:00", "Z")
    gateway.ensure(owner)
    target = (
        int(Decimal(str(later.timestamp())).to_integral_value(rounding="ROUND_CEILING"))
        + 2
    )
    sleep(max(0, target - datetime.now(UTC).timestamp()) + 0.02)
    request, session = issue_new()
    notify(reset)
    assert current_state()["outcome"] == "available"
    passed("late_old_notification_preserves_legitimate_post_change_session")

    # Commit succeeds at PG but its caller receives an unknown result.
    expire()
    command = gateway._command

    async def lost_completion(sql, values):
        result = await command(sql, values)
        if "complete_password_revalidation" in sql:
            raise ConnectionError("synthetic lost commit acknowledgement")
        return result

    gateway._command = lost_completion
    try:
        rejected(lambda: gateway.ensure(owner), (PasswordRevalidationUnavailable,))
    finally:
        gateway._command = command
    before = len(calls)
    second.ensure(owner)
    assert len(calls) == before
    assert current_state()["outcome"] == "available"
    passed("commit_unknown_denies_then_same_request_reconciles_without_new_http")

    # Two independently constructed workers race on the shared persistent claim.
    expire()

    async def concurrent():
        entered = asyncio.Event()
        release = asyncio.Event()

        async def hold_response():
            entered.set()
            await release.wait()

        mode["hook"] = hold_response
        first = asyncio.create_task(gateway.ensure_async(owner))
        await asyncio.wait_for(entered.wait(), timeout=2)
        before = len(calls)
        try:
            try:
                await second.ensure_async(owner)
            except PasswordRevalidationUnavailable:
                pass
            else:
                raise AssertionError("Second worker bypassed in-flight claim.")
            assert len(calls) == before
        finally:
            mode.pop("hook")
            release.set()
            await first

    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        runner.run(concurrent())
    passed("simultaneous_workers_one_inflight_one_get_no_duplicate_token")

    # Inherited execution budget terminates real PG lock waiting and its socket.
    expire()
    before = len(calls)
    with admin.connect() as blocker:
        blocker.execute(
            text("SELECT user_id FROM gmi.users WHERE user_id=:o FOR UPDATE"),
            {"o": owner},
        )
        start = monotonic()
        with execution_budget(0.4):
            rejected(lambda: gateway.ensure(owner), (PasswordRevalidationUnavailable,))
        elapsed = monotonic() - start
        assert 0.2 <= elapsed < 1.5
        with admin.connect() as observer:
            assert (
                observer.scalar(
                    text(
                        "SELECT count(*) FROM pg_stat_activity "
                        "WHERE usename=:u AND state='active'"
                    ),
                    {"u": checker.url.username},
                )
                == 0
            )
    assert len(calls) == before
    passed("inherited_deadline_cancels_real_pg_lock_wait_and_closes_socket")

    # An otherwise healthy provider cannot authorize a rotated/revoked session.
    for sql in (
        "UPDATE gmi.application_sessions SET session_token_hash=:d WHERE session_id=:s",
        "UPDATE gmi.application_sessions SET revoked_at=clock_timestamp() "
        "WHERE session_id=:s",
    ):
        request, session = issue_new()
        with admin.begin() as connection:
            connection.execute(
                text(sql),
                {"s": session.session_id, "d": uuid4().bytes + uuid4().bytes},
            )
        before = len(calls)
        with protected_session(owner, session.session_id, request.session_token_hash):
            rejected(lambda: gateway.ensure(owner), (SessionAuthorizationRequired,))
        assert len(calls) == before

    passed("healthy_provider_does_not_override_rotation_or_revocation")
