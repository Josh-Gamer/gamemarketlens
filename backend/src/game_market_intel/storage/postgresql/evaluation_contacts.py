"""One creation and bounded status queries for a committed operation.

Install after evaluation_actions. No runtime role may call the lower-level
dispatch, bind or settle primitives. Never recover a send from the database.
A missing outcome blocks every later contact, including after lease takeover.
"""

from game_market_intel.storage.postgresql.evaluation_source_journal import _protect

CONTACT = "evaluation_contact(uuid,uuid,text,uuid,bigint,uuid,text,uuid,integer,uuid)"
CHECK = (
    "evaluation_check_contact(uuid,uuid,text,uuid,bigint,uuid,text,uuid,integer,uuid)"
)
SEEN = "evaluation_seen(uuid,uuid,text,uuid,text,uuid,jsonb)"
COMPLETE = "evaluation_complete(uuid,uuid,text,uuid,text,uuid,jsonb,bytea)"


def definitions() -> str:
    return f"""
CREATE TABLE gmi.evaluation_contacts (
    operation uuid NOT NULL REFERENCES gmi.evaluation_holds(operation),
    ordinal integer NOT NULL CHECK(ordinal BETWEEN 0 AND 30),
    contact uuid NOT NULL UNIQUE,
    worker uuid NOT NULL,
    generation bigint NOT NULL CHECK(generation>0),
    head text NOT NULL REFERENCES gmi.evaluation_entries(head),
    issued timestamptz NOT NULL CHECK(isfinite(issued)),
    checked timestamptz CHECK(checked IS NULL OR
        (isfinite(checked) AND checked>=issued)),
    received timestamptz CHECK(received IS NULL OR (isfinite(received)
        AND checked IS NOT NULL AND received>=checked)),
    status text CHECK(status IN ('queued','in_progress','completed','failed',
        'incomplete','cancelled')),
    fingerprint text CHECK(fingerprint ~ '^[a-f0-9]{{64}}$'),
    transition_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    CHECK((status IS NULL)=(received IS NULL)
        AND (fingerprint IS NULL)=(received IS NULL)),
    PRIMARY KEY(operation,ordinal)
);
{_protect("evaluation_contacts", "checked,received,status,fingerprint,transition_xid")}

CREATE FUNCTION gmi.evaluation_contact(
    who uuid,task uuid,bound text,agent uuid,num bigint,token uuid,
    expected text,op uuid,attempt integer,identifier uuid
) RETURNS text LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $contact$
DECLARE
    prior gmi.evaluation_contacts%ROWTYPE; tip text;
    v gmi.evaluation_positions%ROWTYPE; h gmi.evaluation_holds%ROWTYPE;
    stamp timestamptz;
BEGIN
    PERFORM gmi.evaluation_fence(who,task,bound,agent,num,token,expected);
    SELECT * INTO STRICT v FROM gmi.evaluation_positions
        WHERE ticket=task AND operation=op AND request IS NOT NULL;
    SELECT * INTO STRICT h FROM gmi.evaluation_holds WHERE operation=op FOR UPDATE;
    stamp:=clock_timestamp();
    IF attempt IS NULL OR attempt NOT BETWEEN 0 AND 30
       OR identifier IS NULL OR identifier='00000000-0000-0000-0000-000000000000'
       OR EXISTS (SELECT FROM gmi.evaluation_results WHERE operation=op)
       OR h.transition_xid=pg_current_xact_id()
       OR h.reserved_session IS DISTINCT FROM
           nullif(current_setting('app.password_session_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Unavailable contact'; END IF;
    IF attempt=0 THEN
        IF h.dispatched IS NOT NULL OR NOT EXISTS (
            SELECT FROM gmi.evaluation_tickets WHERE ticket=task
              AND deadline>=stamp+interval '30 seconds')
        THEN RAISE EXCEPTION 'Submission unavailable'; END IF;
        IF gmi.evaluation_dispatch(who,task,bound,agent,num,token,expected,op,
            h.confirmation) IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'Dispatch refused'; END IF;
        tip:=gmi.evaluation_tip(task);
    ELSE
        SELECT * INTO STRICT prior FROM gmi.evaluation_contacts
            WHERE operation=op AND ordinal=attempt-1;
        IF v.slot>23 OR h.dispatched IS NULL OR h.response_id IS NULL
           OR prior.head<>expected OR prior.received IS NULL
           OR prior.status NOT IN ('queued','in_progress')
           OR prior.transition_xid=pg_current_xact_id()
           OR prior.received+interval '2 seconds'>stamp
           OR stamp>=h.dispatched+interval '240 seconds'
        THEN RAISE EXCEPTION 'No fresh pending observation'; END IF;
        tip:=expected;
    END IF;
    INSERT INTO gmi.evaluation_contacts
        (operation,ordinal,contact,worker,generation,head,issued)
        VALUES(op,attempt,identifier,agent,num,tip,clock_timestamp());
    RETURN tip;
END
$contact$;
REVOKE ALL ON FUNCTION gmi.{CONTACT} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{CONTACT} TO gmi_auth_function_owner;

-- Independent confirmation after commit, still subject to the current lease.
-- A crash before or after this point never authorizes another send.
CREATE FUNCTION gmi.evaluation_check_contact(
    who uuid,task uuid,bound text,agent uuid,num bigint,token uuid,
    expected text,op uuid,attempt integer,identifier uuid
) RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $check$
DECLARE
    h gmi.evaluation_holds%ROWTYPE;
    deadline_at timestamptz; stamp timestamptz; checksum text; amount bigint;
BEGIN
    PERFORM gmi.evaluation_fence(who,task,bound,agent,num,token,expected);
    SELECT * INTO STRICT h FROM gmi.evaluation_holds WHERE operation=op;
    SELECT least(t.deadline,h.dispatched+interval '240 seconds'),v.request
        INTO STRICT deadline_at,checksum
        FROM gmi.evaluation_tickets t JOIN gmi.evaluation_positions v USING(ticket)
        JOIN gmi.evaluation_entries e USING(ticket)
        WHERE t.ticket=task AND v.operation=op AND e.head=expected
            AND e.kind='dispatch' AND e.position=v.position AND e.evidence=v.pin
            AND e.content=uuid_send(op)||decode(v.request,'hex');
    stamp:=clock_timestamp();
    IF h.dispatched IS NULL OR (attempt=0)<>(h.response_id IS NULL)
       OR (attempt=0 AND (h.account_day<>stamp::date
            OR deadline_at<stamp+interval '30 seconds'))
       OR stamp>=deadline_at OR EXISTS (
            SELECT FROM gmi.evaluation_results WHERE operation=op)
    THEN RAISE EXCEPTION 'Expired or closed contact'; END IF;
    IF attempt=0 THEN
        SELECT exposure INTO STRICT amount FROM gmi.evaluation_risk_checks
            WHERE ticket=task AND operation=op AND reason='dispatch';
        PERFORM gmi.evaluation_risk(who,task,op,'confirm',amount);
    END IF;
    UPDATE gmi.evaluation_contacts SET checked=stamp,transition_xid=pg_current_xact_id()
        WHERE operation=op AND ordinal=attempt AND contact=identifier
          AND head=expected AND worker=agent AND generation=num
          AND checked IS NULL AND transition_xid<>pg_current_xact_id();
    IF NOT FOUND THEN RAISE EXCEPTION 'Unconfirmed contact'; END IF;
    RETURN jsonb_build_object('operation',op,'ordinal',attempt,'contact',identifier,
        'head',expected,'request',checksum,'response_id',h.response_id,
        'checked',stamp,'deadline',deadline_at);
END
$check$;
REVOKE ALL ON FUNCTION gmi.{CHECK} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{CHECK} TO gmi_auth_function_owner;
""" + _receipt()


