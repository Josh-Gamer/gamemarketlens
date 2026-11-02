"""Guarded manual posting of an already committed, verified web receipt.

Candidate only; the successor installer must freeze its catalog and permissions.
No provider read, new receipt, price inference, budget increase or content change.
"""
# Fixed reviewed SQL, never caller-selected statements.
# ruff: noqa: E501

TABLE = "official_web_money_recoveries"
POST_SIGNATURE = "recover_administration_web_money(uuid,uuid,uuid,uuid,text)"
READ_SIGNATURE = "read_administration_web_money_recovery(uuid,uuid)"
FUNCTION_SIGNATURES = (POST_SIGNATURE, READ_SIGNATURE)

DDL = """
CREATE TABLE gmi.official_web_money_recoveries (
    request_id uuid PRIMARY KEY CHECK(request_id<>'00000000-0000-0000-0000-000000000000'),
    actor_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    owner_user_id uuid NOT NULL REFERENCES gmi.users(user_id) ON DELETE RESTRICT,
    operation_id uuid NOT NULL UNIQUE REFERENCES gmi.official_web_money_receipts(operation_id),
    receipt_sha256 text NOT NULL CHECK(receipt_sha256 ~ '^[0-9a-f]{64}$'),
    result jsonb NOT NULL CHECK(jsonb_typeof(result)='object' AND octet_length(result::text)<=4096),
    CHECK(result->>'request_id' IS NOT DISTINCT FROM request_id::text),
    CHECK(result->>'actor_user_id' IS NOT DISTINCT FROM actor_user_id::text),
    CHECK(result->>'owner_user_id' IS NOT DISTINCT FROM owner_user_id::text),
    CHECK(result->>'operation_id' IS NOT DISTINCT FROM operation_id::text),
    CHECK(result->>'receipt_sha256' IS NOT DISTINCT FROM receipt_sha256)
);
"""

POST = """
CREATE FUNCTION gmi.recover_administration_web_money(
    p_actor uuid,p_request uuid,p_owner uuid,p_operation uuid,p_receipt text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $admin_web_money$
DECLARE previous_owner text:=current_setting('app.current_user_id',true);
    item gmi.official_web_collection_records%ROWTYPE;
    receipt gmi.official_web_money_receipts%ROWTYPE;
    attempt gmi.daily_product_attempts%ROWTYPE;
    old gmi.official_web_money_recoveries%ROWTYPE;
    revised jsonb; next_attempt jsonb; content bytea; returned bytea;
    result jsonb; stamp timestamptz; stamp_text text; source_index integer;
BEGIN
    IF p_actor IS NULL OR p_request IS NULL OR p_owner IS NULL OR p_operation IS NULL
       OR '00000000-0000-0000-0000-000000000000'::uuid IN(p_actor,p_request,p_owner,p_operation)
       OR p_actor IS DISTINCT FROM NULLIF(previous_owner,'')::uuid
       OR p_receipt IS NULL OR p_receipt !~ '^[0-9a-f]{64}$'
       OR current_setting('transaction_isolation') IS DISTINCT FROM 'read committed'
    THEN RAISE EXCEPTION 'Web money recovery authority unavailable.' USING ERRCODE='42501'; END IF;
    -- Existing policy -> global money -> ordered users order. No HTTP occurs.
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM singleton FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Web recovery accounting unavailable.'; END IF;
    PERFORM user_id FROM gmi.users WHERE user_id IN(p_actor,p_owner) ORDER BY user_id FOR UPDATE;
    PERFORM gmi.administration_guard(p_actor,'manual_recovery');
    SELECT * INTO old FROM gmi.official_web_money_recoveries WHERE request_id=p_request;
    IF FOUND THEN
        IF old.actor_user_id IS DISTINCT FROM p_actor OR old.owner_user_id IS DISTINCT FROM p_owner
           OR old.operation_id IS DISTINCT FROM p_operation OR old.receipt_sha256 IS DISTINCT FROM p_receipt
        THEN RAISE EXCEPTION 'Web recovery request conflicts.'; END IF;
        RETURN old.result;
    END IF;
    IF EXISTS(SELECT 1 FROM gmi.official_web_money_recoveries WHERE operation_id=p_operation)
    THEN RAISE EXCEPTION 'Web recovery already has an audit.'; END IF;
    -- Owner lock serializes ordinary worker changes; use the same attempt-before-
    -- journal order as the existing product command. No old worker is recreated.
    SELECT * INTO item FROM gmi.official_web_collection_records
      WHERE owner_user_id=p_owner AND operation_id=p_operation;
    IF NOT FOUND THEN RAISE EXCEPTION 'Web recovery operation unavailable.'; END IF;
    SELECT * INTO attempt FROM gmi.daily_product_attempts
      WHERE owner_user_id=p_owner AND attempt_id=item.attempt_id FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Web recovery product unavailable.'; END IF;
    SELECT * INTO item FROM gmi.official_web_collection_records
      WHERE owner_user_id=p_owner AND operation_id=p_operation FOR UPDATE;
    SELECT * INTO receipt FROM gmi.official_web_money_receipts
      WHERE owner_user_id=p_owner AND operation_id=p_operation;
    IF NOT FOUND OR receipt.receipt_sha256 IS DISTINCT FROM p_receipt
       OR receipt.binding_sha256 IS DISTINCT FROM item.binding_sha256
       OR receipt.retained_xid=pg_current_xact_id()
       OR item.record->>'dispatched_at' IS NULL
       OR item.record->>'money' IS NOT NULL
       OR receipt.content IS DISTINCT FROM gmi.news_binding_canonical(receipt.evidence,0)
       OR receipt.receipt_sha256 IS DISTINCT FROM encode(sha256(receipt.content),'hex')
    THEN RAISE EXCEPTION 'Committed unposted web receipt unavailable.'; END IF;
    -- Unlike worker completion this uses current operator authority, while the
    -- immutable original dispatch remains the sole account/request/fee target.
    PERFORM 1 FROM gmi.official_web_completion_authority a
      WHERE a.owner_user_id=p_owner AND a.operation_id=p_operation
        AND a.binding_sha256=item.binding_sha256
        AND a.session_id::text=item.record#>>'{binding,session_id}'
        AND a.worker_id::text=item.record#>>'{binding,worker_id}'
        AND a.fence::text=item.record#>>'{binding,fence}';
    IF NOT FOUND THEN RAISE EXCEPTION 'Web recovery original custody unavailable.'; END IF;
    stamp:=clock_timestamp();
    stamp_text:=to_char(stamp AT TIME ZONE 'UTC','YYYY-MM-DD"T"HH24:MI:SS')
      ||CASE WHEN extract(microseconds FROM stamp)::bigint%1000000=0 THEN ''
          ELSE to_char(stamp AT TIME ZONE 'UTC','.US') END||'Z';
    revised:=item.record || jsonb_build_object('money',receipt.evidence,
        'revision',item.revision+1,'updated_at',stamp_text);
    content:=gmi.news_binding_canonical(revised,0);
    source_index:=CASE item.record#>>'{binding,request,version}'
        WHEN 'official-web-search-v1' THEN 0 ELSE 1 END;
    next_attempt:=jsonb_set(attempt.state,ARRAY['source_charges',source_index::text,'receipt'],
        gmi.official_web_product_receipt_internal(content),false);
    PERFORM set_config('app.current_user_id',p_owner::text,true);
    returned:=gmi.official_web_product_command_internal(p_owner,attempt.revision,
        gmi.news_binding_canonical(attempt.state,0),gmi.news_binding_canonical(next_attempt,0),
        item.revision,'money',content);
    IF returned IS DISTINCT FROM content THEN RAISE EXCEPTION 'Web recovery acknowledgement differs.'; END IF;
    result:=jsonb_build_object('request_id',p_request,'actor_user_id',p_actor,
        'owner_user_id',p_owner,'operation_id',p_operation,
        'receipt_sha256',p_receipt,'binding_sha256',item.binding_sha256,
        'before_journal_sha256',encode(sha256(item.content),'hex'),
        'after_journal_sha256',encode(sha256(content),'hex'),
        'actual_usd_nano',receipt.evidence->'actual_usd_nano','posted_at',stamp_text);
    INSERT INTO gmi.official_web_money_recoveries
      VALUES(p_request,p_actor,p_owner,p_operation,p_receipt,result);
    PERFORM set_config('app.current_user_id',COALESCE(previous_owner,''),true);
    RETURN result;
END;
$admin_web_money$;
"""

