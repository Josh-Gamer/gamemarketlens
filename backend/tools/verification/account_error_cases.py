"""Bounded real-PG account denials, V2 failures and owner-lock ordering."""

from __future__ import annotations

import asyncio
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from time import monotonic, sleep
from urllib.parse import unquote
from uuid import uuid4

import httpx
from pydantic import SecretStr
from sqlalchemy import insert, text
from sqlalchemy.exc import SQLAlchemyError

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.password_revalidation import (
    ManagementPasswordClient,
    PasswordRevalidationUnavailable,
)
from game_market_intel.authentication.password_revalidation_capacity import permit_delay
from game_market_intel.authentication.research_session_policy import (
    V2,
)
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)
from game_market_intel.storage.postgresql.report_history_models import (
    AutomaticReportArtifactRow,
    AutomaticReportRow,
)
from tests.unit.test_research_cost_policy import synthetic_policy
from tools.verification import postgresql_foundation as pg
from tools.verification.password_revalidation_cases import ISSUER, MANAGEMENT, issue
from tools.verification.password_session_scenarios import rejected

CLAIM = "SELECT gmi.claim_password_revalidation(:owner,:request,:client,NULL,NULL)"
COMPLETE = (
    "SELECT gmi.complete_password_revalidation("
    ":request,:reset,:value,:cutoff,:received,:digest)"
)
CONFIRM = "SELECT gmi.confirm_password_revalidation(:request)"


