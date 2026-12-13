"""Disconnected contact accounting cases for the journal fixture only.

Production never simulates a prefix or changes a lease. Slot two uses
a synthetic history of 29 earlier GETs to test the exact cutoff.
"""

_SNAPSHOT = """
DO $isolation$
DECLARE item text; who uuid:=md5('owner')::uuid;
BEGIN
    FOREACH item IN ARRAY
        ARRAY['owner','batch','seal','release','member','session'] LOOP
        BEGIN
            IF item='member' THEN PERFORM set_config('test.member','no',true); END IF;
            IF item='session' THEN PERFORM set_config('test.active','no',true); END IF;
            PERFORM * FROM gmi.evaluation_snapshot(
                CASE WHEN item='owner' THEN gen_random_uuid() ELSE who END,
                CASE WHEN item='batch' THEN gen_random_uuid()
                    ELSE md5('study')::uuid END,
                CASE WHEN item='seal' THEN repeat('e',64) ELSE '##SEAL##' END,
                CASE WHEN item='release' THEN repeat('f',40) ELSE repeat('c',40) END);
        EXCEPTION WHEN no_data_found OR raise_exception THEN CONTINUE;
        END;
        RAISE EXCEPTION 'wrong snapshot %',item;
    END LOOP;
END
$isolation$;
SELECT 'fixture-snapshot '||jsonb_build_array(section,lane_no,item_no,info,
    encode(body,'hex'))::text FROM gmi.evaluation_snapshot(md5('owner')::uuid,
    md5('study')::uuid,'##SEAL##',repeat('c',40));
SELECT 'private snapshot, account, scope, session and release checks passed';
"""

_HELPERS = """
CREATE FUNCTION public.visit(verb text,i int,j int,denied bool DEFAULT false,
    bad text DEFAULT '') RETURNS void LANGUAGE plpgsql AS $test$
DECLARE
    w public.winner%ROWTYPE;
    who uuid:=md5('owner')::uuid; task uuid:=md5('ticket')::uuid;
    bound text:=repeat('a',64);
    tip text:=gmi.evaluation_tip(task);
    op uuid:=md5('op'||i)::uuid; contact_id uuid:=md5('visit'||i||'/'||j)::uuid;
    reply bytea:=(ARRAY[##REPLIES##]::bytea[])[i];
    doc jsonb:=convert_from(reply,'UTF8')::jsonb;
    obs jsonb:=doc->'remote';
    payload jsonb; success boolean; checksum text;
BEGIN
    SELECT * INTO STRICT w FROM public.winner ORDER BY n DESC LIMIT 1;
    SELECT p.request INTO STRICT checksum FROM gmi.evaluation_positions p
        WHERE operation=op;
    IF bad='contact' THEN contact_id:=gen_random_uuid();
    ELSIF bad='worker' THEN w.agent:=gen_random_uuid();
    ELSIF bad='response' THEN obs:=obs||'{"response_id":"resp_foreign"}';
    ELSIF bad='binding' THEN obs:=jsonb_set(obs,'{binding,stage}','"other"');
    ELSIF bad='digest' THEN
        reply:=convert_to(jsonb_set(doc,'{remote,response_sha256}',
            to_jsonb(repeat('f',64)))::text,'UTF8');
    END IF;
    BEGIN
        IF verb='issue' THEN
            success:=gmi.evaluation_contact(who,task,bound,w.agent,w.n,w.permit,
                tip,op,j,contact_id)=gmi.evaluation_tip(task);
        ELSIF verb='check' THEN
            payload:=gmi.evaluation_check_contact(who,task,bound,w.agent,w.n,
                w.permit,tip,op,j,contact_id);
            success:=(payload->>'operation')::uuid=op
                AND payload->>'request'=checksum AND payload->>'head'=tip
                AND (payload->>'ordinal')::integer=j
                AND (payload->>'contact')::uuid=contact_id
                AND (payload->>'deadline')::timestamptz
                  >(payload->>'checked')::timestamptz
                AND (payload->>'response_id') IS NOT DISTINCT FROM
                    CASE WHEN j<>0 THEN obs->>'response_id' END;
        ELSIF verb IN ('pending','done') THEN
            IF verb='pending' THEN obs:=obs||'{"status":"in_progress"}'; END IF;
            success:=gmi.evaluation_seen(who,task,bound,op,tip,contact_id,obs);
        ELSIF verb='settle' THEN
            payload:=jsonb_build_object('request',checksum,
                'response_id',obs->>'response_id','bill',doc->'bill',
                'state','answered','evidence',encode(sha256(reply),'hex'));
            success:=gmi.evaluation_complete(who,task,bound,op,tip,contact_id,
                payload,reply)<>tip;
        END IF;
    EXCEPTION WHEN raise_exception OR no_data_found OR unique_violation
            OR check_violation THEN
        IF denied AND j=31 AND SQLERRM<>'Unavailable contact' THEN RAISE; END IF;
        IF denied THEN RETURN; END IF;
        RAISE;
    END;
    IF denied OR success IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'visit mismatch % % % %',verb,i,j,bad; END IF;
END
$test$;
"""

