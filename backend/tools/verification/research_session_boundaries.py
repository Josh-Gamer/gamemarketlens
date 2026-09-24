"""Post-lock database time gates over explicit historical synthetic fixtures."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.engine import Engine

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.authentication.research_session_policy import V2
from game_market_intel.authentication.session_revocation_intent import (
    RevocationIntentCommand,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
    PostgresqlAuthPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.password_report_boundaries import wait_blocked
from tools.verification.research_session_scenarios import issue


@dataclass(frozen=True)
class HistoricalSession:
    kind: str
    proof: BusinessSessionAuthorization
    auth_time: int


def seed_historical(admin: Engine) -> tuple[HistoricalSession, ...]:
    """Fixture import before first activation; never used as issuance evidence.

    No active policy is disabled, no trigger is disabled, and no existing session
    or authentication evidence is rewritten. Separate signed OIDC gates own issuance.
    """
    with admin.connect() as connection:
        assert (
            connection.scalar(text("SELECT active FROM gmi.password_security_policy"))
            is False
        )
    boundary = int(datetime.now(UTC).timestamp()) + 25
    cases = []
    for index, kind in enumerate(("idle", "absolute")):
        auth = boundary - (1800 if kind == "idle" else 14400)
        created = datetime.fromtimestamp(auth, UTC)
        idle = datetime.fromtimestamp(boundary, UTC)
        deadline = created + timedelta(hours=4)
        owner, _ = pg._seed_sign_in_identity(
            admin, seed=890 + index, now=created - timedelta(hours=1)
        )
        session, digest = uuid4(), hashlib.sha256(uuid4().bytes).digest()
        with admin.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO gmi.application_sessions "
                    "(session_id,user_id,session_token_hash,created_at,last_seen_at,"
                    "idle_expires_at,absolute_expires_at,rotation_counter,"
                    "safe_client_metadata)"
                    " VALUES(:session,:owner,:digest,:created,:seen,:idle,:deadline,0,"
                    '\'{"client_kind":"browser"}\'::jsonb)'
                ),
                {
                    "session": session,
                    "owner": owner,
                    "digest": digest,
                    "created": created,
                    "seen": datetime.now(UTC),
                    "idle": idle,
                    "deadline": deadline,
                },
            )
        cases.append(
            HistoricalSession(
                kind,
                BusinessSessionAuthorization(
                    owner, session, digest, deadline, V2, idle
                ),
                auth,
            )
        )
    return tuple(cases)


def source_authorized(runtime: pg._RoleSpecificRuntime, proof: Any) -> bool:
    with (
        authorization_scope(proof),
        PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=proof.owner
        ) as unit,
    ):
        try:
            unit.research_cost.authorize_source()
        except SessionAuthorizationRequired:
            return False
        return True


def verify(
    admin: Engine,
    runtime: pg._RoleSpecificRuntime,
    cases: tuple[HistoricalSession, ...],
    passed: Callable[[str], None],
) -> None:
    # Import only the fixture's declared historical evidence after the v2 schema
    # and explicit transition exist. No v1 row is relabelled.
    with admin.begin() as connection:
        assert (
            connection.scalar(text("SELECT version FROM gmi.password_security_policy"))
            == V2
        )
        for case in cases:
            proof = case.proof
            connection.execute(
                text(
                    "INSERT INTO gmi.password_session_evidence VALUES("
                    ":session,:owner,:attempt,:auth,:auth,:policy,:deadline)"
                ),
                {
                    "session": proof.session,
                    "owner": proof.owner,
                    "attempt": uuid4(),
                    "auth": case.auth_time,
                    "policy": V2,
                    "deadline": proof.deadline,
                },
            )
    for case in cases:
        assert source_authorized(runtime, case.proof)
    # Hold both owners before their respective I/D; observe real worker lock waits.
    blockers = [admin.connect() for _ in cases]
    try:
        for connection, case in zip(blockers, cases, strict=True):
            connection.execute(
                text("SELECT user_id FROM gmi.users WHERE user_id=:owner FOR UPDATE"),
                {"owner": case.proof.owner},
            )

        def activity(case: HistoricalSession) -> Any:
            proof = case.proof
            command = replace(
                pg._current_session_touch_request(
                    user_id=proof.owner,
                    session_id=proof.session,
                    token_hash=proof.credential_digest,
                    lock_key=890,
                    observed_at=datetime.now(UTC),
                ),
                business_activity=True,
            )
            with PostgresqlAuthPersistenceUnitOfWork(
                runtime.factories.auth,
                password_candidate=True,
                research_session_policy=V2,
            ) as unit:
                result = unit.gateway.touch_current_application_session(command)
                unit.commit()
                return result

        with ThreadPoolExecutor(max_workers=2) as workers:
            pending = [workers.submit(activity, case) for case in cases]
            for connection in blockers:
                wait_blocked(admin, connection.scalar(text("SELECT pg_backend_pid()")))
            assert all(not task.done() for task in pending)
            limit = time.monotonic() + 30
            while True:
                with admin.connect() as observer:
                    expired = observer.scalar(
                        text("SELECT clock_timestamp()>=:deadline"),
                        {"deadline": cases[0].proof.admission_deadline},
                    )
                if expired:
                    break
                assert time.monotonic() < limit
                time.sleep(0.05)
            for connection in blockers:
                connection.commit()
            for case, task in zip(cases, pending, strict=True):
                assert task.result(timeout=5).outcome == "unavailable"
                assert not source_authorized(runtime, case.proof)
                with admin.connect() as observer:
                    row = observer.execute(
                        text(
                            "SELECT idle_expires_at,absolute_expires_at "
                            "FROM gmi.application_sessions WHERE session_id=:session"
                        ),
                        {"session": case.proof.session},
                    ).one()
                assert tuple(row) == (case.proof.idle_deadline, case.proof.deadline)
                passed("post_lock_" + case.kind + "_expiry_no_revival_or_source")
    finally:
        for connection in blockers:
            connection.close()

    owner, identity = pg._seed_sign_in_identity(
        admin, seed=892, now=datetime.now(UTC) - timedelta(hours=1)
    )
    auth = int(datetime.now(UTC).timestamp()) - 297
    request, result = issue(
        runtime, policy=V2, owner=owner, identity=identity, seed=892, auth=auth
    )
    proof = BusinessSessionAuthorization(
        owner,
        request.session_id,
        request.session_token_hash,
        result.absolute_expires_at,
        V2,
        result.idle_expires_at,
    )
    command = RevocationIntentCommand(
        "create", owner, proof.session, proof.credential_digest, uuid4(), "revoke_all"
    )
    with PostgresqlAuthPersistenceUnitOfWork(
        runtime.factories.auth, password_candidate=True, research_session_policy=V2
    ) as unit:
        value = unit.gateway.session_revocation_intent(command)
        assert value.outcome == "pending" and value.pending.recent_authentication
        unit.commit()
    limit = time.monotonic() + 5
    while datetime.now(UTC).timestamp() < auth + 300:
        assert time.monotonic() < limit
        time.sleep(0.05)
    with PostgresqlAuthPersistenceUnitOfWork(
        runtime.factories.auth, password_candidate=True, research_session_policy=V2
    ) as unit:
        stale = unit.gateway.session_revocation_intent(
            replace(command, action="consume")
        )
        assert stale.outcome == "reauthentication_required"
        assert stale.cookie_disposition == "retain_cookie"
        unit.rollback()
    assert source_authorized(runtime, proof)
    passed("real_recent_300_boundary_preserves_valid_ordinary_v2")
