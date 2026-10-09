"""SC21 worker-attested no-invocation receipts, not provider settlement.

Only the synchronous pre-create branch calls this interface. Missing response
evidence never establishes non-invocation. All changes share the fee/owner locks
and the caller's transaction with its daily journal; no provider IO or retry.
"""

TABLE = "model_request_abandonments"
SIGNATURE = "abandon_model_request(uuid,text,uuid,text,jsonb)"

DDL = """
CREATE TABLE gmi.model_request_abandonments (
    kind text NOT NULL CHECK(kind IN ('research','translation','strategy')),
    operation_id uuid NOT NULL,
    stage text NOT NULL CHECK(stage IN ('extraction','synthesis','translation')),
    owner_user_id uuid NOT NULL REFERENCES gmi.research_cost_owners(owner_user_id)
        ON DELETE RESTRICT,
    receipt jsonb NOT NULL CHECK(jsonb_typeof(receipt)='object'
        AND octet_length(receipt::text)<=4096),
    PRIMARY KEY(kind,operation_id,stage),
    FOREIGN KEY(kind,operation_id,stage)
        REFERENCES gmi.model_executions(kind,operation_id,stage),
    CHECK((receipt->>'kind') IS NOT DISTINCT FROM kind),
    CHECK((receipt#>>'{binding,operation_id}') IS NOT DISTINCT FROM operation_id::text),
    CHECK((receipt#>>'{binding,stage}') IS NOT DISTINCT FROM stage),
    CHECK((receipt->>'reason') IS NOT DISTINCT FROM 'deadline_before_create')
);
"""

