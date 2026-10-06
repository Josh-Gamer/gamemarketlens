"""Expiry fences local work, refunds only undispatched stages, preserves risk."""

# ruff: noqa: E501
REAP = """
CREATE FUNCTION gmi.reap_model_queue() RETURNS integer
LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp AS $queue_reap$
DECLARE ticket gmi.model_queue%ROWTYPE; item jsonb; stamp timestamptz;
    refund bigint; retained bigint; selected_stage text; state text;
    stages text[]; isolated text[]; count_recovered integer:=0;
BEGIN
    -- Internal only. The public queue entry owns policy then global locks.
    FOR ticket IN SELECT q.* FROM gmi.model_queue q
        WHERE q.state IN ('waiting','ready','running') AND q.deadline<=clock_timestamp()
        ORDER BY q.created_at,q.operation_id LIMIT 15 FOR UPDATE LOOP
        stamp:=clock_timestamp(); refund:=0; retained:=0; item:=NULL;
        isolated:=ARRAY[]::text[];
        IF ticket.state='running' THEN
            UPDATE gmi.model_queue SET state='recovering'
                WHERE kind=ticket.kind AND operation_id=ticket.operation_id;
            PERFORM 1 FROM gmi.research_cost_owners
                WHERE owner_user_id=ticket.owner_user_id FOR UPDATE;
            IF ticket.kind='research' THEN
                SELECT to_jsonb(t) INTO item FROM gmi.research_cost_operations t
                    WHERE operation_id=ticket.operation_id FOR UPDATE;
                stages:=ARRAY['extraction','synthesis'];
            ELSIF ticket.kind='translation' THEN
                SELECT to_jsonb(t) INTO item FROM gmi.report_translation_attempts t
                    WHERE attempt_id=ticket.operation_id FOR UPDATE;
                stages:=ARRAY['translation'];
            ELSE
                SELECT to_jsonb(t) INTO item FROM gmi.strategy_attempts t
                    WHERE run_id=ticket.operation_id FOR UPDATE;
                stages:=ARRAY['synthesis','review'];
            END IF;
            IF item IS NULL OR item->>'owner_user_id' IS DISTINCT FROM ticket.owner_user_id::text
               OR item->>'slot_released' IS DISTINCT FROM 'false'
            THEN RAISE EXCEPTION 'Expired queue accounting unavailable.'; END IF;
            FOREACH selected_stage IN ARRAY stages LOOP
                state:=CASE WHEN ticket.kind='translation' THEN item->>'progress'
                    ELSE item->>(selected_stage || '_state') END;
                IF state='reserved' THEN
                    refund:=refund+CASE WHEN ticket.kind='translation'
                        THEN (item->>'reserved_units')::bigint
                        ELSE (item->>(selected_stage || '_reserved'))::bigint END;
                ELSIF state IN ('dispatched','uncertain') THEN
                    retained:=retained+CASE WHEN ticket.kind='translation'
                        THEN (item->>'reserved_units')::bigint
                        ELSE (item->>(selected_stage || '_reserved'))::bigint END;
                    isolated:=array_append(isolated,CASE WHEN ticket.kind='strategy'
                        THEN CASE selected_stage WHEN 'synthesis' THEN 'extraction'
                            ELSE 'synthesis' END ELSE selected_stage END);
                ELSIF state NOT IN ('settled','released') THEN
                    RAISE EXCEPTION 'Expired queue stage unavailable.';
                END IF;
            END LOOP;
            IF retained>0 THEN
                INSERT INTO gmi.model_risk_isolations(kind,operation_id,owner_user_id,
                    stages,prior_state_sha256,held_units)
                VALUES(ticket.kind,ticket.operation_id,ticket.owner_user_id,isolated,
                    encode(sha256(convert_to((item-ARRAY['session_id','credential_digest',
                        'session_policy'])::text,'UTF8')),'hex'),retained);
                PERFORM gmi.refresh_model_risk(ticket.kind,ticket.operation_id);
            END IF;
            IF ticket.kind='research' THEN
                UPDATE gmi.research_cost_operations SET closed=true,slot_released=true,
                    extraction_state=CASE extraction_state WHEN 'reserved' THEN 'released'
                        ELSE extraction_state END,
                    synthesis_state=CASE synthesis_state WHEN 'reserved' THEN 'released'
                        ELSE synthesis_state END WHERE operation_id=ticket.operation_id;
            ELSIF ticket.kind='translation' THEN
                UPDATE gmi.report_translation_attempts SET slot_released=true,updated_at=stamp,
                    progress=CASE WHEN retained>0 THEN 'uncertain' WHEN refund>0
                        THEN 'failed_before_dispatch' ELSE 'failed_after_settlement' END
                    WHERE attempt_id=ticket.operation_id;
            ELSE
                UPDATE gmi.strategy_attempts SET slot_released=true,updated_at=stamp,
                    state=CASE WHEN retained>0 THEN 'uncertain' ELSE 'failed' END,
                    synthesis_state=CASE synthesis_state WHEN 'reserved' THEN 'released'
                        ELSE synthesis_state END,
                    review_state=CASE review_state WHEN 'reserved' THEN 'released'
                        ELSE review_state END WHERE run_id=ticket.operation_id;
            END IF;
            UPDATE gmi.research_cost_control SET active_count=active_count-1,
                held_units=held_units-refund WHERE singleton=1 AND active_count>=1 AND held_units>=refund;
            IF NOT FOUND THEN RAISE EXCEPTION 'Expired global counter unavailable.'; END IF;
            UPDATE gmi.research_cost_owners SET active_count=active_count-1,
                held_units=held_units-refund WHERE owner_user_id=ticket.owner_user_id
                    AND active_count>=1 AND held_units>=refund;
            IF NOT FOUND THEN RAISE EXCEPTION 'Expired owner counter unavailable.'; END IF;
        END IF;
        INSERT INTO gmi.model_queue_recoveries(kind,operation_id,prior_sha256,
            released_undispatched,retained_unknown)
        VALUES(ticket.kind,ticket.operation_id,encode(sha256(convert_to(
            (to_jsonb(ticket)-'credential_digest')::text,'UTF8')),'hex'),refund,retained);
        UPDATE gmi.model_queue SET state='expired',finished_at=stamp
            WHERE kind=ticket.kind AND operation_id=ticket.operation_id;
        count_recovered:=count_recovered+1;
    END LOOP;
    RETURN count_recovered;
END;
$queue_reap$;
"""
