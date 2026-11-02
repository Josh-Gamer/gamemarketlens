"""Inactive operator proposals from the current adopted policy, never user prices.

No allowance, policy, original quote, receipt or budget is modified. A review
clears only the existing historical quote blocker for that exact corrected
quote; dispatch still passes all ordinary account, source and fee checks.
"""
# Reviewed fixed SQL and keys.
# ruff: noqa: E501

READ_SIGNATURE = "read_administration_web_quote_proposal(uuid,uuid,uuid,text,text)"
APPLY_SIGNATURE = "apply_administration_web_quote_proposal(uuid,uuid,uuid,text,text)"
FUNCTION_SIGNATURES = (READ_SIGNATURE, APPLY_SIGNATURE)

READ = """
CREATE FUNCTION gmi.read_administration_web_quote_proposal(
    p_actor uuid,p_owner uuid,p_operation uuid,p_receipt text,p_proposal text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $admin_web_proposal$
DECLARE item gmi.official_web_collection_records%ROWTYPE;
    receipt gmi.official_web_money_receipts%ROWTYPE; q jsonb; previous jsonb;
    old_quote jsonb; request jsonb; authority text; digest text; actor uuid;
    actual bigint; stamp timestamptz:=clock_timestamp();
BEGIN
    IF p_actor IS NULL OR p_owner IS NULL OR p_operation IS NULL
       OR '00000000-0000-0000-0000-000000000000'::uuid IN(p_actor,p_owner,p_operation)
       OR p_actor IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_receipt IS NULL OR p_receipt !~ '^[0-9a-f]{64}$'
       OR (p_proposal IS NOT NULL AND p_proposal !~ '^[0-9a-f]{64}$')
    THEN RAISE EXCEPTION 'Web review observation unavailable.' USING ERRCODE='42501'; END IF;
    PERFORM gmi.administration_guard(p_actor,'observe');
    SELECT * INTO item FROM gmi.official_web_collection_records
      WHERE owner_user_id=p_owner AND operation_id=p_operation;
    IF NOT FOUND THEN RETURN NULL; END IF;
    SELECT * INTO receipt FROM gmi.official_web_money_receipts
      WHERE owner_user_id=p_owner AND operation_id=p_operation AND receipt_sha256=p_receipt;
    IF NOT FOUND OR receipt.binding_sha256 IS DISTINCT FROM item.binding_sha256
       OR item.record->'money' IS DISTINCT FROM receipt.evidence
    THEN RETURN NULL; END IF;
    old_quote:=item.record#>'{binding,supplier_quote}';
    actual:=(receipt.evidence->>'actual_usd_nano')::bigint;
    IF actual<=(old_quote->>'reserve_usd_nano')::bigint
       OR (item.record#>>'{credits,charged_credits}')::numeric>(old_quote->>'maximum_credits')::numeric
    THEN RETURN NULL; END IF;

    -- A lost acknowledgement is found by the original immutable proposal even
    -- if the current policy was later disabled, replaced or expired.
    IF p_proposal IS NOT NULL THEN
        SELECT a.review INTO previous FROM gmi.official_web_quote_reviews a
          WHERE a.operation_id=p_operation AND a.review->>'receipt_sha256'=p_receipt
            AND encode(sha256(gmi.news_binding_canonical(
                (a.review-ARRAY['actor_user_id','reason']) ||
                jsonb_build_object('owner_user_id',p_owner,'operation_id',p_operation),0)),'hex')=p_proposal;
    END IF;
    IF previous IS NOT NULL THEN
        q:=previous->'replacement_quote'; authority:=previous->>'authority_sha256';
        actor:=(previous->>'actor_user_id')::uuid;
    ELSE
        -- Disabled admission does not block accounting review; this grants no
        -- dispatch permission. Only the selected, still-valid policy is used.
        SELECT p.policy->'official_web'->CASE
            WHEN item.record#>>'{binding,request,version}'='official-web-search-v1' THEN 'search_quote'
            WHEN item.record#>>'{binding,request,version}'='official-web-extract-v1' THEN 'extract_quote' END,
            p.sha256 INTO q,authority
          FROM gmi.uniform_research_control c
          JOIN gmi.uniform_research_policies p ON p.revision=c.revision
          WHERE c.singleton=1 AND p.sha256=encode(sha256(p.content),'hex')
            AND p.policy=convert_from(p.content,'UTF8')::jsonb
            AND p.policy->>'version'='uniform-research-policy-v9'
            AND (p.policy->>'starts_at')::timestamptz<=stamp
            AND (p.policy->'expires_at'='null'::jsonb OR (p.policy->>'expires_at')::timestamptz>stamp);
        IF NOT FOUND OR q IS NULL OR q='null'::jsonb
           OR q-ARRAY['pricing_evidence_sha256','reserve_usd_nano','charge_basis']
              IS DISTINCT FROM old_quote-ARRAY['pricing_evidence_sha256','reserve_usd_nano','charge_basis']
           OR q->>'charge_basis' IS DISTINCT FROM 'bounded-incremental-charge'
           OR COALESCE(q->>'pricing_evidence_sha256','') !~ '^[0-9a-f]{64}$'
           OR q->>'pricing_evidence_sha256' IS NOT DISTINCT FROM old_quote->>'pricing_evidence_sha256'
           OR jsonb_typeof(q->'reserve_usd_nano') IS DISTINCT FROM 'number'
           OR COALESCE(q->>'reserve_usd_nano','') !~ '^[0-9]+$'
           OR (q->>'reserve_usd_nano')::numeric NOT BETWEEN actual AND 9000000000000000
        THEN RETURN NULL; END IF;
        SELECT a.actor_user_id INTO actor FROM gmi.official_web_quote_reviews a
          WHERE a.operation_id=p_operation AND a.review->>'receipt_sha256'=p_receipt
            AND a.review->>'authority_sha256'=authority AND a.review->'replacement_quote'=q;
    END IF;
    request:=jsonb_build_object('owner_user_id',p_owner,'operation_id',p_operation,
        'authority_sha256',authority,'receipt_sha256',p_receipt,'replacement_quote',q);
    digest:=encode(sha256(gmi.news_binding_canonical(request,0)),'hex');
    IF p_proposal IS NOT NULL AND digest IS DISTINCT FROM p_proposal THEN RETURN NULL; END IF;
    RETURN jsonb_build_object('request',request,'proposal_sha256',digest,
        'original_reserved_usd_nano',(old_quote->>'reserve_usd_nano')::bigint,
        'actual_usd_nano',actual,'reviewed_by',actor);
END;
$admin_web_proposal$;
"""

