"""Apply a retained provider Logs receipt to a closed task's original product day.

The operations-only deposit accepts a verified, reduced accounting row. The web
management role can act on an existing committed deposit, never supply log
evidence via a browser. Actual money requires a separate attributable receipt.
"""

from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD

# ruff: noqa: E501

DDL = """
CREATE TABLE gmi.administration_web_log_evidence (
    operation_id uuid PRIMARY KEY REFERENCES gmi.official_web_collection_records(operation_id),
    request_id uuid UNIQUE NOT NULL, evidence jsonb NOT NULL CHECK(jsonb_typeof(evidence)='object'),
    envelope_sha256 text NOT NULL CHECK(envelope_sha256 ~ '^[0-9a-f]{64}$'),
    receipt_sha256 text NOT NULL CHECK(receipt_sha256=encode(sha256(gmi.news_binding_canonical(evidence,0)),'hex')),
    verified_at timestamptz NOT NULL CHECK(isfinite(verified_at)),
    custody_sha256 text NOT NULL CHECK(custody_sha256 ~ '^[0-9a-f]{64}$'),
    deposited_at timestamptz NOT NULL DEFAULT clock_timestamp() CHECK(deposited_at>=verified_at),
    deposit_xid xid8 NOT NULL DEFAULT pg_current_xact_id()
);
CREATE TABLE gmi.administration_web_log_postings (
    operation_id uuid PRIMARY KEY REFERENCES gmi.administration_web_log_evidence(operation_id),
    request_id uuid NOT NULL, actor_user_id uuid NOT NULL REFERENCES gmi.users(user_id),
    outcome jsonb NOT NULL CHECK(jsonb_typeof(outcome)='object'),
    posted_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
"""

RETAIN_SIGNATURE = (
    "retain_verified_web_log(uuid,uuid,jsonb,text,timestamp with time zone)"
)
RETAIN = """
CREATE FUNCTION gmi.retain_verified_web_log(p_request uuid,p_operation uuid,p_row jsonb,p_envelope text,p_verified timestamptz)
RETURNS text LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $retain$
DECLARE item gmi.official_web_collection_records%ROWTYPE; previous gmi.administration_web_log_evidence%ROWTYPE;
    digest text; observed timestamptz;
BEGIN
__GUARD__
    IF p_row IS NULL OR jsonb_typeof(p_row) IS DISTINCT FROM 'object'
       OR octet_length(p_row::text)>3072 OR COALESCE(p_envelope,'') !~ '^[0-9a-f]{64}$'
       OR p_verified IS NULL OR NOT isfinite(p_verified) OR p_verified>clock_timestamp()
       OR (SELECT array_agg(key ORDER BY key) FROM jsonb_object_keys(p_row) key) IS DISTINCT FROM
         ARRAY['account_sha256','binding_sha256','charged_credits','depth','endpoint','logged_at','source_response_sha256','supplier_request_id','version']
       OR p_row->>'version' IS DISTINCT FROM 'official-web-request-log-v1' OR p_row->>'depth' IS DISTINCT FROM 'basic'
       OR jsonb_typeof(p_row->'charged_credits') IS DISTINCT FROM 'string'
       OR COALESCE(p_row->>'charged_credits','') !~ '^(0|[1-9][0-9]{0,3})([.][0-9]{1,12})?$'
       OR (p_row->>'charged_credits')::numeric>1000
    THEN RAISE EXCEPTION 'Invalid retained source usage.'; END IF;
    SELECT * INTO STRICT item FROM gmi.official_web_collection_records WHERE operation_id=p_operation;
    observed:=(p_row->>'logged_at')::timestamptz;
    IF item.record->>'state' IS DISTINCT FROM 'finished'
       OR item.record#>>'{observation,receipt,request_id_status}' IS DISTINCT FROM 'reported'
       OR p_row->>'supplier_request_id' IS NULL OR p_row->>'supplier_request_id' IS DISTINCT FROM item.record#>>'{observation,receipt,request_id}'
       OR p_row->>'source_response_sha256' IS NULL OR p_row->>'source_response_sha256' IS DISTINCT FROM item.record#>>'{observation,receipt,response_sha256}'
       OR p_row->>'account_sha256' IS DISTINCT FROM item.record#>>'{binding,supplier_quote,account_sha256}'
       OR p_row->>'binding_sha256' IS DISTINCT FROM item.binding_sha256
       OR p_row->>'endpoint' IS DISTINCT FROM (CASE item.record#>>'{binding,request,version}'
          WHEN 'official-web-search-v1' THEN 'search' WHEN 'official-web-extract-v1' THEN 'extract' END)
       OR observed IS NULL OR NOT isfinite(observed) OR observed>p_verified
       OR item.record->>'dispatched_at' IS NULL OR item.record->>'completed_at' IS NULL
       OR observed<(item.record->>'dispatched_at')::timestamptz OR p_verified<(item.record->>'completed_at')::timestamptz
    THEN RAISE EXCEPTION 'Retained source usage differs from dispatch.'; END IF;
    digest:=encode(sha256(gmi.news_binding_canonical(p_row,0)),'hex');
    INSERT INTO gmi.administration_web_log_evidence(operation_id,request_id,evidence,envelope_sha256,receipt_sha256,verified_at,custody_sha256)
        VALUES(p_operation,p_request,p_row,p_envelope,digest,p_verified,encode(sha256(convert_to(session_user,'UTF8')),'hex'))
        ON CONFLICT(operation_id) DO NOTHING;
    SELECT * INTO STRICT previous FROM gmi.administration_web_log_evidence WHERE operation_id=p_operation;
    IF previous.receipt_sha256<>digest OR previous.evidence<>p_row OR previous.envelope_sha256<>p_envelope
       OR previous.verified_at<>p_verified THEN RAISE EXCEPTION 'Retained source usage conflicts.'; END IF;
    RETURN digest;
END $retain$;
""".replace("__GUARD__", OPERATOR_GUARD)