ABANDON = """
CREATE FUNCTION gmi.abandon_model_request(
    p_owner uuid,p_kind text,p_operation uuid,p_stage text,p_binding jsonb
) RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $abandon$
DECLARE
    item jsonb; evidence gmi.model_executions%ROWTYPE;
    prior gmi.model_request_abandonments%ROWTYPE;
    selected text; stages text[]; current_stage text; stage_state text;
    refund bigint:=0; stamp timestamptz; receipt jsonb;
BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    PERFORM 1 FROM gmi.research_cost_owners WHERE owner_user_id=p_owner FOR UPDATE;
    item:=gmi.model_execution_item(p_owner,p_kind,p_operation);
    SELECT * INTO evidence FROM gmi.model_executions
        WHERE kind=p_kind AND operation_id=p_operation AND stage=p_stage FOR UPDATE;
    IF evidence.operation_id IS NULL OR evidence.owner_user_id<>p_owner
       OR evidence.binding IS DISTINCT FROM p_binding
       OR evidence.observation IS NOT NULL OR evidence.response_id IS NOT NULL
       OR evidence.remote_status<>'unknown'
    THEN RAISE EXCEPTION 'Uncalled request binding unavailable.'; END IF;
    SELECT * INTO prior FROM gmi.model_request_abandonments
        WHERE kind=p_kind AND operation_id=p_operation AND stage=p_stage;
    IF prior.operation_id IS NOT NULL THEN
        IF prior.owner_user_id<>p_owner
           OR prior.receipt->'binding' IS DISTINCT FROM p_binding
        THEN RAISE EXCEPTION 'Uncalled request receipt conflict.'; END IF;
        RETURN prior.receipt;
    END IF;
    IF item->>'slot_released' IS DISTINCT FROM 'false'
       OR EXISTS(SELECT 1 FROM gmi.model_request_abandonments
            WHERE kind=p_kind AND operation_id=p_operation)
       OR NOT EXISTS(SELECT 1 FROM gmi.model_queue
            WHERE kind=p_kind AND operation_id=p_operation
                AND owner_user_id=p_owner AND state='running'
                AND deadline>clock_timestamp())
    THEN RAISE EXCEPTION 'Uncalled request execution is fenced.'; END IF;
    IF p_kind='research' AND p_stage IN ('extraction','synthesis')
       AND item->>'closed'='false' THEN
        selected:=p_stage; stages:=ARRAY['extraction','synthesis'];
    ELSIF p_kind='strategy' AND p_stage IN ('extraction','synthesis')
       AND item->>'state'='running' THEN
        selected:=CASE p_stage WHEN 'extraction' THEN 'synthesis' ELSE 'review' END;
        stages:=ARRAY['synthesis','review'];
    ELSIF p_kind='translation' AND p_stage='translation' THEN
        selected:='translation'; stages:=ARRAY['translation'];
    ELSE RAISE EXCEPTION 'Uncalled request state unavailable.'; END IF;
    FOREACH current_stage IN ARRAY stages LOOP
        stage_state:=CASE WHEN p_kind='translation' THEN item->>'progress'
            ELSE item->>(current_stage || '_state') END;
        IF (current_stage=selected AND stage_state IS DISTINCT FROM 'dispatched')
           OR (current_stage<>selected
                AND (stage_state IS NULL OR stage_state NOT IN ('reserved','settled')))
        THEN RAISE EXCEPTION 'Uncalled request has incompatible stages.'; END IF;
        IF current_stage=selected OR stage_state='reserved' THEN
            refund:=refund+CASE WHEN p_kind='translation'
                THEN (item->>'reserved_units')::bigint
                ELSE (item->>(current_stage || '_reserved'))::bigint END;
        END IF;
    END LOOP;
    stamp:=clock_timestamp();
    receipt:=jsonb_build_object(
        'kind',p_kind,'binding',p_binding,'reason','deadline_before_create',
        'registered_at',evidence.created_at,
        'permit_dispatched_at',CASE WHEN p_kind='translation'
            THEN item->'dispatched_at' ELSE 'null'::jsonb END,
        'abandoned_at',stamp,'released_units',refund,
        'prior_state_sha256',encode(sha256(convert_to(
            (item-ARRAY['session_id','credential_digest','session_policy'])::text,
            'UTF8')),'hex'));
    INSERT INTO gmi.model_request_abandonments(kind,operation_id,stage,owner_user_id,receipt)
        VALUES(p_kind,p_operation,p_stage,p_owner,receipt);
    IF p_kind='research' THEN
        UPDATE gmi.research_cost_operations SET closed=true,slot_released=true,
            extraction_state=CASE WHEN extraction_state='reserved' OR selected='extraction'
                THEN 'released' ELSE extraction_state END,
            synthesis_state=CASE WHEN synthesis_state='reserved' OR selected='synthesis'
                THEN 'released' ELSE synthesis_state END
            WHERE operation_id=p_operation AND owner_user_id=p_owner;
    ELSIF p_kind='strategy' THEN
        UPDATE gmi.strategy_attempts SET state='failed',slot_released=true,updated_at=stamp,
            synthesis_state=CASE WHEN synthesis_state='reserved' OR selected='synthesis'
                THEN 'released' ELSE synthesis_state END,
            review_state=CASE WHEN review_state='reserved' OR selected='review'
                THEN 'released' ELSE review_state END
            WHERE run_id=p_operation AND owner_user_id=p_owner;
    ELSE
        -- Keep the original permit timestamp in the immutable receipt above.
        -- This is pre-call abandonment, never a zero-usage provider settlement.
        UPDATE gmi.report_translation_attempts
            SET progress='failed_before_dispatch',slot_released=true,updated_at=stamp,
                dispatched_at=NULL
            WHERE attempt_id=p_operation AND owner_user_id=p_owner;
    END IF;
    UPDATE gmi.research_cost_control SET active_count=active_count-1,
        held_units=held_units-refund
        WHERE singleton=1 AND active_count>=1 AND held_units>=refund;
    IF NOT FOUND THEN RAISE EXCEPTION 'Uncalled global accounting unavailable.'; END IF;
    UPDATE gmi.research_cost_owners SET active_count=active_count-1,
        held_units=held_units-refund
        WHERE owner_user_id=p_owner AND active_count>=1 AND held_units>=refund;
    IF NOT FOUND THEN RAISE EXCEPTION 'Uncalled owner accounting unavailable.'; END IF;
    RETURN receipt;
END;
$abandon$;
"""  # noqa: E501


def security_statements() -> tuple[str, ...]:
    return (
        f"ALTER TABLE gmi.{TABLE} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE gmi.{TABLE} FORCE ROW LEVEL SECURITY",
        f"REVOKE ALL ON gmi.{TABLE} FROM PUBLIC",
        f"GRANT SELECT,INSERT ON gmi.{TABLE} TO gmi_auth_function_owner",
        f"CREATE POLICY {TABLE}_function ON gmi.{TABLE} "
        "TO gmi_auth_function_owner USING(true) WITH CHECK(true)",
        f"GRANT SELECT ON gmi.{TABLE} TO gmi_operator_runtime",
        f"CREATE POLICY {TABLE}_operator ON gmi.{TABLE} "
        "FOR SELECT TO gmi_operator_runtime USING(true)",
        f"GRANT SELECT ON gmi.{TABLE} TO gmi_authenticated_runtime",
        f"CREATE POLICY {TABLE}_owned ON gmi.{TABLE} "
        "FOR SELECT TO gmi_authenticated_runtime USING("
        "owner_user_id=NULLIF(current_setting('app.current_user_id',true),'')::uuid "
        "AND gmi.password_business_guard(owner_user_id))",
    )
