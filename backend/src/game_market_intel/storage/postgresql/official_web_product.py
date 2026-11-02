"""Private atomic web/product-day bridge; not installed or runtime-admitted.

The caller must still own current plan/lease/rights/allowance admission. This
command atomically joins the existing web/shared-USD journal to its already
reserved product day. It adds no model permit, retry, public grant or commit.
"""
# Fixed reviewed SQL; no request-supplied identifiers.
# ruff: noqa: E501

RECEIPT_SIGNATURE = "official_web_product_receipt_internal(bytea)"
COMMAND_SIGNATURE = (
    "official_web_product_command_internal(uuid,integer,bytea,bytea,integer,text,bytea)"
)
FUNCTION_SIGNATURES = (RECEIPT_SIGNATURE, COMMAND_SIGNATURE)

RECEIPT = """
CREATE FUNCTION gmi.official_web_product_receipt_internal(p_content bytea)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_daily_receipt$
DECLARE v jsonb; b jsonb; money jsonb;
BEGIN
    IF p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 262144
    THEN RAISE EXCEPTION 'Web product receipt unavailable.'; END IF;
    v:=convert_from(p_content,'UTF8')::jsonb; b:=v->'binding';
    PERFORM gmi.validate_official_web_journal_internal(v);
    IF p_content<>gmi.news_binding_canonical(v,0)
    THEN RAISE EXCEPTION 'Web product receipt is not canonical.'; END IF;
    money:=CASE WHEN v->'money'='null'::jsonb THEN 'null'::jsonb ELSE
        jsonb_build_object('actual_units',v#>'{money,actual_usd_nano}',
            'evidence_sha256',v#>'{money,evidence_sha256}',
            'verified_at',v#>'{money,verified_at}') END;
    RETURN jsonb_build_object(
        'operation_id',b->'operation_id',
        'binding_sha256',encode(sha256(gmi.news_binding_canonical(b,0)),'hex'),
        'journal_sha256',encode(sha256(p_content),'hex'),
        'revision',v->'revision','state',v->'state',
        'created_at',b->'created_at','updated_at',v->'updated_at',
        'dispatched_at',v->'dispatched_at','completed_at',v->'completed_at',
        'money',money);
END;
$web_daily_receipt$;
"""

