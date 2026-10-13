"""Pure bounded source-receipt transitions; no owner, model or fee authority.

The future owning command must lock the exact registered source run and check
its plan, parent, session and source turn. These helpers do not grant dispatch.
"""

# Candidate literals: PostgreSQL18.6 component checks passed on October12.
# Owning-command component checks are separate; registration/adoption are pending.
# ruff: noqa: E501
VALIDATE = """
CREATE FUNCTION gmi.competition_receipts_validate(p_rows jsonb)
RETURNS void LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $competition_validate$
DECLARE item jsonb; call_value jsonb; observation jsonb; stage text; state text;
    expected_bytes integer; expected_seconds integer;
BEGIN
    IF jsonb_typeof(p_rows) IS DISTINCT FROM 'array'
       OR octet_length(p_rows::text)>32768
    THEN RAISE EXCEPTION 'Collection receipts unavailable.'; END IF;
    IF jsonb_array_length(p_rows) NOT BETWEEN 1 AND 30
    THEN RAISE EXCEPTION 'Collection receipt count unavailable.'; END IF;
    FOR item IN SELECT value FROM jsonb_array_elements(p_rows) LOOP
        IF jsonb_typeof(item) IS DISTINCT FROM 'object'
        THEN RAISE EXCEPTION 'Collection receipt shape unavailable.'; END IF;
        IF (SELECT count(*) FROM jsonb_object_keys(item))<>4
           OR item-ARRAY['call','state','observation','spent_usd_nano']<>'{}'::jsonb
        THEN RAISE EXCEPTION 'Collection receipt fields unavailable.'; END IF;
        call_value:=item->'call';
        IF jsonb_typeof(call_value) IS DISTINCT FROM 'object'
        THEN RAISE EXCEPTION 'Collection call unavailable.'; END IF;
        stage:=call_value->>'stage'; state:=item->>'state';
        IF (SELECT count(*) FROM jsonb_object_keys(call_value))<>5
           OR call_value-ARRAY['call_id','stage','request_sha256','response_bytes','timeout_seconds']<>'{}'::jsonb
           OR COALESCE(stage,'') NOT IN ('token','validate','games','revoke','history')
           OR COALESCE(state,'') NOT IN ('reserved','dispatched','returned','settled','released')
           OR jsonb_typeof(call_value->'call_id') IS DISTINCT FROM 'string'
           OR jsonb_typeof(call_value->'request_sha256') IS DISTINCT FROM 'string'
           OR COALESCE(call_value->>'request_sha256','') !~ '^[0-9a-f]{64}$'
        THEN RAISE EXCEPTION 'Collection call fields unavailable.'; END IF;
        IF stage='history' THEN
            IF call_value->>'call_id' !~ '^history-[0-5]$'
            THEN RAISE EXCEPTION 'Collection history identity unavailable.'; END IF;
        ELSE
            IF call_value->>'call_id' !~ ('^igdb-[1-9][0-9]{0,9}-' || stage || '$')
               OR split_part(call_value->>'call_id','-',2)::bigint>2147483647
            THEN RAISE EXCEPTION 'Collection profile identity unavailable.'; END IF;
        END IF;
        expected_bytes:=CASE stage WHEN 'token' THEN 8192 WHEN 'validate' THEN 8192
            WHEN 'games' THEN 524288 WHEN 'revoke' THEN 1024 ELSE 1048576 END;
        expected_seconds:=CASE stage WHEN 'validate' THEN 3 WHEN 'games' THEN 8
            WHEN 'history' THEN 8 ELSE 4 END;
        IF call_value->'response_bytes' IS DISTINCT FROM to_jsonb(expected_bytes)
           OR call_value->'timeout_seconds' IS DISTINCT FROM to_jsonb(expected_seconds)
           OR (state='settled' AND item->'spent_usd_nano' IS DISTINCT FROM '0'::jsonb)
           OR (state<>'settled' AND item->'spent_usd_nano' IS DISTINCT FROM 'null'::jsonb)
        THEN RAISE EXCEPTION 'Collection receipt bounds unavailable.'; END IF;
        observation:=item->'observation';
        IF state NOT IN ('returned','settled') THEN
            IF observation IS DISTINCT FROM 'null'::jsonb
            THEN RAISE EXCEPTION 'Collection observation is premature.'; END IF;
        ELSE
            IF jsonb_typeof(observation) IS DISTINCT FROM 'object'
            THEN RAISE EXCEPTION 'Collection observation unavailable.'; END IF;
            IF (SELECT count(*) FROM jsonb_object_keys(observation))<>4
               OR observation-ARRAY['status_code','received_bytes','body_complete','elapsed_ms']<>'{}'::jsonb
               OR COALESCE(observation->>'status_code','') !~ '^[1-5][0-9]{2}$'
               OR COALESCE(observation->>'received_bytes','') !~ '^(0|[1-9][0-9]{0,6})$'
               OR COALESCE(observation->>'elapsed_ms','') !~ '^(0|[1-9][0-9]{0,5})$'
               OR EXISTS(SELECT 1 FROM unnest(ARRAY['status_code','received_bytes','elapsed_ms']) AS k
                    WHERE jsonb_typeof(observation->k) IS DISTINCT FROM 'number')
               OR jsonb_typeof(observation->'body_complete') IS DISTINCT FROM 'boolean'
               OR (observation->>'received_bytes')::integer>expected_bytes
               OR (observation->>'elapsed_ms')::integer>300000
            THEN RAISE EXCEPTION 'Collection observation bounds unavailable.'; END IF;
        END IF;
    END LOOP;
    IF EXISTS(SELECT 1 FROM jsonb_array_elements(p_rows) AS r
        GROUP BY r#>>'{call,call_id}' HAVING count(*)>1)
    THEN RAISE EXCEPTION 'Collection receipt identity is duplicated.'; END IF;
    IF EXISTS(
        SELECT 1 FROM jsonb_array_elements(p_rows) AS r
        WHERE r#>>'{call,stage}'<>'history'
        GROUP BY split_part(r#>>'{call,call_id}','-',2)
        HAVING count(*)<>4 OR count(DISTINCT r#>>'{call,request_sha256}')<>1)
       OR (SELECT count(DISTINCT split_part(r#>>'{call,call_id}','-',2))
           FROM jsonb_array_elements(p_rows) AS r WHERE r#>>'{call,stage}'<>'history')>6
       OR (SELECT COALESCE(max(split_part(r#>>'{call,call_id}','-',2)::integer),-1)
                <>count(*)-1
           FROM jsonb_array_elements(p_rows) AS r WHERE r#>>'{call,stage}'='history')
    THEN RAISE EXCEPTION 'Collection receipt inventory unavailable.'; END IF;
END;
$competition_validate$;
"""

