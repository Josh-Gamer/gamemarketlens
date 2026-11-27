"""Acquire and complete one due financial operation without claiming the product."""

# ruff: noqa: E501
CLAIM = """
CREATE FUNCTION gmi.claim_closed_web_fee(p_read uuid,p_account text) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $claim$
DECLARE item gmi.official_web_collection_records%ROWTYPE; c gmi.closed_web_fee_cases%ROWTYPE;
    previous gmi.closed_web_fee_reads%ROWTYPE; stamp timestamptz; ends timestamptz;
    reason text; action text; identity jsonb; bound jsonb;
BEGIN
    IF p_read IS NULL OR p_read='00000000-0000-0000-0000-000000000000'::uuid
       OR COALESCE(p_account,'') !~ '^[0-9a-f]{64}$' OR current_setting('transaction_isolation')<>'read committed'
    THEN RAISE EXCEPTION 'Fee lookup identity unavailable.'; END IF;
    IF NOT EXISTS(SELECT 1 FROM gmi.closed_web_fee_control WHERE singleton=1 AND enabled) THEN RETURN NULL; END IF;
    SELECT * INTO c FROM gmi.closed_web_fee_cases WHERE due_at<=clock_timestamp()
      ORDER BY due_at,operation_id LIMIT 1 FOR UPDATE SKIP LOCKED;
    IF NOT FOUND THEN RETURN NULL; END IF;
    stamp:=clock_timestamp();
    SELECT * INTO previous FROM gmi.closed_web_fee_reads WHERE operation_id=c.operation_id AND finished_at IS NULL FOR UPDATE;
    IF FOUND THEN
        IF previous.expires_at<=stamp THEN PERFORM gmi.finish_closed_web_fee_internal(previous.read_id,'lease_expired'); END IF;
        RETURN NULL;
    END IF;
    SELECT * INTO STRICT item FROM gmi.official_web_collection_records WHERE operation_id=c.operation_id;
    ends:=stamp+interval '120 seconds';
    INSERT INTO gmi.closed_web_fee_reads(read_id,operation_id,opened_at,expires_at)
        VALUES(p_read,c.operation_id,stamp,ends);
    UPDATE gmi.closed_web_fee_cases SET due_at=ends WHERE operation_id=c.operation_id;
    bound:=item.record->'binding';
    IF item.record->>'money' IS NOT NULL THEN reason:='settled';
    ELSIF item.record->>'budget_assessment' IS NOT NULL THEN reason:='assessed';
    ELSIF NOT EXISTS(SELECT FROM gmi.product_jobs j JOIN gmi.daily_product_attempts a ON
        (a.owner_user_id,a.attempt_id)=(j.owner_user_id,j.request_id)
        WHERE (j.owner_user_id,j.request_id)=(item.owner_user_id,item.attempt_id)
        AND j.closed_at IS NOT NULL AND j.worker_id IS NULL AND j.lease_expires_at IS NULL AND a.state->>'closed_at' IS NOT NULL)
        OR item.record->>'state' IS DISTINCT FROM 'finished'
        OR bound#>>'{supplier_quote,budget_accounting}' IS DISTINCT FROM 'matched-log-full-reservation-v1'
        OR item.record IS DISTINCT FROM convert_from(item.content,'UTF8')::jsonb
        OR item.binding_sha256 IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(bound,0)),'hex')
    THEN reason:='financial_exception';
    ELSIF EXISTS(SELECT FROM gmi.official_web_money_receipts WHERE operation_id=c.operation_id) THEN reason:='financial_exception';
    ELSIF bound#>>'{supplier_quote,account_sha256}' IS DISTINCT FROM p_account THEN reason:='account_mismatch';
    ELSIF item.record#>>'{observation,receipt,request_id_status}' IS DISTINCT FROM 'reported'
        OR COALESCE(item.record#>>'{observation,receipt,request_id}','') !~ '^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$'
    THEN reason:='identity_missing';
    ELSIF EXISTS(SELECT FROM gmi.administration_web_log_evidence WHERE operation_id=c.operation_id) THEN
        IF NOT EXISTS(SELECT FROM gmi.administration_web_log_evidence e WHERE e.operation_id=c.operation_id
            AND e.evidence->>'version'='official-web-request-log-v1'
            AND (e.evidence->>'charged_credits')::numeric<=(bound#>>'{supplier_quote,maximum_credits}')::numeric)
        THEN reason:='over_quote'; ELSE action:='post'; END IF;
    ELSE
        action:='lookup';
        identity:=jsonb_build_object('binding_sha256',item.binding_sha256,'account_sha256',p_account,
            'source_response_sha256',item.record#>'{observation,receipt,response_sha256}',
            'supplier_request_id',item.record#>'{observation,receipt,request_id}',
            'endpoint',CASE bound#>>'{request,version}' WHEN 'official-web-search-v1' THEN 'search'
                WHEN 'official-web-extract-v1' THEN 'extract' END,
            'dispatched_at',item.record->'dispatched_at','completed_at',item.record->'completed_at',
            'updated_at',item.record->'updated_at','credits',item.record->'credits',
            'synthetic',bound#>'{supplier_quote,synthetic}',
            'reported_credits',item.record#>'{observation,receipt,usage,reported_credits}');
    END IF;
    IF reason IS NOT NULL THEN PERFORM gmi.finish_closed_web_fee_internal(p_read,reason); RETURN NULL; END IF;
    RETURN jsonb_build_object('read_id',p_read,'operation_id',c.operation_id,'owner_id',item.owner_user_id,'expires_at',ends,
        'action',action,'identity',identity);
END $claim$;
"""

