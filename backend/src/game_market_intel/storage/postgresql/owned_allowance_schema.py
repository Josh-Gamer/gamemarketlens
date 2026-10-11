"""Owner-only effective allowance reads; no operator authority is inherited."""

SIGNATURE = "read_owned_daily_product_allowance(uuid,date,text)"

READ = """
CREATE FUNCTION gmi.read_owned_daily_product_allowance(
    p_owner uuid,p_day date,p_policy text) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $owned_allowance$
DECLARE policy jsonb; personal gmi.administration_allowances%ROWTYPE;
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM
        NULLIF(current_setting('app.current_user_id',true),'')::uuid
        OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Allowance identity unavailable.' USING ERRCODE='42501';
    END IF;
    IF p_day IS NULL OR NOT isfinite(p_day)
        OR p_day IS DISTINCT FROM (clock_timestamp() AT TIME ZONE 'UTC')::date
        OR p_policy IS NULL
    THEN RAISE EXCEPTION 'Allowance window unavailable.'; END IF;
    -- The authenticated UoW already holds the owner lock used by adjustments.
    -- Never take policy/execution/fee locks after that owner.
    SELECT p.limits INTO policy FROM gmi.daily_product_control c
        JOIN gmi.daily_product_policies p ON p.version=c.active_version
        WHERE c.singleton=1 AND p.version=p_policy;
    IF policy IS NULL THEN RAISE EXCEPTION 'Allowance policy changed.'; END IF;
    IF NOT gmi.designated_test_account(p_owner) THEN
        SELECT * INTO personal FROM gmi.administration_allowances
            WHERE owner_user_id=p_owner AND day=p_day AND policy_version=p_policy;
    END IF;
    RETURN jsonb_build_object('owner_user_id',p_owner,'day',p_day,
        'policy_version',p_policy,'revision',COALESCE(personal.revision,0),
        'limits',policy||COALESCE(personal.limits,'{}'::jsonb));
END $owned_allowance$;
"""
