"""Observed bidirectional mutation/notification ordering on task PostgreSQL."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.storage.auth import ApplicationSessionRotationRequest
from game_market_intel.storage.persistence_errors import PersistenceError
from game_market_intel.storage.postgresql.research_cost import configure_synthetic_cost
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
    PostgresqlAuthPersistenceUnitOfWork,
)
from tests.unit.test_research_cost_policy import synthetic_policy
from tools.verification import postgresql_foundation as pg
from tools.verification.password_report_boundaries import wait_blocked
from tools.verification.research_cost import _admission


def verify(
    admin: Engine,
    runtime: pg._RoleSpecificRuntime,
    receiver: Engine,
    issue: Callable[..., Any],
    notify: Callable[..., dict[str, Any]],
    passed: Callable[[str], None],
) -> None:
    from tools.verification.password_session_scenarios import APPLY, CONFIG, rejected

    policy = synthetic_policy()
    admission = _admission(runtime.authenticated_engine)
    seed = 100
    for kind in ("touch", "rotation", "reserve", "dispatch", "issuance"):
        for business_first in (True, False):
            seed += 1
            owner, identity = pg._seed_sign_in_identity(
                admin,
                seed=seed,
                now=datetime.now(UTC) - timedelta(hours=1),
            )
            arguments = dict(
                target_owner=owner,
                target_identity=identity,
                target_seed=seed,
            )
            request, result = issue(**arguments)
            proof = BusinessSessionAuthorization(
                owner,
                request.session_id,
                request.session_token_hash,
                result.absolute_expires_at,
            )
            if kind in ("reserve", "dispatch"):
                with Session(runtime.operator_engine) as session:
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
            operation = None
            reserved_id = uuid4()
            if kind == "dispatch":
                with authorization_scope(proof):
                    operation = admission.reserve(owner, policy.model)
            digest = hashlib.sha256(uuid4().bytes).digest()
            touch = pg._current_session_touch_request(
                user_id=owner,
                session_id=proof.session,
                token_hash=proof.credential_digest,
                lock_key=80000 + seed,
                observed_at=datetime.now(UTC),
            )
            rotation = ApplicationSessionRotationRequest(
                owner,
                proof.session,
                proof.credential_digest,
                digest,
                80000 + seed,
                90000 + seed,
                {"client_kind": "browser"},
                datetime.now(UTC),
                uuid4(),
                uuid4(),
            )

            def command(unit: Any) -> Any:
                if kind == "touch":
                    return unit.gateway.touch_current_application_session(touch)
                if kind == "rotation":
                    return unit.gateway.rotate_application_session(rotation)
                return unit.research_cost.command(
                    operation.operation_id if operation else reserved_id,
                    "dispatch" if kind == "dispatch" else "reserve",
                    policy=policy,
                    stage="extraction" if operation else None,
                )

            def unit_for() -> Any:
                if kind in ("touch", "rotation"):
                    return PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth)
                return PostgresqlAuthenticatedPersistenceUnitOfWork(
                    runtime.factories.authenticated,
                    owner_user_id=owner,
                )

            def run_business() -> Any:
                if kind == "issuance":
                    return issue(**arguments)
                with authorization_scope(proof), unit_for() as unit:
                    value = command(unit)
                    unit.commit()
                    return value

            second = int(datetime.now(UTC).timestamp())
            stamp = datetime.fromtimestamp(second, UTC)
            reset = stamp.isoformat().replace("+00:00", "Z")
            if business_first:
                with ThreadPoolExecutor(max_workers=1) as workers:
                    pending: list[Any] = []

                    def observe(unit: Any, value: Any) -> None:
                        assert unit._session is not None
                        blocker = unit._session.scalar(text("SELECT pg_backend_pid()"))
                        pending.append(
                            workers.submit(
                                notify,
                                seed,
                                reset,
                                Decimal(second),
                            )
                        )
                        wait_blocked(admin, blocker)
                        assert not pending[0].done()
                        if kind in ("touch", "rotation", "issuance"):
                            assert value.outcome in ("available", "rotated", "issued")
                        else:
                            assert value["outcome"] in ("reserved", "authorized")

                    if kind == "issuance":
                        issue(**arguments, before_commit=observe)
                    else:
                        with authorization_scope(proof), unit_for() as unit:
                            value = command(unit)
                            observe(unit, value)
                            unit.commit()
                    assert pending[0].result(timeout=5)["outcome"] == "applied"
            else:
                with receiver.connect() as notification:
                    value = notification.scalar(
                        APPLY,
                        dict(
                            delivery=uuid4(),
                            digest=hashlib.sha256(uuid4().bytes).digest(),
                            issuer=CONFIG.issuer,
                            tenant=CONFIG.tenant,
                            connection=CONFIG.connection_id,
                            target=CONFIG.target_origin,
                            subject=f"synthetic-existing-subject-{seed}",
                            reset=reset,
                            value=Decimal(second),
                            cutoff=second,
                            sent=stamp,
                            received=stamp,
                        ),
                    )
                    assert value["outcome"] == "applied"
                    blocker = notification.scalar(text("SELECT pg_backend_pid()"))
                    with ThreadPoolExecutor(max_workers=1) as workers:
                        if kind in ("reserve", "dispatch", "issuance"):
                            pending_work = workers.submit(
                                rejected,
                                run_business,
                                (PersistenceError,),
                            )
                        else:
                            pending_work = workers.submit(run_business)
                        wait_blocked(admin, blocker)
                        assert not pending_work.done()
                        notification.commit()
                        outcome = pending_work.result(timeout=5)
                        if kind in ("touch", "rotation"):
                            assert outcome.outcome not in ("available", "rotated")
            if operation is not None:
                if business_first:
                    admission.settle(operation, "extraction", 442)
                admission.close(operation)
            if kind == "reserve" and business_first:
                with unit_for() as unit:
                    closed = unit.research_cost.command(reserved_id, "close")
                    assert closed["outcome"] == "closed"
                    unit.commit()
            with authorization_scope(proof):
                rejected(
                    lambda: admission.authorize_source(owner),
                    (SessionAuthorizationRequired,),
                )
            passed(
                f"observed_{kind}_"
                f"{'before' if business_first else 'after'}_notification"
            )

    # Late issuance must not receive a fresh five minutes after waiting.
    owner, identity = pg._seed_sign_in_identity(
        admin,
        seed=150,
        now=datetime.now(UTC) - timedelta(hours=1),
    )
    auth_time = int(datetime.now(UTC).timestamp()) - 298
    with admin.connect() as blocker:
        blocker.execute(
            text("SELECT user_id FROM gmi.users WHERE user_id=:owner FOR UPDATE"),
            {"owner": owner},
        )
        pid = blocker.scalar(text("SELECT pg_backend_pid()"))
        with ThreadPoolExecutor(max_workers=1) as workers:
            pending_issue = workers.submit(
                rejected,
                lambda: issue(
                    target_owner=owner,
                    target_identity=identity,
                    target_seed=150,
                    auth=auth_time,
                    age=301,
                ),
                (PersistenceError,),
            )
            wait_blocked(admin, pid)
            limit = time.monotonic() + 5
            expired = False
            while time.monotonic() < limit:
                with admin.connect() as observer:
                    expired = (
                        observer.scalar(
                            text(
                                "SELECT extract(epoch FROM clock_timestamp())"
                                ">=:deadline"
                            ),
                            {"deadline": auth_time + 300},
                        )
                        is True
                    )
                if expired:
                    break
            assert expired and not pending_issue.done()
            blocker.commit()
            pending_issue.result(timeout=5)
    with admin.connect() as connection:
        assert (
            connection.scalar(
                text(
                    "SELECT count(*) FROM gmi.application_sessions WHERE user_id=:owner"
                ),
                {"owner": owner},
            )
            == 0
        )
    passed("observed_issuance_lock_wait_crosses_D_and_cannot_publish_credentials")
