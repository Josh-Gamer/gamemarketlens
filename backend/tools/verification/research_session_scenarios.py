"""Synthetic R5 issuance and mutation gates over the existing PostgreSQL owners."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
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
from game_market_intel.authentication.research_session_policy import V1, V2
from game_market_intel.authentication.session_revocation_intent import (
    RevocationIntentCommand,
)
from game_market_intel.storage.auth import (
    OtherApplicationSessionRevocationRequest,
)
from game_market_intel.storage.persistence_errors import PersistenceError
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_receiver,
    require_policy_configuration,
)
from game_market_intel.storage.postgresql.research_session_transition import (
    transition_research_session_policy,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
    PostgresqlAuthPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.password_session_scenarios import CONFIG, rejected


def issue(
    runtime: pg._RoleSpecificRuntime,
    *,
    policy: str,
    owner: UUID,
    identity: UUID,
    seed: int,
    intent: str = "sign_in",
    auth: int | None = None,
    owner_seed: int | None = None,
    before_commit: Callable[[Any, Any], None] | None = None,
    expected_outcome: str | None = None,
    subject: str | None = None,
    email: str | None = None,
) -> tuple[Any, Any]:
    """Real SQL issuance; signed-result inputs here are explicit synthetic fixtures."""
    now = datetime.now(UTC)
    attempt_time = now - timedelta(seconds=2)
    if auth is not None:
        attempt_time = min(attempt_time, datetime.fromtimestamp(auth, UTC))
    attempt = pg._auth_attempt_parameters(seed % 100, attempt_time, intent)
    for field in ("handle_digest", "state_digest", "nonce_digest"):
        attempt[field] = hashlib.sha256(uuid4().bytes).digest()
    attempt["sealed_pkce_verifier"] = b"\x01" + (uuid4().bytes * 4)[:60]
    options = dict(password_candidate=True, research_session_policy=policy)
    with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth, **options) as unit:
        unit.gateway.create_oidc_authorization_attempt(**attempt)
        unit.commit()
    with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth, **options) as unit:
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
            seed=owner_seed or seed,
            observed_at=now,
            user_id=owner,
            identity_id=identity,
        )
        if intent == "sign_in"
        else pg._activation_request(attempt, seed=seed, observed_at=now)
    )
    request = replace(
        request,
        session_token_hash=hashlib.sha256(uuid4().bytes).digest(),
        verified_auth_time=auth if auth is not None else int(now.timestamp()) - 1,
        verified_issued_at=int(now.timestamp()),
    )
    if subject is not None:
        request = replace(request, provider_subject=subject)
    if email is not None:
        request = replace(request, normalized_email=email)
    with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth, **options) as unit:
        result = (
            unit.gateway.sign_in_existing_binding_and_issue_application_session(request)
            if intent == "sign_in"
            else unit.gateway.activate_verified_self_registered_account(request)
        )
        expected = expected_outcome or (
            "issued" if intent == "sign_in" else "activated"
        )
        assert result.outcome == expected
        if before_commit is not None:
            before_commit(unit, result)
        else:
            unit.commit()
    return request, result


def verify_v1(
    admin: Engine,
    runtime: pg._RoleSpecificRuntime,
    receiver: Engine,
    revision: str,
    seed: int,
    passed: Callable[[str], None],
) -> tuple[Any, Any]:
    for category, engine in (
        ("auth", runtime.auth_engine),
        ("pre_auth", runtime.pre_auth_engine),
        ("authenticated", runtime.authenticated_engine),
    ):
        assert admit_application_database(engine, category) == revision
    admit_password_receiver(receiver)
    with runtime.operator_engine.begin() as connection:
        assert (
            connection.scalar(
                text("SELECT gmi.configure_password_security(:i,:t,:c,:o,true)"),
                dict(
                    i=CONFIG.issuer,
                    t=CONFIG.tenant,
                    c=CONFIG.connection_id,
                    o=CONFIG.target_origin,
                ),
            )
            is True
        )
    assert require_policy_configuration(runtime.auth_engine, CONFIG)
    owner, identity = pg._seed_sign_in_identity(
        admin, seed=seed, now=datetime.now(UTC) - timedelta(hours=1)
    )
    request, result = issue(
        runtime, policy=V1, owner=owner, identity=identity, seed=seed
    )
    assert result.session_policy_version == V1
    assert result.absolute_expires_at == datetime.fromtimestamp(
        request.verified_auth_time + 300, UTC
    )
    assert result.idle_expires_at == result.absolute_expires_at
    passed(revision + "_v1_startup_issuance_receiver")
    return request, result


def verify_v2(
    admin: Engine,
    runtime: pg._RoleSpecificRuntime,
    receiver: Engine,
    old: tuple[Any, Any],
    passed: Callable[[str], None],
) -> None:
    old_request, old_result = old
    with admin.connect() as connection:
        old_rows = connection.execute(
            text("SELECT * FROM gmi.password_session_evidence ORDER BY session_id")
        ).all()
    transition_id = uuid4()
    with Session(runtime.operator_engine) as session:
        transition_research_session_policy(session, transition_id, CONFIG)
        session.commit()
    with Session(runtime.operator_engine) as session:
        transition_research_session_policy(session, transition_id, CONFIG)
        session.commit()
    assert require_policy_configuration(runtime.auth_engine, CONFIG, issuance_policy=V2)
    rejected(
        lambda: require_policy_configuration(runtime.auth_engine, CONFIG), (ValueError,)
    )
    admit_password_receiver(receiver)
    with admin.connect() as connection:
        assert (
            connection.execute(
                text("SELECT * FROM gmi.password_session_evidence ORDER BY session_id")
            ).all()
            == old_rows
        )
    for engine in (runtime.auth_engine, runtime.authenticated_engine, receiver):
        with engine.connect() as connection:
            rejected(
                lambda: connection.execute(
                    text(
                        "SELECT gmi.transition_research_session_policy("
                        "NULL,NULL,NULL,NULL,NULL,NULL,NULL)"
                    )
                ),
                (SQLAlchemyError,),
            )
    passed("explicit_drained_transition_replay_old_evidence_and_receiver_preserved")

    owner, identity = pg._seed_sign_in_identity(
        admin, seed=810, now=datetime.now(UTC) - timedelta(hours=1)
    )
    rejected(
        lambda: issue(
            runtime, policy=V1, owner=owner, identity=identity, seed=811, owner_seed=810
        ),
        (PersistenceError, ValueError),
    )
    request, result = issue(
        runtime, policy=V2, owner=owner, identity=identity, seed=810
    )
    assert result.session_policy_version == V2
    assert result.absolute_expires_at == min(
        result.session_created_at + timedelta(hours=4),
        datetime.fromtimestamp(request.verified_auth_time + 14400, UTC),
    )
    assert result.idle_expires_at == min(
        result.session_created_at + timedelta(minutes=30), result.absolute_expires_at
    )
    proof = BusinessSessionAuthorization(
        owner,
        request.session_id,
        request.session_token_hash,
        result.absolute_expires_at,
        V2,
        result.idle_expires_at,
    )

    def authorized(value: BusinessSessionAuthorization) -> bool:
        with (
            authorization_scope(value),
            PostgresqlAuthenticatedPersistenceUnitOfWork(
                runtime.factories.authenticated, owner_user_id=value.owner
            ) as unit,
        ):
            try:
                unit.research_cost.authorize_source()
            except SessionAuthorizationRequired:
                return False
            return True

    assert authorized(proof)
    old_proof = BusinessSessionAuthorization(
        old_result.user_id,
        old_request.session_id,
        old_request.session_token_hash,
        old_result.absolute_expires_at,
        V1,
    )
    assert authorized(old_proof)
    passed("v2_real_issuance_deadlines_with_live_v1_coexistence_and_old_graph_denial")

    def touch(activity: bool) -> Any:
        command = replace(
            pg._current_session_touch_request(
                user_id=owner,
                session_id=proof.session,
                token_hash=proof.credential_digest,
                lock_key=810,
                observed_at=datetime.now(UTC),
            ),
            business_activity=activity,
        )
        with PostgresqlAuthPersistenceUnitOfWork(
            runtime.factories.auth, password_candidate=True, research_session_policy=V2
        ) as unit:
            value = unit.gateway.touch_current_application_session(command)
            unit.commit()
            return value

    passive = touch(False)
    assert passive.idle_expires_at == proof.idle_deadline
    active = touch(True)
    assert active.idle_expires_at > passive.idle_expires_at
    assert active.idle_expires_at == active.database_checked_at + timedelta(minutes=30)
    assert active.last_seen_at == passive.last_seen_at
    assert touch(False).idle_expires_at == active.idle_expires_at
    proof = replace(proof, idle_deadline=active.idle_expires_at)
    assert authorized(proof)
    passed("passive_no_activity_exact_idle_despite_audit_coalescing")

    other_request, other_result = issue(
        runtime, policy=V2, owner=owner, identity=identity, seed=812, owner_seed=810
    )
    intent_id = uuid4()
    command = RevocationIntentCommand(
        "create",
        owner,
        proof.session,
        proof.credential_digest,
        intent_id,
        "revoke_other",
        other_request.session_id,
    )

    def intent(value: RevocationIntentCommand) -> Any:
        with PostgresqlAuthPersistenceUnitOfWork(
            runtime.factories.auth, password_candidate=True, research_session_policy=V2
        ) as unit:
            result = unit.gateway.session_revocation_intent(value)
            unit.commit()
            return result

    pending = intent(command)
    assert pending.outcome == "pending" and pending.pending.recent_authentication
    assert authorized(proof)
    target_proof = BusinessSessionAuthorization(
        owner,
        other_request.session_id,
        other_request.session_token_hash,
        other_result.absolute_expires_at,
        V2,
        other_result.idle_expires_at,
    )
    assert authorized(target_proof)
    assert (
        intent(replace(command, action="consume", intent_id=uuid4())).outcome
        == "forbidden"
    )
    revoke = OtherApplicationSessionRevocationRequest(
        owner,
        proof.session,
        proof.credential_digest,
        other_request.session_id,
        command.lock_key,
        datetime.now(UTC),
        uuid4(),
        uuid4(),
    )
    with PostgresqlAuthPersistenceUnitOfWork(
        runtime.factories.auth, password_candidate=True, research_session_policy=V2
    ) as unit:
        assert (
            unit.gateway.revoke_one_other_own_application_session(revoke).outcome
            == "unavailable"
        )
        unit.rollback()
    with PostgresqlAuthPersistenceUnitOfWork(
        runtime.factories.auth, password_candidate=True, research_session_policy=V2
    ) as unit:
        assert (
            unit.gateway.session_revocation_intent(
                replace(command, action="consume")
            ).outcome
            == "consumed"
        )
        unit.rollback()
    assert (
        intent(
            replace(
                command,
                action="read",
                intent_id=None,
                purpose=None,
                target_session_id=None,
            )
        ).outcome
        == "pending"
    )
    with PostgresqlAuthPersistenceUnitOfWork(
        runtime.factories.auth, password_candidate=True, research_session_policy=V2
    ) as unit:
        assert (
            unit.gateway.session_revocation_intent(
                replace(command, action="consume")
            ).outcome
            == "consumed"
        )
        assert (
            unit.gateway.revoke_one_other_own_application_session(revoke).outcome
            == "revoked"
        )
        unit.commit()
    assert not authorized(target_proof) and authorized(proof)
    assert intent(replace(command, action="consume")).outcome == "forbidden"
    with admin.connect() as connection:
        assert (
            connection.scalar(text("SELECT count(*) FROM gmi.password_change_receipts"))
            == 0
        )
        assert (
            connection.scalar(text("SELECT count(*) FROM gmi.owner_password_security"))
            == 0
        )
    passed(
        "intent_exact_target_atomic_rollback_commit_replay_and_no_notification_dependency"
    )
