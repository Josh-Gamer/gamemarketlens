"""Reduce redundant checkpoint validation inside an event fee reservation."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import closed_web_fee_catalog as prior
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v81-event-reservation"
RESERVATION = "reserve_news_models(uuid,uuid,bytea)"
_BINDING = """       OR linked.attempt_id IS NULL
    THEN RAISE EXCEPTION 'News fee product binding unavailable.'; END IF;"""
_DUPLICATE = (
    "       OR linked.attempt_id IS NULL\n"
    "       OR gmi.require_product_job_model_phase("
    "p_owner,linked.attempt_id,'news') IS DISTINCT FROM true\n"
    "    THEN RAISE EXCEPTION 'News fee product binding unavailable.'; END IF;"
)


def reservation_definition(predecessor: str) -> str:
    """Both input readers check the current news phase before any fee write."""
    return replace_once(predecessor, _DUPLICATE, _BINDING)


def install(connection: Connection) -> None:
    sql = connection.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    prior.admit_catalog(connection)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))

    definitions = [reservation_definition(body(connection, RESERVATION))]
    for signature in (*PASSWORD_HELPERS, "security_contract_version()"):
        definitions.append(
            replace_once(body(connection, signature), prior.CONTRACT, CONTRACT)
        )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    # Each lookup follows the same stored run. Plan the joins in that order.
    sql(
        "ALTER FUNCTION gmi.product_job_collection_reference("
        "gmi.product_jobs,timestamptz) SET join_collapse_limit TO 1"
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