COMMAND = """
CREATE FUNCTION gmi.official_web_product_command_internal(
    p_owner uuid,p_product_revision integer,p_before bytea,p_after bytea,
    p_journal_revision integer,p_action text,p_content bytea)
RETURNS bytea LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $web_daily_command$
DECLARE before_state jsonb; after_state jsonb; v jsonb; b jsonb; budget jsonb;
    current_state jsonb; current_revision integer; product_day date; usage jsonb;
    parent_content bytea; parent_hash text; parent_plan jsonb;
    source_index integer; source_name text; source_item jsonb; receipt jsonb;
    old_content bytea; received bytea; old_receipt jsonb;
    operation uuid; attempt uuid; stamp timestamptz; deadline timestamptz;
    old_hold bigint; new_hold bigint; old_spent bigint; new_spent bigint;
    paid_before boolean; paid_after boolean; paid_delta integer; field text;
    revised_usage jsonb; counter bigint;
BEGIN
    IF p_owner IS NULL OR p_owner IS DISTINCT FROM NULLIF(current_setting('app.current_user_id',true),'')::uuid
       OR current_setting('transaction_isolation') IS DISTINCT FROM 'read committed'
       OR p_product_revision IS NULL OR p_product_revision NOT BETWEEN 1 AND 64
       OR p_journal_revision IS NULL OR p_journal_revision NOT BETWEEN 0 AND 5
       OR p_action IS NULL OR p_action NOT IN('register','dispatch','observe','project','fail','release','money','credits')
       OR p_before IS NULL OR octet_length(p_before) NOT BETWEEN 1 AND 16384
       OR p_after IS NULL OR octet_length(p_after) NOT BETWEEN 1 AND 16384
       OR p_content IS NULL OR octet_length(p_content) NOT BETWEEN 1 AND 262144
    THEN RAISE EXCEPTION 'Web product transaction unavailable.'; END IF;
    before_state:=convert_from(p_before,'UTF8')::jsonb;
    after_state:=convert_from(p_after,'UTF8')::jsonb;
    v:=convert_from(p_content,'UTF8')::jsonb; b:=v->'binding';
    receipt:=gmi.official_web_product_receipt_internal(p_content);
    operation:=(b->>'operation_id')::uuid; attempt:=(b->>'attempt_id')::uuid;
    IF p_before<>gmi.news_binding_canonical(before_state,0)
       OR p_after<>gmi.news_binding_canonical(after_state,0)
       OR b->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR before_state->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR before_state->>'attempt_id' IS DISTINCT FROM attempt::text
    THEN RAISE EXCEPTION 'Web product input differs from its owner.'; END IF;
    -- Same global-money-before-owner order as model work.
    -- Dispatch/credit updates also serialize the shared supplier allowance.
    -- Response/content updates do not take the global money lock.
    IF p_action IN('register','release','money','dispatch','credits') THEN
        PERFORM gmi.lock_official_web_money_internal(p_owner);
    END IF;
    PERFORM user_id FROM gmi.users WHERE user_id=p_owner FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Web product owner unavailable.'; END IF;
    SELECT state,revision,day INTO current_state,current_revision,product_day
        FROM gmi.daily_product_attempts
        WHERE owner_user_id=p_owner AND attempt_id=attempt FOR UPDATE;
    SELECT content INTO old_content FROM gmi.official_web_collection_records
        WHERE owner_user_id=p_owner AND operation_id=operation FOR UPDATE;
    IF current_state=after_state AND old_content=p_content THEN
        IF p_action='dispatch' THEN
            RAISE EXCEPTION 'Web dispatch was already acknowledged.';
        END IF;
        RETURN old_content; -- Readback replay only, never a new HTTP permission.
    END IF;
    IF current_state IS DISTINCT FROM before_state OR current_revision IS DISTINCT FROM p_product_revision
    THEN RAISE EXCEPTION 'Web product revision conflict.'; END IF;
    budget:=before_state->'execution_budget';
    IF before_state->>'kind' IS DISTINCT FROM 'report'
       OR budget->>'version' IS DISTINCT FROM 'automatic-product-v6'
       OR jsonb_typeof(before_state->'source_charges') IS DISTINCT FROM 'array'
       OR jsonb_array_length(before_state->'source_charges')<>2
       OR jsonb_typeof(budget->'source_reservations') IS DISTINCT FROM 'array'
       OR jsonb_array_length(budget->'source_reservations')<>2
       OR before_state#>>'{source_charges,0,reservation,source}' IS DISTINCT FROM 'official_web_search'
       OR before_state#>>'{source_charges,1,reservation,source}' IS DISTINCT FROM 'official_web_extract'
       OR EXISTS(SELECT 1 FROM jsonb_array_elements(before_state->'source_charges') WITH ORDINALITY c(value,ord)
            WHERE c.value->'reservation' IS DISTINCT FROM budget->'source_reservations'->(c.ord::integer-1)
              OR NOT c.value ?& ARRAY['reservation','receipt','cancelled_at'])
    THEN RAISE EXCEPTION 'Web product source inventory unavailable.'; END IF;
    SELECT content,sha256,plan INTO parent_content,parent_hash,parent_plan
        FROM gmi.automatic_research_plans WHERE owner_user_id=p_owner AND attempt_id=attempt;
    IF parent_content IS NULL OR parent_plan IS DISTINCT FROM convert_from(parent_content,'UTF8')::jsonb
       OR parent_hash IS DISTINCT FROM encode(sha256(parent_content),'hex')
       OR parent_hash IS DISTINCT FROM budget->>'plan_sha256'
       OR parent_hash IS DISTINCT FROM b->>'parent_execution_sha256'
       OR parent_plan->>'request_sha256' IS DISTINCT FROM before_state->>'request_sha256'
       OR b->>'request_sha256' IS DISTINCT FROM before_state->>'request_sha256'
       OR b->>'policy_sha256' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(parent_plan->'policy',0)),'hex')
    THEN RAISE EXCEPTION 'Web product frozen parent differs.'; END IF;
    -- Reuse every V5 budget check; the successor adds only its bounded web time.
    deadline:=(before_state->>'created_at')::timestamptz+make_interval(secs=>
        gmi.automatic_product_seconds((budget-'source_reservations') || jsonb_build_object('version','automatic-product-v5'))+270);
    stamp:=clock_timestamp();
    IF (b->>'created_at')::timestamptz<(before_state->>'created_at')::timestamptz
       OR (b->>'deadline_at')::timestamptz>deadline OR (v->>'updated_at')::timestamptz>stamp
       OR (v->>'dispatched_at')::timestamptz>=deadline
       OR (before_state->>'closed_at' IS NOT NULL AND
           ((b->>'created_at')::timestamptz>(before_state->>'closed_at')::timestamptz
            OR (v->>'dispatched_at')::timestamptz>(before_state->>'closed_at')::timestamptz))
    THEN RAISE EXCEPTION 'Web product receipt exceeds its original window.'; END IF;
    source_index:=CASE WHEN b#>>'{request,version}'='official-web-search-v1' THEN 0 ELSE 1 END;
    source_name:=CASE source_index WHEN 0 THEN 'official_web_search' ELSE 'official_web_extract' END;
    source_item:=before_state->'source_charges'->source_index;
    old_receipt:=source_item->'receipt';
    IF source_item#>>'{reservation,source}' IS DISTINCT FROM source_name
       OR source_item#>>'{reservation,quote_sha256}' IS DISTINCT FROM encode(sha256(gmi.news_binding_canonical(b->'supplier_quote',0)),'hex')
       OR source_item#>'{reservation,reserved_units}' IS DISTINCT FROM b#>'{supplier_quote,reserve_usd_nano}'
       OR source_item->'cancelled_at' IS DISTINCT FROM 'null'::jsonb
       OR (old_content IS NULL AND (old_receipt IS DISTINCT FROM 'null'::jsonb OR p_action<>'register'
            OR p_journal_revision<>0 OR before_state->>'closed_at' IS NOT NULL OR stamp>=deadline))
       OR (old_content IS NOT NULL AND (old_receipt IS DISTINCT FROM gmi.official_web_product_receipt_internal(old_content)
            OR p_action='register' OR p_journal_revision<>(convert_from(old_content,'UTF8')::jsonb->>'revision')::integer))
       OR after_state IS DISTINCT FROM jsonb_set(before_state,ARRAY['source_charges',source_index::text,'receipt'],receipt,false)
    THEN RAISE EXCEPTION 'Web product projection differs from its journal.'; END IF;
    IF before_state->'result'<>'null'::jsonb AND
       ((receipt->>'completed_at')::timestamptz>(before_state#>>'{result,verified_at}')::timestamptz
        OR (receipt#>>'{money,verified_at}')::timestamptz>(before_state#>>'{result,verified_at}')::timestamptz)
    THEN RAISE EXCEPTION 'Web accounting cannot backdate product success.'; END IF;
    SELECT d.usage INTO usage FROM gmi.daily_product_days d
        WHERE owner_user_id=p_owner AND day=product_day FOR UPDATE;
    IF usage IS NULL OR usage->>'owner_user_id' IS DISTINCT FROM p_owner::text
       OR usage->'window' IS DISTINCT FROM before_state->'window'
    THEN RAISE EXCEPTION 'Web product daily snapshot unavailable.'; END IF;
    FOREACH field IN ARRAY ARRAY['successful_reports','reserved_reports','paid_attempts','reserved_attempts','spent_units','held_units'] LOOP
        IF jsonb_typeof(usage->field) IS DISTINCT FROM 'number' OR COALESCE(usage->>field,'') !~ '^(0|[1-9][0-9]{0,15})$'
           OR (usage->>field)::bigint>9000000000000000
        THEN RAISE EXCEPTION 'Web product daily counter missing or invalid.'; END IF;
    END LOOP;
    old_hold:=CASE WHEN old_receipt->>'state'='released' OR jsonb_typeof(old_receipt->'money')='object'
        THEN 0 ELSE (source_item#>>'{reservation,reserved_units}')::bigint END;
    new_hold:=CASE WHEN receipt->>'state'='released' OR jsonb_typeof(receipt->'money')='object'
        THEN 0 ELSE (source_item#>>'{reservation,reserved_units}')::bigint END;
    old_spent:=COALESCE((old_receipt#>>'{money,actual_units}')::bigint,0);
    new_spent:=COALESCE((receipt#>>'{money,actual_units}')::bigint,0);
    SELECT EXISTS(SELECT 1 FROM jsonb_array_elements(before_state->'stages') s
        WHERE s->>'dispatched_at' IS NOT NULL OR s->>'late_invocation_observed_at' IS NOT NULL)
        OR EXISTS(SELECT 1 FROM jsonb_array_elements(before_state->'source_charges') s
            WHERE s#>>'{receipt,dispatched_at}' IS NOT NULL) INTO paid_before;
    paid_after:=paid_before OR receipt->>'dispatched_at' IS NOT NULL;
    paid_delta:=paid_after::integer-paid_before::integer;
    revised_usage:=usage || jsonb_build_object(
        'paid_attempts',(usage->>'paid_attempts')::bigint+paid_delta,
        'reserved_attempts',(usage->>'reserved_attempts')::bigint-CASE WHEN before_state->>'closed_at' IS NULL THEN paid_delta ELSE 0 END,
        'held_units',(usage->>'held_units')::bigint+new_hold-old_hold,
        'spent_units',(usage->>'spent_units')::bigint+new_spent-old_spent);
    FOREACH field IN ARRAY ARRAY['paid_attempts','reserved_attempts','held_units','spent_units'] LOOP
        counter:=(revised_usage->>field)::bigint;
        IF counter NOT BETWEEN 0 AND 9000000000000000
        THEN RAISE EXCEPTION 'Web product daily totals differ.'; END IF;
    END LOOP;
    IF p_action='register' THEN
        received:=gmi.register_official_web_collection_internal(p_owner,p_content);
    ELSE
        received:=gmi.official_web_collection_command_internal(p_owner,operation,
            receipt->>'binding_sha256',p_journal_revision,p_action,p_content);
    END IF;
    IF received IS DISTINCT FROM p_content
    THEN RAISE EXCEPTION 'Web product acknowledgement differs.'; END IF;
    UPDATE gmi.daily_product_attempts SET state=after_state,revision=revision+1,updated_at=stamp
        WHERE owner_user_id=p_owner AND attempt_id=attempt AND revision=p_product_revision;
    IF NOT FOUND THEN RAISE EXCEPTION 'Web product revision conflict.'; END IF;
    UPDATE gmi.daily_product_days SET usage=revised_usage WHERE owner_user_id=p_owner AND day=product_day;
    INSERT INTO gmi.daily_product_events(owner_user_id,attempt_id,revision,action,state,occurred_at)
        VALUES(p_owner,attempt,p_product_revision+1,'source',after_state,stamp);
    RETURN received;
END;
$web_daily_command$;
"""

# Candidate-only successor: retained actions are unchanged; no new runtime grant.
EVENT_DDL = """
ALTER TABLE gmi.daily_product_attempts DROP CONSTRAINT daily_product_attempts_state_check2;
ALTER TABLE gmi.daily_product_attempts ADD CONSTRAINT daily_product_attempts_state_check2
CHECK(jsonb_typeof(state->'stages')='array' AND jsonb_array_length(state->'stages') BETWEEN 1 AND
    (CASE WHEN state#>>'{execution_budget,version}' IN ('automatic-product-v4','automatic-product-v5','automatic-product-v6') THEN 7 ELSE 5 END));
ALTER TABLE gmi.daily_product_events DROP CONSTRAINT daily_product_events_action_check;
ALTER TABLE gmi.daily_product_events ADD CONSTRAINT daily_product_events_action_check
CHECK(action IN('reserve','claim','dispatch','settle','fence','complete','reconcile',
    'abandon','expire','late','publish','native_language','evidence_refusal','source'));
"""
FUNCTIONS = (RECEIPT, COMMAND)


def security_statements() -> tuple[str, ...]:
    return tuple(
        f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        for signature in FUNCTION_SIGNATURES
    )
