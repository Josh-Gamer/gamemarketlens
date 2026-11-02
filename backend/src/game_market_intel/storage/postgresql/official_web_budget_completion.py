"""Original-proof wrappers composed by the inactive SC47 component installer."""
# Fixed SQL; no caller-selected action.
# ruff: noqa: E501

READ_SIGNATURE = "read_official_web_budget(uuid,uuid,text)"
POST_SIGNATURE = "complete_official_web_budget(uuid,integer,bytea,bytea,integer,bytea)"

READ = """
CREATE FUNCTION gmi.read_official_web_budget(p_owner uuid,p_operation uuid,p_binding text)
RETURNS TABLE(journal bytea,attempt jsonb,revision integer,pending_money boolean)
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_owned_budget_read$
BEGIN
    PERFORM gmi.require_official_web_completion_internal(p_owner,p_operation,p_binding);
    RETURN QUERY SELECT r.content,d.state,d.revision,
        r.record->>'money' IS NULL AND EXISTS(
            SELECT 1 FROM gmi.official_web_money_receipts m
            WHERE m.owner_user_id=r.owner_user_id AND m.operation_id=r.operation_id
                AND m.binding_sha256=r.binding_sha256)
      FROM gmi.official_web_collection_records r
      JOIN gmi.daily_product_attempts d ON d.owner_user_id=r.owner_user_id AND d.attempt_id=r.attempt_id
      WHERE r.owner_user_id=p_owner AND r.operation_id=p_operation AND r.binding_sha256=p_binding;
END;
$web_owned_budget_read$;
"""

POST = """
CREATE FUNCTION gmi.complete_official_web_budget(
    p_owner uuid,p_product_revision integer,p_before bytea,p_after bytea,p_journal_revision integer,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $web_owned_budget_post$
DECLARE v jsonb; b jsonb;
BEGIN
    IF p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 262144
    THEN RAISE EXCEPTION 'Web budget journal unavailable.'; END IF;
    v:=convert_from(p_content,'UTF8')::jsonb; b:=v->'binding';
    PERFORM gmi.require_official_web_completion_internal(p_owner,(b->>'operation_id')::uuid,
        encode(sha256(gmi.news_binding_canonical(b,0)),'hex'));
    -- The private command rejects retained actual money, validates full reserve,
    -- and atomically preserves shared, owner, product-day and audit accounting.
    RETURN gmi.official_web_product_command_internal(p_owner,p_product_revision,p_before,p_after,
        p_journal_revision,'assessment',p_content);
END;
$web_owned_budget_post$;
"""

FUNCTIONS = ((READ_SIGNATURE, READ), (POST_SIGNATURE, POST))
