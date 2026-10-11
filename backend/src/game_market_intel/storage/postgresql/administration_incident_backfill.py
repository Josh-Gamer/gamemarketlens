"""Migration-only history projection; no source records or charges are changed.

The enclosing successor owns closed/drained admission and transaction timeout.
Temporary schema-owner SELECT policies are removed in the same transaction.
No new callable function or runtime capability survives this backfill.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

# Exact SQL remains reviewed with the successor migration.
# ruff: noqa: E501
SOURCES = (
    "daily_product_events",
    "daily_product_operations",
    "model_risk_isolations",
    "model_recovery_jobs",
    "model_recovery_checks",
    "model_cost_recoveries",
)
APPEND = "append_administration_incident(uuid,text,uuid,text,text,text,timestamp with time zone,jsonb)"

PRODUCTS = """
DO $backfill$
DECLARE row_value record; event_name text;
BEGIN
    FOR row_value IN
        WITH failed AS (
            SELECT owner_user_id,attempt_id,min(revision) first_revision
            FROM gmi.daily_product_events
            WHERE state->>'closed_at' IS NOT NULL AND state->>'result' IS NULL
            GROUP BY owner_user_id,attempt_id
        )
        SELECT e.owner_user_id,e.attempt_id,e.revision,e.occurred_at,
            e.owner_user_id::text || '/' || e.attempt_id::text || '/' || e.revision::text source_key,
            jsonb_build_object(
                'product_kind',e.state->>'kind','action',e.action,
                'closed',e.state->>'closed_at' IS NOT NULL,
                'complete_saved',e.state->>'result' IS NOT NULL,
                'original_saved',e.state->>'original' IS NOT NULL,
                'held_units',coalesce(sum(CASE WHEN s->>'state' IN (
                    'planned','claimed','dispatched','uncertain','unconfirmed')
                    THEN (s->>'reserved_units')::bigint ELSE 0 END),0),
                'actual_units',coalesce(sum((s->>'actual_units')::bigint),0),
                'unknown_stages',count(*) FILTER(WHERE s->>'state' IN ('uncertain','unconfirmed')),
                'dispatched_stages',count(*) FILTER(WHERE s->>'dispatched_at' IS NOT NULL
                    OR s->>'late_invocation_observed_at' IS NOT NULL)) facts
        FROM gmi.daily_product_events e JOIN failed f USING(owner_user_id,attempt_id)
        CROSS JOIN LATERAL jsonb_array_elements(e.state->'stages') s
        WHERE e.revision>=f.first_revision
        GROUP BY e.owner_user_id,e.attempt_id,e.revision,e.occurred_at,e.state,e.action
        ORDER BY e.owner_user_id,e.attempt_id,e.revision
    LOOP
        SELECT event INTO event_name FROM gmi.administration_incident_events
            WHERE source='product' AND source_key=row_value.source_key;
        IF NOT FOUND THEN
            event_name:=CASE WHEN EXISTS(SELECT 1 FROM gmi.administration_incidents
                WHERE owner_user_id=row_value.owner_user_id AND scope='product'
                    AND subject_id=row_value.attempt_id)
                THEN 'product_updated' ELSE 'product_stopped' END;
        END IF;
        PERFORM gmi.append_administration_incident(row_value.owner_user_id,'product',
            row_value.attempt_id,'product',row_value.source_key,event_name,
            row_value.occurred_at,row_value.facts);
    END LOOP;
