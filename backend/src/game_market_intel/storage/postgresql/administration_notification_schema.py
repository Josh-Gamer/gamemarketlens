"""Meaningful notification projection; the complete incident timeline is retained.

This successor addition is not installed by importing the module. The migration
must backfill and freeze the complete successor catalog before runtime adoption.
"""

# PostgreSQL is reviewed literally and admitted by the successor catalog.
# ruff: noqa: E501

TABLE = "administration_notifications"
DDL = """
CREATE TABLE gmi.administration_notifications (
    incident_id uuid NOT NULL,
    notification_key text NOT NULL CHECK(length(notification_key) BETWEEN 1 AND 180),
    revision bigint NOT NULL CHECK(revision>0),
    kind text NOT NULL CHECK(kind IN ('fault','risk','outcome')),
    PRIMARY KEY(incident_id,notification_key),
    FOREIGN KEY(incident_id,revision)
        REFERENCES gmi.administration_incident_events(incident_id,revision)
);
CREATE INDEX administration_notifications_latest
    ON gmi.administration_notifications(incident_id,revision DESC,kind);
"""

CUE = """
CREATE FUNCTION gmi.administration_notification_cues(p_event text,p_facts jsonb)
RETURNS TABLE(notification_key text,kind text)
LANGUAGE sql IMMUTABLE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $notice$
WITH subject AS (
    SELECT (p_facts->>'operation_kind') || '/' ||
        (p_facts->>'operation_id') AS operation,
        (p_facts->>'operation_kind') || '/' || (p_facts->>'operation_id') ||
        '/' || (p_facts->>'stage') AS stage
)
-- Semantic keys deliberately coalesce different journal representations of the
-- same result. A later independent operation/stage has its own key.
SELECT 'product:failure','fault'
WHERE p_event='product_stopped'
    OR (p_event='product_updated' AND p_facts->'closed'='true'::jsonb
        AND p_facts->'complete_saved'='false'::jsonb)
UNION ALL
SELECT 'product:complete','outcome'
WHERE p_event='product_updated' AND p_facts->'complete_saved'='true'::jsonb
UNION ALL
SELECT 'product:original','outcome'
WHERE p_event='product_updated' AND p_facts->'original_saved'='true'::jsonb
    AND p_facts->'complete_saved'='false'::jsonb
UNION ALL
SELECT operation || ':isolated','fault' FROM subject
WHERE p_event='execution_isolated'
UNION ALL
-- Terminal remote execution does not assert terminal or zero monetary cost.
SELECT operation || ':remote-known','outcome' FROM subject
WHERE p_event='remote_status_known'
UNION ALL
SELECT stage || ':risk-retained','risk' FROM subject
WHERE p_event='recovery_provisioned'
    OR (p_event='recovery_snapshot' AND p_facts->>'state'='provisioned')
UNION ALL
SELECT stage || ':settled','outcome' FROM subject
WHERE p_event IN ('cost_settled','recovery_settled')
    OR (p_event='recovery_snapshot' AND p_facts->>'state'='settled')
UNION ALL
SELECT stage || ':binding-mismatch','risk' FROM subject
WHERE p_event='verification_finished' AND p_facts->>'outcome'='binding_mismatch'
UNION ALL
SELECT stage || ':usage-missing','risk' FROM subject
WHERE p_event='verification_finished' AND p_facts->>'outcome'='terminal_usage_missing';
-- Waiting, leasing, pending/transport checks and ordinary product progress have
-- no cue. Verified usage alone is not a settlement; the ledger result notifies.
$notice$;
"""

PROJECT = """
CREATE FUNCTION gmi.project_administration_notification() RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $notice$
BEGIN
    -- The source transaction already holds this incident's append lock. No
    -- account, cost, operation or execution lock is introduced here.
    INSERT INTO gmi.administration_notifications(
        incident_id,notification_key,revision,kind)
    SELECT NEW.incident_id,c.notification_key,NEW.revision,c.kind
    FROM gmi.administration_notification_cues(NEW.event,NEW.facts) c
    ON CONFLICT(incident_id,notification_key) DO NOTHING;
    RETURN NEW;
END $notice$;
"""

BACKFILL = """
INSERT INTO gmi.administration_notifications(
    incident_id,notification_key,revision,kind)
SELECT DISTINCT ON(e.incident_id,c.notification_key)
    e.incident_id,c.notification_key,e.revision,c.kind
FROM gmi.administration_incident_events e
CROSS JOIN LATERAL gmi.administration_notification_cues(e.event,e.facts) c
ORDER BY e.incident_id,c.notification_key,e.revision;
"""

TRIGGER = """
CREATE TRIGGER administration_notification_projection
AFTER INSERT ON gmi.administration_incident_events
FOR EACH ROW EXECUTE FUNCTION gmi.project_administration_notification();
"""

FUNCTIONS = (
    ("administration_notification_cues(text,jsonb)", CUE, False),
    ("project_administration_notification()", PROJECT, False),
)
