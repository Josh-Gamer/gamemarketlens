"""Inactive atomic commercial journal helpers; not a runtime admission API.

A future owned product wrapper must independently verify the stored plan, session,
source permission, execution fence and scheduler before these internal helpers.
Only the no-login function owner receives table privileges. No installer imports
this module, and none of its functions grants application or operator access.
"""

# Reviewed fixed SQL literals. All calls use short transactions, never provider I/O.
# ruff: noqa: E501

from game_market_intel.storage.postgresql.gamalytic_country_schema import (
    VALIDATE_COUNTRIES,
)

TABLES = ("gamalytic_collection_records", "gamalytic_collection_events")
READ_SIGNATURE = "read_gamalytic_collection_internal(uuid,uuid,text)"
REGISTER_SIGNATURE = "register_gamalytic_collection_internal(uuid,bytea)"
COMMAND_SIGNATURE = (
    "gamalytic_collection_command_internal(uuid,uuid,text,integer,text,bytea)"
)
FUNCTION_SIGNATURES = (READ_SIGNATURE, REGISTER_SIGNATURE, COMMAND_SIGNATURE)

DDL = """
CREATE TABLE gmi.gamalytic_collection_records (
    operation_id uuid PRIMARY KEY REFERENCES gmi.gamalytic_allowance_requests(operation_id),
    owner_user_id uuid NOT NULL,
    attempt_id uuid NOT NULL,
    binding_content bytea NOT NULL CHECK(octet_length(binding_content) BETWEEN 1 AND 16384),
    binding_sha256 text NOT NULL CHECK(binding_sha256=encode(sha256(binding_content),'hex')),
    binding jsonb NOT NULL CHECK(binding=convert_from(binding_content,'UTF8')::jsonb),
    revision integer NOT NULL CHECK(revision BETWEEN 1 AND 4),
    receipt jsonb NOT NULL CHECK(jsonb_typeof(receipt)='object' AND octet_length(receipt::text)<=4096),
    snapshot_content bytea CHECK(octet_length(snapshot_content) BETWEEN 1 AND 16384),
    snapshot jsonb CHECK(snapshot=convert_from(snapshot_content,'UTF8')::jsonb),
    UNIQUE(owner_user_id,operation_id),
    FOREIGN KEY(owner_user_id,attempt_id) REFERENCES gmi.automatic_research_plans(owner_user_id,attempt_id),
    CHECK(binding->>'owner_user_id' IS NOT DISTINCT FROM owner_user_id::text),
    CHECK(binding->>'attempt_id' IS NOT DISTINCT FROM attempt_id::text),
    CHECK(binding->>'operation_id' IS NOT DISTINCT FROM operation_id::text),
    CHECK(receipt->>'binding_sha256' IS NOT DISTINCT FROM binding_sha256),
    CHECK((snapshot IS NULL)=(snapshot_content IS NULL)),
    CHECK((receipt#>>'{outcome,kind}' IS NOT DISTINCT FROM 'projection')=(snapshot IS NOT NULL)),
    CHECK(snapshot IS NULL OR receipt#>>'{outcome,snapshot_sha256}'=encode(sha256(snapshot_content),'hex'))
);
CREATE TABLE gmi.gamalytic_collection_events (
    owner_user_id uuid NOT NULL,
    operation_id uuid NOT NULL,
    revision integer NOT NULL CHECK(revision BETWEEN 1 AND 4),
    action text NOT NULL CHECK(action IN('register','dispatch','observe','publish','fail','transport_failed','release')),
    receipt jsonb NOT NULL CHECK(jsonb_typeof(receipt)='object' AND octet_length(receipt::text)<=4096),
    allowance jsonb NOT NULL CHECK(jsonb_typeof(allowance)='object' AND octet_length(allowance::text)<=4096),
    PRIMARY KEY(owner_user_id,operation_id,revision),
    FOREIGN KEY(owner_user_id,operation_id) REFERENCES gmi.gamalytic_collection_records(owner_user_id,operation_id)
);
"""

