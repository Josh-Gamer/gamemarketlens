"""Install the bounded library price refresh after the paired study has closed."""

from importlib.resources import files

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import paired_report_catalog as previous
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.price_refresh_schedule import extend_schedule
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v75-price-refresh"
FUNCTIONS = (
    ("read", "price_refresh_read(uuid,uuid)"),
    ("command", "price_refresh_command(uuid,uuid,text,uuid,uuid,bytea,text)"),
    ("select", "price_refresh_select(uuid,text,text,boolean)"),
    ("retire", "price_refresh_retire_due()"),
)


def _statement(name: str) -> str:
    return (
        files(__package__)
        .joinpath("price_refresh_sql", name + ".sql")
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
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))
    if connection.scalar(
        text(
            """SELECT EXISTS(SELECT 1 FROM gmi.saved_event_reviews
                  WHERE registered_at IS NOT NULL AND settled_at IS NULL
                    AND abandonment IS NULL)
                OR EXISTS(SELECT 1 FROM gmi.quality_study_cases WHERE stopped_at IS NULL
                  OR (reserved_at IS NOT NULL AND released_at IS NULL
                      AND settled_at IS NULL))
                OR EXISTS(SELECT 1 FROM gmi.paired_report_cases WHERE stopped_at IS NULL
                  OR (invoked_at IS NOT NULL AND settled_at IS NULL)
                  OR (reserved_at IS NOT NULL AND released_at IS NULL
                      AND settled_at IS NULL))"""
        )
    ):
        raise ValueError("An existing review or experiment still requires recovery.")
    guards = [
        replace_once(
            body(connection, signature),
            f"gmi.security_contract_version()<>'{previous.CONTRACT}'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql(_statement("tables"))
    sql(
        "GRANT CREATE ON SCHEMA gmi TO "
        "gmi_auth_function_owner,gmi_operator_function_owner"
    )
    extend_schedule(connection)
    for name, signature in FUNCTIONS:
        if name == "retire":
            sql("SET LOCAL ROLE gmi_operator_function_owner")
        sql(_statement(name), execution_options={"no_parameters": True})
        sql(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
        sql(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in guards:
        sql(definition, execution_options={"no_parameters": True})
    sql(
        "CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text "
        "LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER "
        "SET search_path=pg_catalog "
        f"AS $contract$ SELECT '{CONTRACT}'::text $contract$;"
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql(
        "REVOKE CREATE ON SCHEMA gmi FROM "
        "gmi_auth_function_owner,gmi_operator_function_owner"
    )
    sql("RESET ROLE")
