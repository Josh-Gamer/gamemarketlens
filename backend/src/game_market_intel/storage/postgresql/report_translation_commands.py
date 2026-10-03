"""Translation-only admission shares accounting without replacing research SQL."""

CONFIGURE = """
CREATE FUNCTION gmi.configure_report_translation(p_policy jsonb,p_enabled boolean)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $translation_configure$
DECLARE
    control gmi.research_cost_control%ROWTYPE;
    prior gmi.report_translation_control%ROWTYPE;
BEGIN
    PERFORM gmi.password_policy_lock();
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO prior FROM gmi.report_translation_control WHERE singleton=1 FOR UPDATE;
    IF control.singleton IS NULL OR p_enabled IS NULL
       OR p_policy IS NULL OR jsonb_typeof(p_policy)<>'object'
       OR octet_length(p_policy::text)>8192
       OR (p_policy-'translation_output'-'version') IS DISTINCT FROM (control.policy-'version')
       OR p_policy->>'version' IS DISTINCT FROM (control.policy->>'version') || '.translation-v1'
       OR char_length(p_policy->>'version')>64
       OR (p_policy->>'model'='gpt-6-luna' AND
           p_policy->'translation_output' IS DISTINCT FROM '32768'::jsonb)
       OR (p_policy->>'model'='synthetic-model' AND
           p_policy->'translation_output' IS DISTINCT FROM '512'::jsonb)
       OR p_policy->>'model' NOT IN ('gpt-6-luna','synthetic-model')
       OR (prior.singleton IS NOT NULL AND prior.policy IS DISTINCT FROM p_policy)
    THEN RAISE EXCEPTION 'Translation policy unavailable.'; END IF;
    INSERT INTO gmi.report_translation_control(singleton,policy,enabled)
        VALUES(1,p_policy,p_enabled)
        ON CONFLICT(singleton) DO UPDATE SET enabled=excluded.enabled;
    -- No budget reset, membership grant or implicit research activation.
    RETURN true;
END;
$translation_configure$;
"""  # noqa: E501