UNRESOLVED = """
CREATE FUNCTION gmi.competition_receipts_unresolved(p_rows jsonb)
RETURNS boolean LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $competition_unresolved$
BEGIN
    PERFORM gmi.competition_receipts_validate(p_rows);
    RETURN EXISTS(SELECT 1 FROM jsonb_array_elements(p_rows) AS r
        WHERE r->>'state' IN ('dispatched','returned'))
        OR EXISTS(SELECT 1 FROM jsonb_array_elements(p_rows) AS token
            WHERE token#>>'{call,stage}'='token' AND token->>'state'='settled'
              AND token#>>'{observation,status_code}'='200'
              AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(p_rows) AS cleanup
                  WHERE cleanup#>>'{call,call_id}'=replace(token#>>'{call,call_id}','-token','-revoke')
                    AND cleanup->>'state'='settled'
                    AND cleanup#>>'{observation,status_code}'='200'));
END;
$competition_unresolved$;
"""

ADVANCE = """
CREATE FUNCTION gmi.competition_receipt_advance(
    p_rows jsonb,p_call text,p_state text,p_observation jsonb)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $competition_advance$
DECLARE item jsonb; position integer; prior text; stage text; prefix text; result jsonb;
BEGIN
    PERFORM gmi.competition_receipts_validate(p_rows);
    IF p_call IS NULL OR p_state IS NULL
    THEN RAISE EXCEPTION 'Collection transition unavailable.'; END IF;
    SELECT value,(ordinality-1)::integer INTO item,position
        FROM jsonb_array_elements(p_rows) WITH ORDINALITY
        WHERE value#>>'{call,call_id}'=p_call;
    IF item IS NULL THEN RAISE EXCEPTION 'Collection call unavailable.'; END IF;
    prior:=item->>'state'; stage:=item#>>'{call,stage}';
    prefix:='igdb-' || split_part(p_call,'-',2);
    IF NOT ((prior='reserved' AND p_state IN ('dispatched','released'))
        OR (prior='dispatched' AND p_state='returned')
        OR (prior='returned' AND p_state='settled'))
       OR ((p_state='returned') IS DISTINCT FROM (p_observation IS NOT NULL))
    THEN RAISE EXCEPTION 'Collection transition unavailable.'; END IF;
    IF p_state='dispatched' THEN
        IF stage IN ('token','history') AND gmi.competition_receipts_unresolved(p_rows)
        THEN RAISE EXCEPTION 'Prior collection is unresolved.'; END IF;
        IF stage IN ('validate','games') AND (
            EXISTS(SELECT 1 FROM jsonb_array_elements(p_rows) AS r
                WHERE r->>'state' IN ('dispatched','returned'))
            OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(p_rows) AS r
                WHERE r#>>'{call,call_id}'=prefix ||
                    CASE stage WHEN 'validate' THEN '-token' ELSE '-validate' END
                  AND r->>'state'='settled' AND r#>>'{observation,status_code}'='200')
            OR NOT EXISTS(SELECT 1 FROM jsonb_array_elements(p_rows) AS r
                WHERE r#>>'{call,call_id}'=prefix || '-revoke' AND r->>'state'='reserved'))
        THEN RAISE EXCEPTION 'Profile prerequisite unavailable.'; END IF;
        IF stage='revoke' AND NOT EXISTS(SELECT 1 FROM jsonb_array_elements(p_rows) AS r
            WHERE r#>>'{call,call_id}'=prefix || '-token'
              AND r->>'state' IN ('dispatched','returned','settled'))
        THEN RAISE EXCEPTION 'Cleanup prerequisite unavailable.'; END IF;
    END IF;
    item:=jsonb_set(item,'{state}',to_jsonb(p_state));
    IF p_state='returned' THEN item:=jsonb_set(item,'{observation}',p_observation); END IF;
    IF p_state='settled' THEN item:=jsonb_set(item,'{spent_usd_nano}','0'::jsonb); END IF;
    result:=jsonb_set(p_rows,ARRAY[position::text],item);
    PERFORM gmi.competition_receipts_validate(result);
    RETURN result;
END;
$competition_advance$;
"""

RELEASE = """
CREATE FUNCTION gmi.competition_receipts_release_unused(p_rows jsonb)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $competition_release$
DECLARE result jsonb;
BEGIN
    PERFORM gmi.competition_receipts_validate(p_rows);
    SELECT jsonb_agg(CASE WHEN value->>'state'='reserved'
        THEN jsonb_set(value,'{state}','"released"'::jsonb)
        ELSE value END ORDER BY ordinality) INTO result
        FROM jsonb_array_elements(p_rows) WITH ORDINALITY;
    RETURN result;
END;
$competition_release$;
"""

SIGNATURES = (
    "competition_receipts_validate(jsonb)",
    "competition_receipts_unresolved(jsonb)",
    "competition_receipt_advance(jsonb,text,text,jsonb)",
    "competition_receipts_release_unused(jsonb)",
)
FUNCTIONS = (VALIDATE, UNRESOLVED, ADVANCE, RELEASE)
