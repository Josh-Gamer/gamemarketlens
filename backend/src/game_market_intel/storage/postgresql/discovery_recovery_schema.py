"""Append-only operator recovery; original discovery evidence stays unchanged."""

from game_market_intel.storage.postgresql.private_research_schema import (
    CONFIGURE as CONFIGURE_PRIVATE,
)
from game_market_intel.storage.postgresql.private_research_upgrade import (
    DISCOVERY,
    replace_once,
)

RECOVERY_TABLE = "discovery_recovery_receipts"
INSPECT_SIGNATURE = "inspect_discovery_recovery(uuid)"
PENDING_SIGNATURE = "pending_discovery_recovery(uuid)"
RECOVER_SIGNATURE = "recover_discovery_operation(jsonb,text)"

DDL = """
CREATE TABLE gmi.discovery_recovery_receipts (
    operation_id uuid PRIMARY KEY
        REFERENCES gmi.research_trial_discovery_runs(operation_id) ON DELETE RESTRICT,
    diagnostic_id uuid NOT NULL CHECK(diagnostic_id<>'00000000-0000-0000-0000-000000000000'),
    snapshot_sha256 text COLLATE "C" NOT NULL CHECK(snapshot_sha256 ~ '^[0-9a-f]{64}$'),
    snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'
        AND octet_length(snapshot::text)<=16384),
    residual text COLLATE "C" NOT NULL
        CHECK(residual IN ('no_token_dispatched','token_cleanup_unproven')),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(isfinite(recorded_at))
);
"""  # noqa: E501 - exact database DDL has independent catalog verification.

PENDING = """
CREATE FUNCTION gmi.pending_discovery_recovery(p_trial uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $discovery_pending$
DECLARE operations jsonb;
BEGIN
    IF NOT EXISTS(SELECT 1 FROM gmi.research_trials
        WHERE trial_id=p_trial AND private_enabled AND NOT closed)
    THEN RAISE EXCEPTION 'Discovery recovery trial unavailable.'; END IF;
    SELECT COALESCE(jsonb_agg(operation_id ORDER BY operation_id),'[]'::jsonb)
    INTO operations FROM (
        SELECT r.operation_id FROM gmi.research_trial_discovery_runs r
        WHERE r.trial_id=p_trial AND (NOT r.closed OR r.failed)
            AND NOT EXISTS(SELECT 1 FROM gmi.discovery_recovery_receipts x
                WHERE x.operation_id=r.operation_id)
        ORDER BY r.operation_id LIMIT 21
    ) bounded;
    IF jsonb_array_length(operations)>20 THEN
        RAISE EXCEPTION 'Discovery recovery inventory overflow.'; END IF;
    RETURN operations;
END;
$discovery_pending$;
"""

INSPECT = """
CREATE FUNCTION gmi.inspect_discovery_recovery(p_operation uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $discovery_inspect$
DECLARE
    run gmi.research_trial_discovery_runs%ROWTYPE;
    permits jsonb;
BEGIN
    SELECT * INTO run FROM gmi.research_trial_discovery_runs
        WHERE operation_id=p_operation;
    IF NOT FOUND OR NOT EXISTS(SELECT 1 FROM gmi.research_trials
        WHERE trial_id=run.trial_id AND private_enabled)
    THEN RAISE EXCEPTION 'Discovery recovery record unavailable.'; END IF;
    SELECT COALESCE(jsonb_agg(jsonb_build_object(
        'permit_id',p.permit_id,'provider',p.provider,'request_key',p.request_key,
        'dispatched_at_us',floor(extract(epoch FROM p.dispatched_at)*1000000)::bigint,
        'maximum_bytes',p.maximum_bytes,'completed',p.completed,
        'response_observed',p.response_observed,'received_bytes',p.received_bytes
    ) ORDER BY p.permit_id),'[]'::jsonb) INTO permits
    FROM (SELECT * FROM gmi.research_trial_discovery
        WHERE operation_id=p_operation ORDER BY permit_id LIMIT 12) p;
    IF jsonb_array_length(permits)>11 THEN
        RAISE EXCEPTION 'Discovery recovery projection overflow.'; END IF;
    RETURN jsonb_build_object(
        'version','discovery-recovery-snapshot-v1',
        'trial_id',run.trial_id,'owner_user_id',run.owner_user_id,
        'operation_id',run.operation_id,
        'admitted_at_us',floor(extract(epoch FROM run.admitted_at)*1000000)::bigint,
        'closed',run.closed,'failed',run.failed,'permits',permits
    );
END;
$discovery_inspect$;
"""

