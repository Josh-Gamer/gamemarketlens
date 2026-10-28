"""Append saved-output corrections without changing historical source journals.

Migration-only, with temporary schema-owner read policies. No runtime callable
interface or additional persistent grant is created; the enclosing migration
owns exact predecessor admission, quiescence, catalog and atomic commit.
"""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_incident_backfill import (
    APPEND,
)
from game_market_intel.storage.postgresql.administration_product_outcome_schema import (
    READING_OUTCOME,
)

# Exact migration SQL is reviewed and exercised against native PostgreSQL.
# ruff: noqa: E501
TABLES = (
    "daily_product_attempts",
    "daily_product_events",
    "administration_incidents",
    "administration_incident_events",
)

CORRECT = (
    """
DO $reading_outcome$
DECLARE item record; facts jsonb; outcome text;
BEGIN
    FOR item IN
        SELECT a.owner_user_id,a.attempt_id,a.revision,a.state,
            e.action,e.occurred_at,e.state AS event_state
        FROM gmi.daily_product_attempts a
        JOIN gmi.administration_incidents i ON i.owner_user_id=a.owner_user_id
            AND i.scope='product' AND i.subject_id=a.attempt_id
        LEFT JOIN gmi.daily_product_events e ON e.owner_user_id=a.owner_user_id
            AND e.attempt_id=a.attempt_id AND e.revision=a.revision
        WHERE a.state->>'closed_at' IS NOT NULL
            AND a.state->>'original' IS NOT NULL AND a.state->>'result' IS NULL
        ORDER BY a.owner_user_id,a.attempt_id
    LOOP
        SELECT """
    + READING_OUTCOME
    + """ INTO outcome FROM jsonb_array_elements(item.state->'stages') s;
        -- A financial reconciliation cannot retrospectively establish output.
        IF outcome IS DISTINCT FROM 'outputs_received' THEN CONTINUE; END IF;
        IF item.event_state IS DISTINCT FROM item.state THEN
            RAISE EXCEPTION 'Product reading-outcome journal mismatch.';
        END IF;
        -- New trigger projections already express this outcome. Preserve their
        -- exact event and read marker rather than adding a second notification.
        IF EXISTS(
            SELECT 1 FROM (
                SELECT e.facts FROM gmi.administration_incident_events e
                JOIN gmi.administration_incidents i USING(incident_id)
                WHERE i.owner_user_id=item.owner_user_id AND i.scope='product'
                    AND i.subject_id=item.attempt_id AND e.source='product'
                ORDER BY e.revision DESC LIMIT 1
            ) latest WHERE latest.facts->>'reading_outcome'='outputs_received'
        ) THEN CONTINUE; END IF;
        SELECT jsonb_build_object(
            'product_kind',item.state->>'kind','action',item.action,
            'closed',true,'complete_saved',false,'original_saved',true,
            'held_units',coalesce(sum(CASE WHEN s->>'state' IN (
                'planned','claimed','dispatched','uncertain','unconfirmed')
                THEN (s->>'reserved_units')::bigint ELSE 0 END),0),
            'actual_units',coalesce(sum((s->>'actual_units')::bigint),0),
            'unknown_stages',count(*) FILTER(WHERE s->>'state' IN ('uncertain','unconfirmed')),
            'dispatched_stages',count(*) FILTER(WHERE s->>'dispatched_at' IS NOT NULL
                OR s->>'late_invocation_observed_at' IS NOT NULL),
            'reading_outcome',outcome)
        INTO facts FROM jsonb_array_elements(item.state->'stages') s;
        PERFORM gmi.append_administration_incident(item.owner_user_id,'product',
            item.attempt_id,'product','reading-outcome/v1/' || item.owner_user_id::text
                || '/' || item.attempt_id::text || '/' || item.revision::text,
            'product_updated',item.occurred_at,facts);
    END LOOP;
END $reading_outcome$;
"""
)


def correct_history(connection: Connection) -> None:
    """Append verified corrections; caller owns the transaction and final gate."""
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    for table in TABLES:
        connection.exec_driver_sql(
            f"CREATE POLICY product_outcome_backfill_read ON gmi.{table} "
            "FOR SELECT TO gmi_schema_owner USING(true)"
        )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_operator_function_owner")
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{APPEND} TO gmi_schema_owner"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(CORRECT)
    connection.exec_driver_sql("SET LOCAL ROLE gmi_operator_function_owner")
    connection.exec_driver_sql(
        f"REVOKE EXECUTE ON FUNCTION gmi.{APPEND} FROM gmi_schema_owner"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    for table in TABLES:
        connection.exec_driver_sql(
            f"DROP POLICY product_outcome_backfill_read ON gmi.{table}"
        )
