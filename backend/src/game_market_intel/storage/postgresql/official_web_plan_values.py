"""Inactive web policy/quote values; no account, page or dispatch authority.

The successor admission path must install these together with current execution,
credit, money and publication guards. No migration or runtime grant uses them yet.
"""
# Reviewed fixed SQL. Canonical hashing reuses the bounded saved-news serializer.
# ruff: noqa: E501

RESERVATIONS_SIGNATURE = "official_web_policy_reservations(jsonb)"
RESERVATIONS = """
CREATE FUNCTION gmi.official_web_policy_reservations(p_web jsonb)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_policy_reservations$
DECLARE q jsonb; field text; k text; amount bigint; result jsonb:='[]'::jsonb;
BEGIN
    IF jsonb_typeof(p_web) IS DISTINCT FROM 'object'
       OR NOT p_web ?& ARRAY['provider_permission','search_quote','extract_quote']
       OR p_web-ARRAY['provider_permission','page_permission','search_quote','extract_quote']<>'{}'::jsonb
       OR (p_web ? 'page_permission' AND (
            jsonb_typeof(p_web->'page_permission') IS DISTINCT FROM 'object'
            OR p_web#>'{page_permission,synthetic}' IS DISTINCT FROM p_web#>'{provider_permission,synthetic}'))
       OR jsonb_typeof(p_web->'provider_permission') IS DISTINCT FROM 'object'
       OR jsonb_typeof(p_web#>'{provider_permission,synthetic}') IS DISTINCT FROM 'boolean'
    THEN RAISE EXCEPTION 'Web supplier policy unavailable.'; END IF;
    FOREACH field IN ARRAY ARRAY['search_quote','extract_quote'] LOOP
        q:=p_web->field;
        IF jsonb_typeof(q) IS DISTINCT FROM 'object'
           OR NOT q ?& ARRAY['supplier','account_sha256','allowance_sha256',
                'pricing_evidence_sha256','maximum_requests','maximum_credits',
                'currency','unit','reserve_usd_nano','charge_basis','synthetic']
           OR q-ARRAY['supplier','account_sha256','allowance_sha256',
                'pricing_evidence_sha256','maximum_requests','maximum_credits',
                'currency','unit','reserve_usd_nano','charge_basis','synthetic','budget_accounting']<>'{}'::jsonb
           OR (q ? 'budget_accounting' AND q->>'budget_accounting'
                IS DISTINCT FROM 'matched-log-full-reservation-v1')
           OR q->>'supplier' IS DISTINCT FROM 'tavily'
           OR q->'maximum_requests' IS DISTINCT FROM '1'::jsonb
           OR q->'maximum_credits' IS DISTINCT FROM '1'::jsonb
           OR q->>'currency' IS DISTINCT FROM 'USD'
           OR q->>'unit' IS DISTINCT FROM 'usd_nano'
           OR q->'synthetic' IS DISTINCT FROM p_web#>'{provider_permission,synthetic}'
           OR jsonb_typeof(q->'reserve_usd_nano') IS DISTINCT FROM 'number'
           OR COALESCE(q->>'reserve_usd_nano','') !~ '^(0|[1-9][0-9]{0,15})$'
           OR COALESCE(q->>'charge_basis','') NOT IN('bounded-incremental-charge','verified-included-charge')
        THEN RAISE EXCEPTION 'Web supplier quote unavailable.'; END IF;
        FOREACH k IN ARRAY ARRAY['account_sha256','allowance_sha256','pricing_evidence_sha256'] LOOP
            IF jsonb_typeof(q->k) IS DISTINCT FROM 'string'
               OR COALESCE(q->>k,'') !~ '^[0-9a-f]{64}$'
            THEN RAISE EXCEPTION 'Web supplier quote evidence unavailable.'; END IF;
        END LOOP;
        amount:=(q->>'reserve_usd_nano')::bigint;
        IF amount NOT BETWEEN 0 AND 9000000000000000
           OR ((amount=0) IS DISTINCT FROM (q->>'charge_basis'='verified-included-charge'))
        THEN RAISE EXCEPTION 'Web monetary quote differs from its basis.'; END IF;
        result:=result || jsonb_build_array(jsonb_build_object(
            'source',CASE WHEN field='search_quote' THEN 'official_web_search' ELSE 'official_web_extract' END,
            'quote_sha256',encode(sha256(gmi.news_binding_canonical(q,0)),'hex'),
            'reserved_units',amount));
    END LOOP;
    IF p_web#>'{search_quote,account_sha256}' IS DISTINCT FROM p_web#>'{extract_quote,account_sha256}'
       OR p_web#>'{search_quote,allowance_sha256}' IS DISTINCT FROM p_web#>'{extract_quote,allowance_sha256}'
    THEN RAISE EXCEPTION 'Web supplier accounts or allowances differ.'; END IF;
    RETURN result;
END;
$web_policy_reservations$;
"""

RISK_SIGNATURE = "official_web_reservation_risk(jsonb)"
RISK = """
CREATE FUNCTION gmi.official_web_reservation_risk(p_sources jsonb)
RETURNS bigint LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_reservation_risk$
DECLARE item jsonb; ordinal bigint; total numeric:=0;
BEGIN
    IF jsonb_typeof(p_sources) IS DISTINCT FROM 'array'
       OR jsonb_array_length(p_sources)<>2
    THEN RAISE EXCEPTION 'Web reservation inventory unavailable.'; END IF;
    FOR item,ordinal IN SELECT value,ord FROM jsonb_array_elements(p_sources)
            WITH ORDINALITY s(value,ord) LOOP
        IF jsonb_typeof(item) IS DISTINCT FROM 'object'
           OR NOT item ?& ARRAY['source','quote_sha256','reserved_units']
           OR item-ARRAY['source','quote_sha256','reserved_units']<>'{}'::jsonb
           OR item->>'source' IS DISTINCT FROM
                (CASE WHEN ordinal=1 THEN 'official_web_search' ELSE 'official_web_extract' END)
           OR jsonb_typeof(item->'quote_sha256') IS DISTINCT FROM 'string'
           OR COALESCE(item->>'quote_sha256','') !~ '^[0-9a-f]{64}$'
           OR jsonb_typeof(item->'reserved_units') IS DISTINCT FROM 'number'
           OR COALESCE(item->>'reserved_units','') !~ '^(0|[1-9][0-9]{0,15})$'
           OR (item->>'reserved_units')::numeric NOT BETWEEN 0 AND 9000000000000000
        THEN RAISE EXCEPTION 'Web reservation differs.'; END IF;
        total:=total+(item->>'reserved_units')::numeric;
    END LOOP;
    IF total>9000000000000000 THEN RAISE EXCEPTION 'Web risk bound exceeded.'; END IF;
    RETURN total::bigint;
END;
$web_reservation_risk$;
"""

FUNCTIONS = ((RESERVATIONS_SIGNATURE, RESERVATIONS), (RISK_SIGNATURE, RISK))
