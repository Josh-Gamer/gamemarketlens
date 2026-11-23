"""SC64. Install a disabled, owner-bound one-review continuation."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import saved_event_review_commands as commands
from game_market_intel.storage.postgresql import saved_event_review_guards as guards
from game_market_intel.storage.postgresql import saved_event_review_schema as schema
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.event_review_output_catalog import (
    CONTRACT as PREDECESSOR,
)
from game_market_intel.storage.postgresql.event_review_output_catalog import (
    admit_event_review_output_catalog,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.saved_event_review_catalog import CONTRACT
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK


def install(connection: Connection) -> None:
    sql = connection.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    admit_event_review_output_catalog(connection)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))
    helpers = [
        replace_once(
            body(connection, signature),
            f"gmi.security_contract_version()<>'{PREDECESSOR}'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    connection.execute(text(schema.DDL))
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for signature, definition, role in (
        (
            "configure_saved_event_review(jsonb,text,timestamptz)",
            schema.CONFIGURE,
            "gmi_operator_runtime",
        ),
        (
            "revoke_saved_event_review(uuid)",
            schema.REVOKE_GRANT,
            "gmi_operator_runtime",
        ),
        (
            "read_saved_event_review_input(uuid,text)",
            schema.READ_INPUT,
            "gmi_authenticated_runtime",
        ),
        (
            "read_saved_event_review_version(uuid,text)",
            schema.READ_VERSION,
            "gmi_authenticated_runtime",
        ),
        (
            "read_saved_event_review_status(uuid,text)",
            schema.READ_STATUS,
            "gmi_authenticated_runtime",
        ),
        ("saved_event_review_charge(jsonb)", guards.CHARGE, None),
        (
            "admit_saved_event_review(uuid,text,uuid,jsonb)",
            commands.ADMIT,
            "gmi_authenticated_runtime",
        ),
        (
            "record_saved_event_review(uuid,uuid,text,jsonb)",
            commands.RECORD,
            "gmi_authenticated_runtime",
        ),
        (
            "publish_saved_event_review(uuid,uuid,bytea)",
            commands.PUBLISH,
            "gmi_authenticated_runtime",
        ),
        ("saved_event_review_daily_guard()", guards.GUARD, None),
        ("retire_saved_event_review()", guards.RETIRE, None),
    ):
        connection.execute(text(definition))
        sql(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
        if role is not None:
            sql(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO {role}")
    for definition in helpers:
        connection.execute(text(definition))
    sql(
        "CREATE OR REPLACE FUNCTION gmi.security_contract_version() "
        "RETURNS text LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER "
        f"SET search_path=pg_catalog AS $c$ SELECT '{CONTRACT}'::text $c$;"
    )
    for trigger in ("saved_event_review_daily_guard()", "retire_saved_event_review()"):
        sql(f"GRANT EXECUTE ON FUNCTION gmi.{trigger} TO gmi_schema_owner")
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql(
        "CREATE TRIGGER saved_event_review_daily BEFORE INSERT OR UPDATE "
        "ON gmi.daily_product_attempts "
        "FOR EACH ROW WHEN (NEW.state->>'kind'='event_review') "
        "EXECUTE FUNCTION gmi.saved_event_review_daily_guard()"
    )
    sql(
        "CREATE TRIGGER saved_event_review_retirement AFTER UPDATE OF lifecycle_state "
        "ON gmi.automatic_reports "
        "FOR EACH ROW WHEN (OLD.lifecycle_state='active' "
        "AND NEW.lifecycle_state<>'active') "
        "EXECUTE FUNCTION gmi.retire_saved_event_review()"
    )
    sql(
        "CREATE TRIGGER saved_event_review_deletion AFTER DELETE "
        "ON gmi.automatic_reports "
        "FOR EACH ROW EXECUTE FUNCTION gmi.retire_saved_event_review()"
    )
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for trigger in ("saved_event_review_daily_guard()", "retire_saved_event_review()"):
        sql(f"REVOKE EXECUTE ON FUNCTION gmi.{trigger} FROM gmi_schema_owner")
    sql("RESET ROLE")
