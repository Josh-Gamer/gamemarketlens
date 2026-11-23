"""SC65. Apply the existing optional cumulative limit to saved reviews."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.saved_event_review_catalog import (
    CONTRACT as PREDECESSOR,
)
from game_market_intel.storage.postgresql.saved_event_review_catalog import (
    admit_saved_event_review_catalog,
)
from game_market_intel.storage.postgresql.saved_review_budget_catalog import CONTRACT
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK


def shared_budget_admission(definition: str) -> str:
    """Keep the finite-cap test and all other admission guards from SC64."""
    predicate = "spent_units+assessed_units+held_units+due<=limit_units"
    return replace_once(
        definition,
        f"AND active_count<max_active AND {predicate};",
        f"AND active_count<max_active AND (limit_units IS NULL OR {predicate});",
    )


def install(connection: Connection) -> None:
    sql = connection.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    admit_saved_event_review_catalog(connection)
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
    changes = [
        shared_budget_admission(
            body(connection, "admit_saved_event_review(uuid,text,uuid,jsonb)")
        )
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
    for definition in changes:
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
