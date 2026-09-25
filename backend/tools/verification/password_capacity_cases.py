"""Real task-PG capacity admission with synthetic users and mocked Auth0 I/O."""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path
from time import monotonic
from urllib.parse import unquote
from uuid import uuid4

import httpx
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.authentication.password_revalidation import (
    ManagementPasswordClient,
    PasswordRevalidationUnavailable,
)
from game_market_intel.storage.postgresql.password_capacity_transition import (
    expand_password_revalidation,
)
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_receiver,
)
from game_market_intel.storage.postgresql.password_revalidation_catalog import (
    admit_revalidation_principal,
)
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)
from tools.verification.password_revalidation_cases import ISSUER, MANAGEMENT
from tools.verification.password_session_scenarios import rejected


def verify(admin, runtime, receiver, checker, owners, predecessor, passed, output):
    def scalar(engine, sql, **values):
        with engine.begin() as connection:
            return connection.scalar(text(sql), values)

    def claim(owner, request=None, **extra):
        request = request or uuid4()
        result = scalar(
            checker,
            "SELECT gmi.claim_password_revalidation(:owner,:request,:client,"
            ":session,:digest)",
            owner=owner,
            request=request,
            client=MANAGEMENT.client_id,
            session=extra.get("session"),
            digest=extra.get("digest"),
        )
        return request, result

    def permit(request, kind="user"):
        return scalar(
            checker,
            "SELECT gmi.permit_password_revalidation(:request,:kind)",
            request=request,
            kind=kind,
        )

    def state():
        return scalar(checker, "SELECT gmi.password_revalidation_state()")

    def fixture_reset(*, budget=False):
        # Only the explicitly disposable, labeled synthetic task cluster.
        with admin.begin() as connection:
            connection.execute(
                text("DELETE FROM gmi.password_revalidation_observations")
            )
            connection.execute(text("DELETE FROM gmi.password_revalidation_requests"))
            if budget:
                connection.execute(text("DELETE FROM gmi.password_revalidation_budget"))
            else:
                connection.execute(
                    text(
                        "UPDATE gmi.password_revalidation_budget SET "
                        "next_user_at=clock_timestamp(),next_token_at=clock_timestamp()"
                    )
                )

    def fixture_budget(users, tokens=0, *, seen70=False, seen90=False):
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.password_revalidation_budget SET user_count=:users,"
                    "token_count=:tokens,next_user_at=clock_timestamp(),"
                    "next_token_at=clock_timestamp(),user_alert_70=:s70,"
                    "user_alert_90=:s90,token_alert_70=false,token_alert_90=false "
                    "WHERE day=(clock_timestamp() AT TIME ZONE 'UTC')::date"
                ),
                dict(users=users, tokens=tokens, s70=seen70, s90=seen90),
            )

    for category, engine in (
        ("authenticated", runtime.authenticated_engine),
        ("auth", runtime.auth_engine),
        ("pre_auth", runtime.pre_auth_engine),
    ):
        assert admit_application_database(engine, category) == "r5pc0023"
    admit_password_receiver(receiver)
    admit_revalidation_principal(checker)
    passed("reviewed_complete_catalog_and_unchanged_four_five_function_logins")

    registration = scalar(
        admin, "SELECT row_to_json(c) FROM gmi.authentication_control_state c"
    )
    request_id = uuid4()
    with Session(runtime.operator_engine) as transaction:
        rejected(
            lambda: expand_password_revalidation(
                transaction, request_id=request_id, expected_request_id=uuid4()
            ),
            (SQLAlchemyError,),
        )
        transaction.rollback()
    assert state()["coverage"] == "allowlist"
    for _ in range(2):
        with Session(runtime.operator_engine) as transaction:
            expand_password_revalidation(
                transaction, request_id=request_id, expected_request_id=predecessor
            )
            transaction.commit()
    with Session(runtime.operator_engine) as transaction:
        rejected(
            lambda: expand_password_revalidation(
                transaction, request_id=uuid4(), expected_request_id=predecessor
            ),
            (SQLAlchemyError,),
        )
        transaction.rollback()
    policy = state()
    assert policy["required"] and policy["coverage"] == "application"
    assert (policy["daily_users"], policy["daily_tokens"], policy["max_inflight"]) == (
        3000,
        24,
        8,
    )
    assert (policy["usage"]["user_count"], policy["usage"]["token_count"]) == (19, 2)
    assert registration == scalar(
        admin, "SELECT row_to_json(c) FROM gmi.authentication_control_state c"
    )
    passed("operator_cas_idempotence_and_adoption_preserve_registration_and_usage")

    for engine in (checker, receiver, runtime.auth_engine):
        with engine.connect() as connection:
            rejected(
                lambda: connection.execute(
                    text("SELECT gmi.expand_password_revalidation(:r,:e)"),
                    dict(r=uuid4(), e=request_id),
                ),
                (SQLAlchemyError,),
            )
        with engine.connect() as connection:
            rejected(
                lambda: connection.execute(
                    text("UPDATE gmi.password_revalidation_policy SET required=false")
                ),
                (SQLAlchemyError,),
            )
    passed("runtime_principals_cannot_adopt_or_mutate_policy")

    admitted = []
    busy = 0
    for owner in owners:
        request, result = claim(owner)
        if result["outcome"] == "claimed":
            admitted.append((owner, request, result))
            start = datetime.fromisoformat(result["started_at"])
            assert (
                datetime.fromisoformat(result["deadline"]) - start
            ).total_seconds() == 10
            assert (
                datetime.fromisoformat(result["valid_until"]) - start
            ).total_seconds() == 600
        else:
            assert result == {"outcome": "busy"}
            busy += 1
    assert len(admitted) == 8 and busy == 92
    for _ in range(20):
        _, pending = claim(admitted[0][0])
        assert pending == {
            "outcome": "pending",
            "request_id": str(admitted[0][1]),
            "deadline": admitted[0][2]["deadline"],
        }
    assert state()["inflight"] == 8
    assert state()["usage"]["user_count"] == 19
    passed(
        "hundred_login_burst_eight_claims_ninety_two_bounded_busy_same_user_coalescing"
    )

    fixture_reset()
    assert claim(uuid4())[1] == {"outcome": "unavailable"}
    assert claim(owners[0], session=uuid4(), digest=b"x" * 32)[1] == {
        "outcome": "invalid_session"
    }
    with admin.begin() as connection:
        connection.execute(
            text("UPDATE gmi.users SET status='disabled' WHERE user_id=:owner"),
            dict(owner=owners[0]),
        )
    assert claim(owners[0])[1] == {"outcome": "unavailable"}
    with admin.begin() as connection:
        connection.execute(
            text("UPDATE gmi.users SET status='active' WHERE user_id=:owner"),
            dict(owner=owners[0]),
        )
        connection.execute(
            text("UPDATE gmi.external_identities SET issuer=:i WHERE user_id=:owner"),
            dict(i="https://wrong.example.invalid/", owner=owners[1]),
        )
    assert claim(owners[1])[1] == {"outcome": "unavailable"}
    with admin.begin() as connection:
        connection.execute(
            text("UPDATE gmi.external_identities SET issuer=:i WHERE user_id=:owner"),
            dict(i=ISSUER, owner=owners[1]),
        )
    passed("unbound_disabled_wrong_issuer_and_invalid_session_fail_before_http")

    fixture_reset()
    first, _ = claim(owners[0])
    second, _ = claim(owners[1])
    allowed = permit(first)
    assert allowed["outcome"] == "allowed" and allowed["used"] == 20
    wait = permit(second)
    assert wait["outcome"] == "wait" and 0 < wait["seconds"] <= 1
    assert state()["usage"]["user_count"] == 20
    assert permit(first) == {"outcome": "unavailable"}
    passed("global_one_second_rate_wait_never_charges_or_reuses_permit")

    for used, expected_alert, s70, s90 in (
        (2099, [70], False, False),
        (2699, [90], True, False),
        (2700, [], True, True),
        (2999, [], True, True),
    ):
        fixture_reset()
        fixture_budget(used, seen70=s70, seen90=s90)
        request, _ = claim(owners[2])
        result = permit(request)
        assert result == dict(
            outcome="allowed",
            kind="user",
            used=used + 1,
            limit=3000,
            alerts=expected_alert,
        )
        checker.dispose()  # A fresh connection cannot erase durable counters/flags.
        assert state()["usage"]["user_count"] == used + 1
    fixture_reset()
    request, _ = claim(owners[2])
    assert permit(request) == {"outcome": "unavailable"}
    with admin.connect() as connection:
        rejected(
            lambda: connection.execute(
                text("UPDATE gmi.password_revalidation_budget SET user_count=3001")
            ),
            (SQLAlchemyError,),
        )
    passed("durable_70_90_alerts_and_three_thousand_hard_cap")

    for used, alerts in ((16, [70]), (21, [70, 90]), (23, [70, 90])):
        fixture_reset()
        fixture_budget(0, used)
        request, _ = claim(owners[3])
        result = permit(request, "token")
        assert result["outcome"] == "allowed" and result["used"] == used + 1
        assert result["alerts"] == alerts
    fixture_reset()
    request, _ = claim(owners[3])
    assert permit(request, "token") == {"outcome": "unavailable"}
    assert state()["usage"]["token_count"] == 24
    passed("token_24_cap_and_thresholds_survive_connection_restart")

    fixture_reset(budget=True)
    with admin.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO gmi.password_revalidation_budget"
                "(day,user_count,token_count,next_user_at,next_token_at) VALUES"
                "((clock_timestamp() AT TIME ZONE 'UTC')::date-1,3000,24,"
                "clock_timestamp()+interval '1 second',clock_timestamp())"
            )
        )
    request, _ = claim(owners[0])
    assert permit(request)["outcome"] == "wait"
    assert state()["usage"]["user_count"] == 0
    passed("utc_rollover_resets_counts_without_rate_burst")

    async def scenarios():
        fixture_reset(budget=True)
        calls = []
        active = 0
        peak = 0
        rate_limited = False

        async def respond(request):
            nonlocal active, peak
            calls.append((request.method, monotonic()))
            if request.method == "POST":
                return httpx.Response(
                    200,
                    json=dict(
                        access_token="synthetic-capacity-token",
                        expires_in=86400,
                        scope="read:users",
                        token_type="Bearer",
                    ),
                )
            if rate_limited:
                return httpx.Response(429, headers={"Retry-After": "60"})
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(1.1)
            active -= 1
            subject = unquote(request.url.path.split("/")[-1])
            return httpx.Response(
                200,
                json=dict(
                    user_id=subject,
                    last_password_reset="2020-01-01T00:00:00Z",
                    identities=[
                        dict(
                            connection=MANAGEMENT.connection,
                            provider="auth0",
                            user_id=subject.removeprefix("auth0|"),
                            isSocial=False,
                        )
                    ],
                ),
            )

        def gateway():
            client = ManagementPasswordClient(
                MANAGEMENT, transport=httpx.MockTransport(respond)
            )
            url = checker.url.set(query={"sslmode": "disable"})
            return PasswordRevalidationGateway(
                SecretStr(url.render_as_string(hide_password=False)), MANAGEMENT, client
            )

        shared = gateway()
        start = monotonic()
        await asyncio.gather(*(shared.ensure_async(owner) for owner in owners[:8]))
        elapsed = monotonic() - start
        gets = [stamp for method, stamp in calls if method == "GET"]
        assert len(gets) == 8 and sum(m == "POST" for m, _ in calls) == 1
        assert 2 <= peak <= 8 and elapsed < 10
        assert all(b - a >= 0.9 for a, b in zip(gets, gets[1:]))
        assert state()["inflight"] == 0
        passed(
            "eight_actual_gateways_overlap_http_under_global_rate_and_ten_second_bound"
        )

        fixture_reset()
        calls.clear()
        await asyncio.gather(*(shared.ensure_async(owners[10]) for _ in range(20)))
        assert [m for m, _ in calls] == ["GET"]
        passed("twenty_same_user_gateway_waiters_share_one_http_result")

        calls.clear()
        shared.close()
        fresh = gateway()
        await fresh.ensure_async(owners[10])
        assert calls == []
        passed("new_process_client_reuses_durable_fresh_observation_without_token")

        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.password_revalidation_requests SET "
                    "started_at=started_at-interval '601 seconds',"
                    "deadline=deadline-interval '601 seconds',"
                    "valid_until=valid_until-interval '601 seconds',"
                    "confirmed_at=confirmed_at-interval '601 seconds'"
                )
            )
            connection.execute(
                text(
                    "UPDATE gmi.password_revalidation_observations SET "
                    "valid_until=valid_until-interval '601 seconds'"
                )
            )
        fixture_budget(0)
        await fresh.ensure_async(owners[10])
        assert [m for m, _ in calls] == ["POST", "GET"]
        passed("expired_six_hundred_second_observation_requires_new_read_after_restart")

        fixture_reset()
        calls.clear()
        rate_limited = True
        rejected_sync = False
        try:
            await fresh.ensure_async(owners[20])
        except PasswordRevalidationUnavailable:
            rejected_sync = True
        assert rejected_sync and [m for m, _ in calls] == ["GET"]
        spent = state()["usage"]["user_count"]
        assert state()["inflight"] == 1
        old_request = scalar(
            admin, "SELECT request_id FROM gmi.password_revalidation_requests"
        )
        assert claim(owners[20])[1]["request_id"] == str(old_request)
        assert state()["usage"]["user_count"] == spent
        passed("upstream_429_spends_once_no_retry_and_preserves_uncertain_lease")

        fresh.close()
        fixture_reset()
        fixture_budget(3000, 24, seen70=True, seen90=True)
        calls.clear()
        exhausted = gateway()
        try:
            await exhausted.ensure_async(owners[30])
        except PasswordRevalidationUnavailable:
            pass
        else:
            raise AssertionError("Exhaustion allowed a cold client")
        assert calls == []
        exhausted.close()
        passed("exhausted_budget_after_process_restart_performs_zero_upstream_io")
        return dict(
            distinct_users=8,
            distinct_gets=8,
            elapsed_seconds=elapsed,
            maximum_http_inflight=peak,
            same_user_waiters=20,
            same_user_gets=1,
            actual_http="httpx.MockTransport only",
            live_provider_calls=0,
        )

    with asyncio.Runner(
        loop_factory=asyncio.SelectorEventLoop if sys.platform == "win32" else None
    ) as runner:
        metrics = runner.run(scenarios())
    (Path(output) / "capacity-metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n",
        encoding="utf-8",
    )
