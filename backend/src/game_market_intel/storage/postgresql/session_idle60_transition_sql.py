"""Finite V2-to-V3 policy adoption; never invoked by migration or startup."""

CONTRACT = "gml-security-v25-session-idle60"

# Preserve the existing operator-only signature and ACL. V1-to-V2 still requires
# adopt_password_revalidation; this function cannot replace that adoption.
TRANSITION = """
CREATE OR REPLACE FUNCTION gmi.transition_research_session_policy(
    p_request uuid,p_expected text,p_target text,
    p_issuer text,p_tenant text,p_connection text,p_origin text) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $idle60$
DECLARE prior gmi.session_policy_transition%ROWTYPE;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles r
        WHERE r.rolname=session_user AND r.rolcanlogin AND NOT
        (r.rolsuper OR r.rolcreatedb OR r.rolcreaterole OR r.rolreplication
         OR r.rolbypassrls))
       OR (SELECT count(*) FROM pg_catalog.pg_auth_members m
           JOIN pg_catalog.pg_roles r ON r.oid=m.member
           WHERE r.rolname IN (session_user,'gmi_operator_runtime')) <> 1
       OR NOT EXISTS (SELECT 1 FROM pg_catalog.pg_auth_members m
           JOIN pg_catalog.pg_roles r ON r.oid=m.member
           JOIN pg_catalog.pg_roles c ON c.oid=m.roleid
           WHERE r.rolname=session_user AND c.rolname='gmi_operator_runtime'
             AND m.inherit_option AND NOT m.set_option AND NOT m.admin_option)
    THEN RAISE EXCEPTION 'Session policy operator required.'; END IF;
    IF p_request IS NULL
       OR p_expected IS DISTINCT FROM 'r5-research-idle1800-absolute14400-v2'
       OR p_target IS DISTINCT FROM 'r5-research-idle3600-absolute14400-v3'
    THEN RAISE EXCEPTION 'Session policy transition rejected.'; END IF;
    -- Exclusive from the start: never upgrade a shared policy lock.
    PERFORM pg_advisory_xact_lock(18417,1);
    IF gmi.security_contract_version()<>'gml-security-v25-session-idle60'
       OR NOT EXISTS(SELECT 1 FROM gmi.password_security_policy
            WHERE singleton=1 AND active AND issuer=p_issuer AND tenant=p_tenant
                AND connection_id=p_connection AND target_origin=p_origin)
       OR NOT EXISTS(SELECT 1 FROM gmi.password_revalidation_policy
            WHERE singleton=1 AND required AND request_id IS NOT NULL)
    THEN RAISE EXCEPTION 'Session policy configuration mismatch.'; END IF;
    SELECT * INTO prior FROM gmi.session_policy_transition WHERE singleton=2;
    IF FOUND THEN
        IF prior.request_id<>p_request OR NOT EXISTS(
            SELECT 1 FROM gmi.password_security_policy
            WHERE singleton=1 AND active AND version=p_target)
        THEN RAISE EXCEPTION 'Session policy transition conflict.'; END IF;
        RETURN jsonb_build_object('outcome','transitioned','request_id',p_request);
    END IF;
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT EXISTS(SELECT 1 FROM gmi.password_security_policy
            WHERE singleton=1 AND active AND version=p_expected)
       OR EXISTS(SELECT 1 FROM gmi.research_cost_control
            WHERE enabled OR active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.research_cost_owners WHERE active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.research_cost_operations WHERE NOT slot_released)
       OR EXISTS(SELECT 1 FROM gmi.model_queue
            WHERE state IN ('waiting','ready','running','recovering'))
       OR EXISTS(SELECT 1 FROM gmi.source_turns WHERE state IN ('waiting','running'))
    THEN RAISE EXCEPTION 'Close and drain before session policy adoption.'; END IF;
    -- Unknown remote fees may remain held; this changes no fee or execution row.
    UPDATE gmi.password_security_policy SET version=p_target WHERE singleton=1;
    INSERT INTO gmi.session_policy_transition
        VALUES(2,p_request,p_expected,p_target,clock_timestamp());
    RETURN jsonb_build_object('outcome','transitioned','request_id',p_request);
END $idle60$;
"""
