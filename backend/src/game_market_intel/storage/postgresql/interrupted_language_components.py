"""Install report-stage recovery on an independently verified SC68 catalog."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    event_review_interruption as proof,
)
from game_market_intel.storage.postgresql import (
    interrupted_language_phases as phases,
)
from game_market_intel.storage.postgresql import (
    interrupted_language_resume as resume,
)
from game_market_intel.storage.postgresql import root_extraction_inputs_schema as inputs
from game_market_intel.storage.postgresql import root_reservation_handoff as handoff
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.historical_search_catalog import (
    CONTRACT as PREDECESSOR,
)
from game_market_intel.storage.postgresql.historical_search_catalog import (
    admit_historical_search_catalog,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.report_stage_recovery_catalog import CONTRACT
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

TRANSFORMS = {
    "record_model_execution(uuid,text,uuid,text,jsonb,jsonb)": proof.record,
    "product_job_news_reference(gmi.product_jobs,timestamp with time zone)": (
        phases.news_reference
    ),
    "product_job_strategy_reference(gmi.product_jobs,timestamp with time zone)": (
        phases.strategy_reference
    ),
    "validate_product_job_checkpoint(gmi.product_jobs,bytea)": (
        phases.validate_checkpoint
    ),
    "handoff_product_job_news(uuid,uuid)": phases.handoff_news,
    "product_job_transition_guard()": phases.transition_guard,
    "require_product_job_model_phase(uuid,uuid,text)": phases.require_model_phase,
    "daily_product_operation(uuid,uuid,text,text,uuid,boolean)": resume.daily_operation,
    "product_job_resumable(gmi.product_jobs)": lambda sql: handoff.resume(
        resume.resumable(sql)
    ),
    "reconcile_product_jobs()": handoff.reconcile,
    "cancel_product_job(uuid,uuid)": handoff.cancel,
    "reap_model_queue()": handoff.reap,
    "research_cost_command(uuid,uuid,text,text,jsonb,bigint)": handoff.operation,
}


SCHEMA_GUARD = "daily_product_attempt_immutable()"


def install_components(connection: Connection) -> None:
    sql = connection.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    admit_historical_search_catalog(connection)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))
    if connection.scalar(
        text(
            "SELECT EXISTS(SELECT 1 FROM gmi.saved_event_reviews WHERE registered_at "
            "IS NOT NULL AND settled_at IS NULL AND abandonment IS NULL)"
        )
    ):
        raise ValueError("An unsettled saved review must be resolved before migration.")
    definitions = [
        transform(body(connection, sig)) for sig, transform in TRANSFORMS.items()
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql(proof.DDL)
    sql(inputs.DDL)
    guard = body(connection, SCHEMA_GUARD)
    connection.execute(text(resume.immutable_attempt(guard)))
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.execute(text(handoff.ELIGIBLE))
    sql(
        "REVOKE ALL ON FUNCTION gmi.root_reservation_available"
        "(gmi.product_jobs,timestamptz) FROM PUBLIC"
    )
    connection.execute(text(handoff.PARK))
    sql("REVOKE ALL ON FUNCTION gmi.park_root_reservation(uuid,uuid,uuid) FROM PUBLIC")
    sql(
        "GRANT EXECUTE ON FUNCTION gmi.park_root_reservation(uuid,uuid,uuid) "
        "TO gmi_authenticated_runtime"
    )
    sql(inputs.CLEAN)
    connection.execute(text(inputs.ACCESS))
    sql("REVOKE ALL ON FUNCTION gmi.clear_product_root_inputs() FROM PUBLIC")
    sql("GRANT EXECUTE ON FUNCTION gmi.clear_product_root_inputs() TO gmi_schema_owner")
    sql(f"REVOKE ALL ON FUNCTION gmi.{inputs.SIGNATURE} FROM PUBLIC")
    sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{inputs.SIGNATURE} TO gmi_authenticated_runtime"
    )
    connection.execute(text(proof.REFERENCE))
    sql(f"REVOKE ALL ON FUNCTION gmi.{proof.REFERENCE_SIGNATURE} FROM PUBLIC")
    for sig in PASSWORD_HELPERS:
        definitions.append(
            replace_once(
                body(connection, sig),
                f"gmi.security_contract_version()<>'{PREDECESSOR}'",
                f"gmi.security_contract_version()<>'{CONTRACT}'",
            )
        )
    for definition in definitions:
        connection.execute(text(definition))
    sql(
        "CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text "
        "LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER "
        "SET search_path=pg_catalog "
        f"AS $c$ SELECT '{CONTRACT}'::text $c$;"
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql(inputs.TRIGGER)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql(
        "REVOKE EXECUTE ON FUNCTION gmi.clear_product_root_inputs() "
        "FROM gmi_schema_owner"
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