READ = """
CREATE FUNCTION gmi.read_gamalytic_collection_internal(p_owner uuid,p_operation uuid,p_binding text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_read$
DECLARE value jsonb;
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Gamalytic collection owner unavailable.'; END IF;
    SELECT jsonb_build_object('version','gamalytic-collection-record-v1',
        'binding',r.binding,'revision',r.revision,'receipt',r.receipt,
        'allowance',to_jsonb(a),'snapshot',r.snapshot) INTO value
    FROM gmi.gamalytic_collection_records r JOIN gmi.gamalytic_allowance_requests a USING(operation_id)
    WHERE r.operation_id=p_operation AND r.owner_user_id=p_owner AND r.binding_sha256=p_binding
      AND a.owner_user_id=r.owner_user_id AND a.attempt_id=r.attempt_id
      AND a.binding_sha256=r.binding_sha256
      AND a.allowance_sha256=r.binding->>'supplier_allowance_sha256';
    IF value IS NULL THEN RAISE EXCEPTION 'Gamalytic collection unavailable.'; END IF;
    RETURN value;
END;
$gamalytic_read$;
"""

REGISTER = """
CREATE FUNCTION gmi.register_gamalytic_collection_internal(p_owner uuid,p_content bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_register$
DECLARE value jsonb; digest text; operation uuid; attempt uuid; quota jsonb;
    item gmi.gamalytic_collection_records%ROWTYPE; receipt jsonb; stamp timestamptz;
BEGIN
    IF p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 16384
       OR p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Gamalytic collection registration unavailable.'; END IF;
    value:=convert_from(p_content,'UTF8')::jsonb;
    IF jsonb_typeof(value) IS DISTINCT FROM 'object'
       OR p_content IS DISTINCT FROM gmi.news_binding_canonical(value,0)
       OR value->>'version' IS DISTINCT FROM 'gamalytic-collection-binding-v1'
       OR value->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR value->>'source_charge' IS DISTINCT FROM 'explicitly-included-no-incremental-charge'
    THEN RAISE EXCEPTION 'Gamalytic collection binding differs.'; END IF;
    digest:=encode(sha256(p_content),'hex');
    operation:=(value->>'operation_id')::uuid; attempt:=(value->>'attempt_id')::uuid;
    -- Allowance acquires provider control -> request. Never acquire the journal first.
    quota:=gmi.reserve_gamalytic_allowance(p_owner,attempt,operation,digest,value->>'supplier_allowance_sha256');
    SELECT * INTO item FROM gmi.gamalytic_collection_records WHERE operation_id=operation FOR UPDATE;
    IF item.operation_id IS NOT NULL THEN
        IF item.binding_content IS DISTINCT FROM p_content
        THEN RAISE EXCEPTION 'Gamalytic collection replay differs.'; END IF;
        RETURN gmi.read_gamalytic_collection_internal(p_owner,operation,digest);
    END IF;
    stamp:=(quota->>'updated_at')::timestamptz;
    IF quota->>'state' NOT IN('reserved','denied')
       OR NOT isfinite((value->>'created_at')::timestamptz)
       OR NOT isfinite((value->>'deadline_at')::timestamptz)
       OR (value->>'created_at')::timestamptz>stamp
       OR (value->>'deadline_at')::timestamptz<=stamp
       OR value->>'created_at' IS NULL OR value->>'deadline_at' IS NULL
    THEN RAISE EXCEPTION 'Gamalytic collection cannot restart or renew.'; END IF;
    receipt:=jsonb_build_object('binding_sha256',digest,
        'state',CASE WHEN quota->>'state'='denied' THEN 'released' ELSE 'reserved' END,
        'updated_at',stamp,'observation',NULL,'spent_usd_nano',NULL,
        'outcome',CASE WHEN quota->>'state'='denied' THEN
            jsonb_build_object('kind','allowance_omission','reason','supplier_allowance_exhausted') ELSE NULL END);
    INSERT INTO gmi.gamalytic_collection_records(operation_id,owner_user_id,attempt_id,
        binding_content,binding_sha256,binding,revision,receipt)
        VALUES(operation,p_owner,attempt,p_content,digest,value,1,receipt);
    INSERT INTO gmi.gamalytic_collection_events VALUES(p_owner,operation,1,'register',receipt,quota);
    RETURN gmi.read_gamalytic_collection_internal(p_owner,operation,digest);
END;
$gamalytic_register$;
"""

