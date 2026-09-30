"""Private report image grants reuse finite durable visual custody without reset."""

CONFIGURE = """
CREATE FUNCTION gmi.private_report_visual(
    p_trial uuid,p_report text,p_digest text,p_game integer
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $private_visual$
DECLARE
    owner_id uuid;
    document jsonb;
    began timestamptz;
    item record;
BEGIN
    owner_id:=NULLIF(current_setting('app.current_user_id',true),'')::uuid;
    IF owner_id IS NULL OR p_trial IS NULL
       OR NOT gmi.private_research_member(owner_id,p_trial)
       OR gmi.password_business_guard(owner_id) IS DISTINCT FROM true
       OR p_report IS NULL OR p_report !~ '^report-[0-9a-f]{12}$'
       OR p_digest IS NULL OR p_digest !~ '^[0-9a-f]{64}$'
       OR p_game IS NULL OR p_game<1
    THEN RETURN NULL; END IF;
    -- Serialize only this member's new grants. Never replenish an old report.
    PERFORM 1 FROM gmi.private_research_members
        WHERE trial_id=p_trial AND owner_user_id=owner_id FOR UPDATE;
    SELECT * INTO item FROM gmi.saved_report_visual_admissions
        WHERE owner_user_id=owner_id AND report_id=p_report FOR UPDATE;
    IF FOUND THEN
        IF item.closed OR item.configuration->>'canonical_sha256'<>p_digest
           OR item.configuration->>'game_id'<>p_game::text
        THEN RETURN NULL; END IF;
        RETURN item.configuration;
    END IF;
    IF NOT EXISTS(SELECT 1 FROM gmi.joint_identity_manifests m
        JOIN gmi.research_trial_manifests t USING(manifest_id)
        WHERE t.trial_id=p_trial AND m.owner_user_id=owner_id AND NOT m.revoked
          AND m.scope->'research_object'->>'canonical_source'='IGDB'
          AND m.scope->'research_object'->>'canonical_source_id'=p_game::text)
    THEN RETURN NULL; END IF;
    began:=date_trunc('second',clock_timestamp());
    document:=jsonb_build_object(
        'version','saved-report-visual-v2','admission_id',gen_random_uuid(),
        'owner_user_id',owner_id,'report_id',p_report,'canonical_sha256',p_digest,
        'game_id',p_game,'starts_at',to_char(began AT TIME ZONE 'UTC',
            'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'ends_at',to_char((began+interval '1 hour') AT TIME ZONE 'UTC',
            'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'display_ends_at',to_char((began+interval '30 days') AT TIME ZONE 'UTC',
            'YYYY-MM-DD"T"HH24:MI:SS"Z"'),
        'web_preparations',1,'pdf_preparations',1,
        'bytes_per_preparation',8388608,'delivery','private-owner',
        'use_basis','private-research-visual-v1');
    IF gmi.configure_saved_report_visual('adopt',document) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Private visual admission unavailable.'; END IF;
    RETURN document;
END;
$private_visual$;
"""

CLEANUP = """
CREATE FUNCTION gmi.expire_private_report_visuals()
RETURNS integer LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $private_visual_expiry$
DECLARE removed integer;
BEGIN
    -- Only already expired private-cache bytes. Claims and old grants survive.
    WITH expired AS (
        SELECT admission_id FROM gmi.saved_report_visual_admissions
        WHERE configuration->>'use_basis'='private-research-visual-v1'
          AND (closed OR display_ends_at<=clock_timestamp())
          AND (web_cache IS NOT NULL OR pdf_cache IS NOT NULL)
        ORDER BY display_ends_at,admission_id LIMIT 100 FOR UPDATE SKIP LOCKED
    )
    UPDATE gmi.saved_report_visual_admissions
        SET web_cache=NULL,pdf_cache=NULL
        WHERE admission_id IN (SELECT admission_id FROM expired);
    GET DIAGNOSTICS removed=ROW_COUNT;
    RETURN removed;
END;
$private_visual_expiry$;
"""