def _receipt() -> str:
    return f"""
-- Late outcomes remain attributable after withdrawal. Unknown transport
-- and malformed, unbound observations leave the original risk outstanding.
CREATE FUNCTION gmi.evaluation_seen(
    who uuid,task uuid,bound text,op uuid,expected text,identifier uuid,remote jsonb
) RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $seen$
DECLARE
    seen gmi.evaluation_contacts%ROWTYPE;
    h gmi.evaluation_holds%ROWTYPE;
    pinned text; rid text:=remote->>'response_id'; wire jsonb;
BEGIN
    IF current_setting('transaction_isolation')<>'read committed'
       OR gmi.lock_daily_product_execution(who) IS DISTINCT FROM true
       OR who IS DISTINCT FROM
           nullif(current_setting('app.current_user_id',true),'')::uuid
    THEN RAISE EXCEPTION 'Unavailable observation'; END IF;
    SELECT v.request INTO STRICT pinned
        FROM gmi.evaluation_tickets t JOIN gmi.evaluation_rosters r USING(study)
        JOIN gmi.evaluation_positions v USING(ticket)
        WHERE t.ticket=task AND t.binding=bound AND r.owner_id=who
          AND v.operation=op FOR UPDATE OF t;
    SELECT * INTO STRICT seen FROM gmi.evaluation_contacts
        WHERE operation=op AND contact=identifier AND head=expected
            AND checked IS NOT NULL AND received IS NULL
            AND transition_xid<>pg_current_xact_id() FOR UPDATE;
    SELECT * INTO STRICT h FROM gmi.evaluation_holds WHERE operation=op;
    SELECT convert_from(content,'UTF8')::jsonb->'envelope' INTO STRICT wire
        FROM gmi.evaluation_entries e WHERE e.ticket=task AND e.kind='request'
          AND e.checksum=pinned;
    IF remote IS NULL OR octet_length(remote::text)>2048
        OR jsonb_typeof(remote) IS DISTINCT FROM 'object'
        OR jsonb_typeof(remote->'response_id') IS DISTINCT FROM 'string'
        OR jsonb_typeof(remote->'response_sha256') IS DISTINCT FROM 'string'
        OR jsonb_typeof(remote->'status') IS DISTINCT FROM 'string'
        OR remote->'binding' IS DISTINCT FROM jsonb_build_object(
            'operation_id',op,'model',wire->>'model',
            'request_sha256',wire#>>'{{metadata,gml_request_sha256}}',
            'stage',wire#>>'{{metadata,gml_stage}}')
        OR wire#>>'{{metadata,gml_operation_id}}' IS DISTINCT FROM op::text
        OR gmi.evaluation_tip(task) IS DISTINCT FROM expected
        OR EXISTS (SELECT FROM gmi.evaluation_results WHERE operation=op)
    THEN RAISE EXCEPTION 'Unverified observation'; END IF;
    IF seen.ordinal=0 THEN
        IF gmi.evaluation_observe(who,task,bound,op,expected,'bind',
            jsonb_build_object('response_id',rid,'request',pinned),NULL)
            IS DISTINCT FROM expected
        THEN RAISE EXCEPTION 'No binding'; END IF;
    ELSIF h.response_id IS DISTINCT FROM rid THEN
        RAISE EXCEPTION 'Foreign response';
    END IF;
    UPDATE gmi.evaluation_contacts SET received=clock_timestamp(),
        status=remote->>'status',fingerprint=remote->>'response_sha256',
        transition_xid=pg_current_xact_id() WHERE contact=identifier;
    RETURN true;
END
$seen$;
REVOKE ALL ON FUNCTION gmi.{SEEN} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{SEEN} TO gmi_auth_function_owner;

CREATE FUNCTION gmi.evaluation_complete(
    who uuid,task uuid,bound text,op uuid,expected text,identifier uuid,
    receipt jsonb,payload bytea
) RETURNS text LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $complete$
DECLARE
    doc jsonb;
BEGIN
    IF payload IS NULL OR octet_length(payload) NOT BETWEEN 1 AND 4194304
    THEN RAISE EXCEPTION 'Invalid observation size'; END IF;
    doc:=convert_from(payload,'UTF8')::jsonb;
    IF NOT EXISTS (SELECT FROM gmi.evaluation_contacts c
        WHERE c.operation=op AND c.contact=identifier AND c.head=expected
          AND c.transition_xid<>pg_current_xact_id()
          AND c.received IS NOT NULL AND c.status NOT IN ('queued','in_progress')
          AND c.fingerprint=doc#>>'{{remote,response_sha256}}'
          AND c.status=doc#>>'{{remote,status}}'
          AND (c.status='completed' OR receipt->>'state'='invalid')
          AND doc#>>'{{remote,binding,operation_id}}'=op::text
          AND doc#>>'{{remote,response_id}}'=receipt->>'response_id'
          AND doc->'bill'=receipt->'bill')
    THEN RAISE EXCEPTION 'Unconfirmed terminal observation'; END IF;
    RETURN gmi.evaluation_observe(who,task,bound,op,expected,'settle',receipt,payload);
END
$complete$;
REVOKE ALL ON FUNCTION gmi.{COMPLETE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{COMPLETE} TO gmi_auth_function_owner;
"""
