"""Admit the four-read late Logs schedule without changing the adopted policy."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import site_claim_catalog as previous
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.late_usage_wait_sql import (
    TRANSFORMS,
    version_wait,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v79-late-usage-wait"
_OWNER = text(
    "SELECT pg_get_userbyid(proowner) FROM pg_proc "
    "WHERE oid=to_regprocedure(:signature)"
)
_DEADLINE = """
ALTER TABLE gmi.official_web_accounting_waits
    DROP CONSTRAINT official_web_accounting_waits_check2,
    ADD CONSTRAINT official_web_accounting_waits_check2 CHECK (
        isfinite(deadline_at) AND deadline_at>opened_at
        AND COALESCE(scope->>'version','') IN (
            'official-web-accounting-wait-v1','reviewed-event-accounting-wait-v1',
            'official-web-accounting-wait-v2','reviewed-event-accounting-wait-v2')
        AND deadline_at<=opened_at+CASE WHEN scope->>'version' IN (
            'official-web-accounting-wait-v2','reviewed-event-accounting-wait-v2')
            THEN interval '2520 seconds' ELSE interval '1800 seconds' END)
"""


def install(connection: Connection) -> None:
    """Install on an admitted, drained predecessor in the caller's transaction."""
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
        text("""
        SELECT EXISTS (SELECT FROM gmi.saved_event_reviews
            WHERE registered_at IS NOT NULL AND settled_at IS NULL
              AND abandonment IS NULL)
        OR EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL
            OR (invoked_at IS NOT NULL AND settled_at IS NULL)
            OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
        OR EXISTS (SELECT FROM gmi.paired_report_cases WHERE stopped_at IS NULL
            OR (invoked_at IS NOT NULL AND settled_at IS NULL)
            OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
        OR EXISTS (SELECT FROM gmi.quality_study_cases WHERE stopped_at IS NULL
            OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
    """)
    ):
        raise ValueError("A review or experiment still requires recovery.")

    updates = []
    for signature in TRANSFORMS:
        owner = connection.scalar(_OWNER, {"signature": f"gmi.{signature}"})
        if owner not in {"gmi_auth_function_owner", "gmi_schema_owner"}:
            raise ValueError(f"Unexpected function owner for {signature}.")
        updates.append((owner, version_wait(signature, body(connection, signature))))
    for signature in PASSWORD_HELPERS:
        definition = replace_once(
            body(connection, signature),
            f"gmi.security_contract_version()<>'{previous.CONTRACT}'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        updates.append(("gmi_auth_function_owner", definition))
    sql("SET LOCAL ROLE gmi_operator_function_owner")
    if connection.scalar(
        text(
            "SELECT EXISTS (SELECT FROM gmi.price_refresh "
            "WHERE state IN ('waiting','sent_unconfirmed','received'))"
        )
    ):
        raise ValueError("An existing price update still requires recovery.")
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql(_DEADLINE)
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    for owner, definition in updates:
        sql(f"SET LOCAL ROLE {owner}")
        sql(definition, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql(
        "CREATE OR REPLACE FUNCTION gmi.security_contract_version() "
        "RETURNS text LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER "
        "SET search_path=pg_catalog AS $contract$ "
        f"SELECT '{CONTRACT}'::text $contract$;"
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
