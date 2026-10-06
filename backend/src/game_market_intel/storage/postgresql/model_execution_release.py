"""Release verified terminal execution only; preserve every monetary hold."""

RELEASE = """
CREATE FUNCTION gmi.release_model_execution(p_owner uuid,p_kind text,p_operation uuid)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $execution_release$
DECLARE
    item jsonb;
    stages text[];
    selected_stage text;
    state text;
    evidence jsonb:='[]'::jsonb;
    observation jsonb;
BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    PERFORM 1 FROM gmi.research_cost_owners WHERE owner_user_id=p_owner FOR UPDATE;
    item:=gmi.model_execution_item(p_owner,p_kind,p_operation);
    IF item->>'slot_released'='true' THEN RETURN false; END IF;
    IF p_kind='research' THEN
        IF item->>'closed' IS DISTINCT FROM 'true' THEN RETURN false; END IF;
        stages:=ARRAY['extraction','synthesis'];
    ELSIF p_kind='translation' THEN
        IF item->>'progress' IS DISTINCT FROM 'uncertain' THEN RETURN false; END IF;
        stages:=ARRAY['translation'];
    ELSIF p_kind='strategy' THEN
        IF item->>'state' IS DISTINCT FROM 'uncertain' THEN RETURN false; END IF;
        stages:=ARRAY['extraction','synthesis'];
    ELSE RAISE EXCEPTION 'Model execution kind unavailable.';
    END IF;
    FOREACH selected_stage IN ARRAY stages LOOP
        state:=CASE
            WHEN p_kind='translation' THEN 'dispatched'
            WHEN p_kind='research' THEN item->>(selected_stage || '_state')
            ELSE item->>(CASE selected_stage WHEN 'extraction' THEN 'synthesis_state'
                ELSE 'review_state' END) END;
        IF state IS NULL OR state='reserved' THEN RETURN false; END IF;
        IF state='dispatched' THEN
            SELECT e.observation INTO observation FROM gmi.model_executions e
                WHERE e.kind=p_kind AND e.operation_id=p_operation
                    AND e.stage=selected_stage
                    AND e.owner_user_id=p_owner AND e.remote_status IN
                        ('completed','failed','incomplete','cancelled');
            IF observation IS NULL THEN RETURN false; END IF;
            evidence:=evidence || jsonb_build_array(observation);
        ELSIF state NOT IN ('settled','released') THEN
            RAISE EXCEPTION 'Model execution state unavailable.';
        END IF;
    END LOOP;
    -- Normal settled/undispatched closure belongs to its existing owner.
    IF jsonb_array_length(evidence)=0 THEN RETURN false; END IF;
    IF NOT EXISTS(SELECT 1 FROM gmi.research_cost_control
            WHERE singleton=1 AND active_count>=1)
       OR NOT EXISTS(SELECT 1 FROM gmi.research_cost_owners
            WHERE owner_user_id=p_owner AND active_count>=1)
    THEN RAISE EXCEPTION 'Model execution occupancy unavailable.'; END IF;
    INSERT INTO gmi.model_execution_releases(kind,operation_id,owner_user_id,
        prior_state_sha256,terminal_evidence)
    VALUES(p_kind,p_operation,p_owner,
        encode(sha256(convert_to((item-ARRAY['session_id','credential_digest',
            'session_policy'])::text,'UTF8')),'hex'),evidence);
    IF p_kind='research' THEN
        UPDATE gmi.research_cost_operations SET slot_released=true
            WHERE operation_id=p_operation;
    ELSIF p_kind='translation' THEN
        UPDATE gmi.report_translation_attempts SET slot_released=true
            WHERE attempt_id=p_operation;
    ELSE
        UPDATE gmi.strategy_attempts SET slot_released=true
            WHERE run_id=p_operation;
    END IF;
    UPDATE gmi.research_cost_control SET active_count=active_count-1 WHERE singleton=1;
    UPDATE gmi.research_cost_owners SET active_count=active_count-1 WHERE owner_user_id=p_owner;
    -- No held_units/spent_units/stage/usage/publication or new-dispatch mutation.
    RETURN true;
END;
$execution_release$;
"""  # noqa: E501
