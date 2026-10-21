"""SC39 to SC40 range extension; keep all adopted controls and retained data."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.model_capacity_catalog import CONTRACT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_catalog import (
    CONTRACT as PREDECESSOR,
)
from game_market_intel.storage.postgresql.product_queue_catalog import (
    admit_product_queue_catalog,
)
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONFIGURE_SIGNATURE = "configure_model_risk(text,boolean,integer,integer,bigint)"
QUEUE_QUIESCENT = """
DO $queue_quiescent$ BEGIN
    PERFORM 1 FROM gmi.product_queue_control WHERE singleton=1 FOR UPDATE;
    IF EXISTS(SELECT 1 FROM gmi.product_queue_control WHERE accepting OR claiming)
       OR EXISTS(SELECT 1 FROM gmi.product_jobs WHERE closed_at IS NULL)
    THEN RAISE EXCEPTION 'Close and drain product jobs before capacity migration.';
    END IF;
END $queue_quiescent$;
"""


def install(connection: Connection) -> None:
    """Caller owns atomic commit; range support never adopts a higher value."""
    admit_product_queue_catalog(connection)
    connection.exec_driver_sql("SET LOCAL lock_timeout='3s'")
    connection.exec_driver_sql("SET LOCAL statement_timeout='10s'")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18417,1)")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18413,14)")
    connection.execute(text(QUIESCENT))
    connection.execute(text(BOUND_WORK))
    connection.execute(text(PRODUCTS_QUIESCENT))
    connection.execute(text(QUEUE_QUIESCENT))
    configuration = replace_once(
        body(connection, CONFIGURE_SIGNATURE),
        "p_active NOT BETWEEN 1 AND 3",
        "p_active NOT BETWEEN 1 AND 4",
    )
    helpers = [
        replace_once(
            body(connection, signature),
            f"gmi.security_contract_version()<>'{PREDECESSOR}'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "ALTER TABLE gmi.model_risk_control "
        "DROP CONSTRAINT model_risk_control_max_active_check, "
        "ADD CONSTRAINT model_risk_control_max_active_check "
        "CHECK(max_active BETWEEN 1 AND 4)"
    )
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in (configuration, *helpers):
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
