"""SC126. Add empty, independently authorized comparison windows."""

# ruff: noqa: E501
from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import coverage_editions_catalog as prior
from game_market_intel.storage.postgresql import (
    evaluation_actions,
    evaluation_admission,
    evaluation_contacts,
    evaluation_enrollment,
    evaluation_gateway,
    evaluation_journal,
    evaluation_lane,
    evaluation_ledger,
    evaluation_schedule,
    evaluation_snapshot,
    evaluation_source_journal,
    evaluation_supply,
)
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

CONTRACT = "gml-security-v126-controlled-pairs"


def install(c: Connection) -> None:
    """Caller owns the transaction. Keep old charges, grants and windows intact."""
    sql = c.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    prior.admit_catalog(c)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for guard in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        c.execute(text(guard))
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
        "SELECT EXISTS (SELECT FROM gmi.paired_followup_cases WHERE (reading_claims ? 'opened' AND NOT reading_claims ? 'stopped') OR (replacement_reading ? 'opened' AND NOT replacement_reading ? 'stopped'))"
    ).scalar_one():
        raise ValueError("A reading window is open.")
    definitions = [
        replace_once(body(c, sig), prior.CONTRACT, CONTRACT)
        for sig in (*PASSWORD_HELPERS, "security_contract_version()")
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql(
        "ALTER TABLE gmi.model_queue DROP CONSTRAINT model_queue_kind_check,"
        " ADD CONSTRAINT model_queue_kind_check CHECK(kind IN"
        " ('research','translation','strategy','news','experiment'))"
    )
    for part in (
        evaluation_source_journal.definitions,
        evaluation_ledger.definitions,
        evaluation_admission.definitions,
        evaluation_lane.definitions,
        evaluation_journal.definitions,
        evaluation_actions.definitions,
        evaluation_contacts.definitions,
        evaluation_snapshot.definitions,
        evaluation_enrollment.storage,
        evaluation_supply.definitions,
    ):
        sql(part(), execution_options={"no_parameters": True})
    evaluation_schedule.constraints(c)
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for ddl in (
        evaluation_gateway.definitions(),
        evaluation_enrollment.gate(),
        evaluation_supply.gateway(),
        *evaluation_schedule.definitions(c),
        *definitions,
    ):
        sql(ddl, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
