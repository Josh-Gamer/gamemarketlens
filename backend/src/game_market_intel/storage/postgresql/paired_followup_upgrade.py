"""Install the receipt-linked follow-up for the concluded paired experiment."""

from importlib.resources import files

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import price_refresh_catalog as previous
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

CONTRACT = "gml-security-v76-paired-followup"
FUNCTIONS = (
    ("control", "paired_followup_control(uuid,text,text)", "gmi_operator_runtime"),
    (
        "claim",
        "paired_followup_claim(uuid,uuid,text,text,uuid)",
        "gmi_authenticated_runtime",
    ),
    (
        "receipt",
        "paired_followup_receipt(uuid,uuid,jsonb,jsonb,text,text,smallint)",
        "gmi_authenticated_runtime",
    ),
)


def _statement(name: str) -> str:
    return (
        files(__package__)
        .joinpath("paired_followup_sql", name + ".sql")
        .read_text(encoding="utf-8")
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
    if connection.scalar(
        text(
            """SELECT EXISTS(SELECT 1 FROM gmi.paired_report_cases
            WHERE stopped_at IS NULL OR
            (invoked_at IS NOT NULL AND settled_at IS NULL) OR
            (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
           OR EXISTS(SELECT 1 FROM gmi.quality_study_cases WHERE stopped_at IS NULL OR
            (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
           OR EXISTS(SELECT 1 FROM gmi.saved_event_reviews
            WHERE registered_at IS NOT NULL AND settled_at IS NULL
            AND abandonment IS NULL)"""
        )
    ):
        raise ValueError("A previous study or saved review still requires recovery.")
    guards = [
        replace_once(
            body(connection, signature),
            f"gmi.security_contract_version()<>'{previous.CONTRACT}'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
    sql("SET LOCAL ROLE gmi_operator_function_owner")
    if connection.scalar(
        text(
            "SELECT EXISTS(SELECT 1 FROM gmi.price_refresh WHERE state IN "
            "('waiting','sent_unconfirmed','received'))"
        )
    ):
        raise ValueError("An in-flight price update still requires recovery.")
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql(_statement("table"))
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for name, signature, grantee in FUNCTIONS:
        sql(_statement(name), execution_options={"no_parameters": True})
        sql(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
        sql(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO {grantee}")
    for definition in guards:
        sql(definition, execution_options={"no_parameters": True})
    sql(
        "CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text "
        "LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER SET "
        "search_path=pg_catalog "
        f"AS $contract$ SELECT '{CONTRACT}'::text $contract$;"
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
