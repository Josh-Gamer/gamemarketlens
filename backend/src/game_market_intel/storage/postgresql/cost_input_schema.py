"""SC19 frozen maximum-input policies and an operator-only atomic transition."""

import json

FUNCTIONS = ("calibrate_model_cost_policy", "inspect_model_cost_calibration")
OLD_POLICY = {
    "version": "r1r4-gpt6-luna-2026-09-23-v1",
    "model": "gpt-6-luna",
    "currency": "USD",
    "unit": "usd_nano",
    "synthetic": False,
    "bound_method": "responses-full-context-v1",
    "settlement": "openai-direct-gpt6-luna-standard-2026-09-23-v1",
    "input_ceiling": 1050000,
    "extraction_output": 4096,
    "synthesis_output": 6144,
    "request_bytes": 262144,
    "input_rate": 250,
    "cached_input_rate": 20,
    "output_rate": 750,
    "service_tier": "default",
    "source_policy": "existing-free-sources-v1",
}
NEW_POLICY = {
    **OLD_POLICY,
    "version": "r1r4-gpt6-luna-max-input-v2",
    "bound_method": "responses-max-input-v1",
    "input_ceiling": 922000,
}
OLD_TRANSLATION = {
    **OLD_POLICY,
    "version": str(OLD_POLICY["version"]) + ".translation-v1",
    "translation_output": 32768,
}
NEW_TRANSLATION = {
    **NEW_POLICY,
    "version": str(NEW_POLICY["version"]) + ".translation-v1",
    "translation_output": 32768,
}

# Same role shape as the retained R1 transition; no caller-supplied actor.
OPERATOR_GUARD = """
    IF NOT EXISTS (SELECT 1 FROM pg_roles r
        WHERE r.rolname=session_user AND r.rolcanlogin AND NOT
        (r.rolsuper OR r.rolcreatedb OR r.rolcreaterole OR r.rolreplication
         OR r.rolbypassrls))
       OR (SELECT count(*) FROM pg_auth_members m
           JOIN pg_roles r ON r.oid=m.member
           WHERE r.rolname IN (session_user,'gmi_operator_runtime'))<>1
       OR NOT EXISTS (SELECT 1 FROM pg_auth_members m
           JOIN pg_roles r ON r.oid=m.member JOIN pg_roles c ON c.oid=m.roleid
           WHERE r.rolname=session_user AND c.rolname='gmi_operator_runtime'
             AND m.inherit_option AND NOT m.set_option AND NOT m.admin_option)
    THEN RAISE EXCEPTION 'Model cost calibration unavailable.'; END IF;
    IF p_request IS NULL OR p_request='00000000-0000-0000-0000-000000000000'::uuid
    THEN RAISE EXCEPTION 'Model cost calibration request unavailable.'; END IF;
"""

