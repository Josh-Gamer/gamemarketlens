"""Expose the settled receipt needed to reopen a completed prepublication edition."""

# Existing database definitions are matched and fingerprinted as exact SQL.
# ruff: noqa: E501
from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import prepublication_catalog as previous
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.postreview_upgrade import CLAIM
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v119-reading-history"


def claim_definition(source: str) -> str:
    original = (
        "(r.ordinal IN (200,208) AND r.owner_id=p_owner AND r.stopped_at IS NOT NULL"
    )
    # There are earlier historical grants with that prefix. Insert only at the
    # settled_self projection. All existing authorization checks still precede it.
    anchor = "RETURN (CASE WHEN (" + original
    current = """(r.ordinal BETWEEN 231 AND 246 AND (r.ordinal-229)%9 >= 2
          AND r.owner_id=p_owner AND r.stopped_at IS NULL
          AND clock_timestamp() >= r.opened_at AND clock_timestamp() < r.deadline
          AND r.verdict='usable' AND r.response_id IS NOT NULL AND r.parsed_sha256 IS NOT NULL
          AND EXISTS (SELECT FROM gmi.paired_followup_cases reader
              WHERE reader.owner_id=r.owner_id
              AND reader.ordinal=229+9*((r.ordinal-229)/9)
              AND reader.opened_at=r.opened_at AND reader.deadline=r.deadline
              AND reader.stopped_at IS NULL AND reader.reading_claims ? 'opened'
              AND NOT reader.reading_claims ? 'stopped'))"""
    return replace_once(
        source, anchor, "RETURN (CASE WHEN (" + current + " OR " + original
    )


def install(connection: Connection) -> None:
    sql = connection.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    previous.admit_catalog(connection)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for guard in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(guard))
    for table in (
        "quality_study_cases",
        "paired_report_cases",
        "paired_followup_cases",
    ):
        if sql(
            f"SELECT EXISTS (SELECT FROM gmi.{table} WHERE stopped_at IS NULL OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))"
        ).scalar_one():
            raise ValueError("An experiment or risk reservation is open.")
    if sql(
        "SELECT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE reading_claims ? 'opened' AND NOT reading_claims ? 'stopped')"
    ).scalar_one():
        raise ValueError("A reading window is open.")
    definitions = [
        claim_definition(body(connection, CLAIM)),
        *(
            replace_once(body(connection, sig), previous.CONTRACT, CONTRACT)
            for sig in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for ddl in definitions:
        sql(ddl, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
