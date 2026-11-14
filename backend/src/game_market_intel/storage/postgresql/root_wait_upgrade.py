"""SC54 to SC55: explicit root clocks and unchanged privilege scope."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.commercial_regeneration_catalog import (
    CONTRACT as PREDECESSOR,
)
from game_market_intel.storage.postgresql.commercial_regeneration_catalog import (
    admit_commercial_regeneration_catalog,
)
from game_market_intel.storage.postgresql.event_product_transforms import (
    installed_successor,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.root_wait_catalog import CONTRACT
from game_market_intel.storage.postgresql.root_wait_execution import TRANSFORMS
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

JOINT_CLOCK_BEFORE = "CHECK ((deadline <= (admitted_at + '00:04:00'::interval)))"
JOINT_CLOCK_AFTER = "CHECK ((deadline <= (admitted_at + '00:18:30'::interval)))"


def install(connection: Connection) -> None:
    """Caller owns commit; replace twelve functions, helpers and one clock CHECK."""
    admit_commercial_regeneration_catalog(connection)
    connection.exec_driver_sql("SET LOCAL lock_timeout='3s'")
    connection.exec_driver_sql("SET LOCAL statement_timeout='10s'")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18417,1)")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18413,14)")
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))
    definitions = [
        installed_successor(body(connection, signature), transform)
        for signature, transform in TRANSFORMS.items()
    ]
    definitions.extend(
        replace_once(
            body(connection, signature),
            f"gmi.security_contract_version()<>'{PREDECESSOR}'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "ALTER TABLE gmi.joint_runs DROP CONSTRAINT joint_runs_check, "
        "ADD CONSTRAINT joint_runs_check "
        "CHECK (deadline <= admitted_at + interval '1110 seconds')"
    )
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
