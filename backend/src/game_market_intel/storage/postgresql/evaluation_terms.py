"""Read only the private terms needed to check one designated trial.

The policy reader already authenticates the account. Project the allowance
terms in the same transaction, without exposing account identifiers, supplier
plans, private approval references, usage history or unrelated source families.
"""

READ = "study_terms(uuid,uuid)"


def gateway() -> str:
    return f"""
CREATE FUNCTION gmi.study_terms(p_owner uuid,p_trial uuid) RETURNS bytea
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $terms$
DECLARE
    versions jsonb; allowances jsonb; result bytea; retention text;
BEGIN
    IF current_setting('transaction_isolation')<>'read committed'
       OR p_owner IS NULL OR p_trial IS NULL
       OR p_owner IS DISTINCT FROM
            nullif(current_setting('app.current_user_id',true),'')::uuid
       OR nullif(current_setting('app.password_session_id',true),'') IS NULL
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
       OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
       OR gmi.private_research_member(p_owner,p_trial) IS DISTINCT FROM true
       OR gmi.evaluation_policy_active() IS DISTINCT FROM true
    THEN RETURN NULL; END IF;
    SELECT m.report_retention,(
        SELECT jsonb_agg(v ORDER BY array_position(
            ARRAY['igdb','steam_store','steam_reviews','itad'],v->>'stream'))
        FROM jsonb_array_elements(t.private_use_versions) v
        WHERE v->>'stream' IN ('igdb','steam_store','steam_reviews','itad'))
    INTO STRICT retention,versions
    FROM gmi.private_research_members m JOIN gmi.research_trials t USING(trial_id)
    WHERE m.owner_user_id=p_owner AND m.trial_id=p_trial AND m.enabled
        AND t.private_enabled AND NOT t.closed;

    SELECT jsonb_agg(jsonb_build_object(
        'provider',provider,'request_limit',request_limit,'byte_limit',byte_limit,
        'account_reference',CASE WHEN provider='steam'
            AND account_reference='not_applicable' THEN 'not_applicable'
            ELSE encode(sha256(convert_to(account_reference,'UTF8')),'hex') END,
        'permission_snapshot',jsonb_build_object(
            'entitlement',a->'entitlement','use_versions',a->'use_versions',
            'plan',CASE WHEN provider='steam' AND a->>'plan'='not_applicable'
                THEN 'not_applicable' ELSE
                encode(sha256(convert_to(a->>'plan','UTF8')),'hex') END,
            'approval_reference',
                encode(sha256(convert_to(a->>'approval_reference','UTF8')),'hex'),
            'overage_exposure',a->'overage_exposure',
            'incremental_spend_ceiling',a->'incremental_spend_ceiling'))
        ORDER BY array_position(ARRAY['igdb','steam','itad'],provider))
    INTO allowances FROM (
        SELECT provider,request_limit,byte_limit,account_reference,
            permission_snapshot AS a
        FROM gmi.research_trial_sources WHERE trial_id=p_trial
            AND provider IN ('igdb','steam','itad')
            AND permission_snapshot @>
                '{{"overage_exposure":false,"incremental_spend_ceiling":0}}'
            AND jsonb_typeof(permission_snapshot->'plan')='string'
            AND jsonb_typeof(permission_snapshot->'approval_reference')='string'
            AND length(account_reference)>0
            AND length(permission_snapshot->>'plan')>0
            AND length(permission_snapshot->>'approval_reference')>0
    ) terms;
    IF (jsonb_array_length(versions)=4 AND jsonb_array_length(allowances)=3
        AND retention='until_manual_deletion') IS DISTINCT FROM true
    THEN RETURN NULL; END IF;
    result:=convert_to(jsonb_build_object('private',versions,'retention',retention,
        'allowances',allowances)::text,'UTF8');
    IF octet_length(result)>32768 THEN RETURN NULL; END IF;
    RETURN result;
END
$terms$;
REVOKE ALL ON FUNCTION gmi.{READ} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{READ} TO gmi_authenticated_runtime;
"""