COMMAND = (
    """
CREATE FUNCTION gmi.gamalytic_collection_command_internal(
    p_owner uuid,p_operation uuid,p_binding text,p_revision integer,p_action text,p_content bytea)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $gamalytic_collection$
<<collection_command>>
DECLARE item gmi.gamalytic_collection_records%ROWTYPE; quota gmi.gamalytic_allowance_requests%ROWTYPE;
    receipt jsonb; payload jsonb; state text; stamp timestamptz; reason text; outcome jsonb;
    quota_result jsonb; keys text[]; status integer; metric_count integer; text_available boolean;
    entry jsonb; covered text[]:=ARRAY[]::text[]; measure numeric; field text;
    geo jsonb; country_count integer; geo_omitted integer; geo_total numeric:=0;
    geo_codes text[]:=ARRAY[]::text[]; geo_indices integer[]:=ARRAY[]::integer[];
BEGIN
    IF p_owner IS NULL OR p_operation IS NULL OR p_binding IS NULL OR p_revision IS NULL
       OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR p_action IS NULL OR p_action NOT IN('dispatch','observe','publish','fail','transport_failed','release')
       OR (p_action='dispatch') IS DISTINCT FROM (p_content IS NULL)
       OR (p_content IS NOT NULL AND octet_length(p_content) NOT BETWEEN 1 AND 16384)
    THEN RAISE EXCEPTION 'Gamalytic collection command unavailable.'; END IF;
    PERFORM 1 FROM gmi.gamalytic_allowance_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO quota FROM gmi.gamalytic_allowance_requests WHERE operation_id=p_operation FOR UPDATE;
    SELECT * INTO item FROM gmi.gamalytic_collection_records WHERE operation_id=p_operation FOR UPDATE;
    IF item.operation_id IS NULL OR quota.operation_id IS NULL OR item.owner_user_id IS DISTINCT FROM p_owner
       OR quota.owner_user_id IS DISTINCT FROM p_owner OR item.binding_sha256 IS DISTINCT FROM p_binding
       OR quota.binding_sha256 IS DISTINCT FROM p_binding OR item.revision<>p_revision
       OR quota.allowance_sha256 IS DISTINCT FROM item.binding->>'supplier_allowance_sha256'
    THEN RAISE EXCEPTION 'Gamalytic collection revision or binding differs.'; END IF;
    receipt:=item.receipt; state:=receipt->>'state'; stamp:=clock_timestamp();
    IF stamp<(receipt->>'updated_at')::timestamptz
       OR (p_action IN('dispatch','publish') AND stamp>=(item.binding->>'deadline_at')::timestamptz)
    THEN RAISE EXCEPTION 'Gamalytic collection deadline or clock differs.'; END IF;
    IF p_content IS NOT NULL THEN
        payload:=convert_from(p_content,'UTF8')::jsonb;
        IF jsonb_typeof(payload) IS DISTINCT FROM 'object'
           OR p_content IS DISTINCT FROM gmi.news_binding_canonical(payload,0)
        THEN RAISE EXCEPTION 'Gamalytic collection payload differs.'; END IF;
        SELECT array_agg(key ORDER BY key COLLATE "C") INTO keys FROM jsonb_object_keys(payload) key;
    END IF;
    IF p_action='dispatch' THEN
        IF state<>'reserved' OR quota.state<>'reserved'
        THEN RAISE EXCEPTION 'Gamalytic dispatch cannot repeat.'; END IF;
        quota_result:=gmi.gamalytic_allowance_command(p_owner,p_operation,p_binding,quota.revision,'dispatch');
        stamp:=(quota_result->>'updated_at')::timestamptz;
        receipt:=receipt||jsonb_build_object('state','dispatched');
    ELSIF p_action='observe' THEN
        IF state<>'dispatched' OR quota.state<>'dispatched'
           OR keys IS DISTINCT FROM ARRAY['body_complete','elapsed_ms','received_bytes','status_code']
           OR jsonb_typeof(payload->'body_complete') IS DISTINCT FROM 'boolean'
           OR jsonb_typeof(payload->'status_code') IS DISTINCT FROM 'number'
           OR jsonb_typeof(payload->'received_bytes') IS DISTINCT FROM 'number'
           OR jsonb_typeof(payload->'elapsed_ms') IS DISTINCT FROM 'number'
           OR (payload->>'status_code')::integer NOT BETWEEN 100 AND 599
           OR (payload->>'received_bytes')::integer NOT BETWEEN 0 AND 270336
           OR (payload->>'elapsed_ms')::integer NOT BETWEEN 0 AND 300000
        THEN RAISE EXCEPTION 'Gamalytic response observation differs.'; END IF;
        quota_result:=gmi.gamalytic_allowance_command(p_owner,p_operation,p_binding,quota.revision,'finish');
        stamp:=(quota_result->>'updated_at')::timestamptz;
        receipt:=receipt||jsonb_build_object('state','returned','observation',payload);
    ELSIF p_action='publish' THEN
        IF state<>'returned' OR quota.state<>'finished'
           OR receipt#>>'{observation,status_code}' IS DISTINCT FROM '200'
           OR receipt#>'{observation,body_complete}' IS DISTINCT FROM 'true'::jsonb
           OR (receipt#>>'{observation,received_bytes}')::integer NOT BETWEEN 1 AND 262144
           OR payload->>'version' IS DISTINCT FROM (CASE item.binding#>>'{request,version}'
                WHEN 'gamalytic-detail-request-v1' THEN 'gamalytic-detail-snapshot-v1'
                WHEN 'gamalytic-detail-request-v2' THEN 'gamalytic-detail-snapshot-v2' ELSE 'invalid' END)
           OR payload->'request' IS DISTINCT FROM item.binding->'request'
           OR payload->'response_bytes' IS DISTINCT FROM receipt#>'{observation,received_bytes}'
           OR payload->>'response_sha256' IS NULL OR payload->>'response_sha256' !~ '^[0-9a-f]{64}$'
           OR payload->>'retrieved_at' IS NULL
           OR NOT isfinite((payload->>'retrieved_at')::timestamptz)
           OR quota.dispatched_at IS NULL
           OR (payload->>'retrieved_at')::timestamptz<quota.dispatched_at
           OR (payload->>'retrieved_at')::timestamptz>stamp
           OR jsonb_typeof(payload->'estimates') IS DISTINCT FROM 'array'
           OR jsonb_array_length(payload->'estimates')>6
        THEN RAISE EXCEPTION 'Gamalytic saved projection differs.'; END IF;
        IF keys IS DISTINCT FROM (CASE WHEN payload->>'version'='gamalytic-detail-snapshot-v2'
                THEN ARRAY['countries'] ELSE ARRAY[]::text[] END)
            ||ARRAY['description','description_extent','estimates','monetary_currency','name',
                'omissions','platform','provider_as_of','request','response_bytes','response_sha256','retrieved_at','version']
           OR payload->>'platform' IS DISTINCT FROM 'Steam'
           OR payload->>'provider_as_of' IS DISTINCT FROM 'not_supplied'
           OR payload->>'monetary_currency' IS DISTINCT FROM 'unverified'
           OR payload->>'description_extent' IS DISTINCT FROM 'short_description'
           OR jsonb_typeof(payload->'name') IS DISTINCT FROM 'string'
           OR char_length(btrim(payload->>'name')) NOT BETWEEN 1 AND 300
           OR char_length(payload->>'name')>300
           OR jsonb_typeof(payload->'description') NOT IN('null','string')
           OR (jsonb_typeof(payload->'description')='string' AND (
                char_length(btrim(payload->>'description')) NOT BETWEEN 1 AND 1024
                OR char_length(payload->>'description')>1024))
           OR jsonb_typeof(payload->'omissions') IS DISTINCT FROM 'array'
           OR jsonb_array_length(payload->'omissions')>7
           OR payload->>'retrieved_at' !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}([.][0-9]{1,6})?(Z|[+]00:00)$'
           OR EXISTS(SELECT 1 FROM regexp_split_to_table(
                (payload->>'name')||COALESCE(payload->>'description',''),'') ch
                WHERE ascii(ch) BETWEEN 127 AND 159 OR (ascii(ch)<32 AND ascii(ch) NOT IN(9,10,13)))
        THEN RAISE EXCEPTION 'Gamalytic projection shape differs.'; END IF;
        FOR entry IN SELECT jsonb_array_elements(payload->'estimates') LOOP
            IF jsonb_typeof(entry) IS DISTINCT FROM 'object'
            THEN RAISE EXCEPTION 'Gamalytic estimate shape differs.'; END IF;
            SELECT array_agg(key ORDER BY key COLLATE "C") INTO keys FROM jsonb_object_keys(entry) key;
            IF keys IS DISTINCT FROM ARRAY['basis','field','value']
               OR entry->>'basis' IS DISTINCT FROM 'supplier_estimate'
               OR jsonb_typeof(entry->'field') IS DISTINCT FROM 'string'
               OR entry->>'field' NOT IN('copiesSold','players','owners','avgPlaytime','revenue','totalRevenue')
               OR jsonb_typeof(entry->'value') IS DISTINCT FROM 'string'
               OR char_length(entry->>'value') NOT BETWEEN 1 AND 40
               OR entry->>'value' !~ '^-?[0-9]+([.][0-9]+)?([eE][+-]?[0-9]+)?$'
            THEN RAISE EXCEPTION 'Gamalytic estimate value differs.'; END IF;
            measure:=(entry->>'value')::numeric;
            IF measure<0 OR measure>1000000000000000 OR scale(trim_scale(measure))>18
            THEN RAISE EXCEPTION 'Gamalytic estimate precision differs.'; END IF;
            covered:=array_append(covered,entry->>'field');
        END LOOP;
        FOR entry IN SELECT jsonb_array_elements(payload->'omissions') LOOP
            IF jsonb_typeof(entry) IS DISTINCT FROM 'object'
            THEN RAISE EXCEPTION 'Gamalytic omission shape differs.'; END IF;
            SELECT array_agg(key ORDER BY key COLLATE "C") INTO keys FROM jsonb_object_keys(entry) key;
            IF keys IS DISTINCT FROM ARRAY['field','reason']
               OR jsonb_typeof(entry->'field') IS DISTINCT FROM 'string'
               OR entry->>'field' NOT IN('copiesSold','players','owners','avgPlaytime','revenue','totalRevenue','description')
               OR jsonb_typeof(entry->'reason') IS DISTINCT FROM 'string'
               OR entry->>'reason' NOT IN('not_returned','null','invalid')
            THEN RAISE EXCEPTION 'Gamalytic omission value differs.'; END IF;
            covered:=array_append(covered,entry->>'field');
        END LOOP;
        IF payload->'description'<>'null'::jsonb THEN covered:=array_append(covered,'description'); END IF;
        SELECT array_agg(value ORDER BY value COLLATE "C") INTO keys FROM unnest(covered) value;
        IF keys IS DISTINCT FROM ARRAY['avgPlaytime','copiesSold','description','owners','players','revenue','totalRevenue']
        THEN RAISE EXCEPTION 'Gamalytic projection field coverage differs.'; END IF;
"""
    + VALIDATE_COUNTRIES
    + """
        SELECT count(*) INTO metric_count FROM jsonb_array_elements(payload->'estimates') e
            WHERE e->>'field' IN('copiesSold','players','owners','avgPlaytime');
        metric_count:=CASE WHEN item.binding#>'{permission,model_metrics}'='true'::jsonb THEN metric_count ELSE 0 END;
        text_available:=item.binding#>'{permission,model_text}'='true'::jsonb
            AND payload->'description' IS NOT NULL AND payload->'description'<>'null'::jsonb;
        outcome:=jsonb_build_object('kind','projection','snapshot_sha256',encode(sha256(p_content),'hex'),
            'model_text_available',text_available,'model_metric_count',metric_count);
        IF country_count IS NOT NULL THEN
            outcome:=outcome||jsonb_build_object('model_country_count',
                CASE WHEN item.binding#>'{permission,model_metrics}'='true'::jsonb THEN country_count ELSE 0 END);
        END IF;
        receipt:=receipt||jsonb_build_object('state','settled','spent_usd_nano',0,'outcome',outcome);
    ELSE
        IF keys IS DISTINCT FROM ARRAY['reason'] OR jsonb_typeof(payload->'reason') IS DISTINCT FROM 'string'
        THEN RAISE EXCEPTION 'Gamalytic collection reason differs.'; END IF;
        reason:=payload->>'reason';
        IF p_action='release' THEN
            IF state<>'reserved' OR quota.state<>'reserved' OR reason NOT IN('source_queue_busy','source_wait_expired')
            THEN RAISE EXCEPTION 'Dispatched Gamalytic work cannot be released.'; END IF;
            quota_result:=gmi.gamalytic_allowance_command(p_owner,p_operation,p_binding,quota.revision,'release');
            stamp:=(quota_result->>'updated_at')::timestamptz;
            receipt:=receipt||jsonb_build_object('state','released',
                'outcome',jsonb_build_object('kind','queue_omission','reason',reason));
        ELSIF p_action='transport_failed' THEN
            IF state<>'dispatched' OR quota.state<>'dispatched' OR reason NOT IN('gamalytic_timeout','gamalytic_upstream')
            THEN RAISE EXCEPTION 'Gamalytic transport closure differs.'; END IF;
            quota_result:=gmi.gamalytic_allowance_command(p_owner,p_operation,p_binding,quota.revision,'finish');
            stamp:=(quota_result->>'updated_at')::timestamptz;
            receipt:=receipt||jsonb_build_object('state','settled','spent_usd_nano',0,
                'outcome',jsonb_build_object('kind','transport_failure','reason',reason,'provider_acceptance','unknown'));
        ELSE
            status:=(receipt#>>'{observation,status_code}')::integer;
            IF state<>'returned' OR quota.state<>'finished' OR status IS NULL OR status IN(400,401,403)
               OR reason NOT IN('gamalytic_timeout','gamalytic_rate_limited','gamalytic_unavailable','gamalytic_upstream','gamalytic_response_invalid')
               OR (reason='gamalytic_rate_limited' AND status<>429)
               OR (reason='gamalytic_unavailable' AND status<>404)
               OR (reason='gamalytic_upstream' AND status<500)
            THEN RAISE EXCEPTION 'Gamalytic source rejection is not an ordinary gap.'; END IF;
            receipt:=receipt||jsonb_build_object('state','settled','spent_usd_nano',0,
                'outcome',jsonb_build_object('kind','ordinary_failure','reason',reason));
        END IF;
    END IF;
    receipt:=receipt||jsonb_build_object('updated_at',stamp);
    IF p_action='dispatch' AND stamp>=(item.binding->>'deadline_at')::timestamptz
    THEN RAISE EXCEPTION 'Gamalytic dispatch deadline elapsed.'; END IF;
    UPDATE gmi.gamalytic_collection_records SET revision=revision+1,receipt=collection_command.receipt,
        snapshot_content=CASE WHEN p_action='publish' THEN p_content ELSE snapshot_content END,
        snapshot=CASE WHEN p_action='publish' THEN payload ELSE snapshot END
        WHERE operation_id=p_operation;
    IF quota_result IS NULL THEN quota_result:=to_jsonb(quota); END IF;
    INSERT INTO gmi.gamalytic_collection_events VALUES(p_owner,p_operation,item.revision+1,p_action,receipt,quota_result);
    RETURN gmi.read_gamalytic_collection_internal(p_owner,p_operation,p_binding);
END;
$gamalytic_collection$;
"""
)


def security_statements() -> tuple[str, ...]:
    statements: list[str] = []
    for name in TABLES:
        statements.extend(
            (
                f"ALTER TABLE gmi.{name} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE gmi.{name} FORCE ROW LEVEL SECURITY",
                f"REVOKE ALL ON gmi.{name} FROM PUBLIC",
                f"GRANT SELECT,INSERT ON gmi.{name} TO gmi_auth_function_owner",
                f"CREATE POLICY gamalytic_journal_internal ON gmi.{name} "
                "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
            )
        )
    statements.append(
        "GRANT UPDATE(revision,receipt,snapshot_content,snapshot) "
        "ON gmi.gamalytic_collection_records TO gmi_auth_function_owner"
    )
    statements.extend(
        f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        for signature in FUNCTION_SIGNATURES
    )
    return tuple(statements)
