"""SC56 to SC57: parallel saved reads retain live authorization fences."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.password_probe_catalog import (
    CONTRACT as PREDECESSOR,
)
from game_market_intel.storage.postgresql.password_probe_catalog import (
    admit_password_probe_catalog,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.saved_read_lock_catalog import CONTRACT
from game_market_intel.storage.postgresql.saved_read_lock_definitions import (
    GUARD,
    HELPERS,
    definitions,
    helpers,
)
from game_market_intel.storage.postgresql.saved_read_lock_policies import (
    install as install_read_policies,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK


def install(connection: Connection) -> None:
    """Caller owns commit; rows, privileges, fees and mutation guards stay intact."""
    admit_password_probe_catalog(connection)
    connection.exec_driver_sql("SET LOCAL lock_timeout='3s'")
    connection.exec_driver_sql("SET LOCAL statement_timeout='10s'")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18417,1)")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18413,14)")
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))
    password, readers = helpers(connection), definitions(connection)
    adoption = [
        replace_once(
            body(connection, signature),
            f"gmi.security_contract_version()<>'{PREDECESSOR}'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "GRANT CREATE ON SCHEMA gmi TO gmi_password_function_owner"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_password_function_owner")
    for definition in password:
        connection.execute(text(definition))
    for signature in HELPERS:
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{GUARD} "
        "TO gmi_auth_function_owner,gmi_authenticated_runtime"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_password_function_owner"
    )
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in (*readers, *adoption):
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
    install_read_policies(connection)
    connection.exec_driver_sql("RESET ROLE")
