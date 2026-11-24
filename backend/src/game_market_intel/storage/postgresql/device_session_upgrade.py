"""Migrate the admitted SC66 catalog inside one quiescent transaction."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import event_source_isolation_catalog as sc66
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.device_session_catalog import CONTRACT
from game_market_intel.storage.postgresql.device_session_components import (
    install_components,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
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
    sc66.admit_event_source_isolation_catalog(connection)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))
    if connection.scalar(
        text(
            "SELECT EXISTS(SELECT 1 FROM gmi.saved_event_reviews "
            "WHERE registered_at IS NOT NULL AND settled_at IS NULL "
            "AND abandonment IS NULL)"
        )
    ):
        raise ValueError(
            "An unsettled saved review requires recovery before migration."
        )

    install_components(connection)
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for signature in PASSWORD_HELPERS:
        definition = replace_once(
            body(connection, signature),
            f"gmi.security_contract_version()<>'{sc66.CONTRACT}'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        connection.execute(text(definition))
    sql(
        "CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text "
        "LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER "
        "SET search_path=pg_catalog "
        f"AS $c$ SELECT '{CONTRACT}'::text $c$;"
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