READ = """
CREATE FUNCTION gmi.read_administration_web_money_recovery(p_actor uuid,p_request uuid)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $admin_web_money_read$
DECLARE result jsonb;
BEGIN
    IF p_actor IS NULL OR p_request IS NULL
       OR p_request='00000000-0000-0000-0000-000000000000'
       OR p_actor IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Web recovery observation unavailable.' USING ERRCODE='42501'; END IF;
    PERFORM gmi.administration_guard(p_actor,'observe');
    SELECT r.result INTO result FROM gmi.official_web_money_recoveries r
      WHERE request_id=p_request AND actor_user_id=p_actor;
    RETURN result;
END;
$admin_web_money_read$;
"""

FUNCTIONS = (POST, READ)
TRIGGER = (
    f"CREATE TRIGGER web_money_recovery_immutable BEFORE UPDATE OR DELETE ON gmi.{TABLE} "
    "FOR EACH ROW EXECUTE FUNCTION gmi.immutable_official_web_recovery_internal()"
)


def security_statements() -> tuple[str, ...]:
    statements = [
        f"ALTER TABLE gmi.{TABLE} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE gmi.{TABLE} FORCE ROW LEVEL SECURITY",
        f"REVOKE ALL ON gmi.{TABLE} FROM PUBLIC",
        f"GRANT SELECT,INSERT ON gmi.{TABLE} TO gmi_auth_function_owner",
        f"CREATE POLICY web_money_recovery_internal ON gmi.{TABLE} "
        "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
        TRIGGER,
        "GRANT EXECUTE ON FUNCTION gmi.administration_guard(uuid,text) TO gmi_auth_function_owner",
    ]
    for signature in FUNCTION_SIGNATURES:
        statements.extend(
            (
                f"ALTER FUNCTION gmi.{signature} OWNER TO gmi_auth_function_owner",
                f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC",
                f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_operator_runtime",
            )
        )
    return tuple(statements)
