"""SC45 refusal journal guard; no new table, role, fee action or result credit."""

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Reviewed fixed SQL. The application records only bounded validated reason codes.
# ruff: noqa: E501
CONTRACT = "gml-security-v45-product-outcomes"
IMMUTABLE_SIGNATURE = "daily_product_attempt_immutable()"

REFUSAL_GUARD = """
    IF OLD.state->>'evidence_refusal' IS NOT NULL AND
       NEW.state->'evidence_refusal' IS DISTINCT FROM OLD.state->'evidence_refusal'
    THEN RAISE EXCEPTION 'Evidence refusal is immutable.'; END IF;
    IF NEW.state->>'evidence_refusal' IS NOT NULL AND (
        NEW.state->>'original' IS NOT NULL OR NEW.state->>'result' IS NOT NULL
    ) THEN RAISE EXCEPTION 'Refused product cannot publish a result.'; END IF;
    IF OLD.state->>'evidence_refusal' IS NOT NULL THEN
        FOR i IN 0..jsonb_array_length(OLD.state->'stages')-1 LOOP
            IF NEW.state->'stages'->i->'execution'
                    IS DISTINCT FROM OLD.state->'stages'->i->'execution'
               OR NEW.state->'stages'->i->'claimed_at'
                    IS DISTINCT FROM OLD.state->'stages'->i->'claimed_at'
               OR NEW.state->'stages'->i->'native_language'
                    IS DISTINCT FROM OLD.state->'stages'->i->'native_language'
               OR (OLD.state->'stages'->i->>'state'='planned'
                   AND NEW.state->'stages'->i->>'state' NOT IN('planned','cancelled'))
            THEN RAISE EXCEPTION 'Refused product cannot start new work.'; END IF;
        END LOOP;
    END IF;
    IF OLD.state->>'evidence_refusal' IS NULL AND NEW.state->>'evidence_refusal' IS NOT NULL THEN
        IF OLD.state->>'closed_at' IS NOT NULL OR NEW.state->>'closed_at' IS NOT NULL
           OR NEW.state->>'kind' IS DISTINCT FROM 'report'
           OR NEW.state->>'original' IS NOT NULL OR NEW.state->>'result' IS NOT NULL
           OR jsonb_typeof(NEW.state->'evidence_refusal') IS DISTINCT FROM 'object'
           OR (NEW.state->'evidence_refusal')-ARRAY['version','run_id','observed_at','sources']<>'{}'::jsonb
           OR (SELECT count(*) FROM jsonb_object_keys(NEW.state->'evidence_refusal'))<>4
           OR NEW.state#>'{evidence_refusal,version}' IS DISTINCT FROM '1'::jsonb
           OR jsonb_typeof(NEW.state#>'{evidence_refusal,sources}') IS DISTINCT FROM 'array'
           OR jsonb_array_length(NEW.state#>'{evidence_refusal,sources}')<>6
           OR NEW.state#>>'{evidence_refusal,observed_at}' IS NULL
           OR NOT isfinite((NEW.state#>>'{evidence_refusal,observed_at}')::timestamptz)
           OR (NEW.state#>>'{evidence_refusal,observed_at}')::timestamptz<NEW.created_at
           OR (NEW.state#>>'{evidence_refusal,observed_at}')::timestamptz>NEW.updated_at
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(NEW.state->'stages') s
                WHERE s->>'state' IS NULL OR s->>'state' NOT IN('planned','claimed')
                    OR s->>'dispatched_at' IS NOT NULL
                    OR s->>'late_invocation_observed_at' IS NOT NULL
                    OR s->>'actual_units' IS NOT NULL)
        THEN RAISE EXCEPTION 'Evidence refusal does not describe uncalled report work.'; END IF;
        IF (SELECT array_agg(s->>'stream' ORDER BY n)
            FROM jsonb_array_elements(NEW.state#>'{evidence_refusal,sources}') WITH ORDINALITY x(s,n))
                IS DISTINCT FROM ARRAY['igdb','wikidata','steam_store','steam_reviews','opencritic','itad']
           OR EXISTS(SELECT 1 FROM jsonb_array_elements(NEW.state#>'{evidence_refusal,sources}') s
                WHERE jsonb_typeof(s) IS DISTINCT FROM 'object'
                    OR s-ARRAY['stream','reason']<>'{}'::jsonb
                    OR (SELECT count(*) FROM jsonb_object_keys(s))<>2
                    OR s->>'reason' IS NULL OR s->>'reason' NOT IN(
                        'not_requested','binding_absent','use_not_admitted','not_configured',
                        'source_queue_busy','source_wait_expired','timeout','upstream_unavailable',
                        'invalid_upstream_response','no_data','age_gate','transient_rate_limit',
                        'identity_only','identity_conflict','binding_unverified',
                        'provider_permission','provider_quota'))
        THEN RAISE EXCEPTION 'Evidence refusal source inventory differs.'; END IF;
        PERFORM gmi.require_product_evidence_refusal(NEW.owner_user_id,NEW.attempt_id,NEW.state->'evidence_refusal');
    END IF;
"""

