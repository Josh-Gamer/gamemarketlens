"""Forward-only durable queue with closed controls and preserved predecessor data."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_job_install import install_components
from game_market_intel.storage.postgresql.product_queue_catalog import CONTRACT
from game_market_intel.storage.postgresql.semantic_validation_catalog import (
    CONTRACT as PREDECESSOR,
)
from game_market_intel.storage.postgresql.semantic_validation_catalog import (
    admit_semantic_validation_catalog,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

PRODUCTS_QUIESCENT = """
DO $products_quiescent$ BEGIN
    IF EXISTS(SELECT 1 FROM gmi.daily_product_attempts
        WHERE state->>'closed_at' IS NULL)
    THEN RAISE EXCEPTION 'Finish product requests before product queue migration.';
    END IF;
END $products_quiescent$;
"""


def install(connection: Connection) -> None:
    """Caller owns the transaction; no policy, account or fee adoption is implied."""
    admit_semantic_validation_catalog(connection)
    connection.exec_driver_sql("SET LOCAL lock_timeout='3s'")
    connection.exec_driver_sql("SET LOCAL statement_timeout='10s'")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18417,1)")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18413,14)")
    connection.execute(text(QUIESCENT))
    connection.execute(text(BOUND_WORK))
    connection.execute(text(PRODUCTS_QUIESCENT))
    definitions = [
        replace_once(
            body(connection, signature),
            f"gmi.security_contract_version()<>'{PREDECESSOR}'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
    install_components(connection)
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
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
