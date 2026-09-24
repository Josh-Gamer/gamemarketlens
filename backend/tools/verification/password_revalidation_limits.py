"""Final destructive synthetic-fixture boundaries; no external calls."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from time import monotonic, sleep
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.storage.postgresql.password_revalidation_catalog import (
    admit_revalidation_principal,
)
from tools.verification.password_revalidation_cases import MANAGEMENT
from tools.verification.password_session_scenarios import rejected

CLAIM = text("SELECT gmi.claim_password_revalidation(:o,:r,:c,:s,:d)")
PERMIT = text("SELECT gmi.permit_password_revalidation(:r,:k)")


def verify(admin, checker, passed):
    with admin.connect() as connection:
        owner, session, digest = connection.execute(
            text(
                "SELECT s.user_id,s.session_id,s.session_token_hash "
                "FROM gmi.application_sessions s "
                "JOIN gmi.external_identities i ON i.user_id=s.user_id "
                "WHERE i.subject='auth0|independent-930' AND s.revoked_at IS NULL "
                "ORDER BY s.created_at DESC LIMIT 1"
            )
        ).one()
    parameters = dict(o=owner, r=uuid4(), c=MANAGEMENT.client_id, s=session, d=digest)
    with checker.begin() as connection:
        assert connection.scalar(CLAIM, parameters) == {"outcome": "fresh"}
    with admin.begin() as connection:
        connection.execute(
            text("UPDATE gmi.users SET status='disabled' WHERE user_id=:o"),
            {"o": owner},
        )
    with checker.begin() as connection:
        assert connection.scalar(CLAIM, parameters) == {"outcome": "invalid_session"}
    with admin.begin() as connection:
        connection.execute(
            text("UPDATE gmi.users SET status='active' WHERE user_id=:o"),
            {"o": owner},
        )
    passed("fresh_provider_observation_cannot_override_disabled_account")

    def expire_all():
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.password_revalidation_requests SET "
                    "started_at=statement_timestamp()-interval '600 seconds',"
                    "deadline=statement_timestamp()-interval '590 seconds',"
                    "valid_until=statement_timestamp()"
                )
            )
            connection.execute(
                text(
                    "UPDATE gmi.password_revalidation_observations o "
                    "SET valid_until=r.valid_until "
                    "FROM gmi.password_revalidation_requests r "
                    "WHERE r.request_id=o.request_id"
                )
            )

    expire_all()
    with checker.begin() as connection:
        assert connection.scalar(CLAIM, parameters)["outcome"] == "claimed"
    passed("observation_at_expiry_has_no_grace_or_stale_success")

    with admin.begin() as connection:
        connection.execute(
            text(
                "UPDATE gmi.password_revalidation_requests SET "
                "started_at=statement_timestamp()-interval '9.5 seconds',"
                "deadline=statement_timestamp()+interval '0.5 seconds',"
                "valid_until=statement_timestamp()+interval '590.5 seconds' "
                "WHERE request_id=:r"
            ),
            parameters,
        )
    held = admin.connect()
    transaction = held.begin()
    held.execute(text("SELECT pg_advisory_xact_lock(18417,22)"))

    def permit():
        with checker.begin() as connection:
            connection.execute(text("SET LOCAL statement_timeout = '2s'"))
            return connection.scalar(PERMIT, dict(r=parameters["r"], k="user"))

    try:
        with ThreadPoolExecutor(max_workers=1) as worker:
            pending = worker.submit(permit)
            limit = monotonic() + 2
            with admin.connect() as observer:
                while not observer.scalar(
                    text(
                        "SELECT count(*) FROM pg_stat_activity "
                        "WHERE usename=:u AND wait_event_type='Lock'"
                    ),
                    {"u": checker.url.username},
                ):
                    assert monotonic() < limit
                    observer.execute(text("SELECT pg_stat_clear_snapshot()"))
                    sleep(0.01)
                deadline = observer.scalar(
                    text(
                        "SELECT deadline FROM gmi.password_revalidation_requests "
                        "WHERE request_id=:r"
                    ),
                    parameters,
                )
                sleep(max(0, (deadline - datetime.now(UTC)).total_seconds()) + 0.02)
            transaction.rollback()
            assert pending.result(timeout=2) is False
    finally:
        transaction.close()
        held.close()
    passed("permit_lock_wait_crosses_deadline_without_authorizing_http")

    expire_all()
    parameters["r"] = uuid4()
    with checker.begin() as connection:
        assert connection.scalar(CLAIM, parameters)["outcome"] == "claimed"
    with admin.begin() as connection:
        connection.execute(
            text(
                "UPDATE gmi.password_revalidation_budget SET "
                "user_count=(SELECT daily_users FROM gmi.password_revalidation_policy),"
                "token_count=(SELECT daily_tokens "
                "FROM gmi.password_revalidation_policy)"
            )
        )
    for kind in ("user", "token"):
        with checker.begin() as connection:
            assert connection.scalar(PERMIT, dict(r=parameters["r"], k=kind)) is False
    passed("persistent_daily_user_and_token_limits_refuse_new_permits")

    with admin.begin() as connection:
        connection.exec_driver_sql(
            "GRANT EXECUTE ON FUNCTION gmi.password_logout_state(uuid,uuid,bytea) "
            "TO gmi_password_revalidation_runtime"
        )
    rejected(lambda: admit_revalidation_principal(checker), (ValueError,))
    with admin.begin() as connection:
        connection.exec_driver_sql(
            "REVOKE EXECUTE ON FUNCTION gmi.password_logout_state(uuid,uuid,bytea) "
            "FROM gmi_password_revalidation_runtime"
        )
    admit_revalidation_principal(checker)
    passed("independent_principal_rejects_extra_executable_function")
