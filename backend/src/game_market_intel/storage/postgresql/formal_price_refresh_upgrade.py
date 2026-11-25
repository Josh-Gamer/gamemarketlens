"""Install controlled on-demand price uses while preserving the single-report pilot."""

from importlib.resources import files

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import paired_followup_catalog as previous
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

CONTRACT = "gml-security-v77-eligible-price-refresh"
_COMMAND = "price_refresh_command(uuid,uuid,text,uuid,uuid,bytea,text)"


def _script(name: str) -> str:
    return (
        files(__package__)
        .joinpath("formal_price_refresh_sql", name + ".sql")
        .read_text(encoding="utf-8")
    )


def _command(connection: Connection) -> str:
    definition = body(connection, _COMMAND)
    definition = replace_once(
        definition, "snap jsonb; h text;", "snap jsonb; h text; formal_use boolean;"
    )
    definition = replace_once(
        definition,
        " PERFORM gmi.price_refresh_read(who,operation);",
        """
 PERFORM gmi.price_refresh_read(who,operation);
 SELECT a.formal INTO STRICT formal_use FROM gmi.price_refresh_allowance a
    WHERE a.owner_id=who AND a.op=operation;
 IF formal_use AND ((action='start' AND r.state='offered')
                 OR (action='dispatch' AND r.state='waiting'))
    AND gmi.price_refresh_eligible(who) IS DISTINCT FROM true THEN
    RAISE EXCEPTION 'Price eligibility expired';
 END IF;""",
    )
    definition = replace_once(
        definition,
        "   UPDATE gmi.price_refresh SET request_key=",
        """
   IF formal_use AND NOT EXISTS (
      SELECT FROM gmi.price_refresh_quota(who,operation,'check',NULL)
      WHERE outcome='reserved'
   ) THEN RAISE EXCEPTION 'Price reservation unavailable'; END IF;
   UPDATE gmi.price_refresh SET request_key=""",
    )
    definition = replace_once(
        definition,
        "   UPDATE gmi.price_refresh SET state='cancelled'",
        """
   IF formal_use THEN
      PERFORM gmi.price_refresh_quota(who,operation,'release',NULL);
   END IF;
   UPDATE gmi.price_refresh SET state='cancelled'""",
    )
    return replace_once(
        definition,
        "   UPDATE gmi.price_refresh SET state='sent_unconfirmed'",
        """
   IF formal_use AND NOT EXISTS (
      SELECT FROM gmi.price_refresh_quota(who,operation,'dispatch',NULL)
      WHERE outcome='dispatched'
   ) THEN RAISE EXCEPTION 'Price dispatch unavailable'; END IF;
   UPDATE gmi.price_refresh SET state='sent_unconfirmed'""",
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
        text("""
        SELECT EXISTS (SELECT FROM gmi.saved_event_reviews
                        WHERE registered_at IS NOT NULL
                        AND settled_at IS NULL AND abandonment IS NULL)
            OR EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL
                        OR (invoked_at IS NOT NULL AND settled_at IS NULL)
                        OR (reserved_at IS NOT NULL AND released_at IS NULL
                            AND settled_at IS NULL))
            OR EXISTS (SELECT FROM gmi.paired_report_cases WHERE stopped_at IS NULL
                        OR (invoked_at IS NOT NULL AND settled_at IS NULL)
                        OR (reserved_at IS NOT NULL AND released_at IS NULL
                            AND settled_at IS NULL))
            OR EXISTS (SELECT FROM gmi.quality_study_cases WHERE stopped_at IS NULL
                        OR (reserved_at IS NOT NULL AND released_at IS NULL
                            AND settled_at IS NULL))
    """)
    ):
        raise ValueError("An existing review or experiment still requires recovery.")
    guards = [
        replace_once(
            body(connection, name),
            f"gmi.security_contract_version()<>'{previous.CONTRACT}'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for name in PASSWORD_HELPERS
    ]
    command = _command(connection)
    legacy_select = replace_once(
        body(connection, "price_refresh_select(uuid,text,text,boolean)"),
        "a.permitted_scope=chosen",
        "a.permitted_scope=chosen AND NOT a.formal",
    )
    sql("SET LOCAL ROLE gmi_operator_function_owner")
    if connection.scalar(
        text(
            "SELECT EXISTS (SELECT FROM gmi.price_refresh WHERE state IN "
            "('waiting','sent_unconfirmed','received'))"
        )
    ):
        raise ValueError("An existing price update still requires recovery.")
    retire = replace_once(
        body(connection, "price_refresh_retire_due()"),
        " RETURN next_deadline;",
        """
 UPDATE gmi.price_refresh_capacity SET owner_id=NULL, operation=NULL,
    available_at=NULL, dispatched_at=NULL
    WHERE available_at<=clock_timestamp();
 RETURN least(next_deadline,
    (SELECT min(available_at) FROM gmi.price_refresh_capacity));""",
    )
    # The pilot stored no dispatch timestamp. Charge its slot through a full day
    # after receipt, or the claim deadline when a receipt is missing.
    prior = connection.execute(
        text("""
        SELECT owner_id,op,charged FROM (
            SELECT owner_id,op,coalesce(
                (convert_from(normalized,'UTF8')::jsonb->>'retrieved_at')::timestamptz,
                valid_until
            ) AS charged FROM gmi.price_refresh WHERE source_turn IS NOT NULL
        ) prior WHERE charged > clock_timestamp()-interval '24 hours'
        ORDER BY owner_id,op
    """)
    ).all()
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql(_script("quota_tables"))  # Fixed rolling-capacity slots.
    sql(_script("allowances"))
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_operator_function_owner")
    sql("SET LOCAL ROLE gmi_operator_function_owner")
    sql(retire, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_operator_function_owner")
    if len(prior) > 3 or len({row.owner_id for row in prior}) != len(prior):
        raise ValueError("Previous price dispatches exceed the controlled capacity.")
    for slot, row in enumerate(prior, start=1):
        connection.execute(
            text("""
            UPDATE gmi.price_refresh_capacity SET owner_id=:who,operation=:op,
                dispatched_at=:charged,
                available_at=CAST(:charged AS timestamptz)+interval '24 hours'
              WHERE slot=:slot
                AND CAST(:charged AS timestamptz)+interval '24 hours'>clock_timestamp()
        """),
            dict(who=row.owner_id, op=row.op, charged=row.charged, slot=slot),
        )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for name in ("quota", "admission", "origin", "library"):
        sql(_script(name), execution_options={"no_parameters": True})
    for statement in (command, legacy_select, *guards):
        sql(statement, execution_options={"no_parameters": True})
    sql(
        "CREATE OR REPLACE FUNCTION gmi.security_contract_version() "
        "RETURNS text LANGUAGE sql "
        "IMMUTABLE PARALLEL SAFE SECURITY INVOKER SET search_path=pg_catalog "
        f"AS $contract$ SELECT '{CONTRACT}'::text $contract$;"
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
