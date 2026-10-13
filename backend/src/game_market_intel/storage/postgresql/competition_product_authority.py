"""Candidate caller-only B catalog read; installation grants no source use.

The successor owns the EXECUTE grant. Current SC30/SC31 composition never calls
this function. It exposes no other owner's catalog, credentials or raw receipts.
"""

# Reviewed PostgreSQL literal.
# ruff: noqa: E501

SIGNATURE = "read_competition_product_authority(uuid)"
READ = """
CREATE FUNCTION gmi.read_competition_product_authority(p_owner uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $competition_product_authority$
DECLARE catalog gmi.competition_collection_control%ROWTYPE;
BEGIN
    IF p_owner IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
    THEN RETURN jsonb_build_object('outcome','authentication_required'); END IF;
    SELECT * INTO catalog FROM gmi.competition_collection_control
        WHERE owner_user_id=p_owner AND enabled;
    IF catalog.owner_user_id IS NULL
    THEN RETURN jsonb_build_object('outcome','absent'); END IF;
    IF catalog.revision>2147483647
       OR catalog.plan->>'version' IS DISTINCT FROM 'strategic-competition-plan-v2'
       OR NOT EXISTS(SELECT 1 FROM gmi.competition_collection_control_events
            WHERE owner_user_id=p_owner AND revision=catalog.revision
                AND enabled AND plan=catalog.plan AND receipts=catalog.receipts)
       OR NOT EXISTS(SELECT 1 FROM gmi.strategy_control
            WHERE owner_user_id=p_owner AND enabled AND plan=catalog.plan->'model_plan')
    THEN RAISE EXCEPTION 'Competitive product authority differs.'; END IF;
    PERFORM gmi.validate_competition_plan(catalog.plan);
    RETURN jsonb_build_object('revision',catalog.revision,'plan',catalog.plan);
END;
$competition_product_authority$;
"""
