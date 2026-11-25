"""Install the closed reviewer experiment using the SC72 migration roles."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import market_version_catalog as previous
from game_market_intel.storage.postgresql import quality_study_schema as schema
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.quality_study_commands import (
    CLAIM_SQL,
    RECEIPT_SQL,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK


def install(connection: Connection) -> None:
    sql = connection.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    previous.admit_catalog(connection)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))
    if connection.scalar(
        text(
            "SELECT EXISTS(SELECT 1 FROM gmi.saved_event_reviews WHERE registered_at "
            "IS NOT NULL AND settled_at IS NULL AND abandonment IS NULL)"
        )
    ):
        raise ValueError("A saved event review still requires recovery.")
    guards = [
        replace_once(
            body(connection, signature),
            f"gmi.security_contract_version()<>'{previous.CONTRACT}'",
            f"gmi.security_contract_version()<>'{schema.CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql(schema.TABLE)
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for signature, definition, grantee in (
        (schema.CONTROL, schema.CONTROL_SQL, "gmi_operator_runtime"),
        (schema.CLAIM, CLAIM_SQL, "gmi_authenticated_runtime"),
        (schema.RECEIPT, RECEIPT_SQL, "gmi_authenticated_runtime"),
    ):
        sql(definition, execution_options={"no_parameters": True})
        sql(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
        sql(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO {grantee}")
    for definition in guards:
        sql(definition, execution_options={"no_parameters": True})
    sql(
        "CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text "
        "LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER "
        "SET search_path=pg_catalog "
        f"AS $c$ SELECT '{schema.CONTRACT}'::text $c$;"
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
