"""Exclusive task-PG scenarios. All identities, credentials and costs are synthetic."""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.authentication.password_recovery_security import (
    PasswordChangeConfiguration,
)
from game_market_intel.storage.auth import (
    ApplicationSessionRotationRequest,
)
from game_market_intel.storage.persistence_errors import PersistenceError
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_receiver,
    require_policy_configuration,
)
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
    PostgresqlAuthPersistenceUnitOfWork,
)
from tests.unit.test_research_cost_policy import synthetic_policy
from tools.verification import postgresql_foundation as pg
from tools.verification.research_cost import _admission

CONFIG = PasswordChangeConfiguration(
    "https://synthetic-issuer.example.invalid/",
    "https://synthetic-gmi.example.invalid",
    "synthetic-tenant",
    "synthetic-connection",
    "synthetic_key",
    b"P" * 32,
)
APPLY = text(
    "SELECT gmi.apply_password_change(:delivery,:digest,:issuer,:tenant,"
    ":connection,:target,:subject,:reset,:value,:cutoff,:sent,:received)"
)


def rejected(action: Callable[[], object], errors: tuple[type[Exception], ...]) -> None:
    try:
        action()
    except errors:
        return
    raise AssertionError("Required rejection did not occur.")


def verify(
    admin: Engine,
    runtime: pg._RoleSpecificRuntime,
    receiver: Engine,
    migration: Engine,
    output: Path,
    passed: Callable[[str], None],
) -> None:
    for kind, engine in (
        ("authenticated", runtime.authenticated_engine),
        ("auth", runtime.auth_engine),
        ("pre_auth", runtime.pre_auth_engine),
    ):
        admit_application_database(engine, kind)  # type: ignore[arg-type]
        assert require_policy_configuration(engine, None) is False
        assert require_policy_configuration(engine, CONFIG) is False
    admit_password_receiver(receiver)
    passed("new_inactive_all_runtime_and_receiver_catalog_admissions")

    for engine in (
        runtime.authenticated_engine,
        runtime.auth_engine,
        runtime.pre_auth_engine,
        receiver,
    ):
        for statement in (
            "SELECT * FROM gmi.owner_password_security",
            "UPDATE gmi.password_security_policy SET active=true",
            "SELECT gmi.configure_password_security('x','x','x','x',true)",
            "SET ROLE gmi_password_function_owner",
        ):
            with engine.connect() as connection:
                rejected(
                    lambda: connection.execute(text(statement)),
                    (SQLAlchemyError,),
                )
                connection.rollback()
    passed("least_privilege_no_direct_security_table_access_or_policy_activation")

    def notify(
        seed: int,
        reset: str | None,
        value: Decimal | None,
        *,
        delivery: UUID | None = None,
        digest: bytes | None = None,
    ) -> dict[str, Any]:
        stamp = datetime.now(UTC)
        with receiver.begin() as connection:
            return connection.execute(
                APPLY,
                dict(
                    delivery=delivery or uuid4(),
                    digest=digest or hashlib.sha256(str(uuid4()).encode()).digest(),
                    issuer=CONFIG.issuer,
                    tenant=CONFIG.tenant,
                    connection=CONFIG.connection_id,
                    target=CONFIG.target_origin,
                    subject=f"synthetic-existing-subject-{seed}",
                    reset=reset,
                    value=value,
                    cutoff=int(value.to_integral_value(rounding="ROUND_CEILING"))
                    if value is not None
                    else None,
                    sent=stamp,
                    received=stamp,
                ),
            ).scalar_one()

    assert notify(99, None, None) == {"outcome": "inactive"}
    with admin.connect() as connection:
        assert (
            connection.scalar(text("SELECT count(*) FROM gmi.password_change_receipts"))
            == 0
        )
    owner, identity = pg._seed_sign_in_identity(
        admin,
        seed=1,
        now=datetime.now(UTC) - timedelta(hours=1),
    )
    old_session, old_digest = pg._seed_sign_in_session(
        admin,
        user_id=owner,
        now=datetime.now(UTC) - timedelta(minutes=2),
        token_seed=1,
    )
    inactive_attempt = pg._consumed_activation_attempt(
        runtime,
        seed=1,
        now=datetime.now(UTC) - timedelta(seconds=90),
        intent="sign_in",
    )
    inactive_request = pg._sign_in_request(
        inactive_attempt,
        seed=1,
        observed_at=datetime.now(UTC),
        user_id=owner,
        identity_id=identity,
    )
    assert pg._sign_in(runtime, inactive_request)[0] == "issued"
    passed("inactive_receiver_zero_mutation_and_old_session_issuance_compatible")

    def configure(active: bool) -> bool:
        with runtime.operator_engine.begin() as connection:
            return (
                connection.scalar(
                    text("SELECT gmi.configure_password_security(:i,:t,:c,:o,:a)"),
                    dict(
                        i=CONFIG.issuer,
                        t=CONFIG.tenant,
                        c=CONFIG.connection_id,
                        o=CONFIG.target_origin,
                        a=active,
                    ),
                )
                is True
            )

    # An admitted old request retains the shared policy barrier until commit.
    with runtime.auth_engine.connect() as old_transaction:
        assert (
            old_transaction.scalar(text("SELECT gmi.password_policy_lock()")) is False
        )
        blocker_pid = old_transaction.scalar(text("SELECT pg_backend_pid()"))
        with ThreadPoolExecutor(max_workers=1) as workers:
            activation = workers.submit(configure, True)
            observed = False
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                with admin.connect() as observer:
                    observed = bool(
                        observer.scalar(
                            text(
                                "SELECT EXISTS(SELECT 1 FROM pg_stat_activity "
                                "WHERE :pid=ANY(pg_blocking_pids(pid)))"
                            ),
                            {"pid": blocker_pid},
                        )
                    )
                if observed:
                    break
            assert observed and not activation.done()
            old_transaction.commit()
            assert activation.result(timeout=5)
    assert require_policy_configuration(runtime.auth_engine, CONFIG) is True
    rejected(
        lambda: require_policy_configuration(runtime.auth_engine, None),
        (ValueError,),
    )
    rejected(lambda: configure(False), (SQLAlchemyError,))
    with migration.connect() as connection:
        from alembic import command

        rejected(
            lambda: command.downgrade(pg._alembic_config(connection), "r4it0016"),
            (RuntimeError,),
        )
    passed("observed_activation_waits_old_transaction_then_no_downgrade")

    # Same already-borrowed legacy graph cannot issue without a fresh marker.
    old_attempt = pg._consumed_activation_attempt(
        runtime,
        seed=2,
        now=datetime.now(UTC) - timedelta(seconds=90),
        intent="sign_in",
    )
    old_request = pg._sign_in_request(
        old_attempt,
        seed=1,
        observed_at=datetime.now(UTC),
        user_id=owner,
        identity_id=identity,
    )
    rejected(lambda: pg._sign_in(runtime, old_request), (PersistenceError,))

    def guard(proof: BusinessSessionAuthorization | None, target: UUID = owner) -> bool:
        with (
            authorization_scope(proof),
            PostgresqlAuthenticatedPersistenceUnitOfWork(
                runtime.factories.authenticated,
                owner_user_id=target,
            ) as unit,
        ):
            try:
                unit.research_cost.authorize_source()
            except SessionAuthorizationRequired:
                return False
            return True

    assert not guard(None)
    assert not guard(
        BusinessSessionAuthorization(
            owner,
            old_session,
            old_digest,
            datetime.now(UTC) + timedelta(days=1),
        )
    )
    with runtime.authenticated_engine.begin() as connection:
        connection.execute(
            text("SELECT set_config('app.current_user_id',:o,true)"), {"o": str(owner)}
        )
        assert connection.execute(text("SELECT user_id FROM gmi.users")).all() == []
        assert (
            connection.execute(
                text("SELECT report_id FROM gmi.automatic_reports")
            ).all()
            == []
        )
    passed("active_old_runtime_old_sql_and_unbound_direct_reads_rejected")

    next_seed = 10

    def issue(
        *,
        intent: str = "sign_in",
        auth: int | None = None,
        iat: int | None = None,
        age: float = 2,
        missing: bool = False,
        target_owner: UUID = owner,
        target_identity: UUID = identity,
        target_seed: int = 1,
        before_commit: Callable[[Any, Any], None] | None = None,
    ) -> tuple[Any, Any]:
        nonlocal next_seed
        next_seed += 1
        now = datetime.now(UTC)
        attempt = pg._auth_attempt_parameters(
            next_seed,
            now - timedelta(seconds=age),
            intent,
        )
        with PostgresqlAuthPersistenceUnitOfWork(
            runtime.factories.auth,
            password_candidate=True,
        ) as unit:
            unit.gateway.create_oidc_authorization_attempt(**attempt)
            unit.commit()
        with PostgresqlAuthPersistenceUnitOfWork(
            runtime.factories.auth,
            password_candidate=True,
        ) as unit:
            consumed = unit.gateway.consume_oidc_authorization_attempt(
                handle_digest=attempt["handle_digest"],
                state_digest=attempt["state_digest"],
                observed_at=now,
                audit_event_id=uuid4(),
                correlation_id=uuid4(),
            )
            assert consumed.outcome == "consumed"
            unit.commit()
        request = (
            pg._sign_in_request(
                attempt,
                seed=target_seed,
                observed_at=now,
                user_id=target_owner,
                identity_id=target_identity,
            )
            if intent == "sign_in"
            else pg._activation_request(
                attempt,
                seed=next_seed,
                observed_at=now,
            )
        )
        request = replace(
            request,
            session_token_hash=hashlib.sha256(uuid4().bytes).digest(),
            verified_auth_time=None
            if missing
            else (auth if auth is not None else int(now.timestamp()) - 1),
            verified_issued_at=iat if iat is not None else int(now.timestamp()),
        )
        with PostgresqlAuthPersistenceUnitOfWork(
            runtime.factories.auth,
            password_candidate=True,
        ) as unit:
            result = (
                unit.gateway.sign_in_existing_binding_and_issue_application_session(
                    request
                )
                if intent == "sign_in"
                else unit.gateway.activate_verified_self_registered_account(request)
            )
            if before_commit is not None:
                before_commit(unit, result)
            unit.commit()
        return request, result

    for arguments in (
        {"missing": True},
        {"auth": 1},
        {"auth": int(datetime.now(UTC).timestamp()) + 61},
        {"auth": int(datetime.now(UTC).timestamp()) - 301, "age": 310},
    ):
        rejected(lambda: issue(**arguments), (PersistenceError, ValueError))
    request, result = issue()
    assert result.outcome == "issued" and result.password_policy_applied
    assert result.absolute_expires_at == datetime.fromtimestamp(
        request.verified_auth_time + 300,
        UTC,
    )
    proof = BusinessSessionAuthorization(
        owner,
        request.session_id,
        request.session_token_hash,
        result.absolute_expires_at,
    )
    assert guard(proof)
    pg._reset_registration_control(admin)
    activation_request, activation = issue(intent="sign_up")
    assert activation.outcome == "activated" and activation.password_policy_applied
    assert activation.absolute_expires_at == datetime.fromtimestamp(
        activation_request.verified_auth_time + 300,
        UTC,
    )
    passed(
        "trusted_auth_time_required_signin_signup_absolute_deadline_from_authentication"
    )

    policy = synthetic_policy()
    with Session(runtime.operator_engine) as session:
        configure_synthetic_cost(
            session,
            policy,
            limit=9_000_000,
            concurrent=16,
            enabled=True,
        )
        configure_synthetic_cost(
            session,
            policy,
            limit=9_000_000,
            concurrent=16,
            enabled=True,
            owner=owner,
            owner_limit=9_000_000,
            owner_concurrent=4,
            eligible=True,
        )
        session.commit()
    admission = _admission(runtime.authenticated_engine)
    with authorization_scope(proof):
        operation = admission.reserve(owner, policy.model)
    assert operation.authorization == proof
    admission.dispatch(operation, "extraction")

    rotated_digest = b"R" * 32
    with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
        rotated = unit.gateway.rotate_application_session(
            ApplicationSessionRotationRequest(
                owner,
                request.session_id,
                request.session_token_hash,
                rotated_digest,
                60001,
                60002,
                {"client_kind": "browser"},
                datetime.now(UTC),
                uuid4(),
                uuid4(),
            )
        )
        unit.commit()
    assert rotated.outcome == "rotated"
    assert rotated.session_id == request.session_id
    assert rotated.absolute_expires_at == proof.deadline
    assert not guard(proof)
    rotated_proof = replace(proof, credential_digest=rotated_digest)
    assert guard(rotated_proof)
    other_request, other_result = issue()
    other_proof = BusinessSessionAuthorization(
        owner,
        other_request.session_id,
        other_request.session_token_hash,
        other_result.absolute_expires_at,
    )
    assert other_proof.session != proof.session and guard(other_proof)
    with authorization_scope(other_proof):
        rejected(
            lambda: admission.dispatch(operation, "synthesis"),
            (SessionAuthorizationRequired,),
        )
    passed("valid_same_owner_other_session_cannot_replace_frozen_operation_proof")
    admission.settle(operation, "extraction", 440)
    admission.close(operation)
    with admin.connect() as connection:
        cost = connection.execute(
            text(
                "SELECT extraction_state,synthesis_state,extraction_spent,closed "
                "FROM gmi.research_cost_operations WHERE operation_id=:op"
            ),
            {"op": operation.operation_id},
        ).one()
        assert tuple(cost) == ("settled", "released", 440, True)
    passed("rotation_freezes_same_session_generation_no_next_stage_legal_settle_close")

    delivery, digest = uuid4(), b"D" * 32
    reset_second = int(datetime.now(UTC).timestamp())
    reset = datetime.fromtimestamp(reset_second, UTC).strftime("%Y-%m-%dT%H:%M:%S")
    first = notify(
        1,
        reset + ".000000001Z",
        Decimal(reset_second) + Decimal("1e-9"),
        delivery=delivery,
        digest=digest,
    )
    assert first["outcome"] == "applied" and not guard(rotated_proof)
    assert (
        notify(
            1,
            reset + ".000000001Z",
            Decimal(reset_second) + Decimal("1e-9"),
            delivery=delivery,
            digest=digest,
        )
        == first
    )
    assert notify(
        1, reset + "Z", Decimal(reset_second), delivery=delivery, digest=b"E" * 32
    ) == {"outcome": "conflict"}
    assert notify(1, reset + "Z", Decimal(reset_second))["outcome"] == "stale"
    assert notify(1, None, None)["outcome"] == "unorderable"
    assert notify(1, "invalid", None)["outcome"] == "unorderable"
    assert (
        notify(999, reset + "Z", Decimal(reset_second))["outcome"] == "unknown_identity"
    )
    with receiver.connect() as connection:
        inspected = connection.scalar(
            text("SELECT gmi.inspect_password_change(:d,:h)"),
            dict(d=delivery, h=digest),
        )
        assert inspected == first
    with admin.connect() as connection:
        assert (
            connection.scalar(
                text(
                    "SELECT cutoff_second FROM gmi.owner_password_security "
                    "WHERE owner_user_id=:owner"
                ),
                {"owner": owner},
            )
            == reset_second + 1
        )
        assert (
            connection.scalar(
                text(
                    "SELECT count(*) FROM gmi.password_change_receipts "
                    "WHERE outcome='unknown_identity' AND "
                    "(owner_user_id IS NOT NULL OR reset_text IS NOT NULL)"
                )
            )
            == 0
        )
        assert (
            connection.scalar(
                text("SELECT status FROM gmi.users WHERE user_id=:owner"),
                {"owner": owner},
            )
            == "active"
        )
    for auth_time in (reset_second, reset_second + 1):
        rejected(
            lambda: issue(auth=auth_time, iat=auth_time),
            (PersistenceError,),
        )
    fresh_request, fresh_result = issue(auth=reset_second + 2, iat=reset_second + 2)
    fresh_proof = BusinessSessionAuthorization(
        owner,
        fresh_request.session_id,
        fresh_request.session_token_hash,
        fresh_result.absolute_expires_at,
    )
    assert guard(fresh_proof)
    passed(
        "durable_replay_conflict_raw_precision_monotonic_cutoff_unknown_minimization"
    )

    # A read queued behind the owner lock must decide using DB time after wait.
    # A new session for the signup owner avoids the newer reset cutoff above.
    signup_proof = BusinessSessionAuthorization(
        activation.user_id,
        activation.session_id,
        activation_request.session_token_hash,
        activation.absolute_expires_at,
    )
    assert guard(signup_proof, activation.user_id)
    # Keep the fixture's original evidence intact. A separate ordinary sign-in
    # issues from trusted authentication 297 seconds ago with an older attempt.
    owner_b, identity_b = pg._seed_sign_in_identity(
        admin,
        seed=2,
        now=datetime.now(UTC) - timedelta(hours=1),
    )
    near_request, near_result = issue(
        auth=int(datetime.now(UTC).timestamp()) - 297,
        age=300,
        target_owner=owner_b,
        target_identity=identity_b,
        target_seed=2,
    )
    near_proof = BusinessSessionAuthorization(
        owner_b,
        near_request.session_id,
        near_request.session_token_hash,
        near_result.absolute_expires_at,
    )
    assert guard(near_proof, owner_b)
    with Session(runtime.operator_engine) as session:
        configure_synthetic_cost(
            session,
            policy,
            limit=9_000_000,
            concurrent=16,
            enabled=True,
            owner=owner_b,
            owner_limit=9_000_000,
            owner_concurrent=4,
            eligible=True,
        )
        session.commit()
    with authorization_scope(near_proof):
        near_operation = admission.reserve(owner_b, policy.model)
    admission.dispatch(near_operation, "extraction")
    with admin.connect() as blocker:
        blocker.execute(
            text("SELECT user_id FROM gmi.users WHERE user_id=:owner FOR UPDATE"),
            {"owner": owner_b},
        )
        blocker_pid = blocker.scalar(text("SELECT pg_backend_pid()"))
        with ThreadPoolExecutor(max_workers=1) as workers:
            waiting = workers.submit(guard, near_proof, owner_b)
            observed = False
            limit = time.monotonic() + 5
            while time.monotonic() < limit:
                with admin.connect() as observer:
                    observed = bool(
                        observer.scalar(
                            text(
                                "SELECT EXISTS(SELECT 1 FROM pg_stat_activity "
                                "WHERE :pid=ANY(pg_blocking_pids(pid)))"
                            ),
                            {"pid": blocker_pid},
                        )
                    )
                if observed:
                    break
            assert observed and not waiting.done()
            expired = False
            while time.monotonic() < limit:
                with admin.connect() as observer:
                    expired = bool(
                        observer.scalar(
                            text("SELECT clock_timestamp()>=:deadline"),
                            {"deadline": near_proof.deadline},
                        )
                    )
                if expired:
                    break
            assert expired
            blocker.commit()
            assert waiting.result(timeout=5) is False
    rejected(
        lambda: admission.dispatch(near_operation, "synthesis"),
        (SessionAuthorizationRequired,),
    )
    admission.settle(near_operation, "extraction", 441)
    admission.close(near_operation)
    with admin.connect() as connection:
        cost = connection.execute(
            text(
                "SELECT extraction_state,synthesis_state,extraction_spent,closed "
                "FROM gmi.research_cost_operations WHERE operation_id=:op"
            ),
            {"op": near_operation.operation_id},
        ).one()
        assert tuple(cost) == ("settled", "released", 441, True)
    passed("observed_owner_lock_wait_crosses_D_no_synthesis_legal_settle_close")
    from tools.verification.password_mutation_boundaries import (
        verify as mutation_boundaries,
    )
    from tools.verification.password_report_boundaries import (
        verify as report_boundaries,
    )
    from tools.verification.password_resource_boundaries import verify as resources

    report_boundaries(admin, runtime, receiver, issue, notify, passed)
    mutation_boundaries(admin, runtime, receiver, issue, notify, passed)
    resources(admin, receiver, CONFIG, passed)
    from tools.verification.password_export_projection import (
        verify as export_projection,
    )

    export_projection(admin, owner, output, passed)
    from tools.verification.password_state_boundaries import verify as state_boundaries

    state_boundaries(admin, runtime, notify, passed)
    (output / "scenario-state.json").write_text(
        json.dumps(
            {
                "producer_or_provider_calls": 0,
                "policy": "active only in task PG",
                "decision_time_is_not_commit_time": True,
                "observed_concurrency_and_publication_acceptance": "passed",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
