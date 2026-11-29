"""Bind the existing four-decision window to the supplier observation on its ledger."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair import hollow_repair_manifest
from game_market_intel.storage.postgresql import hollow_repair_study_catalog as prior
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.postreview_upgrade import CONTROL
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v92-receipt-binding"


def install(connection: Connection) -> None:
    sql = connection.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    prior.admit_catalog(connection)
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
            f"SELECT EXISTS(SELECT FROM gmi.{table} WHERE stopped_at IS NULL OR "
            "(reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))"
        ).scalar_one():
            raise ValueError("Study has an open window or reservation.")
    if sql(
        "SELECT EXISTS(SELECT FROM gmi.paired_followup_cases WHERE ordinal >= 64)"
    ).scalar_one():
        raise ValueError("The supplemental window already has a record.")
    field = "receipt->'observation'->>'response_sha256'="
    definition = replace_once(
        body(connection, CONTROL),
        f"{field}'{hollow_repair_manifest.OBSERVATION}'",
        f"{field}'{hollow_repair_manifest.LEDGER_RESPONSE_SHA256}'",
    )
    definitions = [
        definition,
        *(
            replace_once(body(connection, signature), prior.CONTRACT, CONTRACT)
            for signature in (*PASSWORD_HELPERS, "security_contract_version()")
        ),
    ]
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for statement in definitions:
        sql(statement, execution_options={"no_parameters": True})
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
