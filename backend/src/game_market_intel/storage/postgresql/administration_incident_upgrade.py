"""Install incident projection inside the enclosing, verified successor transaction.

No provider IO, user grant, public policy or security marker is changed here.
Existing history is projected without source writes; the final catalog remains
owned by the enclosing successor.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    administration_attention_schema as attention,
)
from game_market_intel.storage.postgresql import (
    administration_attention_summary_schema as attention_summary,
)
from game_market_intel.storage.postgresql import (
    administration_incident_backfill as history,
)
from game_market_intel.storage.postgresql import (
    administration_incident_read_schema as reads,
)
from game_market_intel.storage.postgresql import (
    administration_incident_schema as schema,
)
from game_market_intel.storage.postgresql import (
    administration_operation_state_schema as states,
)
from game_market_intel.storage.postgresql.administration_identity_upgrade import (
    OWNER,
    RUNTIMES,
)


def install(connection: Connection) -> None:
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(schema.DDL + attention.DDL))
    for table in schema.TABLES:
        permissions = (
            "SELECT,INSERT"
            if table == "administration_incident_events"
            else "SELECT,INSERT,UPDATE"
        )
        connection.execute(text(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY"))
        connection.execute(text(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY"))
        connection.execute(text(f"REVOKE ALL ON gmi.{table} FROM {RUNTIMES}"))
        connection.execute(text(f"GRANT {permissions} ON gmi.{table} TO {OWNER}"))
        connection.execute(
            text(
                f"CREATE POLICY administration_incident_owner ON gmi.{table} "
                f"TO {OWNER} USING(true) WITH CHECK(true)"
            )
        )
    for table, columns in (
        ("daily_product_operations", "owner_user_id,attempt_id,kind,operation_id"),
        ("model_recovery_jobs", "owner_user_id,kind,operation_id,stage"),
        *states.READ_COLUMNS.items(),
    ):
        connection.execute(text(f"GRANT SELECT({columns}) ON gmi.{table} TO {OWNER}"))
        connection.execute(
            text(
                f"CREATE POLICY administration_incident_source ON gmi.{table} "
                f"FOR SELECT TO {OWNER} USING(true)"
            )
        )
    connection.execute(text(f"GRANT CREATE ON SCHEMA gmi TO {OWNER}"))
    connection.execute(text(f"SET LOCAL ROLE {OWNER}"))
    for signature, definition, external in (
        *schema.FUNCTIONS,
        *reads.FUNCTIONS,
        *states.FUNCTIONS,
        *attention_summary.FUNCTIONS,
        *attention.FUNCTIONS,
    ):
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
    triggers = ("project_product_incident()", "project_operation_incident()")
    for signature in triggers:
        connection.execute(
            text(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_schema_owner")
        )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(f"REVOKE CREATE ON SCHEMA gmi FROM {OWNER}"))
    connection.execute(text(schema.TRIGGERS))
    connection.execute(text(f"SET LOCAL ROLE {OWNER}"))
    for signature in triggers:
        connection.execute(
            text(f"REVOKE EXECUTE ON FUNCTION gmi.{signature} FROM gmi_schema_owner")
        )
    history.backfill(connection)
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
