"""Synthetic independent-provider scenarios through real function-only logins."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import httpx
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from game_market_intel.authentication.password_recovery_security import (
    PasswordChangeConfiguration,
)
from game_market_intel.authentication.password_revalidation import (
    ManagementConfiguration,
    ManagementPasswordClient,
    PasswordRevalidationUnavailable,
)
from game_market_intel.authentication.research_session_policy import V1, V2
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.password_session_scenarios import rejected

ISSUER = "https://synthetic-r5.us.auth0.com/"
CONFIG = PasswordChangeConfiguration(
    ISSUER,
    "https://synthetic-gmi.example.invalid",
    "synthetic-r5",
    "synthetic-connection",
    "synthetic_key",
    b"P" * 32,
)
MANAGEMENT = ManagementConfiguration(
    ISSUER,
    "SyntheticDatabase",
    "independent-client",
    SecretStr("synthetic-management-secret"),
)


def issue(
    runtime,
    owner,
    identity,
    seed,
    policy,
    *,
    revalidate=None,
    digest=None,
    auth_age=1,
    destination=None,
    device_mode=None,
    before_consume=None,
):
    """Exercise real sign-in using synthetic claims and an optional bound challenge."""
    now = datetime.now(UTC)
    attempt = pg._auth_attempt_parameters(
        seed % 100, now - timedelta(seconds=max(2, auth_age + 1)), "sign_in"
    )
    attempt["provider_issuer"] = ISSUER
    if destination is not None:
        attempt["return_destination"] = destination
    for key in ("handle_digest", "state_digest", "nonce_digest"):
        attempt[key] = uuid4().bytes + uuid4().bytes
    attempt["sealed_pkce_verifier"] = b"\x01" + (uuid4().bytes * 4)[:60]
    with PostgresqlAuthPersistenceUnitOfWork(
        runtime.factories.auth, password_candidate=True, research_session_policy=policy
    ) as unit:
        unit.gateway.create_oidc_authorization_attempt(**attempt)
        unit.commit()
    if before_consume is not None:
        before_consume(attempt["authorization_attempt_id"])
        now = datetime.now(UTC)
    with PostgresqlAuthPersistenceUnitOfWork(
        runtime.factories.auth, password_candidate=True, research_session_policy=policy
    ) as unit:
        result = unit.gateway.consume_oidc_authorization_attempt(
            handle_digest=attempt["handle_digest"],
            state_digest=attempt["state_digest"],
            observed_at=now,
            audit_event_id=uuid4(),
            correlation_id=uuid4(),
        )
        assert result.outcome == "consumed"
        unit.commit()
    request = replace(
        pg._sign_in_request(
            attempt,
            seed=seed,
            observed_at=now,
            user_id=owner,
            identity_id=identity,
        ),
        provider_subject="auth0|independent-" + str(seed),
        session_token_hash=digest
        if digest is not None
        else uuid4().bytes + uuid4().bytes,
        verified_auth_time=int(now.timestamp()) - auth_age,
        device_session_mode=device_mode,
        verified_issued_at=int(now.timestamp()),
    )
    with PostgresqlAuthPersistenceUnitOfWork(
        runtime.factories.auth,
        password_candidate=True,
        research_session_policy=policy,
        revalidate=revalidate,
    ) as unit:
        result = unit.gateway.sign_in_existing_binding_and_issue_application_session(
            request
        )
        assert result.outcome == "issued"
        unit.commit()
    return request, result


def verify(
    admin: Engine,
    runtime,
    receiver: Engine,
    checker: Engine,
    passed,
    *,
    url,
    roles,
    output,
) -> None:
    from game_market_intel.api.bff_application_database import (
        admit_application_database,
    )
    from game_market_intel.storage.postgresql.password_recovery_catalog import (
        admit_password_receiver,
    )
    from game_market_intel.storage.postgresql.password_revalidation_catalog import (
        admit_revalidation_principal,
        require_revalidation_configuration,
    )

    for category, engine in (
        ("authenticated", runtime.authenticated_engine),
        ("auth", runtime.auth_engine),
        ("pre_auth", runtime.pre_auth_engine),
    ):
        assert admit_application_database(engine, category) == "r5ir0022"
        require_revalidation_configuration(engine, None)
    admit_password_receiver(receiver)
    admit_revalidation_principal(checker)
    passed("complete_catalog_all_runtime_receiver_and_independent_principals")
    owners = []
    for seed in (930, 931):
        owner, identity = pg._seed_sign_in_identity(
            admin, seed=seed, now=datetime.now(UTC) - timedelta(hours=1)
        )
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.external_identities "
                    "SET issuer=:issuer,subject=:subject "
                    "WHERE external_identity_id=:identity"
                ),
                dict(
                    issuer=ISSUER,
                    subject="auth0|independent-" + str(seed),
                    identity=identity,
                ),
            )
        owners.append((owner, identity, seed))
    with runtime.operator_engine.begin() as connection:
        assert connection.scalar(
            text("SELECT gmi.configure_password_security(:i,:t,:c,:o,true)"),
            dict(
                i=ISSUER,
                t=CONFIG.tenant,
                c=CONFIG.connection_id,
                o=CONFIG.target_origin,
            ),
        )
    a, identity, seed = owners[0]
    old_request, old = issue(runtime, a, identity, seed, V1)
    assert old.session_policy_version == V1
    for engine in (runtime.auth_engine, runtime.authenticated_engine, receiver):
        with engine.connect() as connection:
            rejected(
                lambda: connection.execute(
                    text(
                        "SELECT gmi.claim_password_revalidation("
                        "NULL,NULL,NULL,NULL,NULL)"
                    )
                ),
                (SQLAlchemyError,),
            )
    with checker.connect() as connection:
        rejected(
            lambda: connection.execute(
                text("UPDATE gmi.password_revalidation_policy SET required=false")
            ),
            (SQLAlchemyError,),
        )
    passed("separate_runtime_and_unchanged_receiver_permissions")
    with checker.begin() as connection:
        assert connection.scalar(
            text(
                "SELECT gmi.claim_password_revalidation("
                ":owner,:request,:client,NULL,NULL)"
            ),
            dict(owner=a, request=uuid4(), client=MANAGEMENT.client_id),
        ) == {"outcome": "disabled"}
    passed("default_off_no_external_request")
    request_id = uuid4()
    adoption = dict(
        request=request_id,
        expected=V1,
        target=V2,
        issuer=ISSUER,
        tenant=CONFIG.tenant,
        connection=CONFIG.connection_id,
        origin=CONFIG.target_origin,
        client=MANAGEMENT.client_id,
        name=MANAGEMENT.connection,
        owners=[entry[0] for entry in owners],
        users=24,
        tokens=6,
    )
    sql = text(
        "SELECT gmi.adopt_password_revalidation("
        ":request,:expected,:target,:issuer,:tenant,:connection,:origin,"
        ":client,:name,:owners,:users,:tokens)"
    )
    with runtime.operator_engine.begin() as connection:
        assert connection.scalar(sql, adoption) == {
            "outcome": "transitioned",
            "request_id": str(request_id),
        }
    with runtime.operator_engine.begin() as connection:
        assert connection.scalar(sql, adoption)["outcome"] == "transitioned"
    with runtime.operator_engine.connect() as connection:
        rejected(
            lambda: connection.execute(sql, adoption | {"tokens": 5}),
            (SQLAlchemyError,),
        )
    with runtime.operator_engine.connect() as connection:
        rejected(
            lambda: connection.execute(
                text(
                    "SELECT gmi.transition_research_session_policy("
                    "NULL,NULL,NULL,NULL,NULL,NULL,NULL)"
                )
            ),
            (SQLAlchemyError,),
        )
    with admin.connect() as connection:
        assert (
            connection.scalar(
                text("SELECT required FROM gmi.password_revalidation_policy")
            )
            is True
        )
        assert (
            connection.scalar(text("SELECT version FROM gmi.password_security_policy"))
            == V2
        )
        assert (
            connection.scalar(
                text(
                    "SELECT policy_version FROM gmi.password_session_evidence "
                    "WHERE session_id=:session"
                ),
                dict(session=old.session_id),
            )
            == V1
        )
    from sqlalchemy.orm import Session

    from game_market_intel.storage.postgresql.research_session_transition import (
        PasswordRevalidationAdoption,
        transition_research_session_policy,
    )

    selected = PasswordRevalidationAdoption(
        MANAGEMENT.client_id,
        MANAGEMENT.connection,
        tuple(entry[0] for entry in owners),
        24,
        6,
    )
    with Session(runtime.operator_engine) as transaction:
        transition_research_session_policy(
            transaction, request_id, CONFIG, revalidation=selected
        )
        transaction.commit()
    for engine in (runtime.auth_engine, runtime.authenticated_engine):
        require_revalidation_configuration(engine, MANAGEMENT)
        rejected(
            lambda: require_revalidation_configuration(engine, None),
            (ValueError,),
        )
    passed("atomic_adoption_exact_helper_replay_old_signature_and_v1_rows")

    calls = []
    reset = datetime.now(UTC) - timedelta(minutes=10)
    mode = {"status": 200, "reset": reset.isoformat().replace("+00:00", "Z")}

    async def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        # If a user lock survived into HTTP this NOWAIT would fail.
        with admin.begin() as connection:
            connection.execute(
                text(
                    "SELECT user_id FROM gmi.users "
                    "WHERE user_id=:owner FOR UPDATE NOWAIT"
                ),
                dict(owner=a),
            )
        if request.method == "POST":
            assert request.url.path == "/oauth/token"
            return httpx.Response(
                200,
                json={
                    "access_token": "synthetic-bearer-independent",
                    "expires_in": 3600,
                    "token_type": "Bearer",
                    "scope": "read:users",
                },
            )
        assert request.url.path == "/api/v2/users/auth0|independent-930"
        if "hook" in mode:
            await mode["hook"]()
        if mode["status"] != 200:
            return httpx.Response(mode["status"])
        return httpx.Response(
            200,
            json={
                "user_id": "auth0|independent-930",
                "last_password_reset": mode["reset"],
                "identities": [
                    {
                        "connection": MANAGEMENT.connection,
                        "provider": "auth0",
                        "user_id": "independent-930",
                        "isSocial": False,
                    }
                ],
            },
        )

    client = ManagementPasswordClient(
        MANAGEMENT, transport=httpx.MockTransport(handler)
    )
    url = checker.url.set(query={"connect_timeout": "5", "sslmode": "disable"})
    gateway = PasswordRevalidationGateway(
        SecretStr(url.render_as_string(hide_password=False)), MANAGEMENT, client
    )
    gateway.ensure(a)
    assert calls == ["POST", "GET"]
    gateway.ensure(a)
    assert calls == ["POST", "GET"]
    with admin.connect() as connection:
        r = connection.execute(
            text(
                "SELECT started_at,deadline,valid_until,received_at,"
                "decision_at,confirmed_at FROM gmi.password_revalidation_requests "
                "WHERE owner_user_id=:owner"
            ),
            dict(owner=a),
        ).one()
        assert r[2] - r[0] == timedelta(seconds=600)
        assert r[1] - r[0] == timedelta(seconds=10)
        assert r[0] <= r[3] <= r[4] <= r[5]
        assert (
            connection.scalar(text("SELECT count(*) FROM gmi.password_change_receipts"))
            == 0
        )
    passed("exact_get_lock_free_http_postcommit_fixed_lease_no_fake_notification")
    request, current = issue(runtime, a, identity, seed, V2, revalidate=gateway.ensure)
    assert current.absolute_expires_at - current.session_created_at > timedelta(hours=3)
    with runtime.auth_engine.begin() as connection:
        available = connection.scalar(
            text(
                "SELECT gmi.research_session_state("
                ":owner,:session,:digest,0,false,:event,:correlation)"
            ),
            dict(
                owner=a,
                session=current.session_id,
                digest=request.session_token_hash,
                event=uuid4(),
                correlation=uuid4(),
            ),
        )
        assert available["outcome"] == "available"
        assert available["timestamps_updated"] is False
    passed("v2_issuance_and_passive_state_keep_idle_deadline")

    def expire() -> None:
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
            available_at = connection.scalar(
                text("SELECT next_user_at FROM gmi.password_revalidation_budget")
            )
        from time import sleep

        wait = max(0.0, (available_at - datetime.now(UTC)).total_seconds())
        assert wait <= 1.0
        sleep(wait + 0.02)

    expire()
    mode["status"] = 429
    rejected(lambda: gateway.ensure(a), (PasswordRevalidationUnavailable,))
    assert calls == ["POST", "GET", "GET"]
    with runtime.auth_engine.connect() as connection:
        rejected(
            lambda: connection.execute(
                text(
                    "SELECT gmi.research_session_state("
                    ":owner,:session,:digest,0,false,:event,:correlation)"
                ),
                dict(
                    owner=a,
                    session=current.session_id,
                    digest=request.session_token_hash,
                    event=uuid4(),
                    correlation=uuid4(),
                ),
            ),
            (SQLAlchemyError,),
        )
    passed("expired_429_no_retry_no_stale_success")
    with runtime.auth_engine.begin() as connection:
        state = connection.scalar(
            text("SELECT gmi.password_logout_state(:owner,:session,:digest)"),
            dict(
                owner=a, session=current.session_id, digest=request.session_token_hash
            ),
        )
        assert state["outcome"] == "available"
    passed("logout_passive_basis_survives_provider_outage")

    # Unknown requests are neither refunded nor blindly retried after a restart.
    second = PasswordRevalidationGateway(
        SecretStr(url.render_as_string(hide_password=False)),
        MANAGEMENT,
        ManagementPasswordClient(MANAGEMENT, transport=httpx.MockTransport(handler)),
    )
    rejected(lambda: second.ensure(a), (PasswordRevalidationUnavailable,))
    assert calls == ["POST", "GET", "GET"]
    with admin.connect() as connection:
        counts = connection.execute(
            text("SELECT user_count,token_count FROM gmi.password_revalidation_budget")
        ).one()
        assert tuple(counts) == (2, 1)
    passed("inflight_and_restart_share_persistent_budget")

    expire()
    mode["status"] = 200
    mode["reset"] = (reset - timedelta(seconds=1)).isoformat().replace("+00:00", "Z")
    rejected(lambda: gateway.ensure(a), (PasswordRevalidationUnavailable,))
    with admin.connect() as connection:
        assert connection.scalar(
            text(
                "SELECT reset_value FROM gmi.owner_password_security "
                "WHERE owner_user_id=:owner"
            ),
            dict(owner=a),
        ) == Decimal(str(reset.timestamp()))
        assert (
            connection.scalar(
                text(
                    "SELECT count(*) FROM gmi.password_revalidation_requests "
                    "WHERE outcome='regressed'"
                )
            )
            == 1
        )
    passed("regressed_provider_timestamp_cannot_move_cutoff_or_lease")
    from tools.verification.password_revalidation_races import verify as races

    races(
        admin,
        runtime,
        receiver,
        checker,
        gateway,
        second,
        a,
        request,
        current,
        mode,
        calls,
        expire,
        lambda: issue(runtime, a, identity, seed, V2, revalidate=gateway.ensure),
        CONFIG,
        passed,
    )
    from tools.verification.password_revalidation_business import verify as business

    business(
        admin,
        runtime,
        gateway,
        a,
        lambda: issue(runtime, a, identity, seed, V2, revalidate=gateway.ensure),
        expire,
        mode,
        calls,
        passed,
    )
    from tools.verification.password_revalidation_joint import verify as joint

    joint(
        admin,
        runtime,
        receiver,
        checker,
        gateway,
        a,
        identity,
        seed,
        expire,
        handler,
        calls,
        passed,
        url,
        roles,
        output / "c17",
    )
    gateway.close()
    second.close()
