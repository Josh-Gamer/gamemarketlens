"""Restricted SC44 admission and synthetic, transaction-rolled-back expiry cases."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import patch
from uuid import uuid4

from psycopg.rows import dict_row
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.storage.postgresql.administration import PostgresqlAdministration
from game_market_intel.storage.postgresql.administration_database import (
    admit_administration_database,
)
from game_market_intel.storage.postgresql.administration_freshness_catalog import (
    CONTRACT,
)
from game_market_intel.storage.postgresql.administration_operator_catalog import (
    admit_operator_administration_catalog,
)
from game_market_intel.storage.postgresql.model_capacity_catalog import (
    admit_product_job_catalog,
)
from game_market_intel.storage.postgresql.model_queue_budget_catalog import (
    admit_product_execution_catalog,
)
from game_market_intel.storage.postgresql.password_authorization import (
    bind_transaction_authorization,
)
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_receiver,
)
from game_market_intel.storage.postgresql.password_revalidation_catalog import (
    admit_revalidation_principal,
)
from tools.verification import administration_grant_cases as grants
from tools.verification import administration_identity_cases as identity
from tools.verification import postgresql_foundation as pg
from tools.verification.administration_account_cases import READ as ACCOUNTS
from tools.verification.administration_allowance_cases import APPLY as ALLOWANCE
from tools.verification.administration_allowance_cases import VALUES
from tools.verification.native_identity_pg import snapshot_data


def admission(resources):
    admin, runtime, url, _roles, receiver, checker, *_ = resources
    for category, engine in (
        ("authenticated", runtime.authenticated_engine),
        ("auth", runtime.auth_engine),
        ("pre_auth", runtime.pre_auth_engine),
    ):
        assert admit_application_database(engine, category) == CONTRACT
    admit_password_receiver(receiver)
    assert admit_revalidation_principal(checker) is True
    with runtime.authenticated_engine.connect() as c:
        assert admit_product_job_catalog(c) == CONTRACT
        assert admit_product_execution_catalog(c) == CONTRACT
    raw = runtime.operator_engine.raw_connection()
    try:
        connection = raw.driver_connection
        original = connection.row_factory
        connection.row_factory = dict_row
        try:
            connection.execute("SET TRANSACTION READ ONLY")
            admit_operator_administration_catalog(
                connection, administration_freshness=True
            )
        finally:
            connection.rollback()
            connection.row_factory = original
    finally:
        raw.close()
    login, password = "gmi_fresh_admin_" + uuid4().hex[:12], "synthetic-freshness"
    with admin.begin() as c:
        c.exec_driver_sql(
            f"CREATE ROLE {login} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
            f"NOREPLICATION NOBYPASSRLS PASSWORD '{password}'"
        )
        c.exec_driver_sql(
            f"GRANT gmi_administration_runtime TO {login} "
            "WITH INHERIT TRUE, SET FALSE, ADMIN FALSE"
        )
    management = pg.create_postgresql_engine(url.set(username=login, password=password))
    try:
        assert admit_administration_database(management) == CONTRACT
    finally:
        management.dispose()


def boundary(admin, proof, *, age, shorter=None):
    """Fixture timestamps only; unchanged production action guards decide access."""
    with admin.connect() as c:
        transaction = c.begin()
        try:
            c.execute(
                text(
                    "UPDATE gmi.administration_grants SET changed_at="
                    "clock_timestamp()-interval '10 minutes' WHERE user_id=:owner"
                ),
                dict(owner=proof.owner),
            )
            c.execute(
                text(
                    "UPDATE gmi.administration_assurances SET "
                    "authenticated_at=clock_timestamp()-:age*interval '1 second',"
                    "verified_at=clock_timestamp()-interval '0.1 second' "
                    "WHERE session_id=:session"
                ),
                dict(age=age, session=proof.session),
            )
            if shorter:
                assert shorter in ("assurance", "session")
                statement = (
                    "UPDATE gmi.administration_assurances SET "
                    "expires_at=clock_timestamp()+interval '20 seconds' "
                    "WHERE session_id=:session"
                    if shorter == "assurance"
                    else "UPDATE gmi.application_sessions SET "
                    "idle_expires_at=clock_timestamp()+interval '20 seconds' "
                    "WHERE session_id=:session"
                )
                try:
                    c.execute(text(statement), dict(session=proof.session))
                except DBAPIError as error:
                    # Adopted sessions forbid shortening. Preserve that protection;
                    # this is not evidence of an earlier-session expiry projection.
                    assert shorter == "session"
                    assert error.orig.sqlstate == "P0001"
                    assert "Session authentication required." in str(error.orig)
                    return
                assert shorter == "assurance"
            c.exec_driver_sql("SET LOCAL ROLE gmi_operator_runtime")
            with authorization_scope(proof), Session(c) as s:
                bind_transaction_authorization(s, proof.owner)
                data = s.scalar(
                    identity.ACCESS, dict(owner=proof.owner, request=uuid4())
                )
                assert data["reauthenticated"] is True
                observed = datetime.fromisoformat(data["observed_at"]).astimezone(UTC)
                if age >= 300:
                    assert data["sensitive_expires_at"] is None
                    assert (
                        s.scalar(
                            ACCOUNTS, dict(owner=proof.owner, search="", after=None)
                        )
                        is not None
                    )
                    for statement, values in (
                        (
                            ALLOWANCE,
                            dict(
                                owner=proof.owner,
                                target=proof.owner,
                                request=uuid4(),
                                snapshot="0" * 64,
                                values=VALUES.model_dump_json(),
                                reason="approved_supplement",
                            ),
                        ),
                        (
                            text(
                                "SELECT gmi.request_administration_recovery("
                                ":owner,:request,:incident,'research',:operation,"
                                "'extraction',:snapshot,'support_review')"
                            ),
                            dict(
                                owner=proof.owner,
                                request=uuid4(),
                                incident=uuid4(),
                                operation=uuid4(),
                                snapshot="0" * 64,
                            ),
                        ),
                    ):
                        try:
                            with s.begin_nested():
                                s.scalar(statement, values)
                        except DBAPIError as error:
                            assert error.orig.sqlstate == "42501"
                        else:
                            raise AssertionError(
                                "Expired sensitive operation accepted."
                            )
                else:
                    expiry = datetime.fromisoformat(data["sensitive_expires_at"])
                    remaining = (expiry - observed).total_seconds()
                    assert 0 < remaining <= (20 if shorter else 300 - age)
                    again = s.scalar(
                        identity.ACCESS, dict(owner=proof.owner, request=uuid4())
                    )
                    assert again["sensitive_expires_at"] == data["sensitive_expires_at"]
        finally:
            transaction.rollback()


def verify(resources, proofs):
    admin, runtime, *_ = resources
    admission(resources)
    passed = [
        "SC44 admits all three BFF roles, operator, management, password and queues"
    ]
    grants.prepare_grants(resources)
    ordinary = proofs[2]
    identity.refused(
        runtime.operator_engine,
        ordinary,
        identity.ACCESS,
        dict(owner=ordinary.owner, request=uuid4()),
    )
    # Reuse the actual synthetic OIDC callback fixture with the adopted V3 policy.
    # Only the fixture's policy constant changes; no runtime guard is mocked.
    with patch("tools.verification.administration_identity_cases.V2", V3):
        proof, parameters = identity.handoff(resources, proofs[0], 931)
    identity.complete_through_adapter(runtime, proof, parameters, 931)
    store = PostgresqlAdministration(runtime.factories.operator, notifications=True)
    with authorization_scope(proof):
        access = store.read_access(uuid4())
        again = store.read_access(uuid4())
    assert access.reauthenticated and access.notifications_enabled
    assert access.observed_at and access.sensitive_expires_at
    assert again.sensitive_expires_at == access.sensitive_expires_at
    assert again.observed_at >= access.observed_at
    with admin.connect() as c:
        limits = c.execute(
            text(
                "SELECT a.authenticated_at+interval '5 minutes',a.expires_at,"
                "s.idle_expires_at,s.absolute_expires_at "
                "FROM gmi.administration_assurances a "
                "JOIN gmi.application_sessions s USING(session_id) "
                "WHERE a.session_id=:session"
            ),
            dict(session=proof.session),
        ).one()
        assert access.sensitive_expires_at == min(limits)
    legacy = identity.invoke(
        runtime.operator_engine,
        proofs[0],
        identity.ACCESS,
        dict(owner=proof.owner, request=uuid4()),
        commit=False,
    )
    assert legacy["reauthenticated"] is False
    assert legacy["sensitive_expires_at"] is None
    passed.append("actual V3 sign-in/challenge keeps assurance on its exact session")
    before = snapshot_data(admin)
    for age in (299, 300, 301):
        boundary(admin, proof, age=age)
    for shorter in ("assurance", "session"):
        boundary(admin, proof, age=30, shorter=shorter)
    assert snapshot_data(admin) == before
    passed.append("299/300/301 seconds, earlier assurance, no read-induced renewal")
    passed.append("deadline equals stored minimum; illegal session shortening refuses")
    passed.append("expired sensitive actions refuse 42501 while observation remains")
    identity.changed_state_refuses(
        admin,
        proof,
        identity.ACCESS,
        dict(owner=proof.owner, request=uuid4()),
        [
            (
                "revoked session",
                "UPDATE gmi.application_sessions SET "
                "revoked_at=clock_timestamp() WHERE session_id=:s",
                dict(s=proof.session),
            ),
            (
                "removed grant",
                "UPDATE gmi.administration_grants SET "
                "capabilities=ARRAY[]::text[] WHERE user_id=:o",
                dict(o=proof.owner),
            ),
        ],
    )
    assert snapshot_data(admin) == before
    passed.append(
        "ordinary account, old session, revoked session and grant remain closed"
    )
    passed.append("expiry scenarios preserve all report, fee, allowance and audit rows")
    return passed
