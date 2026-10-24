"""Inactive two-stage C fees; call authority requires committed registration.

The caller must atomically register the request and daily claim, then commit,
before provider transport. This private fee command alone is never a permit.
"""

# Fixed candidate SQL. No runtime route, catalog admission or live call.
# ruff: noqa: E501
SIGNATURE = "news_model_cost_command(uuid,uuid,text,text,text,bigint)"
COMMAND = """
CREATE FUNCTION gmi.news_model_cost_command(
    p_owner uuid,p_operation uuid,p_binding_sha256 text,p_action text,p_stage text,p_amount bigint)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $news_cost_command$
DECLARE item gmi.news_model_operations%ROWTYPE; control gmi.research_cost_control%ROWTYPE;
    account gmi.research_cost_owners%ROWTYPE; receipt gmi.model_executions%ROWTYPE;
    charge jsonb; records bytea; state_value text; reserve_value bigint; spent_value bigint;
    refund bigint:=0; uncertain boolean:=false; release_count integer:=0;
BEGIN
    IF p_owner IS NULL OR p_operation IS NULL OR p_binding_sha256 IS NULL
       OR p_action IS NULL OR p_action NOT IN('check','dispatch','settle','close')
       OR (p_action IN('check','close') AND p_stage IS NOT NULL)
       OR (p_action IN('dispatch','settle') AND (p_stage IS NULL OR p_stage NOT IN('extraction','synthesis')))
       OR (p_action='settle' AND (p_amount IS NULL OR p_amount<0))
       OR (p_action<>'settle' AND p_amount IS NOT NULL)
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'News model command unavailable.'; END IF;
    SELECT * INTO control FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT * INTO account FROM gmi.research_cost_owners WHERE owner_user_id=p_owner FOR UPDATE;
    -- Exact original session binding remains required for completion. A lost
    -- worker cannot initiate a new dispatch through this completion path.
    PERFORM gmi.model_execution_item(p_owner,'news',p_operation);
    SELECT * INTO item FROM gmi.news_model_operations
        WHERE owner_user_id=p_owner AND operation_id=p_operation FOR UPDATE;
    IF control.singleton IS NULL OR account.owner_user_id IS NULL
       OR item.binding_sha256 IS DISTINCT FROM p_binding_sha256
       OR item.binding_sha256 IS DISTINCT FROM encode(sha256(item.binding_content),'hex')
    THEN RAISE EXCEPTION 'News model fee binding differs.'; END IF;
    IF p_action='close' AND item.closed THEN RETURN false; END IF;
    IF item.closed OR item.slot_released THEN RAISE EXCEPTION 'News model fees are closed.'; END IF;
    IF p_action IN('check','dispatch') THEN
        PERFORM gmi.require_product_job_operation(p_owner,'news',p_operation,true);
        IF NOT control.enabled OR NOT account.eligible OR item.deadline_at<=clock_timestamp()
           OR (item.policy-ARRAY['version','extraction_output','synthesis_output','request_bytes'])
                IS DISTINCT FROM (control.policy-ARRAY['version','extraction_output','synthesis_output','request_bytes'])
        THEN RAISE EXCEPTION 'News model current admission unavailable.'; END IF;
        records:=gmi.read_running_news_model_input(p_owner,item.attempt_id);
        IF item.binding->>'records_sha256' IS DISTINCT FROM encode(sha256(records),'hex')
        THEN RAISE EXCEPTION 'News model input changed.'; END IF;
        -- A read check returns no internal session/credential fields and does
        -- not reserve, dispatch, settle, close or mutate the stage journal.
        IF p_action='check' THEN RETURN true; END IF;
        SELECT s INTO charge FROM gmi.daily_product_attempts a,
            LATERAL jsonb_array_elements(a.state->'stages') s
            WHERE a.owner_user_id=p_owner AND a.attempt_id=item.attempt_id
                AND s->>'stage'=CASE p_stage WHEN 'extraction' THEN 'news_research' ELSE 'news_review' END;
        IF charge->>'state' IS DISTINCT FROM 'planned' OR charge->'execution' IS DISTINCT FROM 'null'::jsonb
           OR charge->'cost_policy' IS DISTINCT FROM item.policy
           OR (p_stage='synthesis' AND item.extraction_state<>'settled')
           OR EXISTS(SELECT 1 FROM gmi.model_executions WHERE operation_id=p_operation AND stage=p_stage)
        THEN RAISE EXCEPTION 'News model dispatch sequence unavailable.'; END IF;
    ELSE
        -- Bound completion may survive a revoked policy; lease/fence still
        -- belongs to the current worker. Recovery owns a lost-worker result.
        PERFORM gmi.require_product_job_operation(p_owner,'news',p_operation,false);
    END IF;
    state_value:=CASE p_stage WHEN 'extraction' THEN item.extraction_state ELSE item.synthesis_state END;
    reserve_value:=CASE p_stage WHEN 'extraction' THEN item.extraction_reserved ELSE item.synthesis_reserved END;
    spent_value:=CASE p_stage WHEN 'extraction' THEN item.extraction_spent ELSE item.synthesis_spent END;
    IF p_action='dispatch' THEN
        IF state_value<>'reserved' THEN RAISE EXCEPTION 'News model stage already used.'; END IF;
        UPDATE gmi.news_model_operations
            SET extraction_state=CASE p_stage WHEN 'extraction' THEN 'dispatched' ELSE extraction_state END,
                synthesis_state=CASE p_stage WHEN 'synthesis' THEN 'dispatched' ELSE synthesis_state END
            WHERE operation_id=p_operation;
    ELSIF p_action='settle' THEN
        SELECT * INTO receipt FROM gmi.model_executions
            WHERE kind='news' AND operation_id=p_operation AND stage=p_stage AND owner_user_id=p_owner;
        IF receipt.operation_id IS NULL OR receipt.observation IS NULL
           OR receipt.remote_status NOT IN('completed','failed','incomplete','cancelled')
           OR p_amount>reserve_value
        THEN RAISE EXCEPTION 'News model settlement evidence unavailable.'; END IF;
        IF state_value='settled' THEN
            IF spent_value IS DISTINCT FROM p_amount THEN RAISE EXCEPTION 'News model settlement changed.'; END IF;
            RETURN false;
        END IF;
        IF state_value<>'dispatched' THEN RAISE EXCEPTION 'News model settlement state unavailable.'; END IF;
        UPDATE gmi.news_model_operations
            SET extraction_state=CASE p_stage WHEN 'extraction' THEN 'settled' ELSE extraction_state END,
                synthesis_state=CASE p_stage WHEN 'synthesis' THEN 'settled' ELSE synthesis_state END,
                extraction_spent=CASE p_stage WHEN 'extraction' THEN p_amount ELSE extraction_spent END,
                synthesis_spent=CASE p_stage WHEN 'synthesis' THEN p_amount ELSE synthesis_spent END
            WHERE operation_id=p_operation;
        UPDATE gmi.research_cost_control SET held_units=held_units-reserve_value,spent_units=spent_units+p_amount
            WHERE singleton=1 AND held_units>=reserve_value;
        IF NOT FOUND THEN RAISE EXCEPTION 'News model global settlement unavailable.'; END IF;
        UPDATE gmi.research_cost_owners SET held_units=held_units-reserve_value,spent_units=spent_units+p_amount
            WHERE owner_user_id=p_owner AND held_units>=reserve_value;
        IF NOT FOUND THEN RAISE EXCEPTION 'News model owner settlement unavailable.'; END IF;
    ELSE
        IF EXISTS(SELECT 1 FROM gmi.model_executions e WHERE operation_id=p_operation
            AND (e.kind<>'news' OR e.owner_user_id<>p_owner OR e.stage NOT IN('extraction','synthesis')
                OR CASE e.stage WHEN 'extraction' THEN item.extraction_state ELSE item.synthesis_state END='reserved'))
        THEN RAISE EXCEPTION 'News model closure cannot infer undispatched usage.'; END IF;
        refund:=CASE item.extraction_state WHEN 'reserved' THEN item.extraction_reserved ELSE 0 END
            +CASE item.synthesis_state WHEN 'reserved' THEN item.synthesis_reserved ELSE 0 END;
        uncertain:=item.extraction_state='dispatched' OR item.synthesis_state='dispatched';
        release_count:=CASE WHEN uncertain THEN 0 ELSE 1 END;
        UPDATE gmi.news_model_operations SET closed=true,slot_released=NOT uncertain,
            closed_at=greatest(clock_timestamp(),created_at),
            extraction_state=CASE extraction_state WHEN 'reserved' THEN 'released' ELSE extraction_state END,
            synthesis_state=CASE synthesis_state WHEN 'reserved' THEN 'released' ELSE synthesis_state END
            WHERE operation_id=p_operation;
        UPDATE gmi.research_cost_control SET held_units=held_units-refund,active_count=active_count-release_count
            WHERE singleton=1 AND held_units>=refund AND active_count>=release_count;
        IF NOT FOUND THEN RAISE EXCEPTION 'News model global closure unavailable.'; END IF;
        UPDATE gmi.research_cost_owners SET held_units=held_units-refund,active_count=active_count-release_count
            WHERE owner_user_id=p_owner AND held_units>=refund AND active_count>=release_count;
        IF NOT FOUND THEN RAISE EXCEPTION 'News model owner closure unavailable.'; END IF;
    END IF;
    RETURN true;
END;
$news_cost_command$;
"""
