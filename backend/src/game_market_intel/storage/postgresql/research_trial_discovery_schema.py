"""Durable identity discovery permissions share the trial's provider allowance."""

DISCOVERY_COMMAND = """
CREATE FUNCTION gmi.research_trial_discovery_command(
    p_owner uuid,p_trial uuid,p_operation uuid,p_action text,
    p_permit uuid,p_key text,p_bytes integer,p_failed boolean
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $trial_discovery$
DECLARE
    trial gmi.research_trials%ROWTYPE;
    run gmi.research_trial_discovery_runs%ROWTYPE;
    allowance gmi.research_trial_sources%ROWTYPE;
    cap integer;
    provider_name text;
    cleanup boolean;
BEGIN
    IF p_owner IS NULL OR p_trial IS NULL OR p_operation IS NULL
       OR p_owner IS DISTINCT FROM
            NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_action IS NULL OR p_action NOT IN ('begin','permit','observe','finish','close')
    THEN RAISE EXCEPTION 'Trial discovery unavailable.'; END IF;
    SELECT * INTO trial FROM gmi.research_trials
        WHERE trial_id=p_trial AND owner_user_id=p_owner FOR SHARE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Trial discovery unavailable.'; END IF;
    -- Shared allowance serializes discovery and report dispatches for this account.
    SELECT * INTO allowance FROM gmi.research_trial_sources
        WHERE trial_id=p_trial AND provider='igdb' FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Trial discovery permission unavailable.'; END IF;
    SELECT * INTO run FROM gmi.research_trial_discovery_runs
        WHERE operation_id=p_operation FOR UPDATE;
    IF FOUND AND (run.trial_id IS DISTINCT FROM p_trial
        OR run.session_id IS DISTINCT FROM
            NULLIF(current_setting('app.password_session_id',true),'')::uuid
        OR run.credential_digest IS DISTINCT FROM decode(
            NULLIF(current_setting('app.password_credential_digest',true),''),'hex'))
    THEN RAISE EXCEPTION 'Trial discovery proof unavailable.'; END IF;
    IF p_action IN ('observe','finish','close') THEN
        IF run.operation_id IS NULL OR run.closed THEN
            RAISE EXCEPTION 'Trial discovery completion unavailable.'; END IF;
        IF p_action='close' THEN
            IF p_failed IS NULL OR EXISTS(SELECT 1 FROM gmi.research_trial_discovery
                WHERE operation_id=p_operation AND NOT completed)
            THEN RAISE EXCEPTION 'Trial discovery completion unavailable.'; END IF;
            UPDATE gmi.research_trial_discovery_runs SET closed=true,failed=p_failed
                WHERE operation_id=p_operation;
        ELSE
            IF p_action='finish' AND p_bytes IS NOT NULL THEN
                RAISE EXCEPTION 'Trial discovery observation unavailable.'; END IF;
            UPDATE gmi.research_trial_discovery SET completed=true,
                response_observed=(p_action='observe'),received_bytes=p_bytes
                WHERE permit_id=p_permit AND operation_id=p_operation AND NOT completed;
            IF NOT FOUND THEN RAISE EXCEPTION 'Trial discovery observation unavailable.'; END IF;
        END IF;
        RETURN jsonb_build_object('outcome','completed');
    END IF;
    cleanup:=COALESCE(p_action='permit' AND p_key='revoke',false);
    IF cleanup THEN
        IF run.operation_id IS NULL OR run.closed
           OR clock_timestamp()>=run.admitted_at+interval '24 seconds'
           OR NOT EXISTS(SELECT 1 FROM gmi.research_trial_discovery
                WHERE operation_id=p_operation AND request_key='token' AND response_observed)
        THEN RAISE EXCEPTION 'Trial discovery cleanup unavailable.'; END IF;
    ELSE
        IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true THEN
            RETURN jsonb_build_object('outcome','authentication_required'); END IF;
        IF trial.closed OR trial.starts_at IS NULL
           OR clock_timestamp()<trial.starts_at OR clock_timestamp()>=trial.ends_at
        THEN RAISE EXCEPTION 'Trial discovery window unavailable.'; END IF;
    END IF;
    IF p_action='begin' THEN
        IF run.operation_id IS NOT NULL THEN
            RAISE EXCEPTION 'Trial discovery already admitted.'; END IF;
        IF EXISTS(SELECT 1 FROM gmi.research_trial_discovery_runs
            WHERE trial_id=p_trial AND (NOT closed OR failed))
           OR EXISTS(SELECT 1 FROM gmi.joint_source_permits p
                JOIN gmi.joint_source_grants g USING(grant_id)
                WHERE g.window_reference IN (SELECT manifest_id
                    FROM gmi.research_trial_manifests WHERE trial_id=p_trial)
                AND NOT p.completed)
        THEN RETURN jsonb_build_object('outcome','dispatch_unknown'); END IF;
        INSERT INTO gmi.research_trial_discovery_runs(
            operation_id,trial_id,session_id,credential_digest)
        VALUES(p_operation,p_trial,
            NULLIF(current_setting('app.password_session_id',true),'')::uuid,
            decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex'));
        RETURN jsonb_build_object('outcome','admitted');
    END IF;
    provider_name:=CASE WHEN p_key LIKE 'itad:%' THEN 'itad'
        WHEN p_key LIKE 'opencritic:%' THEN 'opencritic' ELSE 'igdb' END;
    IF provider_name<>'igdb' THEN
        SELECT * INTO allowance FROM gmi.research_trial_sources
            WHERE trial_id=p_trial AND provider=provider_name FOR UPDATE;
        IF NOT FOUND THEN RAISE EXCEPTION 'Trial discovery permission unavailable.'; END IF;
    END IF;
    cap:=CASE p_key WHEN 'token' THEN 8192 WHEN 'validate' THEN 8192
        WHEN 'games' THEN 524288 WHEN 'revoke' THEN 1024
        WHEN 'itad:lookup' THEN 65536 WHEN 'itad:info' THEN 262144
        WHEN 'itad:prices' THEN 131072 WHEN 'opencritic:search' THEN 65536
        WHEN 'opencritic:detail' THEN 262144 END;
    IF run.operation_id IS NULL OR run.closed OR cap IS NULL
       OR p_bytes IS DISTINCT FROM cap OR p_permit IS NULL
       OR (NOT cleanup AND clock_timestamp()>=run.admitted_at+interval '20 seconds')
       OR EXISTS(SELECT 1 FROM gmi.research_trial_discovery
            WHERE operation_id=p_operation AND (request_key=p_key OR NOT completed))
    THEN RAISE EXCEPTION 'Trial discovery dispatch unavailable.'; END IF;
    IF allowance.requests_occupied>=allowance.request_limit
       OR allowance.bytes_occupied+cap>allowance.byte_limit
    THEN RETURN jsonb_build_object('outcome','quota_exhausted'); END IF;
    INSERT INTO gmi.research_trial_discovery(
        permit_id,operation_id,trial_id,provider,request_key,maximum_bytes)
        VALUES(p_permit,p_operation,p_trial,provider_name,p_key,cap);
    UPDATE gmi.research_trial_sources
        SET requests_occupied=requests_occupied+1,bytes_occupied=bytes_occupied+cap
        WHERE trial_id=p_trial AND provider=provider_name;
    RETURN jsonb_build_object('outcome','permitted','remaining_requests',
        allowance.request_limit-allowance.requests_occupied-1);
END;
$trial_discovery$;
"""  # noqa: E501
