"""Install manual-review preparation without enabling it or committing a migration."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    administration_recovery_execution_upgrade as execution,
)
from game_market_intel.storage.postgresql import (
    administration_recovery_schema as schema,
)
from game_market_intel.storage.postgresql.administration_identity_upgrade import (
    OWNER,
    RUNTIMES,
)


def install(connection: Connection) -> None:
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(schema.DDL))
    for table in schema.TABLES:
        permissions = (
            "SELECT" if table == "administration_recovery_control" else "SELECT,INSERT"
        )
        connection.execute(text(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY"))
        connection.execute(text(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY"))
        connection.execute(text(f"REVOKE ALL ON gmi.{table} FROM {RUNTIMES}"))
        connection.execute(text(f"GRANT {permissions} ON gmi.{table} TO {OWNER}"))
        connection.execute(
            text(
                f"CREATE POLICY administration_recovery_owner ON gmi.{table} "
                f"TO {OWNER} USING(true) WITH CHECK(true)"
            )
        )
    for table, columns in (
        (
            "model_recovery_jobs",
            "state,attempts,deadline,lease_id,lease_expires,held_units",
        ),
        ("model_executions", "binding,response_id"),
        ("research_cost_control", "singleton"),
    ):
        connection.execute(text(f"GRANT SELECT({columns}) ON gmi.{table} TO {OWNER}"))
        if table == "research_cost_control":
            connection.execute(
                text(
                    f"CREATE POLICY administration_recovery_read ON gmi.{table} "
                    f"FOR SELECT TO {OWNER} USING(true)"
                )
            )
    connection.execute(
        text(f"GRANT UPDATE(singleton) ON gmi.research_cost_control TO {OWNER}")
    )
    connection.execute(
        text(
            "CREATE POLICY administration_recovery_lock ON gmi.research_cost_control "
            f"FOR UPDATE TO {OWNER} USING(true) WITH CHECK(false)"
        )
    )
    connection.execute(text(f"GRANT CREATE ON SCHEMA gmi TO {OWNER}"))
    connection.execute(text(f"SET LOCAL ROLE {OWNER}"))
    for signature, definition, external in schema.FUNCTIONS:
        connection.execute(text(definition))
        connection.execute(
            text(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM {RUNTIMES}")
        )
        if external:
            connection.execute(
                text(
                    f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_operator_runtime"
                )
            )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    execution.install(connection)
