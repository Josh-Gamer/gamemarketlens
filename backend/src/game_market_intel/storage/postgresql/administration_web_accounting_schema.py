"""Bounded administrator source-ledger view; no provider read or mutation."""
# Fixed identifiers and JSON keys only.
# ruff: noqa: E501

SIGNATURE = "read_administration_web_accounting(uuid,uuid,uuid)"

READ = """
CREATE FUNCTION gmi.read_administration_web_accounting(p_actor uuid,p_owner uuid,p_after uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $admin_web_accounting$
DECLARE items jsonb; next_id uuid;
BEGIN
    IF p_actor IS NULL OR p_owner IS NULL
       OR '00000000-0000-0000-0000-000000000000'::uuid IN(p_actor,p_owner)
       OR p_after='00000000-0000-0000-0000-000000000000'::uuid
       OR p_actor IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Web accounting observation unavailable.' USING ERRCODE='42501'; END IF;
    PERFORM gmi.administration_guard(p_actor,'observe');
    WITH picked AS (
        SELECT r.* FROM gmi.official_web_collection_records r
        WHERE r.owner_user_id=p_owner AND (p_after IS NULL OR r.operation_id>p_after)
        ORDER BY r.operation_id LIMIT 21
    ), numbered AS (
        SELECT p.*,row_number() OVER(ORDER BY operation_id) AS position FROM picked p
    ), visible AS (
        SELECT n.*,m.evidence AS receipt,m.receipt_sha256,
            (record#>>'{binding,supplier_quote,reserve_usd_nano}')::bigint AS reserve,
            (record#>>'{money,actual_usd_nano}')::bigint AS actual
        FROM numbered n LEFT JOIN gmi.official_web_money_receipts m
          ON m.owner_user_id=n.owner_user_id AND m.operation_id=n.operation_id
        WHERE position<=20
    )
    SELECT COALESCE(jsonb_agg(jsonb_build_object(
        'operation_id',v.operation_id,'attempt_id',v.attempt_id,
        'source',CASE v.record#>>'{binding,request,version}' WHEN 'official-web-search-v1'
            THEN 'official_web_search' ELSE 'official_web_extract' END,
        'created_at',v.record#>>'{binding,created_at}','state',v.record->>'state',
        'reserved_usd_nano',v.reserve,
        'held_usd_nano',CASE WHEN v.actual IS NOT NULL OR v.record->>'state'='released'
            OR v.record->>'budget_assessment' IS NOT NULL THEN 0 ELSE v.reserve END,
        'assessed_usd_nano',CASE WHEN v.actual IS NULL AND v.record->>'budget_assessment' IS NOT NULL
            THEN (v.record#>>'{budget_assessment,assessed_usd_nano}')::bigint ELSE 0 END,
        'original_assessed_usd_nano',(v.record#>>'{budget_assessment,assessed_usd_nano}')::bigint,
        'budget_assessed_at',v.record#>>'{budget_assessment,assessed_at}',
        'actual_usd_nano',v.actual,'verified_usd_nano',(v.receipt->>'actual_usd_nano')::bigint,
        'receipt_sha256',v.receipt_sha256,
        'money_status',CASE
            WHEN v.actual IS NOT NULL THEN 'posted'
            WHEN v.receipt_sha256 IS NOT NULL THEN 'posting_pending'
            WHEN v.record->>'state'='released' THEN 'released'
            WHEN v.record->>'state'='reserved' THEN 'not_dispatched'
            WHEN v.record->>'budget_assessment' IS NOT NULL THEN 'budget_assessed'
            ELSE 'unknown' END,
        'actual_credits',v.record#>>'{credits,charged_credits}',
        'held_credits',CASE WHEN v.record->>'state'='released' OR v.record->>'credits' IS NOT NULL THEN '0' ELSE '1' END,
        'quote_review_required',COALESCE(v.actual>v.reserve,false) AND NOT EXISTS(
            SELECT 1 FROM gmi.official_web_quote_reviews q WHERE q.operation_id=v.operation_id
              AND (q.review#>>'{replacement_quote,reserve_usd_nano}')::bigint>=v.actual
        )
    ) ORDER BY v.operation_id),'[]'::jsonb),
    CASE WHEN (SELECT count(*) FROM picked)>20 THEN
        (SELECT operation_id FROM visible ORDER BY operation_id DESC LIMIT 1)
        ELSE NULL END
    INTO items,next_id FROM visible v;
    RETURN jsonb_build_object('owner_user_id',p_owner,'after_operation_id',p_after,
        'items',items,'next_operation_id',next_id);
END;
$admin_web_accounting$;
"""


def security_statements() -> tuple[str, ...]:
    return (
        f"ALTER FUNCTION gmi.{SIGNATURE} OWNER TO gmi_auth_function_owner",
        f"REVOKE ALL ON FUNCTION gmi.{SIGNATURE} FROM PUBLIC",
        f"GRANT EXECUTE ON FUNCTION gmi.{SIGNATURE} TO gmi_operator_runtime",
    )
