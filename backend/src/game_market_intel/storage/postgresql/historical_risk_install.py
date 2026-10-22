"""Uninstalled components; a frozen successor owns admission and atomic commit."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import historical_risk_schema as schema
from game_market_intel.storage.postgresql import historical_risk_successors as successor
from game_market_intel.storage.postgresql.administration_identity_upgrade import OWNER
from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

RECONCILE_SIGNATURES = (
    "reconcile_model_cost(text,uuid,text,text,jsonb)",
    "reconcile_bound_model_cost(text,uuid,text,text,jsonb)",
)
READ_SIGNATURE = "read_administration_incident_state(uuid,uuid)"


def install_components(connection: Connection) -> None:
    """Never invoke from runtime startup; outer migration verifies predecessor."""
    definitions = [
        successor.reconciliation(body(connection, signature))
        for signature in RECONCILE_SIGNATURES
    ]
    read = successor.incident_state(body(connection, READ_SIGNATURE))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(schema.DDL)
    table = schema.TABLE
    for statement in (
        f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY",
        f"REVOKE ALL ON gmi.{table} FROM PUBLIC",
        f"GRANT SELECT,INSERT ON gmi.{table} TO gmi_auth_function_owner",
        f"CREATE POLICY historical_risk_functions ON gmi.{table} "
        "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
    ):
        connection.exec_driver_sql(statement)
    for table, columns in (
        (
            "administration_recovery_requests",
            "request_id,kind,operation_id,stage,attempt,expires_at",
        ),
        ("administration_recovery_checks", "request_id,expires_at,finished_at,result"),
    ):
        connection.exec_driver_sql(
            f"GRANT SELECT({columns}) ON gmi.{table} TO gmi_auth_function_owner"
        )
        connection.exec_driver_sql(
            f"CREATE POLICY historical_risk_review ON gmi.{table} "
            "FOR SELECT TO gmi_auth_function_owner USING(true)"
        )
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in (
        schema.HOLD,
        schema.INSPECT,
        replace_once(schema.APPLY, "__OPERATOR_GUARD__", OPERATOR_GUARD),
        *definitions,
    ):
        connection.execute(text(definition))
    for signature in (
        schema.HOLD_SIGNATURE,
        schema.INSPECT_SIGNATURE,
        schema.APPLY_SIGNATURE,
    ):
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
    for signature in (schema.INSPECT_SIGNATURE, schema.APPLY_SIGNATURE):
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_operator_runtime"
        )
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{schema.HOLD_SIGNATURE} TO {OWNER}"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql(f"GRANT CREATE ON SCHEMA gmi TO {OWNER}")
    connection.exec_driver_sql(f"SET LOCAL ROLE {OWNER}")
    connection.execute(text(read))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(f"REVOKE CREATE ON SCHEMA gmi FROM {OWNER}")
    connection.exec_driver_sql("RESET ROLE")
