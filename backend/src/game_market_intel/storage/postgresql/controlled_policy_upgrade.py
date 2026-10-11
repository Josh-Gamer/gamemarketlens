"""Install restricted policy controls; enclosing migration owns admission/commit."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import controlled_policy_schema as schema

OWNER = "gmi_auth_function_owner"
RUNTIMES = (
    "PUBLIC,gmi_authenticated_runtime,gmi_preauth_runtime,gmi_auth_runtime,"
    "gmi_operator_runtime,gmi_password_receiver_runtime,"
    "gmi_password_revalidation_runtime,gmi_administration_runtime"
)


def install(connection: Connection) -> None:
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(schema.DDL))
    for table in schema.TABLES:
        permissions = (
            "SELECT,UPDATE" if table == "controlled_policy_control" else "SELECT,INSERT"
        )
        for statement in (
            f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY",
            f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY",
            f"REVOKE ALL ON gmi.{table} FROM {RUNTIMES}",
            f"GRANT {permissions} ON gmi.{table} TO {OWNER}",
            f"CREATE POLICY controlled_policy_owner ON gmi.{table} "
            f"TO {OWNER} USING(true) WITH CHECK(true)",
        ):
            connection.execute(text(statement))
    for table, columns in (
        ("administration_recovery_control", "singleton,enabled,version"),
        ("administration_recovery_requests", "request_id,expires_at"),
        ("administration_recovery_checks", "request_id,result,expires_at"),
    ):
        connection.execute(text(f"GRANT SELECT({columns}) ON gmi.{table} TO {OWNER}"))
        connection.execute(
            text(
                f"CREATE POLICY controlled_policy_read ON gmi.{table} "
                f"FOR SELECT TO {OWNER} USING(true)"
            )
        )
    connection.execute(
        text(f"GRANT UPDATE(enabled) ON gmi.administration_recovery_control TO {OWNER}")
    )
    connection.execute(
        text(
            "CREATE POLICY controlled_policy_change "
            "ON gmi.administration_recovery_control "
            f"FOR UPDATE TO {OWNER} USING(true) WITH CHECK(true)"
        )
    )
    connection.execute(text(f"GRANT CREATE ON SCHEMA gmi TO {OWNER}"))
    connection.execute(text(f"SET LOCAL ROLE {OWNER}"))
    for signature, definition in (
        (schema.READ_SIGNATURE, schema.READ),
        (schema.SIGNATURE, schema.CONFIGURE),
    ):
        connection.execute(text(definition))
        connection.execute(
            text(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM {RUNTIMES}")
        )
        connection.execute(
            text(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_operator_runtime")
        )
    # The internal immutable-version helper remains, but all new operator changes
    # now pass the closed/drained, revisioned activation/restore boundary.
    connection.execute(
        text(
            "REVOKE EXECUTE ON FUNCTION "
            "gmi.configure_daily_product_policy(uuid,text,jsonb,text) "
            "FROM gmi_operator_runtime"
        )
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(f"REVOKE CREATE ON SCHEMA gmi FROM {OWNER}"))