_FIRST = """
BEGIN;
SELECT public.visit('issue',1,0);
SELECT public.visit('check',1,0,true);
COMMIT;
SELECT public.visit('issue',1,0,true);
SELECT public.visit('check',1,0,true,'worker');
SELECT public.visit('check',1,0,true,'contact');
-- Occupation after dispatch and before the final one-use check must still count.
BEGIN;
UPDATE gmi.daily_product_days SET usage=jsonb_set(usage,'{assessed_units}',
    to_jsonb((SELECT effective FROM gmi.evaluation_risk_checks WHERE reason='admit')));
SELECT public.visit('check',1,0,true);
ROLLBACK;
BEGIN;
SELECT public.visit('check',1,0);
SELECT public.visit('done',1,0,true);
COMMIT;
SELECT public.visit('check',1,0,true);
SELECT public.visit('issue',1,1,true);
SELECT public.visit('pending',1,0,true,'binding');
SELECT public.visit('pending',1,0);
SELECT public.visit('issue',1,1,true);
SELECT public.visit('settle',1,0,true);
SELECT pg_sleep(2.02);
SELECT public.visit('issue',1,2,true);
SELECT public.visit('issue',1,1);
SELECT public.visit('check',1,1);
SELECT public.visit('done',1,1,true,'response');
SELECT public.visit('issue',1,2,true);
BEGIN;
SELECT public.visit('done',1,1);
SELECT public.visit('settle',1,1,true);
COMMIT;
SELECT public.visit('settle',1,0,true);
SELECT public.visit('settle',1,1,true,'digest');
SELECT public.visit('settle',1,1);
SELECT public.visit('settle',1,1,true);
SELECT 'single submission, spacing, binding and terminal checks passed';
"""

_SECOND = """
SELECT public.visit('issue',2,0);
SELECT public.visit('check',2,0);
SELECT public.visit('pending',2,0);
-- Test-only synthetic prior calls for the ordinal boundary.
INSERT INTO gmi.evaluation_contacts
    (operation,ordinal,contact,worker,generation,head,issued,checked,received,
     status,fingerprint)
    SELECT operation,n,gen_random_uuid(),worker,generation,head,
        issued,checked,received,status,fingerprint
    FROM gmi.evaluation_contacts CROSS JOIN generate_series(1,29) AS s(n)
    WHERE operation=md5('op2')::uuid;
SELECT pg_sleep(2.02);
SELECT public.visit('issue',2,30);
SELECT public.visit('check',2,30);
BEGIN;
SELECT public.visit('pending',2,30);
SELECT public.visit('issue',2,31,true);
ROLLBACK;
SELECT public.visit('done',2,30);
SELECT public.visit('settle',2,30);
SELECT 'synthetic prefix through 29, final allowed ordinal and upper bound passed';
"""


def extend(template: str) -> str:
    start = "SELECT public.tick('dispatch',1);"
    finish = "SELECT public.tick('strategy',2,true);"
    second = "SELECT public.tick('dispatch',2);"
    stop = "SELECT public.tick('prepare',3,true);"
    for marker in (start, second, stop):
        if template.count(marker) != 1:
            raise ValueError("Review the changed worker fixture.")
    template = (
        template[: template.index(start)] + _FIRST + template[template.index(finish) :]
    )
    template = (
        template[: template.index(second)] + _SECOND + template[template.index(stop) :]
    )
    for old, new in (
        (
            "SELECT public.tick('prepare',2);",
            _SNAPSHOT + "\nSELECT public.tick('prepare',2);",
        ),
        (
            "CREATE FUNCTION public.compete()",
            _HELPERS + "\nCREATE FUNCTION public.compete()",
        ),
        (
            "SELECT public.tick('dispatch',3);",
            "SELECT public.visit('issue',3,0);\nSELECT public.visit('check',3,0);",
        ),
        (
            "SELECT public.tick('inventory',3,true);\nRESET ROLE;",
            """SELECT public.tick('inventory',3,true);
SELECT public.visit('check',3,0,true);
SELECT public.visit('issue',3,0,true);
SELECT public.visit('issue',3,1,true);
RESET ROLE;""",
        ),
        (
            "SELECT public.tick('bind',3);\nSELECT public.tick('settle',3);",
            """SELECT public.visit('issue',3,1,true);
SELECT public.visit('done',3,0);
SELECT public.visit('settle',3,0);
DO $proof$
BEGIN
    BEGIN
        PERFORM * FROM gmi.evaluation_snapshot(md5('owner')::uuid,
            md5('study')::uuid,'##SEAL##',repeat('c',40));
        RAISE EXCEPTION 'snapshot after withdrawal';
    EXCEPTION WHEN no_data_found THEN NULL;
    END;
    IF (SELECT count(*) FROM gmi.evaluation_risk_checks)<>10 OR
        (SELECT count(*) FROM gmi.evaluation_risk_checks
            WHERE reason='admit' AND ordinary=1000 AND exposure+9=effective
              AND balances->2='[1,7,1]'::jsonb)<>1 OR
        EXISTS (SELECT FROM gmi.evaluation_risk_checks k
              JOIN gmi.evaluation_postings p USING(operation)
              WHERE p.reason='reserve' AND (p.balances<>k.balances
                OR p.held_change<>k.exposure OR k.day_receipt IS NULL
                OR k.ordinary<>500000000)) OR
        (SELECT count(*) FROM gmi.evaluation_contacts)<>34
        OR (SELECT count(*) FROM gmi.evaluation_contacts WHERE ordinal=0)<>3
        OR EXISTS (SELECT FROM gmi.evaluation_contacts WHERE received IS NULL)
    THEN RAISE EXCEPTION 'incomplete contact custody'; END IF;
END
$proof$;
SELECT 'unknown on takeover, withdrawal and late settlement passed';
SELECT 'admission, reserve, dispatch and final cost checks reconciled';
SELECT 'fixture-risk '||to_jsonb(k)::text FROM gmi.evaluation_risk_checks k
    ORDER BY checked;""",
        ),
    ):
        if template.count(old) != 1:
            raise ValueError("Review the changed lease fixture.")
        template = template.replace(old, new)
    return template
