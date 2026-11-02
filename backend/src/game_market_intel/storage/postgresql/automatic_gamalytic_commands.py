"""Current commercial call authority and bounded, owner-bound journal entry.

Inactive definitions: no migration, installer or runtime grants. Dispatch and
publication independently rederive saved input; late observations only settle the
original record and never acquire authority to call or publish.
"""

# Fixed reviewed SQL, never caller-selected identifiers.
# ruff: noqa: E501

REQUIRE_SIGNATURE = "require_automatic_gamalytic_call(uuid,uuid,text)"
COMMAND_SIGNATURE = (
    "automatic_gamalytic_collection_command(uuid,uuid,text,integer,text,bytea)"
)
FUNCTION_SIGNATURES = (REQUIRE_SIGNATURE, COMMAND_SIGNATURE)

REQUIRE = """
CREATE FUNCTION gmi.require_automatic_gamalytic_call(p_owner uuid,p_operation uuid,p_binding text)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_current$
DECLARE item gmi.gamalytic_collection_records%ROWTYPE; phase_content bytea;
    phase_name text; rebound bytea; matches integer; stamp timestamptz;
BEGIN
    IF p_owner IS NULL OR p_operation IS NULL OR p_binding IS NULL
       OR p_binding !~ '^[0-9a-f]{64}$'
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Commercial call owner unavailable.'; END IF;
    -- Immutable keys only before the existing policy/fee/owner/job lock order.
    SELECT * INTO item FROM gmi.gamalytic_collection_records
        WHERE owner_user_id=p_owner AND operation_id=p_operation AND binding_sha256=p_binding;
    IF item.operation_id IS NULL OR item.binding_sha256 IS DISTINCT FROM encode(sha256(item.binding_content),'hex')
       OR item.binding IS DISTINCT FROM convert_from(item.binding_content,'UTF8')::jsonb
    THEN RAISE EXCEPTION 'Commercial call custody unavailable.'; END IF;
    SELECT content,phase INTO phase_content,phase_name FROM gmi.gamalytic_collection_phases
        WHERE owner_user_id=p_owner AND attempt_id=item.attempt_id
            AND EXISTS(SELECT 1 FROM jsonb_array_elements(gmi.gamalytic_phase_calls_internal(content)) c
                WHERE gmi.news_binding_canonical(c,0)=item.binding_content);
    IF phase_content IS NULL THEN RAISE EXCEPTION 'Commercial call has no owned phase.'; END IF;
    IF phase_name='commercial_target' THEN
        rebound:=gmi.bind_automatic_gamalytic_target(p_owner,item.attempt_id,phase_content);
    ELSIF phase_name='commercial_comparisons' THEN
        rebound:=gmi.bind_automatic_gamalytic_comparisons(p_owner,item.attempt_id,phase_content);
    ELSE RAISE EXCEPTION 'Commercial call phase unavailable.';
    END IF;
    IF rebound IS DISTINCT FROM phase_content
    THEN RAISE EXCEPTION 'Commercial call phase changed.'; END IF;
    SELECT count(*) INTO matches FROM jsonb_array_elements(gmi.gamalytic_phase_calls_internal(rebound)) c
        WHERE gmi.news_binding_canonical(c,0)=item.binding_content;
    stamp:=clock_timestamp();
    IF matches<>1 OR stamp<(item.binding->>'created_at')::timestamptz
       OR stamp>=(item.binding->>'deadline_at')::timestamptz
       OR NOT EXISTS(SELECT 1 FROM gmi.gamalytic_allowance_control c
            JOIN gmi.gamalytic_allowance_policies p ON p.revision=c.revision
            WHERE c.singleton=1 AND p.policy->'enabled'='true'::jsonb
                AND p.sha256=item.binding->>'supplier_allowance_sha256')
    THEN RAISE EXCEPTION 'Commercial call permission or allowance unavailable.'; END IF;
    -- Receipt state is intentionally not a reusable permit. The atomic journal
    -- transition independently rejects duplicate dispatch or publication.
    RETURN true;
END;
$gamalytic_current$;
"""

COMMAND = """
CREATE FUNCTION gmi.automatic_gamalytic_collection_command(
    p_owner uuid,p_operation uuid,p_binding text,p_revision integer,p_action text,p_content bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_owned_command$
DECLARE attempt uuid; job gmi.product_jobs%ROWTYPE;
BEGIN
    IF p_owner IS NULL OR p_operation IS NULL OR p_binding IS NULL OR p_revision IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_action IS NULL OR p_action NOT IN('dispatch','observe','publish','fail','transport_failed','release')
    THEN RAISE EXCEPTION 'Commercial owned command unavailable.'; END IF;
    IF p_action IN('dispatch','publish') THEN
        IF gmi.require_automatic_gamalytic_call(p_owner,p_operation,p_binding) IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'Commercial current authority unavailable.'; END IF;
    ELSE
        -- Exact late accounting is allowed after cancellation/deadline/fence loss.
        -- It cannot dispatch, publish, reset allowance or erase an unknown call.
        SELECT attempt_id INTO attempt FROM gmi.gamalytic_collection_records
            WHERE owner_user_id=p_owner AND operation_id=p_operation AND binding_sha256=p_binding;
        SELECT * INTO job FROM gmi.product_jobs
            WHERE owner_user_id=p_owner AND request_id=attempt FOR UPDATE;
        IF job.request_id IS NULL
           OR job.session_id IS DISTINCT FROM NULLIF(current_setting('app.password_session_id',true),'')::uuid
           OR job.credential_digest IS DISTINCT FROM decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
           OR job.session_policy IS DISTINCT FROM NULLIF(current_setting('app.password_policy_version',true),'')
        THEN RAISE EXCEPTION 'Commercial observation proof unavailable.'; END IF;
    END IF;
    IF p_action='dispatch' THEN
        PERFORM gmi.source_dispatch_guard(p_owner,p_operation,'gamalytic','report','gamalytic-detail',false);
    END IF;
    RETURN gmi.gamalytic_collection_command_internal(
        p_owner,p_operation,p_binding,p_revision,p_action,p_content);
END;
$gamalytic_owned_command$;
"""
