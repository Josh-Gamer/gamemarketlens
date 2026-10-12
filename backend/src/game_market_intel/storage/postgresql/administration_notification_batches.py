"""Atomic personal read batches with frozen observations and replay receipts."""

# Reviewed SQL is frozen by the successor catalog.
# ruff: noqa: E501
TABLE = "administration_notification_batches"
DDL = """
CREATE TABLE gmi.administration_notification_batches (
    snapshot_id uuid PRIMARY KEY,
    actor_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    grant_revision integer NOT NULL CHECK(grant_revision>0),
    scope text NOT NULL CHECK(scope IN ('page','all')),
    observed_at timestamptz NOT NULL CHECK(isfinite(observed_at)),
    expires_at timestamptz NOT NULL CHECK(expires_at=observed_at+interval '5 minutes'),
    items jsonb NOT NULL CHECK(jsonb_typeof(items)='array'
        AND jsonb_array_length(items)<=5000 AND octet_length(items::text)<=1500000),
    item_count integer NOT NULL CHECK(item_count=jsonb_array_length(items)
        AND (scope<>'page' OR item_count BETWEEN 1 AND 10)),
    apply_request_id uuid UNIQUE,
    acknowledged_at timestamptz CHECK(isfinite(acknowledged_at)
        AND acknowledged_at>=observed_at AND acknowledged_at<expires_at),
    CHECK((apply_request_id IS NULL)=(acknowledged_at IS NULL))
);
CREATE INDEX administration_notification_batches_actor
    ON gmi.administration_notification_batches(actor_user_id,observed_at,snapshot_id);
"""

STATUS = """
CREATE FUNCTION gmi.administration_notification_batch_status(
    p_actor uuid,p_snapshot uuid,p_grant integer,p_now timestamptz
) RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $batch$
DECLARE item gmi.administration_notification_batches%ROWTYPE;
BEGIN
    SELECT * INTO item FROM gmi.administration_notification_batches
        WHERE snapshot_id=p_snapshot AND actor_user_id=p_actor AND grant_revision=p_grant;
    IF NOT FOUND THEN RAISE EXCEPTION 'Notification batch unavailable.'; END IF;
    RETURN jsonb_build_object('observed_at',p_now,
        'snapshot',jsonb_build_object('snapshot_id',item.snapshot_id,'scope',item.scope,
            'observed_at',item.observed_at,'expires_at',item.expires_at,
            'item_count',item.item_count),
        'state',CASE WHEN item.acknowledged_at IS NOT NULL THEN 'applied'
            WHEN p_now>=item.expires_at THEN 'expired' ELSE 'ready' END,
        'receipt',CASE WHEN item.acknowledged_at IS NOT NULL THEN jsonb_build_object(
            'snapshot_id',item.snapshot_id,'request_id',item.apply_request_id,
            'acknowledged_at',item.acknowledged_at,'acknowledged_count',item.item_count)
            ELSE NULL END);
END $batch$;
"""

READ = """
CREATE FUNCTION gmi.read_administration_notification_batch(p_actor uuid,p_snapshot uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $batch$
DECLARE authority gmi.administration_grants%ROWTYPE;
BEGIN
    authority:=gmi.administration_guard(p_actor,'observe');
    RETURN gmi.administration_notification_batch_status(
        p_actor,p_snapshot,authority.revision,clock_timestamp());
END $batch$;
"""