REQUIRE_SIGNATURE = "require_product_evidence_refusal(uuid,uuid,jsonb)"
REQUIRE = """
CREATE FUNCTION gmi.require_product_evidence_refusal(p_owner uuid,p_request uuid,p_value jsonb)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $evidence_refusal$
BEGIN
    IF p_owner IS NULL OR p_request IS NULL OR jsonb_typeof(p_value) IS DISTINCT FROM 'object'
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.require_product_job_execution(p_owner,p_request,true) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Evidence refusal execution unavailable.'; END IF;
    IF NOT EXISTS(
        SELECT 1 FROM gmi.product_jobs j
        JOIN gmi.daily_product_attempts a ON a.owner_user_id=j.owner_user_id AND a.attempt_id=j.request_id
        JOIN gmi.daily_product_operations o ON o.owner_user_id=j.owner_user_id AND o.attempt_id=j.request_id
        JOIN gmi.joint_runs r ON r.owner_user_id=o.owner_user_id AND r.run_id=o.operation_id
        WHERE j.owner_user_id=p_owner AND j.request_id=p_request
            AND j.kind='report' AND j.state='processing' AND j.closed_at IS NULL
            AND j.request_sha256=a.state->>'request_sha256' AND j.execution_started_at=a.created_at
            AND a.state->>'closed_at' IS NULL AND a.state->>'original' IS NULL AND a.state->>'result' IS NULL
            AND o.kind='research' AND r.run_id::text=p_value->>'run_id'
            AND r.closed AND r.admitted_at>=a.created_at
            AND r.admitted_at<=(p_value->>'observed_at')::timestamptz
            AND r.manifest_id::text=convert_from(j.command_content,'UTF8')::jsonb#>>'{command,identity,manifest_id}'
            AND NOT EXISTS(SELECT 1 FROM gmi.joint_source_permits p WHERE p.run_id=r.run_id AND NOT p.completed)
            AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(a.state->'stages') s
                WHERE s->>'state' NOT IN('planned','claimed') OR s->>'dispatched_at' IS NOT NULL
                    OR s->>'late_invocation_observed_at' IS NOT NULL))
    THEN RAISE EXCEPTION 'Evidence refusal lacks its closed bound collection.'; END IF;
    RETURN true;
END;
$evidence_refusal$;
"""


def immutable_body(previous: str) -> str:
    insert_guard = """BEGIN
    IF TG_OP='INSERT' THEN
        IF NEW.state->>'evidence_refusal' IS NOT NULL
        THEN RAISE EXCEPTION 'Refusal requires its existing bound request.'; END IF;
        RETURN NEW;
    END IF;
"""
    changed = replace_once(previous, "BEGIN\n", insert_guard)
    return replace_once(
        changed,
        "    FOREACH field IN ARRAY ARRAY['closed_at','result','original'] LOOP",
        REFUSAL_GUARD
        + "    FOREACH field IN ARRAY ARRAY['closed_at','result','original'] LOOP",
    )


TRIGGER = """
DROP TRIGGER daily_product_attempt_immutable ON gmi.daily_product_attempts;
CREATE TRIGGER daily_product_attempt_immutable
    BEFORE INSERT OR UPDATE ON gmi.daily_product_attempts
    FOR EACH ROW EXECUTE FUNCTION gmi.daily_product_attempt_immutable();
"""


EVENT_CONSTRAINT = """
ALTER TABLE gmi.daily_product_events DROP CONSTRAINT daily_product_events_action_check;
ALTER TABLE gmi.daily_product_events ADD CONSTRAINT daily_product_events_action_check
CHECK(action IN('reserve','claim','dispatch','settle','fence','complete','reconcile',
    'abandon','expire','late','publish','native_language','evidence_refusal'));
"""