def verify(admin, runtime, receiver, checker, owners, passed):
    def scalar(engine, sql, **values):
        with engine.begin() as connection:
            return connection.scalar(text(sql), values)

    def seed(number, status="active"):
        owner, identity = pg._seed_sign_in_identity(
            admin,
            seed=number,
            now=datetime.now(UTC) - timedelta(hours=1),
            status=status,
        )
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.external_identities SET issuer=:i,subject=:s "
                    "WHERE external_identity_id=:e"
                ),
                dict(i=ISSUER, s="auth0|independent-" + str(number), e=identity),
            )
        return owner, identity, number

    def claim(owner):
        request = uuid4()
        result = scalar(
            checker, CLAIM, owner=owner, request=request, client=MANAGEMENT.client_id
        )
        assert result["outcome"] == "claimed"
        assert datetime.fromisoformat(result["deadline"]) - datetime.fromisoformat(
            result["started_at"]
        ) == timedelta(seconds=10)
        assert datetime.fromisoformat(result["valid_until"]) - datetime.fromisoformat(
            result["started_at"]
        ) == timedelta(seconds=600)
        return request

    def completion(request):
        deadline = monotonic() + 3
        while True:
            result = scalar(
                checker,
                "SELECT gmi.permit_password_revalidation(:request,'user')",
                request=request,
            )
            delay = permit_delay(result, "user")
            if delay is None:
                break
            assert monotonic() + delay < deadline
            sleep(delay)
        return dict(
            request=request,
            reset="2026-01-01T00:00:00Z",
            value=1767225600,
            cutoff=1767225600,
            received=datetime.now(UTC),
            digest=b"E" * 32,
        )

    def disable(connection, owner):
        return connection.scalar(
            text(
                "SELECT gmi.disable_account(:request,:owner,"
                "'disable_preserve_data','author_verified_request',:start,:end)"
            ),
            dict(
                request=uuid4(),
                owner=owner,
                start=datetime.now(UTC) - timedelta(minutes=1),
                end=datetime.now(UTC) + timedelta(minutes=10),
            ),
        )

    def race(first_engine, first, second_engine, second):
        # Observe the real blocking PID; no sleep is used to guess transaction order.
        with first_engine.connect() as a, second_engine.connect() as b:
            a.execute(text("SET LOCAL statement_timeout='5s'"))
            b.execute(text("SET LOCAL statement_timeout='5s'"))
            pid_a = a.scalar(text("SELECT pg_backend_pid()"))
            pid_b = b.scalar(text("SELECT pg_backend_pid()"))
            initial = first(a)

            def following():
                try:
                    result = second(b)
                    b.commit()
                    return result
                except SQLAlchemyError as error:
                    b.rollback()
                    return {"sqlstate": error.orig.sqlstate}

            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(following)
                deadline = monotonic() + 3
                with admin.connect() as observer:
                    while not observer.scalar(
                        text("SELECT :a=ANY(pg_blocking_pids(:b))"),
                        dict(a=pid_a, b=pid_b),
                    ):
                        assert not future.done(), "Expected concrete lock wait absent"
                        assert monotonic() < deadline, (
                            "Lock synchronization deadline exceeded"
                        )
                a.commit()
                return initial, future.result(timeout=6)

    state = scalar(checker, "SELECT gmi.password_revalidation_state()")
    assert state["required"] is True and state["coverage"] == "application"
    assert (state["daily_users"], state["daily_tokens"], state["max_inflight"]) == (
        3000,
        24,
        8,
    )
    assert scalar(admin, "SELECT version FROM gmi.password_security_policy") == V2
    for engine in (
        runtime.auth_engine,
        runtime.authenticated_engine,
        runtime.pre_auth_engine,
        receiver,
    ):
        with engine.connect() as connection:
            rejected(
                lambda: connection.execute(
                    text(CLAIM),
                    dict(
                        owner=owners[0][0], request=uuid4(), client=MANAGEMENT.client_id
                    ),
                ),
                (SQLAlchemyError,),
            )
    with checker.connect() as connection:
        rejected(
            lambda: connection.execute(text("UPDATE gmi.users SET status='active'")),
            (SQLAlchemyError,),
        )
    passed("active_v2_required_3000_24_eight_inflight_unchanged_narrow_principals")

    calls = []
    mode = {"status": 200}

    async def handler(request):
        calls.append(request.method)
        if request.method == "POST":
            return httpx.Response(
                200,
                json={
                    "access_token": "synthetic-account-error-token",
                    "token_type": "Bearer",
                    "scope": "read:users",
                    "expires_in": 3600,
                },
            )
        subject = unquote(request.url.path.rsplit("/", 1)[1])
        if mode.get("disable"):
            with runtime.operator_engine.begin() as connection:
                assert disable(connection, mode.pop("disable"))["outcome"] == "disabled"
        return httpx.Response(
            mode["status"],
            json={
                "user_id": subject,
                "last_password_reset": "2026-01-01T00:00:00Z",
                "identities": [
                    {
                        "connection": MANAGEMENT.connection,
                        "provider": "auth0",
                        "user_id": subject.removeprefix("auth0|"),
                        "isSocial": False,
                    }
                ],
            },
        )

    gateway = PasswordRevalidationGateway(
        SecretStr(checker.url.render_as_string(hide_password=False)),
        MANAGEMENT,
        ManagementPasswordClient(MANAGEMENT, transport=httpx.MockTransport(handler)),
    )
    try:
        a, identity, number = owners[0]
        request, session = issue(
            runtime, a, identity, number, V2, revalidate=gateway.ensure
        )
        assert calls == ["POST", "GET"] and session.session_policy_version == V2
        assert session.absolute_expires_at == datetime.fromtimestamp(
            request.verified_auth_time, UTC
        ) + timedelta(hours=4)
        assert scalar(
            admin,
            "SELECT idle_expires_at-last_seen_at FROM gmi.application_sessions "
            "WHERE session_id=:session",
            session=session.session_id,
        ) == timedelta(minutes=30)
        state_sql = (
            "SELECT gmi.research_session_state("
            ":owner,:session,:digest,0,false,:event,:correlation)"
        )
        proof = dict(
            owner=a,
            session=session.session_id,
            digest=request.session_token_hash,
            event=uuid4(),
            correlation=uuid4(),
        )
        assert scalar(runtime.auth_engine, state_sql, **proof)["outcome"] == "available"
        gateway.ensure(a)
        assert calls == ["POST", "GET"]
        passed("real_v2_auth_gateway_issuance_fixed_600s_observation_no_duplicate_io")

        for number, status in (
            (960, "disabled"),
            (961, "deletion_pending"),
            (962, "deleted"),
        ):
            owner, _, _ = seed(number, status)
            before = len(calls)
            rejected(lambda: gateway.ensure(owner), (SessionAuthorizationRequired,))
            assert len(calls) == before
            assert (
                scalar(
                    admin,
                    "SELECT status FROM gmi.users WHERE user_id=:owner",
                    owner=owner,
                )
                == status
            )
        rejected(lambda: gateway.ensure(uuid4()), (SessionAuthorizationRequired,))
        passed("disabled_pending_deleted_unknown_sqlstate_denial_zero_provider")

        # Genuine server errors containing the marker in their text remain unavailable.
        async def message_only():
            await gateway._command("DO $$ BEGIN RAISE EXCEPTION 'GM401'; END $$", ())

        def run_message():
            with asyncio.Runner(
                loop_factory=asyncio.SelectorEventLoop
                if sys.platform == "win32"
                else None
            ) as runner:
                runner.run(message_only())

        rejected(run_message, (PasswordRevalidationUnavailable,))
        passed("sqlstate_only_decoder_never_exception_text")

        # Expire only the synthetic observation; the ordinary session remains live.
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.password_revalidation_requests SET "
                    "started_at=statement_timestamp()-interval '601 seconds',"
                    "deadline=statement_timestamp()-interval '591 seconds',"
                    "valid_until=statement_timestamp()-interval '1 second' "
                    "WHERE owner_user_id=:owner"
                ),
                dict(owner=a),
            )
            connection.execute(
                text(
                    "UPDATE gmi.password_revalidation_observations o "
                    "SET valid_until=r.valid_until "
                    "FROM gmi.password_revalidation_requests r "
                    "WHERE o.request_id=r.request_id AND r.owner_user_id=:owner"
                ),
                dict(owner=a),
            )
        mode["status"] = 503
        before = len(calls)
        rejected(lambda: gateway.ensure(a), (PasswordRevalidationUnavailable,))
        assert len(calls) == before + 1
        with runtime.auth_engine.connect() as connection:
            rejected(
                lambda: connection.execute(text(state_sql), proof), (SQLAlchemyError,)
            )
        assert (
            scalar(
                runtime.auth_engine,
                "SELECT gmi.password_logout_state(:owner,:session,:digest)",
                **{k: proof[k] for k in ("owner", "session", "digest")},
            )["outcome"]
            == "available"
        )
        pending = scalar(
            admin,
            "SELECT row_to_json(r) FROM gmi.password_revalidation_requests r "
            "WHERE owner_user_id=:owner AND outcome='unknown'",
            owner=a,
        )
        usage = scalar(
            admin, "SELECT row_to_json(b) FROM gmi.password_revalidation_budget b"
        )
        assert pending is not None and pending["user_permitted"] is True
        assert (
            scalar(
                admin, "SELECT row_to_json(b) FROM gmi.password_revalidation_budget b"
            )
            == usage
        )
        assert (
            scalar(
                admin,
                "SELECT revoked_at FROM gmi.application_sessions "
                "WHERE session_id=:session",
                session=session.session_id,
            )
            is None
        )
        passed(
            "expired_observation_503_fail_closed_logout_live_unknown_no_refund_no_retry"
        )

        mode["status"] = 200
        owner, _, _ = owners[1]
        mode["disable"] = owner
        before = len(calls)
        rejected(lambda: gateway.ensure(owner), (SessionAuthorizationRequired,))
        assert len(calls) == before + 1
        assert (
            scalar(
                admin,
                "SELECT outcome FROM gmi.password_revalidation_requests "
                "WHERE owner_user_id=:owner",
                owner=owner,
            )
            == "unknown"
        )
        assert (
            scalar(
                admin,
                "SELECT count(*) FROM gmi.password_revalidation_observations "
                "WHERE external_identity_id=:identity",
                identity=owners[1][1],
            )
            == 0
        )
        passed(
            "healthy_new_password_provider_cannot_reenable_mid_exchange_disabled_owner"
        )
    finally:
        gateway.close()

    for index, kind in enumerate(("claim", "complete", "confirm")):
        for disabled_first in (False, True):
            owner, _, _ = seed(970 + index * 2 + int(disabled_first))
            values = dict(owner=owner, request=uuid4(), client=MANAGEMENT.client_id)
            sql = CLAIM
            if kind != "claim":
                request = claim(owner)
                # Use the real permit contract's bounded wait (not a test retry).
                values = completion(request)
                sql = COMPLETE
                if kind == "confirm":
                    assert scalar(checker, COMPLETE, **values) is True
                    values = dict(request=request)
                    sql = CONFIRM

            def operation(c):
                return c.scalar(text(sql), values)

            def change(c):
                return disable(c, owner)

            if disabled_first:
                first, second = race(
                    runtime.operator_engine, change, checker, operation
                )
                assert first["outcome"] == "disabled" and second == {
                    "sqlstate": "GM401"
                }
            else:
                first, second = race(
                    checker, operation, runtime.operator_engine, change
                )
                assert (
                    first is True if kind != "claim" else first["outcome"] == "claimed"
                )
                assert second["outcome"] == "disabled"
            passed(
                kind
                + ("_disable_first" if disabled_first else "_verification_first")
                + "_observed_lock_order"
            )

    policy = json.dumps(synthetic_policy().model_dump(mode="json"))
    scalar(
        runtime.operator_engine,
        "SELECT gmi.configure_research_cost(CAST(:policy AS jsonb),"
        "100000000,8,true,NULL,0,1,false)",
        policy=policy,
    )

    cost_gateway = PasswordRevalidationGateway(
        SecretStr(checker.url.render_as_string(hide_password=False)),
        MANAGEMENT,
        ManagementPasswordClient(MANAGEMENT, transport=httpx.MockTransport(handler)),
    )
    proofs = {}

    def bind(connection, owner):
        request, session = proofs[owner]
        connection.execute(
            text(
                "SELECT set_config('app.current_user_id',:owner,true),"
                "set_config('app.password_session_id',:session,true),"
                "set_config('app.password_credential_digest',:digest,true),"
                "set_config('app.password_deadline',:deadline,true),"
                "set_config('app.password_policy_version',:policy,true)"
            ),
            dict(
                owner=str(owner),
                session=str(session.session_id),
                digest=request.session_token_hash.hex(),
                deadline=session.absolute_expires_at.isoformat(),
                policy=V2,
            ),
        )

    def cost(connection, owner, operation, action):
        bind(connection, owner)
        return connection.scalar(
            text(
                "SELECT gmi.research_cost_command(:owner,:operation,:action,"
                "'extraction',CAST(:policy AS jsonb),440)"
            ),
            dict(owner=owner, operation=operation, action=action, policy=policy),
        )

    for index, kind in enumerate(("source", "reserve", "dispatch", "publication")):
        for disabled_first in (False, True):
            owner, identity, number = seed(980 + index * 2 + int(disabled_first))
            proofs[owner] = issue(
                runtime, owner, identity, number, V2, revalidate=cost_gateway.ensure
            )
            with runtime.operator_engine.begin() as connection:
                connection.execute(
                    text(
                        "SELECT gmi.configure_research_cost("
                        "NULL,0,1,false,:owner,1000000,4,true)"
                    ),
                    dict(owner=owner),
                )
            operation = uuid4()
            if kind == "dispatch":
                with runtime.authenticated_engine.begin() as connection:
                    assert (
                        cost(connection, owner, operation, "reserve")["outcome"]
                        == "reserved"
                    )
            fixture = pg._report_fixture(
                owner,
                "report-" + uuid4().hex[:12],
                "research_report_igdb_game_profile_run",
            )

            def other(connection):
                bind(connection, owner)
                if kind == "source":
                    return connection.scalar(
                        text("SELECT gmi.password_business_guard(:owner)"),
                        dict(owner=owner),
                    )
                if kind != "publication":
                    return cost(connection, owner, operation, kind)["outcome"]
                if not connection.scalar(
                    text("SELECT gmi.lock_automatic_report_owner(:owner)"),
                    dict(owner=owner),
                ):
                    return "unavailable"
                connection.execute(insert(AutomaticReportRow), fixture.row)
                connection.execute(
                    insert(AutomaticReportArtifactRow), list(fixture.artifacts)
                )
                return "published"

            def change(c):
                return disable(c, owner)

            if disabled_first:
                first, second = race(
                    runtime.operator_engine, change, runtime.authenticated_engine, other
                )
                assert first["outcome"] == "disabled"
                assert second in (
                    False,
                    "unavailable",
                    "authentication_required",
                    {"sqlstate": "P0001"},
                )
            else:
                first, second = race(
                    runtime.authenticated_engine, other, runtime.operator_engine, change
                )
                assert (
                    first
                    == {
                        "source": True,
                        "reserve": "reserved",
                        "dispatch": "authorized",
                        "publication": "published",
                    }[kind]
                )
                assert second["outcome"] == "disabled"
                if kind == "dispatch":
                    with runtime.authenticated_engine.begin() as connection:
                        assert (
                            cost(connection, owner, operation, "settle")["outcome"]
                            == "settled"
                        )
                        assert (
                            cost(connection, owner, operation, "close")["outcome"]
                            == "closed"
                        )
            ordering = "disable_first" if disabled_first else "operation_first"
            passed(f"{kind}_{ordering}_settlement_preserved")
    cost_gateway.close()
