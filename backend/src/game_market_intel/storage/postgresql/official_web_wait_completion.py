"""Completion-only delayed-log facade; never restore an old execution proof.

Reuse the admitted product/source/day/shared-budget command and its audit. These
wrappers add a narrow lookup capability, not caller-selected actions or limits.
"""

# Fixed SQL; inactive until full successor and restricted runtime installation.
# ruff: noqa: E501
READ_SIGNATURE = "read_official_web_wait_accounting(uuid,uuid,uuid,uuid)"
READ = """
CREATE FUNCTION gmi.read_official_web_wait_accounting(p_owner uuid,p_lookup uuid,p_worker uuid,p_operation uuid)
RETURNS TABLE(journal bytea,attempt jsonb,revision integer,pending_money boolean)
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_accounting_read$
BEGIN
    PERFORM gmi.require_official_web_wait_lookup_internal(p_owner,p_lookup,p_worker,p_operation,false);
    RETURN QUERY SELECT r.content,d.state,d.revision,
        r.record->>'money' IS NULL AND EXISTS(SELECT 1 FROM gmi.official_web_money_receipts m
            WHERE m.owner_user_id=r.owner_user_id AND m.operation_id=r.operation_id AND m.binding_sha256=r.binding_sha256)
      FROM gmi.official_web_collection_records r JOIN gmi.daily_product_attempts d
        ON d.owner_user_id=r.owner_user_id AND d.attempt_id=r.attempt_id
      WHERE r.owner_user_id=p_owner AND r.operation_id=p_operation;
END;
$web_wait_accounting_read$;
"""

CREDITS_SIGNATURE = "complete_official_web_wait_credits(uuid,uuid,uuid,integer,bytea,bytea,integer,bytea)"
CREDITS = """
CREATE FUNCTION gmi.complete_official_web_wait_credits(
    p_owner uuid,p_lookup uuid,p_worker uuid,p_product_revision integer,
    p_before bytea,p_after bytea,p_journal_revision integer,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_credit_post$
DECLARE v jsonb; b jsonb; l gmi.official_web_accounting_lookups%ROWTYPE;
BEGIN
    IF p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 262144
    THEN RAISE EXCEPTION 'Web lookup credit journal unavailable.'; END IF;
    v:=convert_from(p_content,'UTF8')::jsonb; b:=v->'binding';
    PERFORM gmi.require_official_web_wait_lookup_internal(p_owner,p_lookup,p_worker,(b->>'operation_id')::uuid,false);
    SELECT * INTO l FROM gmi.official_web_accounting_lookups
        WHERE owner_user_id=p_owner AND lookup_id=p_lookup AND worker_id=p_worker;
    -- Only a receipt obtained in this claim may be newly posted. Its fixed
    -- completion capability survives later cancellation/expiry; no new read is
    -- permitted by this wrapper, and the old product cannot be reopened.
    IF jsonb_typeof(v->'credits') IS DISTINCT FROM 'object'
       OR (v#>>'{credits,verified_at}')::timestamptz<l.claimed_at
       OR (v#>>'{credits,verified_at}')::timestamptz>l.lease_expires_at
       OR (l.outcome IN('missing','unavailable')
            AND (v#>>'{credits,verified_at}')::timestamptz>l.finished_at)
    THEN RAISE EXCEPTION 'Web lookup credit evidence exceeds its original claim.'; END IF;
    RETURN gmi.official_web_product_command_internal(p_owner,p_product_revision,p_before,p_after,
        p_journal_revision,'credits',p_content);
END;
$web_wait_credit_post$;
"""

BUDGET_SIGNATURE = "complete_official_web_wait_budget(uuid,uuid,uuid,integer,bytea,bytea,integer,bytea)"
BUDGET = """
CREATE FUNCTION gmi.complete_official_web_wait_budget(
    p_owner uuid,p_lookup uuid,p_worker uuid,p_product_revision integer,
    p_before bytea,p_after bytea,p_journal_revision integer,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_wait_budget_post$
DECLARE v jsonb; b jsonb;
BEGIN
    IF p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 262144
    THEN RAISE EXCEPTION 'Web lookup assessment journal unavailable.'; END IF;
    v:=convert_from(p_content,'UTF8')::jsonb; b:=v->'binding';
    PERFORM gmi.require_official_web_wait_lookup_internal(p_owner,p_lookup,p_worker,(b->>'operation_id')::uuid,false);
    -- Existing rules require independently posted credits, the opted-in quote,
    -- exactly the original full reserve and no retained unposted actual USD.
    -- Actual USD stays unknown; no cancellation, success or source field changes.
    RETURN gmi.official_web_product_command_internal(p_owner,p_product_revision,p_before,p_after,
        p_journal_revision,'assessment',p_content);
END;
$web_wait_budget_post$;
"""
FUNCTIONS = (
    (READ_SIGNATURE, READ),
    (CREDITS_SIGNATURE, CREDITS),
    (BUDGET_SIGNATURE, BUDGET),
)
RUNTIME_SIGNATURES = tuple(signature for signature, _ in FUNCTIONS)
