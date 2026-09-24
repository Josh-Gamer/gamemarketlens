"""Additional bounded R5 PG transition, issuance and intent ordering cases."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.authentication.research_session_policy import V1, V2
from game_market_intel.authentication.session_revocation_intent import (
    RevocationIntentCommand,
)
from game_market_intel.research_reports.controlled_research import current_cost_policy
from game_market_intel.storage.auth import AllApplicationSessionsRevocationRequest
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    configure_synthetic_cost,
)
from game_market_intel.storage.postgresql.research_session_transition import (
    transition_research_session_policy,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthenticatedPersistenceUnitOfWork,
    PostgresqlAuthPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.opencritic_pg_flow import configure
from tools.verification.password_report_boundaries import wait_blocked
from tools.verification.password_session_scenarios import APPLY, CONFIG, rejected
from tools.verification.research_session_boundaries import source_authorized
from tools.verification.research_session_scenarios import issue


def transition_negatives(
    admin: Engine,
    runtime: pg._RoleSpecificRuntime,
    old: tuple[Any, Any],
    passed: Callable[[str], None],
) -> None:
    request, result = old
    proof = BusinessSessionAuthorization(
        result.user_id,
        request.session_id,
        request.session_token_hash,
        result.absolute_expires_at,
        V1,
    )

    def denied(configuration: Any = CONFIG) -> None:
        with Session(runtime.operator_engine) as session:
            rejected(
                lambda: transition_research_session_policy(
                    session, uuid4(), configuration
                ),
                (ValueError, SQLAlchemyError),
            )
            session.rollback()

    denied(replace(CONFIG, target_origin="https://other.example.invalid"))
    with runtime.auth_engine.connect() as connection:
        connection.execute(text("SELECT gmi.password_policy_lock()"))
        pid = connection.scalar(text("SELECT pg_backend_pid()"))
        with ThreadPoolExecutor(max_workers=1) as workers:
            pending = workers.submit(
                denied, replace(CONFIG, target_origin="https://other.example.invalid")
            )
            wait_blocked(admin, pid)
            assert not pending.done()
            connection.commit()
            pending.result(timeout=5)
    configure(runtime, None)
    configure(runtime, proof.owner)
    denied()
    policy = current_cost_policy(synthetic=True)
    costs = ResearchCostAdmission(
        lambda owner: PostgresqlAuthenticatedPersistenceUnitOfWork(
            runtime.factories.authenticated, owner_user_id=owner
        )
    )
    with authorization_scope(proof):
        operation = costs.reserve(proof.owner, policy.model)
    with Session(runtime.operator_engine) as session:
        configure_synthetic_cost(
            session, policy, limit=100_000_000_000, concurrent=4, enabled=False
        )
        session.commit()
    denied()
    costs.close(operation)
    with admin.connect() as connection:
        assert (
            connection.scalar(text("SELECT version FROM gmi.password_security_policy"))
            == V1
        )
        assert (
            connection.scalar(
                text("SELECT count(*) FROM gmi.session_policy_transition")
            )
            == 0
        )
    passed("transition_mismatch_enabled_held_and_old_graph_shared_barrier_rejected")


def issuance_and_intents(
    admin: Engine,
    runtime: pg._RoleSpecificRuntime,
    passed: Callable[[str], None],
) -> None:
    # Public and controlled activation share this original sign_up SQL owner.
    request, result = issue(
        runtime,
        policy=V2,
        owner=uuid4(),
        identity=uuid4(),
        seed=960,
        intent="sign_up",
    )
    assert result.session_policy_version == V2
    assert result.absolute_expires_at == min(
        result.session_created_at + timedelta(hours=4),
        datetime.fromtimestamp(request.verified_auth_time + 14400, UTC),
    )
    again, reentered = issue(
        runtime,
        policy=V2,
        owner=result.user_id,
        identity=result.external_identity_id,
        seed=961,
        subject="synthetic-subject-960",
        email="synthetic-960@example.invalid",
    )
    assert reentered.user_id == result.user_id
    assert reentered.external_identity_id == result.external_identity_id
    assert again.session_id != request.session_id
    with admin.connect() as connection:
        assert (
            connection.scalar(
                text(
                    "SELECT count(*) FROM gmi.research_cost_owners "
                    "WHERE owner_user_id=:o"
                ),
                {"o": result.user_id},
            )
            == 0
        )
    passed("v2_first_binding_shared_activation_and_same_owner_reentry_no_credit")
    for index, status in enumerate(("disabled", "deletion_pending", "deleted")):
        seed = 962 + index
        owner, identity = pg._seed_sign_in_identity(
            admin,
            seed=seed,
            now=datetime.now(UTC) - timedelta(hours=1),
            status=status,
        )
        _, denied = issue(
            runtime,
            policy=V2,
            owner=owner,
            identity=identity,
            seed=seed,
            expected_outcome="unavailable",
        )
        assert denied.session_id is None
    passed("v2_disabled_pending_deleted_cannot_issue")

    owner, identity = pg._seed_sign_in_identity(
        admin, seed=965, now=datetime.now(UTC) - timedelta(hours=1)
    )
    request, result = issue(
        runtime, policy=V2, owner=owner, identity=identity, seed=965
    )
    command = RevocationIntentCommand(
        "create",
        owner,
        request.session_id,
        request.session_token_hash,
        uuid4(),
        "revoke_all",
        None,
    )

    def unit() -> PostgresqlAuthPersistenceUnitOfWork:
        return PostgresqlAuthPersistenceUnitOfWork(
            runtime.factories.auth,
            password_candidate=True,
            research_session_policy=V2,
        )

    with unit() as current:
        assert current.gateway.session_revocation_intent(command).outcome == "pending"
        current.commit()

    def consume() -> str:
        with unit() as current:
            outcome = current.gateway.session_revocation_intent(
                replace(command, action="consume")
            ).outcome
            current.commit()
            return outcome

    with unit() as first:
        assert (
            first.gateway.session_revocation_intent(
                replace(command, action="consume")
            ).outcome
            == "consumed"
        )
        assert first._session is not None
        pid = first._session.scalar(text("SELECT pg_backend_pid()"))
        with ThreadPoolExecutor(max_workers=1) as workers:
            pending = workers.submit(consume)
            wait_blocked(admin, pid)
            first.commit()
            assert pending.result(timeout=5) == "forbidden"
    # The first response is deliberately discarded; no retry can reuse its proof.
    assert consume() == "forbidden"
    with admin.connect() as connection:
        assert (
            connection.scalar(
                text(
                    "SELECT count(*) FROM gmi.session_revocation_intents "
                    "WHERE owner_user_id=:o"
                ),
                {"o": owner},
            )
            == 1
        )
    passed("v2_concurrent_tabs_one_consume_and_discarded_response_replay_denied")

    # Separate historical intent fixture; no issued intent or deadline is rewritten.
    owner, identity = pg._seed_sign_in_identity(
        admin, seed=966, now=datetime.now(UTC) - timedelta(hours=1)
    )
    request, _ = issue(runtime, policy=V2, owner=owner, identity=identity, seed=966)
    command = RevocationIntentCommand(
        "create",
        owner,
        request.session_id,
        request.session_token_hash,
        uuid4(),
        "revoke_all",
        None,
    )
    with admin.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO gmi.session_revocation_intents "
                "(owner_user_id,intent_id,session_id,credential_digest,issuer,subject,"
                "purpose,target_session_id,created_at,expires_at,state)"
                " SELECT :o,:i,:s,:d,:issuer,:subject,'revoke_all',NULL,"
                "stamp-interval '601 seconds',stamp-interval '1 second','pending'"
                " FROM (SELECT clock_timestamp() AS stamp) fixture"
            ),
            {
                "o": owner,
                "i": command.intent_id,
                "s": request.session_id,
                "d": request.session_token_hash,
                "issuer": CONFIG.issuer,
                "subject": "synthetic-existing-subject-966",
            },
        )
    assert consume() == "forbidden"
    with runtime.auth_engine.connect() as connection:
        rejected(
            lambda: connection.execute(
                text("UPDATE gmi.session_revocation_intents SET state='cancelled'")
            ),
            (SQLAlchemyError,),
        )
    passed("v2_historical_expired_intent_and_arbitrary_runtime_write_denied")


def issuance_ordering(
    admin: Engine,
    runtime: pg._RoleSpecificRuntime,
    receiver: Engine,
    passed: Callable[[str], None],
) -> None:
    for index, (signal, issuing_first) in enumerate(
        (("cutoff", True), ("cutoff", False), ("all", True), ("all", False))
    ):
        seed = 970 + index
        owner, identity = pg._seed_sign_in_identity(
            admin, seed=seed, now=datetime.now(UTC) - timedelta(hours=1)
        )
        request, _ = issue(
            runtime, policy=V2, owner=owner, identity=identity, seed=seed
        )
        command = RevocationIntentCommand(
            "create",
            owner,
            request.session_id,
            request.session_token_hash,
            uuid4(),
            "revoke_all",
            None,
        )

        def unit() -> PostgresqlAuthPersistenceUnitOfWork:
            return PostgresqlAuthPersistenceUnitOfWork(
                runtime.factories.auth,
                password_candidate=True,
                research_session_policy=V2,
            )

        with unit() as current:
            assert current.gateway.session_revocation_intent(command).outcome == (
                "pending"
            )
            current.commit()

        def revoke(current: Any) -> None:
            if signal == "all":
                assert (
                    current.gateway.session_revocation_intent(
                        replace(command, action="consume")
                    ).outcome
                    == "consumed"
                )
                revoked = current.gateway.revoke_all_application_sessions(
                    AllApplicationSessionsRevocationRequest(
                        owner,
                        request.session_id,
                        request.session_token_hash,
                        command.lock_key,
                        datetime.now(UTC),
                        uuid4(),
                        uuid4(),
                    )
                )
                assert revoked.outcome == "revoked"
            else:
                stamp = datetime.now(UTC)
                value = current.execute(
                    APPLY,
                    dict(
                        delivery=uuid4(),
                        digest=hashlib.sha256(uuid4().bytes).digest(),
                        issuer=CONFIG.issuer,
                        tenant=CONFIG.tenant,
                        connection=CONFIG.connection_id,
                        target=CONFIG.target_origin,
                        subject=f"synthetic-existing-subject-{seed}",
                        reset=stamp.isoformat().replace("+00:00", "Z"),
                        value=Decimal(str(stamp.timestamp())),
                        cutoff=int(stamp.timestamp()) + 1,
                        sent=stamp,
                        received=stamp,
                    ),
                ).scalar_one()
                assert value["outcome"] == "applied"

        def apply() -> None:
            with unit() if signal == "all" else receiver.connect() as current:
                revoke(current)
                current.commit()

        def issue_another(hook: Any = None) -> tuple[Any, Any]:
            from game_market_intel.storage.persistence_errors import (
                PersistenceOperationError,
            )

            try:
                return issue(
                    runtime,
                    policy=V2,
                    owner=owner,
                    identity=identity,
                    seed=seed + 1000,
                    owner_seed=seed,
                    before_commit=hook,
                    auth=request.verified_auth_time,
                )
            except PersistenceOperationError as error:
                if signal != "cutoff" or issuing_first:
                    raise
                original = error.__context__
                assert isinstance(original, SQLAlchemyError)
                assert original.orig.sqlstate == "P0001"
                assert original.orig.diag.message_primary == (
                    "Session authentication required."
                )
                with admin.connect() as connection:
                    assert (
                        connection.scalar(
                            text(
                                "SELECT count(*) FROM gmi.application_sessions "
                                "WHERE user_id=:owner"
                            ),
                            {"owner": owner},
                        )
                        == 1
                    )
                return None, None

        if issuing_first:

            def before_commit(current: Any, result: Any) -> None:
                pid = current._session.scalar(text("SELECT pg_backend_pid()"))
                with ThreadPoolExecutor(max_workers=1) as workers:
                    pending = workers.submit(apply)
                    wait_blocked(admin, pid)
                    current.commit()
                    pending.result(timeout=5)

            issued, result = issue_another(before_commit)
        else:
            with unit() if signal == "all" else receiver.connect() as current:
                revoke(current)
                connection = current._session if signal == "all" else current
                pid = connection.scalar(text("SELECT pg_backend_pid()"))
                with ThreadPoolExecutor(max_workers=1) as workers:
                    pending = workers.submit(issue_another)
                    wait_blocked(admin, pid)
                    current.commit()
                    issued, result = pending.result(timeout=5)
        if result is not None and result.outcome == "issued":
            proof = BusinessSessionAuthorization(
                owner,
                issued.session_id,
                issued.session_token_hash,
                result.absolute_expires_at,
                V2,
                result.idle_expires_at,
            )
            assert source_authorized(runtime, proof) is (
                signal == "all" and not issuing_first
            )
        passed(
            "v2_issuance_"
            + ("before_" if issuing_first else "after_")
            + signal
            + "_observed_lock_linearization"
        )
