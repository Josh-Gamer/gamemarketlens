"""Successor-only access projection; existing identity/action guards are unchanged."""

READ_ACCESS = """
CREATE OR REPLACE FUNCTION gmi.read_administration_access(p_actor uuid,p_request uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $admin$
DECLARE item gmi.administration_grants%ROWTYPE; stamp timestamptz;
    verified boolean:=false; sensitive_end timestamptz;
BEGIN
    item:=gmi.administration_identity(p_actor);
    stamp:=clock_timestamp();
    SELECT true,least(a.authenticated_at+interval '5 minutes',a.expires_at,
        s.idle_expires_at,s.absolute_expires_at)
    INTO verified,sensitive_end
    FROM gmi.administration_assurances a
    JOIN gmi.application_sessions s ON s.session_id=a.session_id
        AND s.user_id=a.owner_user_id
    WHERE a.owner_user_id=p_actor
        AND a.session_id=NULLIF(
            current_setting('app.password_session_id',true),'')::uuid
        AND a.grant_revision=item.revision AND a.verified_at>=item.changed_at
        AND a.authenticated_at<=a.verified_at AND a.verified_at<=stamp
        AND a.expires_at>stamp;
    verified:=coalesce(verified,false);
    IF sensitive_end<=stamp OR NOT verified THEN sensitive_end:=NULL; END IF;
    PERFORM gmi.administration_record(p_request,p_actor,'access_read',
        jsonb_build_object('grant_revision',item.revision,'reauthenticated',verified));
    RETURN jsonb_build_object('capabilities',item.capabilities,
        'reauthenticated',verified,'observed_at',stamp,
        'sensitive_expires_at',sensitive_end);
END $admin$;
"""
