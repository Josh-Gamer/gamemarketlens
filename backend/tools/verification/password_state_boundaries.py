"""Task-PG state preservation and finite active-configuration rejection."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

from game_market_intel.storage.postgresql.password_recovery_catalog import (
    require_policy_configuration,
)
from game_market_intel.storage.postgresql.unit_of_work import (
    PostgresqlAuthPersistenceUnitOfWork,
)
from tools.verification import postgresql_foundation as pg


def verify(
    admin: Engine,
    runtime: pg._RoleSpecificRuntime,
    notify: Callable[..., dict[str, Any]],
    passed: Callable[[str], None],
) -> None:
    from tools.verification.password_session_scenarios import CONFIG, rejected

    for field, value in (
        ("issuer", "https://other.example.invalid/"),
        ("tenant", "other"),
        ("connection_id", "other"),
        ("target_origin", "https://other.example.invalid"),
    ):
        configuration = replace(CONFIG, **{field: value})
        rejected(
            lambda: require_policy_configuration(runtime.auth_engine, configuration),
            (ValueError,),
        )
    passed("active_exact_issuer_tenant_connection_target_mismatches_rejected")

    for seed, status in enumerate(("disabled", "deletion_pending", "deleted"), 201):
        owner, _ = pg._seed_sign_in_identity(
            admin, seed=seed, now=datetime.now(UTC) - timedelta(hours=1)
        )
        with admin.begin() as connection:
            connection.execute(
                text(
                    "UPDATE gmi.users SET status=CAST(:status AS text),deleted_at="
                    "CASE WHEN CAST(:status AS text)='deleted' "
                    "THEN clock_timestamp() ELSE NULL END "
                    "WHERE user_id=:owner"
                ),
                {"owner": owner, "status": status},
            )
            before = tuple(
                connection.execute(
                    text("SELECT * FROM gmi.users WHERE user_id=:owner"),
                    {"owner": owner},
                ).one()
            )
        second = int(datetime.now(UTC).timestamp())
        reset = datetime.fromtimestamp(second, UTC).isoformat().replace("+00:00", "Z")
        assert notify(seed, reset, Decimal(second))["outcome"] == "account_unavailable"
        with admin.connect() as connection:
            assert (
                tuple(
                    connection.execute(
                        text("SELECT * FROM gmi.users WHERE user_id=:owner"),
                        {"owner": owner},
                    ).one()
                )
                == before
            )
            assert (
                connection.scalar(
                    text(
                        "SELECT count(*) FROM gmi.owner_password_security "
                        "WHERE owner_user_id=:owner"
                    ),
                    {"owner": owner},
                )
                == 0
            )
    passed("notification_never_restores_disabled_deletion_pending_deleted_accounts")

    with admin.connect() as connection:
        before_evidence = connection.execute(
            text("SELECT * FROM gmi.password_session_evidence ORDER BY session_id")
        ).all()
        before_receipts = connection.execute(
            text("SELECT * FROM gmi.password_change_receipts ORDER BY delivery_id")
        ).all()
    assert before_evidence and before_receipts
    with PostgresqlAuthPersistenceUnitOfWork(runtime.factories.auth) as unit:
        result = unit.gateway.cleanup_oidc_authorization_attempts(
            observed_at=datetime.now(UTC) + timedelta(days=2), max_rows=500
        )
        assert result.deleted_count > 0
        unit.commit()
    with admin.connect() as connection:
        assert (
            connection.execute(
                text("SELECT * FROM gmi.password_session_evidence ORDER BY session_id")
            ).all()
            == before_evidence
        )
        assert (
            connection.execute(
                text("SELECT * FROM gmi.password_change_receipts ORDER BY delivery_id")
            ).all()
            == before_receipts
        )
        assert (
            connection.scalar(text("SELECT count(*) FROM gmi.password_auth_attempts"))
            == 0
        )
    passed("ordinary_attempt_cleanup_preserves_session_basis_and_receipt_history")
