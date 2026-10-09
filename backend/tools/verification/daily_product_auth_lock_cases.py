"""Real restricted auth/pre-auth lock timeouts; synthetic PostgreSQL only."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from sqlalchemy import text

from game_market_intel.storage.persistence_errors import PersistenceUnavailableError
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthPersistenceUnitOfWork,
    PostgresqlPreAuthPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg
from tools.verification.native_identity_pg import snapshot_data


def verify(resources, proofs, output):
    admin, runtime, *_ = resources
    proof = proofs[2]
    before = snapshot_data(admin)
    checks = []

    def touch():
        request = pg._current_session_touch_request(
            user_id=proof.owner,
            session_id=proof.session,
            token_hash=proof.credential_digest,
            lock_key=890,
            observed_at=datetime.now(UTC),
        )
        with PostgresqlAuthPersistenceUnitOfWork(
            runtime.factories.auth,
            password_candidate=True,
            research_session_policy=proof.policy_version,
        ) as u:
            assert u._session.scalar(text("SHOW lock_timeout")) == "1s"
            assert u._session.scalar(text("SHOW statement_timeout")) == "5s"
            result = u.gateway.touch_current_application_session(request)
            u.rollback()
            assert result.outcome == "available"

    def resolve():
        with PostgresqlPreAuthPersistenceUnitOfWork(runtime.factories.pre_auth) as u:
            assert u._session.scalar(text("SHOW transaction_read_only")) == "on"
            assert u._session.scalar(text("SHOW lock_timeout")) == "1s"
            assert u._session.scalar(text("SHOW statement_timeout")) == "5s"
            result = u.resolver.resolve_application_session(proof.credential_digest)
            assert result is not None and result.user_id == proof.owner

    for name, statement, operation in (
        (
            "auth_session_owner_lock_timeout",
            "SELECT user_id FROM gmi.users WHERE user_id=:owner FOR UPDATE",
            touch,
        ),
        (
            "preauth_relation_lock_timeout",
            "LOCK TABLE gmi.users IN ACCESS EXCLUSIVE MODE",
            resolve,
        ),
    ):
        with ThreadPoolExecutor(max_workers=1) as pool:
            with admin.begin() as c:
                c.execute(text(statement), {"owner": proof.owner})
                future = pool.submit(operation)
                try:
                    future.result(timeout=5)
                except PersistenceUnavailableError:
                    pass
                else:
                    raise AssertionError("Authentication ignored its lock deadline.")
        assert snapshot_data(admin) == before
        operation()
        assert snapshot_data(admin) == before
        checks.append(name + "_rollback_and_recovery")

    result = {"checks": checks, "production_sql": 0, "provider_calls": 0}
    (output / "daily-auth-lock-cases.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result), flush=True)
