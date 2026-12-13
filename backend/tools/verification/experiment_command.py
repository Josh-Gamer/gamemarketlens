"""Bounded transaction body for the isolated experiment command."""

# ruff: noqa: E501
from tools.verification.experiment_schema import CONFIRM, CONSUME_HOLD, GUARD, RESERVE
from tools.verification.experiment_stream_sql import OBSERVE, STAGE

COMMAND = (
    GUARD
    + STAGE
    + """
            IF a='publish' THEN
                IF n<>16 OR r.pending IS NOT NULL OR r.publication->>'status' NOT IN ('completed','partial')
                    OR b-ARRAY['permit','fence']<>jsonb_build_object('head',r.head,'readings',r.publication->'readings')
                THEN RAISE EXCEPTION 'Incomplete editions'; END IF;
                status:=r.publication->>'status'; finish:=true;
            ELSE
                IF item IS NULL THEN RAISE EXCEPTION 'No next operation'; END IF;
                due:=(item->>'due')::bigint;
                pin:=coalesce(item->>'input',gmi.lab_digest(jsonb_build_array(r.head,'not-required',n+1)));
                op:=jsonb_build_object('slot',item->'slot','operation_id',item->'id','grant_sha256',r.binding,
                    'parent_sha256',r.head,'input_sha256',pin);
"""
    + OBSERVE
    + """
                IF b->'operation' IS DISTINCT FROM op
                    OR (r.pending IS NOT NULL AND r.pending->'operation' IS DISTINCT FROM op)
                    OR b-ARRAY['permit','fence','operation'] IS DISTINCT FROM (CASE a
                        WHEN 'dispatch' THEN jsonb_build_object('confirmation',b->'confirmation')
                        WHEN 'observe' THEN jsonb_build_object('bill',b->'bill','output',item->'output')
                        ELSE '{}'::jsonb END)
                THEN RAISE EXCEPTION 'Wrong operation'; END IF;
                IF a IN ('reserve','dispatch') THEN
                    SELECT active_version INTO STRICT ver FROM gmi.daily_product_control WHERE singleton=1;
                    limits:=gmi.read_owned_daily_product_allowance(p_owner,d,ver)->'limits';
                    IF jsonb_typeof(limits->'risk_units') IS DISTINCT FROM 'number'
                    THEN RAISE EXCEPTION 'No applicable daily allowance'; END IF;
                END IF;
                IF a IN ('skip','reserve') THEN
                    IF r.pending IS NOT NULL OR (a='skip')<>(item->>'input' IS NULL)
                    THEN RAISE EXCEPTION 'Conditional or duplicate call'; END IF;
                    entry:=jsonb_build_object('operation',op,'worker',r.worker,'fence',r.fence,
                        'day',d,'at',to_char(stamp,'YYYY-MM-DD"T"HH24:MI:SS')||
                        CASE WHEN mod(extract(microseconds from stamp)::bigint,1000000)=0 THEN 'Z'
                        ELSE to_char(stamp,'"."US"Z"') END,'observation_sha256',NULL);
                    IF a='skip' THEN
                        amount:=0; verdict:='skipped'; output:=gmi.lab_digest(jsonb_build_array(pin,'no-call'));
                    ELSE
                        IF due+r.reserved>(r.admission->>'budget')::bigint
                        THEN RAISE EXCEPTION 'Plan budget exceeded'; END IF;
"""
    + RESERVE
    + """
                        r.account_day:=d; r.confirmation:=gen_random_uuid(); r.reserved:=r.reserved+due;
                        r.pending:=entry||jsonb_build_object('state','reserved','actual',NULL,
                            'held',due,'output_sha256',NULL,'decision',NULL);
                    END IF;
                ELSIF a='confirm' THEN
                    IF r.pending->>'state' IS DISTINCT FROM 'reserved' OR r.confirmation IS NULL
                    THEN RAISE EXCEPTION 'No committed reserve'; END IF;
                    INSERT INTO gmi.lab_events(id,action,fence,head,event) VALUES(r.id,a,r.fence,r.head,op);
                    RETURN to_jsonb(r.confirmation);
                ELSIF a='dispatch' THEN
                    IF r.pending->>'state' IS DISTINCT FROM 'reserved' OR r.confirmation IS NULL
                        OR b->>'confirmation' IS DISTINCT FROM r.confirmation::text
                    THEN RAISE EXCEPTION 'No confirmation'; END IF;
"""
    + CONFIRM
    + """
                    r.confirmation:=NULL;
                    r.pending:=r.pending||jsonb_build_object('state','unknown','worker',r.worker,'fence',r.fence);
                ELSIF a='observe' THEN
                    IF r.pending->>'state' IS DISTINCT FROM 'unknown' OR r.observation IS NOT NULL
                        OR jsonb_typeof(b->'bill') IS DISTINCT FROM 'object'
                    THEN RAISE EXCEPTION 'No invocation'; END IF;
                    amount:=gmi.paired_report_charge(b->'bill',(item->>'cap')::integer);
                    IF amount IS NULL OR amount<0 OR amount>due THEN RAISE EXCEPTION 'Invalid bill'; END IF;
                    r.observation:=jsonb_build_object('bill',b->'bill','operation',op,'output',item->'output');
                    r.pending:=r.pending||jsonb_build_object('state','bound','observation_sha256',gmi.lab_digest(r.observation));
                    event_data:=r.observation;
                ELSIF a='settle' THEN
                    IF r.pending->>'state' IS DISTINCT FROM 'bound' OR r.observation->'operation' IS DISTINCT FROM op
                        OR r.pending->>'observation_sha256' IS DISTINCT FROM gmi.lab_digest(r.observation)
                    THEN RAISE EXCEPTION 'Missing observation'; END IF;
                    amount:=gmi.paired_report_charge(r.observation->'bill',(item->>'cap')::integer);
                    IF amount IS NULL OR amount<0 OR amount>due THEN RAISE EXCEPTION 'Unpriced observation'; END IF;
"""
    + CONSUME_HOLD
    + """
                    verdict:=item->>'decision'; output:=item->>'output'; entry:=r.pending;
                ELSE RAISE EXCEPTION 'Invalid transition';
                END IF;
                IF a IN ('skip','settle') THEN
                    receipt:=entry||jsonb_build_object('state','settled','held',0,'actual',amount,
                        'decision',verdict,'output_sha256',output);
                    r.history:=r.history||jsonb_build_array(receipt); r.head:=gmi.lab_digest(receipt);
                    r.pending:=NULL; r.observation:=NULL; event_data:=receipt;
                END IF;
            END IF;
        END IF;
    END IF;
    IF a<>'read' THEN
        IF (NOT operator_only OR a='observe') AND a NOT IN ('enter','take','cancel') AND clock_timestamp()>=r.until_at THEN
            RAISE EXCEPTION 'Expired fence'; END IF;
        IF finish THEN
            r.closed:=stamp; r.permit:=NULL; r.confirmation:=NULL;
            IF r.pending IS NOT NULL THEN r.head:=gmi.lab_digest(r.pending); END IF;
            r.closure:=jsonb_build_object('status',status,'head',r.head,'readings',
                CASE WHEN a='publish' THEN r.publication->'readings' ELSE '[]'::jsonb END);
            UPDATE gmi.model_queue SET state=CASE a WHEN 'publish' THEN 'finished'
                WHEN 'expire' THEN 'expired' ELSE 'cancelled' END,finished_at=stamp
                WHERE kind='experiment' AND operation_id=r.id AND state IN ('waiting','ready');
            event_data:=jsonb_build_object('closure',r.closure,'outstanding',r.pending);
        END IF;
        UPDATE gmi.lab_runs SET head=r.head,history=r.history,pending=r.pending,worker=r.worker,fence=r.fence,
            until_at=r.until_at,permit=r.permit,confirmation=r.confirmation,account_day=r.account_day,
            reserved=r.reserved,observation=r.observation,closure=r.closure,closed=r.closed,revoked=r.revoked
            WHERE id=r.id;
        INSERT INTO gmi.lab_events(id,action,fence,head,event) VALUES(r.id,a,r.fence,r.head,coalesce(event_data,r.pending));
    END IF;
    snapshot:=jsonb_build_object('run',jsonb_build_object('spec',r.spec,'grant',
        r.admission||jsonb_build_object('closed',r.closed,'revoked',r.revoked),
        'history',CASE WHEN r.pending IS NULL THEN r.history ELSE r.history||jsonb_build_array(r.pending) END),
        'closure',r.closure);
    IF a='take' THEN RETURN jsonb_build_object('snapshot',snapshot,'permit',r.permit,
        'lease',jsonb_build_object('owner',p_owner,'grant_id',r.id,'worker',r.worker,'fence',r.fence,'until',r.until_at));
    END IF;
    RETURN snapshot;
END;$f$;
"""
)
