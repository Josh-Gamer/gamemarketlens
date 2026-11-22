"""Install selected-game source metadata on the admitted SC58 catalog."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    official_site_policy,
    official_site_search,
)
from game_market_intel.storage.postgresql.administration_identity_upgrade import (
    RUNTIMES,
)
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.model_followup_catalog import (
    CONTRACT as PREDECESSOR,
)
from game_market_intel.storage.postgresql.model_followup_catalog import (
    admit_followup_catalog,
)
from game_market_intel.storage.postgresql.official_site_catalog import CONTRACT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK


def install(connection: Connection) -> None:
    sql = connection.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    admit_followup_catalog(connection)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))
    changes = [
        transform(body(connection, signature))
        for signature, transform in official_site_policy.TRANSFORMS.items()
    ]
    for signature in PASSWORD_HELPERS:
        changes.append(
            replace_once(
                body(connection, signature),
                f"gmi.security_contract_version()<>'{PREDECESSOR}'",
                f"gmi.security_contract_version()<>'{CONTRACT}'",
            )
        )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.execute(text(official_site_search.DEFINITION))
    sql(f"REVOKE ALL ON FUNCTION gmi.{official_site_search.SIGNATURE} FROM {RUNTIMES}")
    for definition in changes:
        connection.execute(text(definition))
    sql(
        "CREATE OR REPLACE FUNCTION gmi.security_contract_version() "
        "RETURNS text LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER "
        "SET search_path=pg_catalog AS $contract$ "
        f"SELECT '{CONTRACT}'::text $contract$;"
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
