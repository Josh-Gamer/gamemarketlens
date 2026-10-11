"""Active-account selector with fixed projection and keyset pagination."""

# ruff: noqa: E501

SIGNATURE = "read_administration_accounts(uuid,text,uuid)"
READ = """
CREATE FUNCTION gmi.read_administration_accounts(p_actor uuid,p_search text,p_after uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $accounts$
DECLARE result jsonb; grant_value gmi.administration_grants;
BEGIN
    grant_value:=gmi.administration_guard(p_actor,'observe');
    IF NOT 'adjust_allowance'=ANY(grant_value.capabilities) THEN
        RAISE EXCEPTION 'Administration access denied.' USING ERRCODE='42501';
    END IF;
    IF p_search IS NULL OR octet_length(p_search)>320
        OR p_search<>btrim(p_search) OR p_search ~ '[[:cntrl:]]'
        OR p_after='00000000-0000-0000-0000-000000000000'
    THEN RAISE EXCEPTION 'Account query invalid.'; END IF;
    -- No fee/execution/target locks. Labels are projected only for active users.
    -- strpos is literal: wildcard characters cannot broaden an email search.
    WITH selected AS MATERIALIZED (
        SELECT u.user_id,CASE WHEN e.email_verified THEN e.normalized_email
            ELSE NULL END AS verified_email
        FROM gmi.users u LEFT JOIN gmi.external_identities e ON e.user_id=u.user_id
        WHERE u.status='active' AND u.deleted_at IS NULL
            AND (p_after IS NULL OR u.user_id>p_after)
            AND (p_search='' OR lower(u.user_id::text)=lower(p_search)
                OR (e.email_verified AND strpos(lower(e.normalized_email),lower(p_search))>0))
        ORDER BY u.user_id LIMIT 21
    ), page AS MATERIALIZED (
        SELECT user_id,verified_email,gmi.designated_test_account(user_id) AS exempt
        FROM selected ORDER BY user_id LIMIT 20
    )
    SELECT jsonb_build_object(
        'observed_at',clock_timestamp(),'search',p_search,'after_user_id',p_after,
        'items',coalesce((SELECT jsonb_agg(to_jsonb(p) ORDER BY user_id) FROM page p),'[]'::jsonb),
        'next_user_id',CASE WHEN (SELECT count(*) FROM selected)>20
            THEN (SELECT user_id FROM page ORDER BY user_id DESC LIMIT 1) ELSE NULL END,
        'policy_active',EXISTS(SELECT 1 FROM gmi.daily_product_control c
            JOIN gmi.daily_product_policies p ON p.version=c.active_version
            WHERE c.singleton=1)) INTO result;
    RETURN result;
END $accounts$;
"""