TRANSITION = """
CREATE FUNCTION gmi.calibrate_model_cost_policy(p_request uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $cost_input_transition$
DECLARE
    control gmi.research_cost_control%ROWTYPE;
    translation gmi.report_translation_control%ROWTYPE;
    prior gmi.research_cost_policy_transitions%ROWTYPE;
    result jsonb;
    actor_hash text;
BEGIN
__GUARD__
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    SELECT * INTO control FROM gmi.research_cost_control
        WHERE singleton=1 FOR UPDATE;
    SELECT * INTO translation FROM gmi.report_translation_control
        WHERE singleton=1 FOR UPDATE;
    SELECT * INTO prior FROM gmi.research_cost_policy_transitions
        WHERE request_id=p_request;
    IF FOUND THEN
        IF prior.old_policy IS DISTINCT FROM '__OLD__'::jsonb
           OR prior.new_policy IS DISTINCT FROM '__NEW__'::jsonb
           OR prior.receipt->>'kind' IS DISTINCT FROM 'max-input-v1'
           OR control.policy IS DISTINCT FROM '__NEW__'::jsonb
           OR (translation.singleton IS NOT NULL
               AND translation.policy IS DISTINCT FROM '__NEW_TRANSLATION__'::jsonb)
        THEN RAISE EXCEPTION 'Model cost calibration conflict.'; END IF;
        RETURN prior.receipt;
    END IF;
    IF control.singleton IS NULL OR control.enabled IS DISTINCT FROM false
       OR control.policy IS DISTINCT FROM '__OLD__'::jsonb
       OR control.active_count<>0
       OR EXISTS(SELECT 1 FROM gmi.research_cost_owners WHERE active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.model_queue
           WHERE state IN ('waiting','ready','running','recovering'))
       OR EXISTS(SELECT 1 FROM gmi.strategy_control WHERE enabled)
       OR (translation.singleton IS NOT NULL
           AND translation.policy IS DISTINCT FROM '__OLD_TRANSLATION__'::jsonb)
    THEN RAISE EXCEPTION 'Close and drain admission before cost calibration.'; END IF;
    -- All historical operations, receipts, risk holds and balances remain exact.
    -- Existing strategic grants are not rewritten or reactivated by this action.
    UPDATE gmi.research_cost_control SET policy='__NEW__'::jsonb WHERE singleton=1;
    UPDATE gmi.report_translation_control SET policy='__NEW_TRANSLATION__'::jsonb
        WHERE singleton=1;
    actor_hash:=encode(sha256(convert_to(session_user,'UTF8')),'hex');
    result:=jsonb_build_object('kind','max-input-v1','outcome','calibrated',
        'request_id',p_request,'enabled',false,
        'spent_units',control.spent_units,'held_units',control.held_units,
        'active_count',control.active_count,'limit_units',control.limit_units,
        'max_active',control.max_active,
        'translation_configured',translation.singleton IS NOT NULL,
        'translation_enabled',translation.enabled,
        'old_sha256',encode(sha256(convert_to(('__OLD__'::jsonb)::text,'UTF8')),'hex'),
        'new_sha256',encode(sha256(convert_to(('__NEW__'::jsonb)::text,'UTF8')),'hex'),
        'actor_sha256',actor_hash);
    INSERT INTO gmi.research_cost_policy_transitions(
        request_id,old_policy,new_policy,old_sha256,new_sha256,actor_sha256,
        receipt,occurred_at)
    VALUES(p_request,'__OLD__'::jsonb,'__NEW__'::jsonb,
        result->>'old_sha256',result->>'new_sha256',actor_hash,result,clock_timestamp());
    RETURN result;
END;
$cost_input_transition$;
"""

INSPECT = """
CREATE FUNCTION gmi.inspect_model_cost_calibration(p_request uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $cost_input_inspect$
DECLARE prior gmi.research_cost_policy_transitions%ROWTYPE;
BEGIN
__GUARD__
    SELECT * INTO prior FROM gmi.research_cost_policy_transitions
        WHERE request_id=p_request;
    IF FOUND THEN
        IF prior.old_policy IS DISTINCT FROM '__OLD__'::jsonb
           OR prior.new_policy IS DISTINCT FROM '__NEW__'::jsonb
           OR prior.receipt->>'kind' IS DISTINCT FROM 'max-input-v1'
        THEN RAISE EXCEPTION 'Model cost calibration conflict.'; END IF;
        RETURN prior.receipt;
    END IF;
    RETURN jsonb_build_object('request_id',p_request,'outcome',
        CASE WHEN EXISTS(SELECT 1 FROM gmi.research_cost_control
            WHERE singleton=1 AND policy='__OLD__'::jsonb)
        THEN 'not_committed' ELSE 'unknown' END);
END;
$cost_input_inspect$;
"""


def new_policy_json() -> str:
    """Frozen constructor for the migration's closed SQL predicate."""
    return json.dumps(NEW_POLICY)


def statements() -> tuple[str, str]:
    """Expand frozen literals; never accepts external SQL or policy."""
    replacements = {
        "__GUARD__": OPERATOR_GUARD,
        "__OLD__": json.dumps(OLD_POLICY),
        "__NEW__": json.dumps(NEW_POLICY),
        "__OLD_TRANSLATION__": json.dumps(OLD_TRANSLATION),
        "__NEW_TRANSLATION__": json.dumps(NEW_TRANSLATION),
    }
    result = []
    for source in (TRANSITION, INSPECT):
        for old, new in replacements.items():
            source = source.replace(old, new)
        result.append(source)
    return result[0], result[1]
