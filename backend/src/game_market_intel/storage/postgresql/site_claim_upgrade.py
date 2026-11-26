"""Select the official-site job before invoking its throwing execution guard."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    formal_price_refresh_catalog as previous,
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

CONTRACT = "gml-security-v78-site-claim-binding"
SOURCE = "require_product_job_source(uuid,uuid,text)"


def bind_claim(definition: str) -> str:
    # The guard raises for an expired or unrelated job. A join predicate can
    # reach it before the planner has matched the claim to the current request.
    definition = replace_once(
        definition,
        "SELECT 1 FROM gmi.request_site_checks k JOIN gmi.product_jobs j",
        "WITH claimed AS MATERIALIZED ("
        "SELECT j AS job FROM gmi.request_site_checks k JOIN gmi.product_jobs j",
    )
    return replace_once(
        definition,
        "AND gmi.require_product_job_source_phase(j,'research') IS TRUE)",
        ") SELECT 1 FROM claimed "
        "WHERE gmi.require_product_job_source_phase(claimed.job,'research') IS TRUE)",
    )


def bind_reservation(definition: str) -> str:
    # The fee function already locks execution and loads this operation by kind
    # and ID. Its modern and legacy branches each recapture the fresh input
    # under that lock. The generic operation guard recaptures it a second time.
    return replace_once(
        definition,
        "       OR gmi.require_product_job_operation(p_owner,'news',p_operation,true)"
        " IS DISTINCT FROM true",
        "       OR linked.operation_id IS DISTINCT FROM p_operation\n"
        "       OR linked.attempt_id IS NULL\n"
        "       OR gmi.require_product_job_model_phase("
        "p_owner,linked.attempt_id,'news') IS DISTINCT FROM true",
    )


def install(connection: Connection) -> None:
    """Install the claim and lock-order fixes on the admitted predecessor."""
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
        text("""
            SELECT EXISTS (SELECT FROM gmi.saved_event_reviews
                             WHERE registered_at IS NOT NULL AND settled_at IS NULL
                               AND abandonment IS NULL)
                OR EXISTS (SELECT FROM gmi.paired_followup_cases
                            WHERE stopped_at IS NULL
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
    # News publication takes the configuration lock before shared money and owner.
    # Official-web registration must use that order before its nested job check.
    registration = body(
        connection, "require_official_web_registration_internal(uuid,bytea)"
    )
    definitions = [
        bind_claim(body(connection, SOURCE)),
        bind_reservation(body(connection, "reserve_news_models(uuid,uuid,bytea)")),
        replace_once(
            registration,
            "    PERFORM gmi.password_policy_lock();\n"
            "    PERFORM gmi.lock_official_web_money_internal(p_owner);",
            "    PERFORM gmi.password_policy_lock();\n"
            "    PERFORM pg_advisory_xact_lock(18413,14);\n"
            "    PERFORM gmi.lock_official_web_money_internal(p_owner);",
        ),
    ]
    for signature in PASSWORD_HELPERS:
        definitions.append(
            replace_once(
                body(connection, signature),
                f"gmi.security_contract_version()<>'{previous.CONTRACT}'",
                f"gmi.security_contract_version()<>'{CONTRACT}'",
            )
        )
    sql("SET LOCAL ROLE gmi_operator_function_owner")
    if connection.scalar(
        text(
            "SELECT EXISTS (SELECT FROM gmi.price_refresh "
            "WHERE state IN ('waiting','sent_unconfirmed','received'))"
        )
    ):
        raise ValueError("An existing price update still requires recovery.")
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        sql(definition, execution_options={"no_parameters": True})
    sql(
        "CREATE OR REPLACE FUNCTION gmi.security_contract_version() "
        "RETURNS text LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER "
        "SET search_path=pg_catalog AS $contract$ "
        f"SELECT '{CONTRACT}'::text $contract$;"
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