POST_SIGNATURE = "assess_administration_web_log(uuid,uuid,uuid)"
POST = """
CREATE FUNCTION gmi.assess_administration_web_log(p_actor uuid,p_request uuid,p_operation uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $post$
DECLARE item gmi.official_web_collection_records%ROWTYPE; proof gmi.administration_web_log_evidence%ROWTYPE;
    attempt gmi.daily_product_attempts%ROWTYPE; old gmi.administration_web_log_postings%ROWTYPE; original_owner text;
    step text; updated jsonb; next_attempt jsonb; credit jsonb; assessment jsonb; result jsonb; stamp_text text;
    source_index integer; received bytea; content bytea;
BEGIN
    original_owner:=current_setting('app.current_user_id',true);
    IF p_actor IS DISTINCT FROM NULLIF(original_owner,'')::uuid OR p_actor IS NULL OR p_operation IS NULL
       OR p_request IS NULL OR '00000000-0000-0000-0000-000000000000'::uuid IN(p_actor,p_operation,p_request)
       OR current_setting('transaction_isolation')<>'read committed' THEN RAISE EXCEPTION 'Risk review denied.' USING ERRCODE='42501'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM gmi.administration_guard(p_actor,'manual_recovery');
    SELECT * INTO STRICT item FROM gmi.official_web_collection_records WHERE operation_id=p_operation;
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    PERFORM user_id FROM gmi.users WHERE user_id IN(p_actor,item.owner_user_id) ORDER BY user_id FOR UPDATE;
    PERFORM gmi.administration_guard(p_actor,'manual_recovery');
    SELECT * INTO old FROM gmi.administration_web_log_postings WHERE operation_id=p_operation;
    IF FOUND THEN RETURN old.outcome; END IF;
    SELECT * INTO STRICT attempt FROM gmi.daily_product_attempts
        WHERE owner_user_id=item.owner_user_id AND attempt_id=item.attempt_id FOR UPDATE;
    SELECT * INTO STRICT item FROM gmi.official_web_collection_records WHERE operation_id=p_operation FOR UPDATE;
    SELECT * INTO STRICT proof FROM gmi.administration_web_log_evidence WHERE operation_id=p_operation;
    IF proof.deposit_xid=pg_current_xact_id() OR item.binding_sha256 IS DISTINCT FROM proof.evidence->>'binding_sha256'
       OR item.record->>'version' IS DISTINCT FROM 'official-web-collection-record-v2'
       OR item.record#>>'{binding,supplier_quote,budget_accounting}' IS DISTINCT FROM 'matched-log-full-reservation-v1'
       OR (proof.evidence->>'charged_credits')::numeric>(item.record#>>'{binding,supplier_quote,maximum_credits}')::numeric
       OR (item.record#>>'{binding,supplier_quote,reserve_usd_nano}')::bigint<=0 OR attempt.state->>'closed_at' IS NULL
       OR item.record->>'state' IS DISTINCT FROM 'finished' OR item.record->>'money' IS NOT NULL
       OR item.record->>'budget_assessment' IS NOT NULL
       OR EXISTS(SELECT 1 FROM gmi.official_web_money_receipts m WHERE m.operation_id=p_operation)
       OR NOT EXISTS(SELECT 1 FROM gmi.product_jobs j WHERE (j.owner_user_id,j.request_id)=(item.owner_user_id,item.attempt_id)
            AND j.closed_at IS NOT NULL AND j.worker_id IS NULL AND j.lease_expires_at IS NULL)
       OR NOT EXISTS(SELECT 1 FROM gmi.official_web_completion_authority a WHERE a.operation_id=p_operation
            AND a.owner_user_id=item.owner_user_id AND a.binding_sha256=item.binding_sha256
            AND a.session_id::text=item.record#>>'{binding,session_id}' AND a.worker_id::text=item.record#>>'{binding,worker_id}'
            AND a.fence::text=item.record#>>'{binding,fence}')
    THEN RAISE EXCEPTION 'Closed source reservation cannot be assessed.'; END IF;
    stamp_text:=gmi.news_binding_time(clock_timestamp());
    credit:=jsonb_build_object('binding_sha256',item.binding_sha256,'evidence_sha256',proof.receipt_sha256,
        'charged_credits',proof.evidence->'charged_credits','verified_at',gmi.news_binding_time(proof.verified_at));
    IF item.record->>'credits' IS NOT NULL THEN
        IF (item.record->'credits')-'verified_at' IS DISTINCT FROM credit-'verified_at'
           OR (item.record#>>'{credits,verified_at}')::timestamptz>clock_timestamp()
        THEN RAISE EXCEPTION 'Existing credited usage differs.'; END IF;
    END IF;
    assessment:=jsonb_build_object('version','matched-log-full-reservation-v1','binding_sha256',item.binding_sha256,
        'quote_sha256',encode(sha256(gmi.news_binding_canonical(item.record#>'{binding,supplier_quote}',0)),'hex'),
        'request_log_sha256',proof.receipt_sha256,'log_response_sha256',proof.envelope_sha256,
        'assessed_usd_nano',item.record#>'{binding,supplier_quote,reserve_usd_nano}','assessed_at',stamp_text);
    source_index:=CASE WHEN proof.evidence->>'endpoint'='search' THEN 0 ELSE 1 END;
    PERFORM set_config('app.current_user_id',item.owner_user_id::text,true);
    FOREACH step IN ARRAY ARRAY['credits','assessment'] LOOP
        IF step='credits' AND item.record->>'credits' IS NOT NULL THEN CONTINUE; END IF;
        updated:=item.record || jsonb_build_object('revision',item.revision+1,'updated_at',stamp_text)
            || CASE WHEN step='credits' THEN jsonb_build_object('credits',credit) ELSE jsonb_build_object('budget_assessment',assessment) END;
        content:=gmi.news_binding_canonical(updated,0);
        next_attempt:=jsonb_set(attempt.state,ARRAY['source_charges',source_index::text,'receipt'],gmi.official_web_product_receipt_internal(content),false);
        received:=gmi.official_web_product_command_internal(item.owner_user_id,attempt.revision,
            gmi.news_binding_canonical(attempt.state,0),gmi.news_binding_canonical(next_attempt,0),item.revision,step,content);
        IF received IS DISTINCT FROM content THEN RAISE EXCEPTION 'Source assessment acknowledgement differs.'; END IF;
        item.record:=updated; item.revision:=item.revision+1; attempt.state:=next_attempt; attempt.revision:=attempt.revision+1;
    END LOOP;
    PERFORM set_config('app.current_user_id',original_owner,true);
    result:=jsonb_build_object('request_id',p_request,'operation_id',p_operation,'receipt_sha256',proof.receipt_sha256,
        'owner_user_id',item.owner_user_id,'original_day',attempt.day,'assessed_units',assessment->'assessed_usd_nano',
        'actual_units',NULL,'assessed_at',stamp_text);
    INSERT INTO gmi.administration_web_log_postings(operation_id,request_id,actor_user_id,outcome) VALUES(p_operation,p_request,p_actor,result);
    RETURN result;
END $post$;
"""
