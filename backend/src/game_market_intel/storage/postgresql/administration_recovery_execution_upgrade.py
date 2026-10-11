"""Install guarded manual dispatch without widening the administration principal."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    administration_recovery_claims as claims,
)
from game_market_intel.storage.postgresql import (
    administration_recovery_settlement as settlement,
)
from game_market_intel.storage.postgresql.administration_identity_upgrade import (
    OWNER,
    RUNTIMES,
)
from game_market_intel.storage.postgresql.administration_recovery_schema import (
    STATE_SIGNATURE,
)

EXECUTION_OWNER = "gmi_auth_function_owner"


def install(connection: Connection) -> None:
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    for table, permissions in (
        ("administration_recovery_control", "SELECT"),
        ("administration_recovery_requests", "SELECT"),
        ("administration_recovery_checks", "SELECT,UPDATE"),
    ):
        connection.execute(
            text(f"GRANT {permissions} ON gmi.{table} TO {EXECUTION_OWNER}")
        )
        connection.execute(
            text(
                f"CREATE POLICY administration_recovery_execution ON gmi.{table} "
                f"TO {EXECUTION_OWNER} USING(true) WITH CHECK(true)"
            )
        )
    connection.execute(text(f"GRANT CREATE ON SCHEMA gmi TO {OWNER}"))
    connection.execute(text(f"SET LOCAL ROLE {OWNER}"))
    for signature in ("administration_guard(uuid,text)", STATE_SIGNATURE):
        connection.execute(
            text(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO {EXECUTION_OWNER}")
        )
    connection.execute(text(settlement.STATUS))
    connection.execute(
        text(
            f"REVOKE ALL ON FUNCTION gmi.{settlement.STATUS_SIGNATURE} FROM {RUNTIMES}"
        )
    )
    connection.execute(
        text(
            f"GRANT EXECUTE ON FUNCTION gmi.{settlement.STATUS_SIGNATURE} "
            "TO gmi_operator_runtime"
        )
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(f"REVOKE CREATE ON SCHEMA gmi FROM {OWNER}"))
    connection.execute(text(f"GRANT CREATE ON SCHEMA gmi TO {EXECUTION_OWNER}"))
    connection.execute(text(f"SET LOCAL ROLE {EXECUTION_OWNER}"))
    for signature, definition in (
        (claims.CLAIM_SIGNATURE, claims.CLAIM),
        (settlement.FINISH_SIGNATURE, settlement.FINISH),
    ):
        connection.execute(text(definition))
        connection.execute(
            text(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM {RUNTIMES}")
        )
        connection.execute(
            text(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_operator_runtime")
        )
    connection.execute(text(claims.AUTOMATIC_CLAIM_WITH_MANUAL))
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(f"REVOKE CREATE ON SCHEMA gmi FROM {EXECUTION_OWNER}"))
