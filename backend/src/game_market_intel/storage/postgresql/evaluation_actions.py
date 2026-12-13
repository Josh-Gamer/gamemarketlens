"""Internal commands combining custody and the one existing fee ledger.

No user-provided SQL, destinations or program choices. These commands do
not interpret replies or grant runtime access. Completion and recovery use
the exact prior operation, even if no new dispatch is allowed.
"""

CHECKPOINT = (
    "evaluation_checkpoint(uuid,uuid,text,uuid,bigint,uuid,text,text,text,bytea)"
)
RESERVE = (
    "evaluation_prepare(uuid,uuid,text,uuid,bigint,uuid,text,uuid,uuid,"
    "integer,integer,text,text,bytea)"
)
SEND = "evaluation_dispatch(uuid,uuid,text,uuid,bigint,uuid,text,uuid,uuid)"
FINISH = "evaluation_observe(uuid,uuid,text,uuid,text,text,jsonb,bytea)"


def definitions() -> str:
    return f"""
CREATE FUNCTION gmi.evaluation_checkpoint(
    who uuid,task uuid,bound text,agent uuid,num bigint,token uuid,
    expected text,tag text,proof text,payload bytea
) RETURNS text LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $checkpoint$
DECLARE
    t gmi.evaluation_tickets%ROWTYPE;
    r gmi.evaluation_rosters%ROWTYPE;
    cnt integer; required integer; target_id uuid; final_head text; stamp timestamptz;
BEGIN
    PERFORM gmi.evaluation_fence(who,task,bound,agent,num,token,expected);
    SELECT * INTO STRICT t FROM gmi.evaluation_tickets WHERE ticket=task;
    SELECT * INTO STRICT r FROM gmi.evaluation_rosters WHERE study=t.study;
    target_id:=r.samples[t.lane];
    required:=CASE WHEN t.lane=0 THEN
        CASE tag WHEN 'panel' THEN 0 WHEN 'review' THEN 18*cardinality(r.samples) END
      ELSE CASE tag WHEN 'collection' THEN 0 WHEN 'strategy' THEN 2
         WHEN 'inventory' THEN 3 WHEN 'inputs' THEN 7 WHEN 'pair' THEN 23 END END;
    SELECT count(*) INTO cnt FROM gmi.evaluation_positions v
        JOIN gmi.evaluation_results x USING(operation) WHERE v.ticket=task
            AND x.state IN ('answered','skipped');
    IF required IS NULL OR cnt<>required OR cnt<>(
        SELECT count(*) FROM gmi.evaluation_positions WHERE ticket=task)
    THEN RAISE EXCEPTION 'Not a completed prefix'; END IF;
    IF tag='inventory' AND NOT EXISTS (
        SELECT FROM gmi.evaluation_attestations a
        WHERE a.ticket=task AND a.prior=expected AND a.proof=evaluation_checkpoint.proof
          AND a.checksum=encode(sha256(payload),'hex'))
    THEN RAISE EXCEPTION 'Different or absent inventory endorsement'; END IF;
    IF tag IN ('collection','strategy') THEN
        IF EXISTS (SELECT FROM gmi.evaluation_source_calls c
                LEFT JOIN gmi.evaluation_source_results x USING(permit)
                WHERE c.sample=target_id AND (x.permit IS NULL
                    OR NOT x.complete OR x.status<>200 OR x.cost_nano<>0))
           OR (SELECT count(*) FROM gmi.evaluation_source_calls
                WHERE sample=target_id AND slot<=16)<>16
           OR (tag='strategy' AND NOT EXISTS (
                SELECT FROM gmi.evaluation_source_calls
                   WHERE sample=target_id AND slot=41))
        THEN RAISE EXCEPTION 'Incomplete source custody'; END IF;
    END IF;
    IF tag='strategy' THEN
        UPDATE gmi.evaluation_source_windows SET stopped_at=clock_timestamp()
            WHERE sample=target_id AND study=t.study AND stopped_at IS NULL;
        IF NOT FOUND THEN RAISE EXCEPTION 'Source window closed'; END IF;
    END IF;
    final_head:=gmi.evaluation_put(task,expected,tag,cnt,proof,payload);
    IF tag IN ('pair','review') THEN
        stamp:=clock_timestamp();
        IF stamp>=t.deadline THEN RAISE EXCEPTION 'Study window expired'; END IF;
        UPDATE gmi.evaluation_tickets SET stopped=stamp
            WHERE ticket=task AND stopped IS NULL;
        IF NOT FOUND THEN RAISE EXCEPTION 'Ticket stopped'; END IF;
        UPDATE gmi.model_queue SET state='finished',finished_at=stamp
            WHERE kind='experiment' AND operation_id=task AND state='ready'
                AND owner_user_id=who;
        IF NOT FOUND THEN RAISE EXCEPTION 'Queue already closed'; END IF;
        UPDATE gmi.evaluation_leases SET until_at=stamp WHERE ticket=task;
    END IF;
    RETURN final_head;
END
$checkpoint$;
REVOKE ALL ON FUNCTION gmi.{CHECKPOINT} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{CHECKPOINT} TO gmi_auth_function_owner;

CREATE FUNCTION gmi.evaluation_prepare(
    who uuid,task uuid,bound text,agent uuid,num bigint,token uuid,
    expected text,op uuid,subject uuid,pos integer,step integer,proof text,
    request_hash text,payload bytea
) RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $prepare$
DECLARE
    w gmi.evaluation_tickets%ROWTYPE;
    needed text; tip text; tag text; fence uuid;
BEGIN
    PERFORM gmi.evaluation_fence(who,task,bound,agent,num,token,expected);
    SELECT * INTO STRICT w FROM gmi.evaluation_tickets WHERE ticket=task;
    needed:=CASE WHEN w.lane=0 THEN 'panel'
        WHEN pos<=2 THEN 'collection' WHEN pos=3 THEN 'strategy'
        WHEN pos<=7 THEN 'inventory' ELSE 'inputs' END;
    IF op IS NULL OR op='00000000-0000-0000-0000-000000000000'::uuid
       OR NOT EXISTS (SELECT FROM gmi.evaluation_entries
           WHERE ticket=task AND kind=needed)
       OR (SELECT count(*) FROM gmi.evaluation_positions WHERE ticket=task)<>pos-1
       OR (request_hash IS NOT NULL AND
           request_hash IS DISTINCT FROM encode(sha256(payload),'hex'))
       OR (request_hash IS NULL AND payload IS DISTINCT FROM convert_to(proof,'UTF8'))
    THEN RAISE EXCEPTION 'Unproved next position'; END IF;
    tag:=CASE WHEN request_hash IS NULL THEN 'skip' ELSE 'request' END;
    INSERT INTO gmi.evaluation_positions VALUES(op,task,pos,subject,step,
        proof,request_hash);
    tip:=gmi.evaluation_put(task,expected,tag,pos,proof,payload);
    IF request_hash IS NULL THEN
        PERFORM gmi.evaluation_money(who,task,bound,op,proof,'skip','{{}}');
    ELSE
        PERFORM gmi.evaluation_money(who,task,bound,op,proof,'reserve',
            jsonb_build_object('request',request_hash));
        SELECT confirmation INTO STRICT fence FROM gmi.evaluation_holds
            WHERE operation=op;
    END IF;
    RETURN jsonb_build_object('head',tip,'confirmation',fence);
END
$prepare$;
REVOKE ALL ON FUNCTION gmi.{RESERVE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{RESERVE} TO gmi_auth_function_owner;

CREATE FUNCTION gmi.evaluation_dispatch(
    who uuid,task uuid,bound text,agent uuid,num bigint,token uuid,
    expected text,op uuid,confirmation uuid
) RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $send$
DECLARE v gmi.evaluation_positions%ROWTYPE;
BEGIN
    PERFORM gmi.evaluation_fence(who,task,bound,agent,num,token,expected);
    SELECT * INTO STRICT v FROM gmi.evaluation_positions
        WHERE ticket=task AND operation=op;
    IF NOT EXISTS(SELECT FROM gmi.evaluation_entries
        WHERE ticket=task AND head=expected AND position=v.position
          AND kind='request' AND evidence=v.pin AND checksum=v.request)
    THEN RAISE EXCEPTION 'Missing originating request'; END IF;
    IF gmi.evaluation_money(who,task,bound,op,v.pin,'dispatch',
        jsonb_build_object('confirmation',confirmation,'request',v.request))
            IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Dispatch not recorded'; END IF;
    PERFORM gmi.evaluation_put(task,expected,'dispatch',v.position,v.pin,
        uuid_send(op)||decode(v.request,'hex'));
    RETURN true;
END
$send$;
REVOKE ALL ON FUNCTION gmi.{SEND} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{SEND} TO gmi_auth_function_owner;

-- This path may run after withdrawal. It can only bind a known dispatch,
-- record a proved late settlement, or release a provably unsent reservation.
CREATE FUNCTION gmi.evaluation_observe(
    who uuid,task uuid,bound text,op uuid,expected text,action text,
    receipt jsonb,payload bytea
) RETURNS text LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $observe$
DECLARE v gmi.evaluation_positions%ROWTYPE; tag text; tip text;
BEGIN
    IF action IS NULL OR action NOT IN ('bind','settle','release')
       OR current_setting('transaction_isolation')<>'read committed'
       OR gmi.lock_daily_product_execution(who) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Observation unavailable'; END IF;
    PERFORM 1 FROM gmi.evaluation_tickets WHERE ticket=task
        AND binding=bound FOR UPDATE;
    IF NOT FOUND OR expected IS NULL
       OR gmi.evaluation_tip(task) IS DISTINCT FROM expected
    THEN RAISE EXCEPTION 'Stale observation'; END IF;
    SELECT * INTO STRICT v FROM gmi.evaluation_positions
        WHERE ticket=task AND operation=op;
    SELECT kind INTO STRICT tag FROM gmi.evaluation_entries
        WHERE ticket=task AND head=expected AND position=v.position
            AND evidence=v.pin AND (
                (kind='request' AND checksum=v.request) OR
                (kind='dispatch' AND content=uuid_send(op)||decode(v.request,'hex')));
    IF (action='release')<>(tag='request')
       OR (action<>'settle' AND payload IS NOT NULL)
       OR (action='settle' AND (payload IS NULL OR
           receipt->>'evidence' IS DISTINCT FROM encode(sha256(payload),'hex')))
    THEN RAISE EXCEPTION 'Unbound evidence'; END IF;
    PERFORM gmi.evaluation_money(who,task,bound,op,v.pin,action,receipt);
    tip:=expected;
    IF action='settle' THEN
        tip:=gmi.evaluation_put(task,expected,'response',v.position,
            receipt->>'evidence',payload);
    END IF;
    RETURN tip;
END
$observe$;
REVOKE ALL ON FUNCTION gmi.{FINISH} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{FINISH} TO gmi_auth_function_owner;
"""