END $backfill$;
"""

OPERATIONS = """
DO $backfill$
DECLARE r record;
BEGIN
    FOR r IN
        WITH events AS (
            SELECT i.owner_user_id,i.kind,i.operation_id,'isolation' source,
                i.kind || '/' || i.operation_id::text || '/' || event_name source_key,
                event_name,occurred_at,jsonb_build_object(
                    'held_at_isolation',i.held_units,'isolated_at',i.isolated_at,
                    'remote_status_known_at',CASE WHEN event_name='remote_status_known'
                        THEN i.resolved_at ELSE NULL END) facts
            FROM gmi.model_risk_isolations i CROSS JOIN LATERAL (
                VALUES('execution_isolated',i.isolated_at),
                      ('remote_status_known',i.resolved_at)
            ) x(event_name,occurred_at) WHERE occurred_at IS NOT NULL
            UNION ALL
            SELECT j.owner_user_id,j.kind,j.operation_id,'verification',c.lease_id::text,
                'verification_finished',c.finished_at,jsonb_build_object(
                    'stage',c.stage,'attempt',c.attempt,'issued_at',c.issued_at,
                    'outcome',CASE WHEN c.result->>'result' IN (
                        'terminal_usage','terminal_usage_missing','pending','binding_mismatch',
                        'not_found','transport_unavailable','invalid_response','local_deadline')
                        THEN c.result->>'result' ELSE 'unverified' END)
            FROM gmi.model_recovery_checks c JOIN gmi.model_recovery_jobs j
                USING(kind,operation_id,stage) WHERE c.finished_at IS NOT NULL
            UNION ALL
            SELECT owner_user_id,kind,operation_id,'settlement',
                kind || '/' || operation_id::text || '/' || stage,
                'cost_settled',recovered_at,jsonb_build_object(
                    'stage',stage,'actual_units',settled_usd_nano,'released_units',released_units)
            FROM gmi.model_cost_recoveries
        )
        SELECT e.owner_user_id,coalesce(o.attempt_id,e.operation_id) subject_id,
            CASE WHEN o.attempt_id IS NULL THEN e.kind ELSE 'product' END scope,
            e.source,e.source_key,e.event_name,e.occurred_at,
            e.facts || jsonb_build_object('operation_kind',e.kind,'operation_id',e.operation_id) facts
        FROM events e LEFT JOIN gmi.daily_product_operations o
            ON o.owner_user_id=e.owner_user_id AND o.kind=e.kind AND o.operation_id=e.operation_id
        ORDER BY e.owner_user_id,subject_id,e.occurred_at,e.source_key
    LOOP
        PERFORM gmi.append_administration_incident(r.owner_user_id,r.scope,r.subject_id,
            r.source,r.source_key,r.event_name,r.occurred_at,r.facts);
    END LOOP;
END $backfill$;
"""

# Jobs hold current state, not a complete transition journal. Record one explicit
# observation, never invent when earlier recovery transitions happened.
RECOVERY_SNAPSHOTS = """
DO $backfill$
DECLARE r record;
BEGIN
    FOR r IN
        SELECT j.owner_user_id,coalesce(o.attempt_id,j.operation_id) subject_id,
            CASE WHEN o.attempt_id IS NULL THEN j.kind ELSE 'product' END scope,
            'history/' || j.kind || '/' || j.operation_id::text || '/' || j.stage source_key,
            jsonb_build_object('operation_kind',j.kind,'operation_id',j.operation_id,
                'stage',j.stage,'state',j.state,'attempts',j.attempts,'held_units',j.held_units,
                'next_at',j.next_at,'deadline',j.deadline,'provisioned_units',j.provisioned_units,
                'settled_at',j.settled_at) facts
        FROM gmi.model_recovery_jobs j LEFT JOIN gmi.daily_product_operations o
            ON o.owner_user_id=j.owner_user_id AND o.kind=j.kind AND o.operation_id=j.operation_id
        WHERE NOT EXISTS(SELECT 1 FROM gmi.administration_incident_events e
            WHERE e.source='recovery' AND (
                e.source_key='history/' || j.kind || '/' || j.operation_id::text || '/' || j.stage
                OR e.source_key LIKE j.kind || '/' || j.operation_id::text || '/' || j.stage || '/%'))
        ORDER BY j.owner_user_id,j.operation_id,j.stage
    LOOP
        PERFORM gmi.append_administration_incident(r.owner_user_id,r.scope,r.subject_id,
            'recovery',r.source_key,'recovery_snapshot',statement_timestamp(),r.facts);
    END LOOP;
END $backfill$;
"""


def backfill(connection: Connection) -> None:
    """Append from existing records inside the migration transaction; never commit."""
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    for table in (
        *SOURCES,
        "administration_incidents",
        "administration_incident_events",
    ):
        connection.execute(
            text(
                f"CREATE POLICY administration_backfill_read ON gmi.{table} "
                "FOR SELECT TO gmi_schema_owner USING(true)"
            )
        )
    connection.execute(text("SET LOCAL ROLE gmi_operator_function_owner"))
    connection.execute(
        text(f"GRANT EXECUTE ON FUNCTION gmi.{APPEND} TO gmi_schema_owner")
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    for statement in (PRODUCTS, OPERATIONS, RECOVERY_SNAPSHOTS):
        connection.execute(text(statement))
    connection.execute(text("SET LOCAL ROLE gmi_operator_function_owner"))
    connection.execute(
        text(f"REVOKE EXECUTE ON FUNCTION gmi.{APPEND} FROM gmi_schema_owner")
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    for table in (
        *SOURCES,
        "administration_incidents",
        "administration_incident_events",
    ):
        connection.execute(
            text(f"DROP POLICY administration_backfill_read ON gmi.{table}")
        )