APPLY = """
CREATE FUNCTION gmi.apply_administration_web_quote_proposal(
    p_actor uuid,p_owner uuid,p_operation uuid,p_receipt text,p_proposal text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $admin_web_proposal_apply$
DECLARE proposal jsonb; review jsonb;
BEGIN
    IF p_proposal IS NULL OR p_proposal !~ '^[0-9a-f]{64}$'
    THEN RAISE EXCEPTION 'Web review proposal unavailable.'; END IF;
    -- Match configuration's policy -> uniform-control -> money/owner order.
    -- The existing wrapper keeps the five-minute manual-recovery guard.
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18417,1);
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Web review accounting unavailable.'; END IF;
    PERFORM user_id FROM gmi.users WHERE user_id IN(p_actor,p_owner) ORDER BY user_id FOR UPDATE;
    proposal:=gmi.read_administration_web_quote_proposal(p_actor,p_owner,p_operation,p_receipt,NULL);
    IF proposal IS NULL OR proposal->>'proposal_sha256' IS DISTINCT FROM p_proposal
    THEN RAISE EXCEPTION 'Web review proposal changed or is unavailable.'; END IF;
    review:=((proposal->'request')-ARRAY['owner_user_id','operation_id'])
        || jsonb_build_object('actor_user_id',p_actor,'reason','verified-price-correction');
    PERFORM gmi.review_administration_web_quote(p_actor,p_owner,p_operation,
        gmi.news_binding_canonical(review,0));
    RETURN gmi.read_administration_web_quote_proposal(p_actor,p_owner,p_operation,p_receipt,p_proposal);
END;
$admin_web_proposal_apply$;
"""

FUNCTIONS = (READ, APPLY)


def security_statements() -> tuple[str, ...]:
    statements: list[str] = []
    for signature in FUNCTION_SIGNATURES:
        statements.extend(
            (
                f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner",
                f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC",
                f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_operator_runtime",
            )
        )
    return tuple(statements)
