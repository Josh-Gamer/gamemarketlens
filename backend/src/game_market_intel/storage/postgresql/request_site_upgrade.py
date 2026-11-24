"""Install request-bound site claims without enabling a policy or making a request."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import request_site_replay as replay
from game_market_intel.storage.postgresql import request_site_schedule as schedule
from game_market_intel.storage.postgresql import request_site_schema as schema
from game_market_intel.storage.postgresql import verified_site_catalog as before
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

CONTRACT = schema.CONTRACT
REVISION = schema.REVISION
SELECT_SITE = "derive_selected_site_search(bytea,timestamp with time zone,jsonb)"
TRANSFORMS = {
    "official_web_policy_reservations(jsonb)": replay.reservations,
    "read_automatic_news_input(uuid,uuid,text)": replay.read_news,
    SELECT_SITE: replay.source_selector,
    "require_official_web_registration_internal(uuid,bytea)": replay.scoped,
    "read_event_model_input_internal(uuid,uuid,integer)": replay.scoped,
    "read_event_accounting_input_internal(uuid,uuid,integer)": replay.scoped,
    "read_completed_event_model_input_internal(uuid,uuid)": replay.scoped,
    "read_event_absence_input_internal(uuid,uuid)": replay.scoped,
    "require_product_job_source(uuid,uuid,text)": schedule.source,
    "source_parent_deadline(uuid,uuid,text)": schedule.parent,
    "source_turn_command(uuid,uuid,uuid,text,text,text,text,integer)": schedule.command,
}


def install(connection: Connection) -> None:
    sql = connection.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    before.admit_catalog(connection)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))
    if connection.scalar(
        text(
            "SELECT EXISTS(SELECT 1 FROM gmi.saved_event_reviews WHERE "
            "registered_at IS NOT NULL AND settled_at IS NULL AND abandonment IS NULL)"
        )
    ):
        raise ValueError(
            "An unsettled saved review requires recovery before migration."
        )
    definitions = [change(body(connection, sig)) for sig, change in TRANSFORMS.items()]
    for signature in PASSWORD_HELPERS:
        definitions.append(
            replace_once(
                body(connection, signature),
                f"gmi.security_contract_version()<>'{before.CONTRACT}'",
                f"gmi.security_contract_version()<>'{CONTRACT}'",
            )
        )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql(schema.TABLE_SQL)
    sql(schedule.DDL)
    sql("ALTER TABLE gmi.request_site_checks ENABLE ROW LEVEL SECURITY")
    sql("ALTER TABLE gmi.request_site_checks FORCE ROW LEVEL SECURITY")
    sql("REVOKE ALL ON gmi.request_site_checks FROM PUBLIC")
    sql(
        "GRANT SELECT,INSERT,UPDATE ON gmi.request_site_checks "
        "TO gmi_auth_function_owner"
    )
    sql(
        "CREATE POLICY site_check_internal ON gmi.request_site_checks "
        "TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
    )
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql(schema.COMMAND_SQL, execution_options={"no_parameters": True})
    sql(f"REVOKE ALL ON FUNCTION gmi.{schema.COMMAND} FROM PUBLIC")
    sql(f"GRANT EXECUTE ON FUNCTION gmi.{schema.COMMAND} TO gmi_authenticated_runtime")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql(
        "CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text "
        "LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER "
        "SET search_path=pg_catalog "
        f"AS $c$ SELECT '{CONTRACT}'::text $c$;"
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