COMMAND = """
CREATE FUNCTION gmi.report_translation_command(
    p_owner uuid,p_report text,p_attempt uuid,p_action text,p_prior uuid,
    p_binding jsonb,p_policy jsonb,p_amount bigint,p_payload bytea
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $translation_command$
DECLARE
    control gmi.research_cost_control%ROWTYPE;
    account gmi.research_cost_owners%ROWTYPE;
    configuration gmi.report_translation_control%ROWTYPE;
    item gmi.report_translation_attempts%ROWTYPE;
    previous gmi.report_translation_attempts%ROWTYPE;
    original gmi.automatic_report_artifacts%ROWTYPE;
    report_row gmi.automatic_reports%ROWTYPE;
    original_json jsonb;
    document jsonb;
    stamp timestamptz;
    reservation bigint;
    released bigint:=0;
    next_progress text;
    proof_session uuid;
    proof_digest bytea;
    proof_policy text;
BEGIN
    PERFORM gmi.password_policy_lock();
    IF p_owner IS NULL OR p_report IS NULL OR p_report !~ '^report-[0-9a-f]{12}$'
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_action IS NULL OR p_action NOT IN (
           'reserve','dispatch','settle','complete','fail','inspect')
       OR (p_action<>'inspect' AND p_attempt IS NULL)
       OR (p_action<>'reserve' AND p_prior IS NOT NULL)
       OR (p_action<>'settle' AND p_amount IS NOT NULL)
       OR (p_action<>'complete' AND p_payload IS NOT NULL)
    THEN RAISE EXCEPTION 'Translation operation unavailable.'; END IF;
    proof_session:=NULLIF(current_setting('app.password_session_id',true),'')::uuid;
    proof_digest:=decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex');
    proof_policy:=NULLIF(current_setting('app.password_policy_version',true),'');
    IF proof_session IS NULL OR proof_digest IS NULL OR proof_policy IS NULL
    THEN RAISE EXCEPTION 'Translation authorization unavailable.'; END IF;
    IF p_action NOT IN ('settle','fail')
       AND gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RETURN jsonb_build_object('outcome','authentication_required'); END IF;

    -- Same global -> owner order as research; serialize attempts and deletion
    -- through the report row, without holding any lock across the model request.
    IF p_action<>'inspect' THEN
        SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
        SELECT * INTO account FROM gmi.research_cost_owners WHERE owner_user_id=p_owner FOR UPDATE;
        SELECT * INTO configuration FROM gmi.report_translation_control WHERE singleton=1 FOR SHARE;
        IF control.singleton IS NULL OR account.owner_user_id IS NULL
           OR configuration.singleton IS NULL
        THEN RAISE EXCEPTION 'Translation accounting unavailable.'; END IF;
    END IF;
    -- Saved reads do not depend on present-day model activation or budget rows.
    SELECT * INTO report_row FROM gmi.automatic_reports
        WHERE owner_user_id=p_owner AND report_id=p_report FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Translation report unavailable.'; END IF;
    SELECT * INTO item FROM gmi.report_translation_attempts
        WHERE attempt_id=p_attempt AND owner_user_id=p_owner AND report_id=p_report;
    IF p_action='inspect' THEN
        IF report_row.lifecycle_state<>'active'
        THEN RAISE EXCEPTION 'Translation report unavailable.'; END IF;
        IF p_attempt IS NULL THEN
            SELECT * INTO item FROM gmi.report_translation_attempts
                WHERE owner_user_id=p_owner AND report_id=p_report
                ORDER BY created_at DESC,attempt_id DESC LIMIT 1;
        END IF;
        IF item.attempt_id IS NULL THEN RETURN jsonb_build_object('outcome','absent'); END IF;
    ELSE
        IF p_action IN ('reserve','dispatch','complete') THEN
            IF report_row.lifecycle_state<>'active'
               OR report_row.report_family<>'joint_game_evidence'
            THEN RAISE EXCEPTION 'Translation report unavailable.'; END IF;
            SELECT * INTO original FROM gmi.automatic_report_artifacts
                WHERE owner_user_id=p_owner AND report_id=p_report AND artifact_kind='json';
            IF NOT FOUND OR original.sha256 IS DISTINCT FROM encode(sha256(original.content),'hex')
               OR p_binding IS NULL OR jsonb_typeof(p_binding)<>'object'
               OR (SELECT count(*) FROM jsonb_object_keys(p_binding))<>5
               OR p_binding->>'owner_user_id' IS DISTINCT FROM p_owner::text
               OR p_binding->>'report_id' IS DISTINCT FROM p_report
               OR p_binding->>'canonical_sha256' IS DISTINCT FROM original.sha256
               OR p_binding->>'sources_sha256' IS NULL
               OR p_binding->>'sources_sha256' !~ '^[0-9a-f]{64}$'
            THEN RAISE EXCEPTION 'Translation original binding unavailable.'; END IF;
            original_json:=convert_from(original.content,'UTF8')::jsonb;
            IF p_binding->>'language' IS NULL
               OR p_binding->>'language' NOT IN ('en','zh-CN','zh-TW')
               OR original_json->'descriptor'->>'report_language'
                    IS DISTINCT FROM p_binding->>'language'
               OR report_row.regeneration_descriptor->>'report_language'
                    IS DISTINCT FROM p_binding->>'language'
               OR original_json ? 'presentation'
            THEN RAISE EXCEPTION 'Translation language binding unavailable.'; END IF;
        END IF;
        IF p_action IN ('reserve','dispatch') THEN
            IF NOT configuration.enabled OR NOT control.enabled OR NOT account.eligible
               OR p_policy IS DISTINCT FROM configuration.policy
               OR (p_policy-'translation_output'-'version')
                    IS DISTINCT FROM (control.policy-'version')
               OR NOT EXISTS(SELECT 1 FROM gmi.private_research_members m
                    WHERE m.owner_user_id=p_owner
                    AND gmi.private_research_member(p_owner,m.trial_id))
            THEN RAISE EXCEPTION 'Translation admission unavailable.'; END IF;
        END IF;
        IF p_action='reserve' THEN
            SELECT * INTO previous FROM gmi.report_translation_attempts
                WHERE owner_user_id=p_owner AND report_id=p_report
                ORDER BY created_at DESC,attempt_id DESC LIMIT 1;
            IF item.attempt_id IS NOT NULL
               OR (previous.attempt_id IS NULL AND p_prior IS NOT NULL)
               OR (previous.attempt_id IS NOT NULL AND (
                    p_prior IS DISTINCT FROM previous.attempt_id OR
                    previous.progress NOT IN ('failed_before_dispatch','failed_after_settlement')))
               OR control.active_count>=control.max_active
               OR account.active_count>=account.max_active
            THEN RAISE EXCEPTION 'Translation attempt already exists or is unavailable.'; END IF;
            reservation:=(p_policy->>'input_ceiling')::bigint*(p_policy->>'input_rate')::bigint
                +(p_policy->>'translation_output')::bigint*(p_policy->>'output_rate')::bigint;
            IF reservation IS NULL OR reservation NOT BETWEEN 1 AND 4500000000000000
               OR control.spent_units+control.held_units+reservation>control.limit_units
               OR account.spent_units+account.held_units+reservation>account.limit_units
            THEN RAISE EXCEPTION 'Translation reservation unavailable.'; END IF;
            stamp:=clock_timestamp();
            INSERT INTO gmi.report_translation_attempts(
                attempt_id,owner_user_id,report_id,binding,policy,reserved_units,
                created_at,updated_at,session_id,credential_digest,session_policy)
            VALUES(p_attempt,p_owner,p_report,p_binding,p_policy,reservation,
                stamp,stamp,proof_session,proof_digest,proof_policy);
            UPDATE gmi.research_cost_control SET held_units=held_units+reservation,
                active_count=active_count+1 WHERE singleton=1;
            UPDATE gmi.research_cost_owners SET held_units=held_units+reservation,
                active_count=active_count+1 WHERE owner_user_id=p_owner;
        ELSE
            IF item.attempt_id IS NULL OR item.binding IS DISTINCT FROM p_binding
               OR item.policy IS DISTINCT FROM p_policy
               OR item.session_id IS DISTINCT FROM proof_session
               OR item.credential_digest IS DISTINCT FROM proof_digest
               OR item.session_policy IS DISTINCT FROM proof_policy
            THEN RAISE EXCEPTION 'Translation execution binding unavailable.'; END IF;
            stamp:=greatest(clock_timestamp(),item.updated_at);
            IF p_action='dispatch' THEN
                IF item.progress<>'reserved'
                THEN RAISE EXCEPTION 'Translation dispatch already consumed.'; END IF;
                UPDATE gmi.report_translation_attempts SET progress='dispatched',
                    dispatched_at=stamp,updated_at=stamp WHERE attempt_id=p_attempt;
            ELSIF p_action='settle' THEN
                IF p_amount IS NULL OR p_amount<0 OR p_amount>item.reserved_units
                   OR item.progress NOT IN ('dispatched','settled')
                   OR (item.progress='settled' AND item.settled_usd_nano<>p_amount)
                THEN RAISE EXCEPTION 'Translation settlement unavailable.'; END IF;
                IF item.progress='dispatched' THEN
                    UPDATE gmi.report_translation_attempts SET progress='settled',
                        settled_usd_nano=p_amount,updated_at=stamp WHERE attempt_id=p_attempt;
                    UPDATE gmi.research_cost_control SET held_units=held_units-item.reserved_units,
                        spent_units=spent_units+p_amount WHERE singleton=1;
                    UPDATE gmi.research_cost_owners SET held_units=held_units-item.reserved_units,
                        spent_units=spent_units+p_amount WHERE owner_user_id=p_owner;
                END IF;
            ELSIF p_action='complete' THEN
                IF item.progress NOT IN ('reserved','settled') OR p_payload IS NULL
                   OR octet_length(p_payload) NOT BETWEEN 1 AND 1048576
                THEN RAISE EXCEPTION 'Translation publication unavailable.'; END IF;
                document:=convert_from(p_payload,'UTF8')::jsonb;
                IF document->'binding' IS DISTINCT FROM item.binding
                   OR document->>'version' IS DISTINCT FROM 'saved-report-translation-v1'
                   OR document->>'attempt_id' IS DISTINCT FROM p_attempt::text
                   OR document->>'model' IS DISTINCT FROM item.policy->>'model'
                   OR document->>'policy_version' IS DISTINCT FROM item.policy->>'version'
                   OR document->>'prompt_version' IS DISTINCT FROM 'joint-report-translation-v1'
                   OR document->'presentation'->>'language'
                        IS DISTINCT FROM item.binding->>'language'
                   OR (item.progress='reserved' AND
                        document->'presentation'->'translations' IS DISTINCT FROM '[]'::jsonb)
                THEN RAISE EXCEPTION 'Translation artifact binding unavailable.'; END IF;
                INSERT INTO gmi.report_translation_artifacts
                    VALUES(p_owner,p_report,p_attempt,p_payload,encode(sha256(p_payload),'hex'));
                UPDATE gmi.report_translation_attempts SET progress='completed',
                    settled_usd_nano=COALESCE(settled_usd_nano,0),slot_released=true,
                    artifact_sha256=encode(sha256(p_payload),'hex'),updated_at=stamp
                    WHERE attempt_id=p_attempt;
                IF item.progress='reserved' THEN released:=item.reserved_units; END IF;
                UPDATE gmi.research_cost_control SET held_units=held_units-released,
                    active_count=active_count-1 WHERE singleton=1;
                UPDATE gmi.research_cost_owners SET held_units=held_units-released,
                    active_count=active_count-1 WHERE owner_user_id=p_owner;
            ELSIF p_action='fail' AND item.progress IN ('reserved','dispatched','settled') THEN
                next_progress:=CASE item.progress
                    WHEN 'reserved' THEN 'failed_before_dispatch'
                    WHEN 'settled' THEN 'failed_after_settlement' ELSE 'uncertain' END;
                IF item.progress='reserved' THEN released:=item.reserved_units; END IF;
                UPDATE gmi.report_translation_attempts SET progress=next_progress,
                    updated_at=stamp,slot_released=(item.progress<>'dispatched')
                    WHERE attempt_id=p_attempt;
                IF item.progress<>'dispatched' THEN
                    UPDATE gmi.research_cost_control SET held_units=held_units-released,
                        active_count=active_count-1 WHERE singleton=1;
                    UPDATE gmi.research_cost_owners SET held_units=held_units-released,
                        active_count=active_count-1 WHERE owner_user_id=p_owner;
                END IF;
                -- Unknown usage keeps its reservation and cannot grant a retry.
            END IF;
        END IF;
        SELECT * INTO item FROM gmi.report_translation_attempts WHERE attempt_id=p_attempt;
    END IF;
    RETURN jsonb_build_object('outcome','recorded','policy',item.policy,'receipt',
        jsonb_build_object('attempt_id',item.attempt_id,'binding',item.binding,
            'created_at',item.created_at,'updated_at',item.updated_at,'progress',item.progress,
            'dispatched_at',item.dispatched_at,'settled_usd_nano',item.settled_usd_nano,
            'artifact_sha256',item.artifact_sha256));
END;
$translation_command$;
"""  # noqa: E501