PREPARE = """
CREATE FUNCTION gmi.prepare_administration_notification_batch(
    p_actor uuid,p_request uuid,p_scope text,p_items jsonb
) RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $batch$
DECLARE authority gmi.administration_grants%ROWTYPE; observed timestamptz;
    captured jsonb; item jsonb; current_state jsonb; latest jsonb;
    identifiers uuid[]; incident uuid; observed_revision bigint; notice bigint; mask integer;
BEGIN
    authority:=gmi.administration_guard(p_actor,'observe');
    IF p_scope IS NULL OR p_scope NOT IN ('page','all') OR p_items IS NULL
        OR jsonb_typeof(p_items)<>'array' OR jsonb_array_length(p_items)>10
        OR (p_scope='page')<>(jsonb_array_length(p_items)>0)
    THEN RAISE EXCEPTION 'Notification batch selection invalid.'; END IF;
    -- One request UUID owns one exact capture. A replay returns that capture,
    -- including an old applied receipt, never a newly observed "all".
    IF NOT gmi.administration_record(p_request,p_actor,'notifications_captured',
        jsonb_build_object('scope',p_scope,'items',p_items,'grant_revision',authority.revision))
    THEN
        RETURN gmi.administration_notification_batch_status(
            p_actor,p_request,authority.revision,clock_timestamp());
    END IF;
    IF p_scope='page' THEN
        identifiers:=ARRAY[]::uuid[];
        FOR item IN SELECT value FROM jsonb_array_elements(p_items) LOOP
            IF jsonb_typeof(item)<>'object'
                OR (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(item) key)
                    IS DISTINCT FROM ARRAY['attention_mask','incident_id','notification_kind',
                        'notification_revision','revision']::text[]
                OR jsonb_typeof(item->'incident_id')<>'string'
                OR coalesce(item->>'revision','') !~ '^[1-9][0-9]*$'
                OR coalesce(item->>'notification_revision','') !~ '^(0|[1-9][0-9]*)$'
                OR coalesce(item->>'attention_mask','') !~ '^[0-3]$'
                OR jsonb_typeof(item->'revision')<>'number'
                OR jsonb_typeof(item->'notification_revision')<>'number'
                OR jsonb_typeof(item->'attention_mask')<>'number'
            THEN RAISE EXCEPTION 'Notification observation invalid.'; END IF;
            incident:=(item->>'incident_id')::uuid;
            observed_revision:=(item->>'revision')::bigint;
            notice:=(item->>'notification_revision')::bigint;
            mask:=(item->>'attention_mask')::integer;
            IF incident=ANY(identifiers) OR notice>observed_revision THEN
                RAISE EXCEPTION 'Notification observation invalid.';
            END IF;
            identifiers:=array_append(identifiers,incident);
            SELECT value INTO current_state FROM gmi.administration_notification_states(
                p_actor,ARRAY[incident],clock_timestamp());
            SELECT jsonb_build_object('revision',n.revision,'kind',n.kind)
                INTO latest FROM gmi.administration_notifications n
                WHERE n.incident_id=incident AND n.revision<=observed_revision
                ORDER BY n.revision DESC,
                    CASE n.kind WHEN 'risk' THEN 3 WHEN 'fault' THEN 2 ELSE 1 END DESC LIMIT 1;
            IF current_state IS NULL OR observed_revision>(current_state->>'revision')::bigint
                OR notice<>coalesce((latest->>'revision')::bigint,0)
                OR item->'notification_kind' IS DISTINCT FROM coalesce(latest->'kind','null'::jsonb)
                OR (mask & (current_state->>'attention_mask')::integer)<>mask
            THEN RAISE EXCEPTION 'Notification observation conflict.'; END IF;
        END LOOP;
        observed:=clock_timestamp();
        captured:=p_items;
    ELSE
        -- Capture only unread subjects, with an overflow sentinel. The whole
        -- history is considered; 5001 never silently becomes "all 5000".
        WITH observation AS MATERIALIZED (SELECT clock_timestamp() stamp),
        states AS MATERIALIZED (
            SELECT s.value FROM observation o,
                LATERAL gmi.administration_notification_states(p_actor,NULL,o.stamp) s
            WHERE s.value->'unread'='true'::jsonb ORDER BY s.incident_id LIMIT 5001
        )
        SELECT o.stamp,coalesce((SELECT jsonb_agg(jsonb_build_object(
            'incident_id',value->'incident_id','revision',value->'revision',
            'notification_revision',value->'notification_revision',
            'notification_kind',value->'notification_kind',
            'attention_mask',value->'attention_mask')
            ORDER BY value->>'incident_id') FROM states),'[]'::jsonb)
        INTO observed,captured FROM observation o;
        IF jsonb_array_length(captured)>5000 THEN
            RAISE EXCEPTION 'Notification batch exceeds bounded capacity.';
        END IF;
    END IF;
    INSERT INTO gmi.administration_notification_batches(
        snapshot_id,actor_user_id,grant_revision,scope,observed_at,expires_at,items,item_count)
    VALUES(p_request,p_actor,authority.revision,p_scope,observed,
        observed+interval '5 minutes',captured,jsonb_array_length(captured));
    RETURN gmi.administration_notification_batch_status(
        p_actor,p_request,authority.revision,clock_timestamp());
END $batch$;
"""

