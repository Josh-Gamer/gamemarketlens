"""SC66. Retain the full cost of a terminal, unusable web response at event review."""

# Fixed PostgreSQL catalog fragments are matched byte for byte.
# ruff: noqa: E501

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.event_source_isolation_catalog import CONTRACT
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.saved_review_budget_catalog import (
    CONTRACT as PREDECESSOR,
)
from game_market_intel.storage.postgresql.saved_review_budget_catalog import (
    admit_saved_review_budget_catalog,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

# All operands refer to the current validated journal. A timeout or ambiguous
# dispatch is never equivalent to a complete response with no accepted content.
_UNUSABLE = """v->>'state'='finished' AND v->>'failure'='web_response_invalid'
                    AND v->'snapshot'='null'::jsonb
                    AND v#>>'{observation,version}'='official-web-response-observation-v2'
                    AND v#>>'{observation,status_code}'='200'
                    AND v#>>'{observation,body_complete}'='true'
                    AND v#>>'{observation,receipt,usage,exceeds_credit_bound}' IS DISTINCT FROM 'true'
                    AND (v#>>'{observation,receipt,usage,reported_credits}' IS NULL
                        OR (v#>>'{observation,receipt,usage,reported_credits}')::numeric
                           <=(v#>>'{binding,supplier_quote,maximum_credits}')::numeric)"""


def event_input(definition: str) -> str:
    old = """IF v->>'snapshot' IS NULL OR v->>'failure' IS NOT NULL OR v->>'credits' IS NOT NULL
                   OR v#>>'{observation,receipt,request_id_status}' IS DISTINCT FROM 'reported'
                   OR v#>>'{observation,receipt,request_id}' IS NULL"""
    return replace_once(
        definition,
        old,
        f"""IF v->>'credits' IS NOT NULL OR NOT (
                    ({_UNUSABLE}) IS TRUE OR (
                    v->>'snapshot' IS NOT NULL AND v->>'failure' IS NULL
                    AND v#>>'{{observation,receipt,request_id_status}}'='reported'
                    AND v#>>'{{observation,receipt,request_id}}' IS NOT NULL) IS TRUE)""",
    )


def saved_metadata(definition: str) -> str:
    return replace_once(
        definition,
        "AND event.revision=4 AND event.action='project';",
        f"""AND event.revision=4 AND event.action=CASE
                        WHEN ({_UNUSABLE}) IS TRUE THEN 'fail' ELSE 'project' END;
            IF ({_UNUSABLE}) IS TRUE
                AND v#>>'{{observation,receipt,request_id_status}}' IS DISTINCT FROM 'reported' THEN
                proof:=proof||jsonb_build_object('log_lookup','unavailable');
            END IF;""",
    )


def handoff(definition: str) -> str:
    return replace_once(
        definition,
        "WHERE s ? 'reservation_at_review';",
        """WHERE s ? 'reservation_at_review'
                AND s#>>'{reservation_at_review,log_lookup}' IS DISTINCT FROM 'unavailable';""",
    )


def review_status(definition: str) -> str:
    # An owned, closed attempt and two explicitly untouched event stages are
    # affirmative evidence. A missing outcome alone cannot establish non-dispatch.
    definition = replace_once(
        definition,
        "RETURN (SELECT CASE WHEN s.payload",
        "RETURN COALESCE((SELECT CASE WHEN s.payload",
    )
    return replace_once(
        definition,
        "AND r.lifecycle_state='active');",
        """AND r.lifecycle_state='active'), (
        SELECT 'not_run' FROM gmi.news_collection_runs n
        JOIN gmi.daily_product_attempts a USING(owner_user_id,attempt_id)
        JOIN gmi.automatic_reports r USING(owner_user_id,report_id)
        WHERE n.owner_user_id=p_owner AND n.report_id=p_report AND r.lifecycle_state='active'
            AND n.state='known' AND n.closed_at IS NOT NULL
            AND a.state->>'closed_at' IS NOT NULL AND a.state->>'kind'='report'
            AND a.state->>'request_sha256'=n.request_sha256
            AND a.state#>>'{original,report_id}'=n.report_id
            AND a.state#>>'{original,content_sha256}'=n.original_sha256
            AND (SELECT array_agg(s->>'stage' ORDER BY s->>'stage')
                FROM jsonb_array_elements(a.state->'stages') s
                WHERE s->>'stage' IN ('news_research','news_review')
                    AND s->>'state'='cancelled' AND s->>'execution' IS NULL
                    AND s->>'claimed_at' IS NULL AND s->>'dispatched_at' IS NULL
                    AND s->>'late_invocation_observed_at' IS NULL AND s->>'actual_units' IS NULL
                )=ARRAY['news_research','news_review']
            AND NOT EXISTS(SELECT 1 FROM gmi.news_model_operations m
                WHERE (m.owner_user_id,m.attempt_id)=(n.owner_user_id,n.attempt_id))
            AND NOT EXISTS(SELECT 1 FROM gmi.saved_news_outcomes o
                WHERE (o.owner_user_id,o.report_id)=(n.owner_user_id,n.report_id))
        ));""",
    )


def install(connection: Connection) -> None:
    sql = connection.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    admit_saved_review_budget_catalog(connection)
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))
    if connection.scalar(
        text(
            "SELECT EXISTS(SELECT 1 FROM gmi.saved_event_reviews "
            "WHERE registered_at IS NOT NULL AND settled_at IS NULL AND abandonment IS NULL)"
        )
    ):
        raise ValueError(
            "An unsettled saved review requires recovery before migration."
        )
    changes = [
        transform(body(connection, signature))
        for signature, transform in (
            ("read_official_web_event_input_internal(uuid,uuid)", event_input),
            ("saved_event_web_metadata_internal(uuid,uuid)", saved_metadata),
            ("handoff_product_job_news(uuid,uuid)", handoff),
            ("read_saved_event_review_status(uuid,text)", review_status),
        )
    ]
    for signature in PASSWORD_HELPERS:
        changes.append(
            replace_once(
                body(connection, signature),
                f"gmi.security_contract_version()<>'{PREDECESSOR}'",
                f"gmi.security_contract_version()<>'{CONTRACT}'",
            )
        )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in changes:
        connection.execute(text(definition))
    sql(
        "CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text "
        "LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER SET search_path=pg_catalog "
        f"AS $c$ SELECT '{CONTRACT}'::text $c$;"
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")
    sql("RESET ROLE")