TURN = """
CREATE FUNCTION gmi.closed_web_fee_turn(p_read uuid,p_action text,p_remaining_ms integer) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $turn$
DECLARE l gmi.closed_web_fee_reads%ROWTYPE; r gmi.official_web_collection_records%ROWTYPE;
    result jsonb; stamp timestamptz;
BEGIN
    IF p_action IS NULL OR p_action NOT IN('enter','claim','dispatch','finish','cancel')
        OR current_setting('transaction_isolation')<>'read committed'
        OR NULLIF(current_setting('app.password_session_id',true),'') IS NOT NULL
        OR NULLIF(current_setting('app.password_credential_digest',true),'') IS NOT NULL
        OR NULLIF(current_setting('app.password_policy_version',true),'') IS NOT NULL
    THEN RAISE EXCEPTION 'Financial lookup requires its background context.'; END IF;
    SELECT * INTO STRICT l FROM gmi.closed_web_fee_reads WHERE read_id=p_read FOR UPDATE;
    SELECT * INTO STRICT r FROM gmi.official_web_collection_records WHERE operation_id=l.operation_id;
    IF p_action IN('enter','claim','dispatch') AND
        (l.finished_at IS NOT NULL OR l.expires_at<=clock_timestamp() OR l.sent_at IS NOT NULL
         OR NOT EXISTS(SELECT FROM gmi.closed_web_fee_control WHERE singleton=1 AND enabled)
         OR EXISTS(SELECT FROM gmi.administration_web_log_evidence WHERE operation_id=r.operation_id)
         OR r.record->>'budget_assessment' IS NOT NULL OR r.record->>'money' IS NOT NULL)
    THEN RAISE EXCEPTION 'Financial lookup is no longer due.'; END IF;
    IF p_action='dispatch' THEN
        stamp:=clock_timestamp();
        IF NOT EXISTS(SELECT FROM gmi.source_turns WHERE request_id=p_read AND operation_id=p_read
            AND purpose='fee_read' AND provider='tavily' AND step='official-web-logs' AND state='running'
            AND owner_user_id=r.owner_user_id AND lease_until>stamp)
        THEN RAISE EXCEPTION 'Financial source turn expired.'; END IF;
        UPDATE gmi.closed_web_fee_reads SET sent_at=stamp WHERE read_id=p_read;
        RETURN jsonb_build_object('outcome','authorized');
    END IF;
    result:=gmi.source_turn_scoped_internal(r.owner_user_id,p_read,p_read,'tavily','fee_read','official-web-logs',
        p_action,p_remaining_ms,l.expires_at);
    RETURN result;
END $turn$;
"""

ACKNOWLEDGE = """
CREATE FUNCTION gmi.record_closed_web_fee(p_read uuid,p_outcome text,p_row jsonb,p_envelope text,p_verified timestamptz)
RETURNS void LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $record$
DECLARE l gmi.closed_web_fee_reads%ROWTYPE; existing gmi.administration_web_log_evidence%ROWTYPE;
BEGIN
    PERFORM c.operation_id FROM gmi.closed_web_fee_cases c JOIN gmi.closed_web_fee_reads r USING(operation_id)
        WHERE r.read_id=p_read FOR UPDATE OF c;
    SELECT * INTO STRICT l FROM gmi.closed_web_fee_reads WHERE read_id=p_read FOR UPDATE;
    IF p_outcome IS NULL OR p_outcome NOT IN('matched','unavailable','missing','page_incomplete','source_busy') THEN
        RAISE EXCEPTION 'Unexpected source fee result.'; END IF;
    IF p_outcome='matched' THEN
        IF l.sent_at IS NULL OR p_verified NOT BETWEEN l.sent_at AND l.expires_at OR p_verified IS NULL
        THEN RAISE EXCEPTION 'Unbound financial receipt.'; END IF;
        SELECT * INTO existing FROM gmi.administration_web_log_evidence WHERE operation_id=l.operation_id;
        IF FOUND THEN
            IF existing.evidence IS DISTINCT FROM p_row THEN RAISE EXCEPTION 'Financial receipts conflict.'; END IF;
        ELSE
            PERFORM gmi.retain_closed_web_fee_internal(p_read,l.operation_id,p_row,p_envelope,p_verified);
        END IF;
        PERFORM gmi.finish_closed_web_fee_internal(p_read,'posting_pending');
    ELSE
        IF p_row IS NOT NULL OR p_envelope IS NOT NULL OR p_verified IS NOT NULL
        THEN RAISE EXCEPTION 'Absent receipt carries unexpected evidence.'; END IF;
        PERFORM gmi.finish_closed_web_fee_internal(p_read,p_outcome);
    END IF;
END $record$;
"""

ASSESS = """
CREATE FUNCTION gmi.assess_closed_web_fee(p_read uuid) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $assess$
DECLARE l gmi.closed_web_fee_reads%ROWTYPE; result jsonb;
BEGIN
    PERFORM c.operation_id FROM gmi.closed_web_fee_cases c JOIN gmi.closed_web_fee_reads r USING(operation_id)
        WHERE r.read_id=p_read FOR UPDATE OF c;
    SELECT * INTO STRICT l FROM gmi.closed_web_fee_reads WHERE read_id=p_read FOR UPDATE;
    IF l.finished_at IS NOT NULL THEN
        IF l.outcome='assessed' THEN
            RETURN (SELECT outcome FROM gmi.administration_web_log_postings WHERE operation_id=l.operation_id);
        END IF;
        RAISE EXCEPTION 'Financial claim is closed.';
    END IF;
    result:=gmi.post_closed_web_fee_internal(NULL,p_read,l.operation_id,p_read);
    PERFORM gmi.finish_closed_web_fee_internal(p_read,'assessed');
    RETURN result;
END $assess$;
"""