APPLY = """
CREATE FUNCTION gmi.apply_administration_notification_batch(
    p_actor uuid,p_snapshot uuid,p_request uuid
) RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $batch$
DECLARE authority gmi.administration_grants%ROWTYPE;
    item gmi.administration_notification_batches%ROWTYPE; stamp timestamptz;
BEGIN
    authority:=gmi.administration_guard(p_actor,'observe');
    -- Audit UUID precedes snapshot and read-marker locks on every invocation.
    PERFORM gmi.administration_record(p_request,p_actor,'notifications_acknowledged',
        jsonb_build_object('snapshot_id',p_snapshot,'grant_revision',authority.revision));
    SELECT * INTO item FROM gmi.administration_notification_batches
        WHERE snapshot_id=p_snapshot AND actor_user_id=p_actor
            AND grant_revision=authority.revision FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Notification batch unavailable.'; END IF;
    stamp:=clock_timestamp();
    IF item.apply_request_id IS NOT NULL THEN
        IF item.apply_request_id<>p_request THEN
            RAISE EXCEPTION 'Notification batch request conflict.';
        END IF;
        RETURN gmi.administration_notification_batch_status(
            p_actor,p_snapshot,authority.revision,stamp);
    END IF;
    IF stamp>=item.expires_at THEN RAISE EXCEPTION 'Notification batch expired.'; END IF;
    -- Exact captured values, sorted in the same order for every batch. No
    -- target account, fee, recovery or execution row is updated or locked.
    INSERT INTO gmi.administration_incident_reads(
        actor_user_id,incident_id,revision,acknowledged_at)
    SELECT p_actor,(v->>'incident_id')::uuid,(v->>'revision')::bigint,stamp
    FROM jsonb_array_elements(item.items) v ORDER BY (v->>'incident_id')::uuid
    ON CONFLICT(actor_user_id,incident_id) DO UPDATE
        SET revision=greatest(gmi.administration_incident_reads.revision,EXCLUDED.revision),
            acknowledged_at=CASE WHEN EXCLUDED.revision>gmi.administration_incident_reads.revision
                THEN EXCLUDED.acknowledged_at ELSE gmi.administration_incident_reads.acknowledged_at END;
    INSERT INTO gmi.administration_attention_reads(
        actor_user_id,incident_id,seen_mask,acknowledged_at)
    SELECT p_actor,(v->>'incident_id')::uuid,(v->>'attention_mask')::integer,stamp
    FROM jsonb_array_elements(item.items) v ORDER BY (v->>'incident_id')::uuid
    ON CONFLICT(actor_user_id,incident_id) DO UPDATE
        SET seen_mask=gmi.administration_attention_reads.seen_mask | EXCLUDED.seen_mask,
            acknowledged_at=CASE WHEN (EXCLUDED.seen_mask & ~gmi.administration_attention_reads.seen_mask)<>0
                THEN EXCLUDED.acknowledged_at ELSE gmi.administration_attention_reads.acknowledged_at END;
    UPDATE gmi.administration_notification_batches
        SET apply_request_id=p_request,acknowledged_at=stamp WHERE snapshot_id=p_snapshot;
    RETURN gmi.administration_notification_batch_status(
        p_actor,p_snapshot,authority.revision,clock_timestamp());
END $batch$;
"""

FUNCTIONS = (
    (
        "administration_notification_batch_status(uuid,uuid,integer,timestamp with time zone)",
        STATUS,
        False,
    ),
    ("read_administration_notification_batch(uuid,uuid)", READ, True),
    ("prepare_administration_notification_batch(uuid,uuid,text,jsonb)", PREPARE, True),
    ("apply_administration_notification_batch(uuid,uuid,uuid)", APPLY, True),
)