RECOVER = """
CREATE FUNCTION gmi.recover_discovery_operation(p_document jsonb,p_canonical text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $discovery_recover$
DECLARE
    control gmi.research_cost_control%ROWTYPE;
    run gmi.research_trial_discovery_runs%ROWTYPE;
    prior gmi.discovery_recovery_receipts%ROWTYPE;
    review jsonb;
    expected jsonb;
    observed jsonb;
    operation uuid;
    diagnostic uuid;
    fingerprint text;
    residual_state text;
    reviewed_us bigint;
    confirmed_us bigint;
    now_us bigint;
BEGIN
    IF jsonb_typeof(p_document) IS DISTINCT FROM 'object'
       OR octet_length(p_document::text)>32768
       OR p_document - ARRAY['version','diagnostic_id','review',
           'confirmed_at_us','accepted_residual']<>'{}'::jsonb
       OR (SELECT count(*) FROM jsonb_object_keys(p_document))<>5
       OR p_document->>'version' IS DISTINCT FROM 'discovery-recovery-decision-v1'
       OR p_canonical IS NULL OR octet_length(p_canonical)>16384
    THEN RAISE EXCEPTION 'Discovery recovery decision unavailable.'; END IF;
    review:=p_document->'review';
    IF jsonb_typeof(review) IS DISTINCT FROM 'object'
       OR review - ARRAY['version','snapshot','snapshot_sha256',
           'reviewed_at_us','residual']<>'{}'::jsonb
       OR (SELECT count(*) FROM jsonb_object_keys(review))<>5
       OR review->>'version' IS DISTINCT FROM 'discovery-recovery-review-v1'
    THEN RAISE EXCEPTION 'Discovery recovery review unavailable.'; END IF;
    expected:=review->'snapshot';
    operation:=(expected->>'operation_id')::uuid;
    diagnostic:=(p_document->>'diagnostic_id')::uuid;
    fingerprint:=encode(sha256(convert_to(p_canonical,'UTF8')),'hex');
    IF operation IS NULL OR diagnostic IS NULL
       OR diagnostic='00000000-0000-0000-0000-000000000000'
       OR p_canonical::jsonb IS DISTINCT FROM expected
       OR review->>'snapshot_sha256' IS DISTINCT FROM fingerprint
    THEN RAISE EXCEPTION 'Discovery recovery proof unavailable.'; END IF;
    -- Use the same source lock as discovery. No transaction spans provider IO.
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND OR control.enabled OR control.active_count<>0 OR control.held_units<>0
    THEN RAISE EXCEPTION 'Discovery recovery requires quiescence.'; END IF;
    SELECT * INTO run FROM gmi.research_trial_discovery_runs WHERE operation_id=operation;
    IF NOT FOUND THEN RAISE EXCEPTION 'Discovery recovery record unavailable.'; END IF;
    PERFORM 1 FROM gmi.research_trials WHERE trial_id=run.trial_id FOR UPDATE;
    PERFORM 1 FROM gmi.research_trial_sources
        WHERE trial_id=run.trial_id AND provider='igdb' FOR UPDATE;
    SELECT * INTO run FROM gmi.research_trial_discovery_runs
        WHERE operation_id=operation FOR UPDATE;
    observed:=gmi.inspect_discovery_recovery(operation);
    IF observed IS DISTINCT FROM expected OR NOT run.closed OR NOT run.failed
       OR clock_timestamp()<run.admitted_at+interval '24 seconds'
       OR EXISTS(SELECT 1 FROM gmi.research_trial_discovery
            WHERE operation_id=operation AND NOT completed)
       OR EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs
            WHERE trial_id=run.trial_id AND NOT closed)
       OR EXISTS(SELECT 1 FROM gmi.joint_source_permits p
            JOIN gmi.joint_source_grants g USING(grant_id)
            JOIN gmi.research_trial_manifests m ON m.manifest_id=g.window_reference
            WHERE m.trial_id=run.trial_id AND NOT p.completed)
    THEN RAISE EXCEPTION 'Discovery recovery record changed or remains active.'; END IF;
    residual_state:=CASE WHEN EXISTS(SELECT 1 FROM gmi.research_trial_discovery
        WHERE operation_id=operation AND request_key='token')
        THEN 'token_cleanup_unproven' ELSE 'no_token_dispatched' END;
    IF review->>'residual' IS DISTINCT FROM residual_state
       OR p_document->>'accepted_residual' IS DISTINCT FROM residual_state
    THEN RAISE EXCEPTION 'Discovery recovery uncertainty was not acknowledged.'; END IF;
    -- An exact replay is readback, never another allowance or evidence mutation.
    SELECT * INTO prior FROM gmi.discovery_recovery_receipts WHERE operation_id=operation;
    IF FOUND THEN
        IF prior.snapshot IS DISTINCT FROM observed OR prior.diagnostic_id<>diagnostic
           OR prior.snapshot_sha256<>fingerprint OR prior.residual<>residual_state
        THEN RAISE EXCEPTION 'Discovery recovery replay differs.'; END IF;
        RETURN jsonb_build_object('outcome','already_recorded','operation_id',operation);
    END IF;
    reviewed_us:=(review->>'reviewed_at_us')::bigint;
    confirmed_us:=(p_document->>'confirmed_at_us')::bigint;
    now_us:=floor(extract(epoch FROM clock_timestamp())*1000000)::bigint;
    IF reviewed_us IS NULL OR confirmed_us IS NULL OR reviewed_us<0
       OR reviewed_us>confirmed_us OR confirmed_us>now_us
       OR confirmed_us>=reviewed_us+300000000 OR now_us>=reviewed_us+300000000
       OR reviewed_us<(observed->>'admitted_at_us')::bigint+24000000
    THEN RAISE EXCEPTION 'Discovery recovery confirmation expired.'; END IF;
    INSERT INTO gmi.discovery_recovery_receipts(
        operation_id,diagnostic_id,snapshot_sha256,snapshot,residual
    ) VALUES(operation,diagnostic,fingerprint,observed,residual_state);
    RETURN jsonb_build_object('outcome','recorded','operation_id',operation);
END;
$discovery_recover$;
"""  # noqa: E501 - bounded SQL is independently verified on PostgreSQL.

CONFIGURE_WITH_RECOVERY = replace_once(
    replace_once(CONFIGURE_PRIVATE, "CREATE FUNCTION ", "CREATE OR REPLACE FUNCTION "),
    """       OR EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs
            WHERE trial_id=p_trial AND (NOT closed OR failed))""",
    """       OR EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs r
            WHERE r.trial_id=p_trial AND (NOT r.closed OR r.failed)
            AND NOT EXISTS(SELECT 1 FROM gmi.discovery_recovery_receipts x
                WHERE x.operation_id=r.operation_id))""",
)

# Existing flags, receipts and usage stay unchanged when quarantine is released.
DISCOVERY_WITH_RECOVERY = replace_once(
    DISCOVERY,
    """        IF EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs
            WHERE trial_id=p_trial AND (NOT closed OR failed))""",
    """        IF EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs r
            WHERE r.trial_id=p_trial AND (NOT r.closed OR r.failed)
            AND NOT EXISTS(SELECT 1 FROM gmi.discovery_recovery_receipts x
                WHERE x.operation_id=r.operation_id))""",
)
