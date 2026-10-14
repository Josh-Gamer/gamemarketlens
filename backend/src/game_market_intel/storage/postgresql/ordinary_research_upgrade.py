"""Atomic SC34 successor; installs no membership or policy activation."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import ordinary_research_schema as schema
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.report_custody_catalog import (
    admit_report_custody_catalog,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

CONTRACT = "gml-security-v35-ordinary-research"


def install(connection: Connection) -> None:
    """Caller owns the transaction; exact predecessor and drained closure required."""
    admit_report_custody_catalog(connection)
    connection.exec_driver_sql("SET LOCAL lock_timeout='3s'")
    connection.exec_driver_sql("SET LOCAL statement_timeout='10s'")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18417,1)")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18413,14)")
    connection.execute(text(QUIESCENT))
    definitions = [
        replace_once(
            body(connection, signature),
            "gmi.security_contract_version()<>'gml-security-v34-report-custody'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.execute(text(schema.DDL))
    connection.exec_driver_sql(
        "GRANT SELECT(user_id,capabilities) ON gmi.administration_grants "
        "TO gmi_auth_function_owner"
    )
    connection.exec_driver_sql(
        "CREATE POLICY ordinary_research_admin_read ON gmi.administration_grants "
        "FOR SELECT TO gmi_auth_function_owner USING(true)"
    )
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.execute(text(schema.CONFIGURE))
    connection.exec_driver_sql(
        f"REVOKE ALL ON FUNCTION gmi.{schema.SIGNATURE} FROM PUBLIC"
    )
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{schema.SIGNATURE} TO gmi_schema_owner"
    )
    for definition in definitions:
        connection.execute(text(definition))
    connection.exec_driver_sql(
        "CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text "
        "LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER "
        "SET search_path=pg_catalog AS $contract$ "
        f"SELECT '{CONTRACT}'::text $contract$;"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")
