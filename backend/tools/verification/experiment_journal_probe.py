"""Race for one lease, restart and reconcile from independent connections.

Uses the empty disconnected admission fixture. The synthetic worker is an
internal caller. Login, actual providers and business payloads are simulated.
Never use these test helpers in a migration.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime

from game_market_intel.storage.postgresql import evaluation_actions, evaluation_journal
from game_market_intel.storage.postgresql.evaluation_statement import PROJECTION
from tools.verification.experiment_admission_probe import _TEST, registration, scenario
from tools.verification.experiment_journal_audit import fixture
from tools.verification.experiment_source_probe import _PROBE

_CASE = r"""
SET ROLE gmi_schema_owner;
##DDL##
RESET ROLE;
##AUDIT##
##SLOTS##
CREATE TABLE public.winner (
    n bigint PRIMARY KEY,
    agent uuid NOT NULL, permit uuid NOT NULL
);
GRANT SELECT,INSERT ON public.winner TO gmi_auth_function_owner;
CREATE FUNCTION public.compete() RETURNS void LANGUAGE plpgsql AS $test$
DECLARE worker uuid:=gen_random_uuid(); result jsonb;
BEGIN
    BEGIN
        result:=gmi.evaluation_claim(md5('owner')::uuid,md5('ticket')::uuid,
            repeat('a',64),worker);
    EXCEPTION WHEN raise_exception THEN
        IF SQLERRM='Not claimable' THEN RETURN; END IF;
        RAISE;
    END;
    IF result->>'head' IS DISTINCT FROM gmi.evaluation_tip(md5('ticket')::uuid)
    THEN RAISE EXCEPTION 'wrong claim head'; END IF;
    INSERT INTO public.winner VALUES((result->>'fence')::bigint,
        worker,(result->>'permit')::uuid);
END
$test$;
CREATE FUNCTION public.collect(first_part boolean) RETURNS void
LANGUAGE plpgsql AS $test$
DECLARE
    s uuid:=md5('study/sample/1')::uuid; p record; permit_id uuid;
    owner_key uuid:=md5('owner')::uuid;
BEGIN
    FOR p IN SELECT * FROM public.positions WHERE
        (first_part AND slot<=16) OR (NOT first_part AND (slot BETWEEN 17 AND 20
            OR slot=41)) ORDER BY CASE WHEN slot BETWEEN 14 AND 16 THEN slot-10
        WHEN slot BETWEEN 5 AND 13 THEN slot+4 ELSE slot END,slot
    LOOP
        permit_id:=gen_random_uuid();
        IF p.stage<>'revoke' THEN
            INSERT INTO gmi.evaluation_source_plan VALUES(
                s,p.slot,public.binding('fixture',p.slot));
        END IF;
        IF p.stage='token' THEN
            INSERT INTO gmi.evaluation_source_plan
                VALUES(s,p.slot+3,public.binding('fixture',p.slot+3));
        END IF;
        IF p.slot=1 THEN
            BEGIN
                PERFORM gmi.fence_evaluation_source(owner_key,md5('study')::uuid,s,
                    '##SEAL##',p.slot,p.provider,p.grp,p.stage,p.cap,
                    public.binding('fixture',p.slot),permit_id);
                RAISE EXCEPTION 'registration seal accepted as source approval';
            EXCEPTION WHEN no_data_found THEN NULL;
            END;
        END IF;
        IF gmi.fence_evaluation_source(owner_key,md5('study')::uuid,s,
            '##APPROVAL##',p.slot,p.provider,p.grp,p.stage,p.cap,
            public.binding('fixture',p.slot),permit_id) IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'source permit rejected'; END IF;
        IF gmi.record_evaluation_source(owner_key,s,permit_id,200,2,true,0)
                IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'source rejected'; END IF;
    END LOOP;
END
$test$;
CREATE FUNCTION public.tick(action text,i int,denied bool DEFAULT false,
    bad text DEFAULT '') RETURNS void LANGUAGE plpgsql AS $test$
DECLARE
    w public.winner%ROWTYPE;
    who uuid:=md5('owner')::uuid; task uuid:=md5('ticket')::uuid;
    subject uuid:=md5('study/sample/1')::uuid; bound text:=repeat('a',64);
    tip text:=gmi.evaluation_tip(task);
    op uuid:=md5('op'||i)::uuid; confirmation uuid;
    proof text:=repeat('e',64);
    data bytea:=coalesce((ARRAY[##REQUESTS##]::bytea[])[i],'marker'::bytea);
    reply bytea:=(ARRAY[##REPLIES##]::bytea[])[i];
    request text:=encode(sha256(data),'hex');
    response text:='resp_fixture'||i;
    receipt jsonb; got boolean;
BEGIN
    SELECT * INTO STRICT w FROM public.winner
       ORDER BY CASE WHEN bad='old' THEN n ELSE -n END LIMIT 1;
    IF bad='stale' THEN tip:=bound;
    ELSIF bad='identity' THEN w.agent:=gen_random_uuid();
    ELSIF bad='token' THEN w.permit:=gen_random_uuid();
    ELSIF bad='switch' THEN subject:=md5('study/sample/2')::uuid;
    ELSIF bad='payload' THEN data:='changed';
    END IF;
    BEGIN
        IF action IN ('prepare','skip') THEN
            IF action='skip' THEN request:=NULL; data:=convert_to(proof,'UTF8'); END IF;
            got:=gmi.evaluation_prepare(who,task,bound,w.agent,w.n,w.permit,tip,
                op,subject,i,i,proof,request,data)->>'head' IS NOT NULL;
        ELSIF action='dispatch' THEN
            SELECT h.confirmation INTO STRICT confirmation
                FROM gmi.evaluation_holds h WHERE operation=op;
            got:=gmi.evaluation_dispatch(who,task,bound,w.agent,w.n,w.permit,tip,
                op,confirmation);
        ELSIF action IN ('bind','settle','release') THEN
            receipt:=jsonb_build_object('request',request,'response_id',response);
            IF action='settle' THEN
                receipt:=receipt||jsonb_build_object(
                  'state','answered','evidence',encode(sha256(reply),'hex'),
                  'bill','{"model":"gpt-6-luna","service_tier":"default",
                    "usage":{"input_tokens":100,"output_tokens":10,"total_tokens":110,
                     "input_tokens_details":{"cached_tokens":0,"cache_write_tokens":0},
                     "output_tokens_details":{"reasoning_tokens":0}}}'::jsonb);
                IF bad='reply' THEN reply:='foreign'; END IF;
            ELSE
                IF action='release' THEN receipt:='{}'; END IF;
                reply:=NULL;
            END IF;
            got:=gmi.evaluation_observe(who,task,bound,op,tip,action,receipt,reply)
                IS NOT NULL;
        ELSE
            got:=gmi.evaluation_checkpoint(who,task,bound,w.agent,w.n,w.permit,
                tip,action,proof,data) IS NOT NULL;
        END IF;
    EXCEPTION WHEN foreign_key_violation THEN
        IF denied AND bad='switch' THEN RETURN; END IF;
        RAISE;
    WHEN raise_exception OR no_data_found OR unique_violation
            OR check_violation THEN
        IF denied AND bad<>'switch' THEN RETURN; END IF;
        RAISE;
    END;
    IF denied OR got IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'unexpected % % %',action,i,bad; END IF;
END
$test$;
SETUP
race(){
ps <<'RACE'
SET ROLE gmi_auth_function_owner;
SELECT public.session_fixture();
SELECT public.compete();
RACE
}
race &
a=$!
race &
b=$!
wait "$a"
wait "$b"
ps <<'WORKER'
SET ROLE gmi_auth_function_owner;
SELECT public.session_fixture();
SET test.unknown='no';
DO $audit$
BEGIN
    IF (SELECT count(*) FROM public.winner)<>1 OR
       (SELECT fence FROM gmi.evaluation_leases)<>1
    THEN RAISE EXCEPTION 'lease race'; END IF;
END
$audit$;
SELECT 'one worker after concurrent claims and closed ACL passed';
SELECT public.tick('prepare',1,true);
SELECT public.tick('collection',0,true);
SELECT public.collect(true);
SELECT public.tick('collection',0,true,'token');
SELECT public.tick('collection',0,true,'identity');
SELECT public.tick('collection',0);
SELECT public.tick('collection',0,true);
SELECT public.tick('prepare',1,true,'stale');
SELECT public.tick('prepare',1,true,'switch');
SELECT public.tick('prepare',1,true,'payload');
SELECT public.tick('skip',1,true);
SELECT public.tick('prepare',2,true);
BEGIN;
SELECT public.tick('prepare',1);
SELECT public.tick('dispatch',1,true);
COMMIT;
UPDATE gmi.evaluation_leases SET until_at=clock_timestamp();
SELECT public.tick('dispatch',1,true);
WORKER
race
ps <<'NEXT'
SET ROLE gmi_auth_function_owner;
SELECT public.session_fixture();
SET test.unknown='no';
SELECT public.tick('dispatch',1,true,'old');
SELECT public.tick('dispatch',1);
SELECT public.tick('dispatch',1,true);
SELECT public.tick('prepare',2,true);
SELECT public.tick('settle',1,true);
SELECT public.tick('bind',1);
SELECT public.tick('settle',1,true,'reply');
SELECT public.tick('settle',1);
SELECT public.tick('strategy',2,true);
SELECT public.tick('prepare',2);
SELECT public.tick('dispatch',2);
SELECT public.tick('bind',2);
SELECT public.tick('settle',2);
SELECT public.tick('prepare',3,true);
SELECT public.tick('strategy',2,true);
SELECT public.collect(false);
SELECT public.tick('strategy',2);
SELECT 'source preconditions, restart, stale token and atomic receipt passed';
SELECT public.tick('prepare',3);
SELECT public.tick('dispatch',3);
UPDATE gmi.evaluation_leases SET until_at=clock_timestamp();
NEXT
race
ps <<'STOP'
SET ROLE gmi_auth_function_owner;
SELECT public.session_fixture();
SELECT public.tick('dispatch',3,true);
SELECT public.tick('release',3,true);
SELECT public.tick('inventory',3,true);
RESET ROLE;
SET SESSION AUTHORIZATION reviewer;
SELECT public.act('stop',-2);
STOP
ps <<'READBACK'
SET ROLE gmi_auth_function_owner;
SELECT public.session_fixture();
SELECT public.tick('release',3,true);
SELECT public.tick('dispatch',3,true);
DO $verify$
BEGIN
    IF (SELECT count(*) FROM public.winner)<>3
       OR (SELECT count(*) FROM gmi.evaluation_entries)<>10
       OR (SELECT count(*) FROM gmi.evaluation_holds WHERE dispatched IS NOT NULL)<>3
       OR (SELECT count(*) FROM gmi.evaluation_results)<>2
       OR (SELECT count(*) FROM gmi.evaluation_postings)<>5
       OR (SELECT state FROM gmi.model_queue)<>'cancelled'
    THEN RAISE EXCEPTION 'lost dispatch or unknown'; END IF;
END
$verify$;
SELECT public.tick('bind',3);
SELECT public.tick('settle',3);
SELECT public.tick('settle',3,true);
SELECT public.tick('inventory',3,true);
DO $verify$
BEGIN
    IF (SELECT count(*) FROM gmi.evaluation_entries)<>11
       OR (SELECT generation FROM gmi.evaluation_entries
            WHERE kind='dispatch' AND position=1) IS DISTINCT FROM 2 OR
          (SELECT generation FROM gmi.evaluation_entries
            WHERE kind='request' AND position=1) IS DISTINCT FROM 1
       OR (SELECT count(*) FROM gmi.evaluation_postings)<>6
       OR gmi.evaluation_balances(md5('owner')::uuid,current_date)
        IS DISTINCT FROM '[[3,45023,2,0],[37,45042,5,0],[1,45007,1]]'::jsonb OR
       EXISTS (SELECT FROM (
            SELECT *,lag(head,1,repeat('a',64)) OVER (ORDER BY seq) AS preceding_head
            FROM gmi.evaluation_entries) e
            WHERE e.prior<>preceding_head OR e.checksum<>encode(sha256(content),'hex')
                OR e.head<>encode(sha256(convert_to('paired-entry-v1/'||ticket||'/'||
                  seq||'/'||prior||'/'||kind||'/'||position||'/'||evidence||
                  '/'||checksum||'/'||coalesce(worker::text,'-')||'/'||
                  coalesce(generation::text,'-'),'UTF8')),'hex'))
    THEN RAISE EXCEPTION 'chain, posting or balance mismatch'; END IF;
END
$verify$;
SELECT 'fixture-window '||to_jsonb(opens+interval '5 minutes')::text
    FROM gmi.evaluation_rosters;
SELECT 'fixture-clock '||(to_jsonb(t)-'study')::text FROM gmi.evaluation_tickets t;
SELECT 'fixture-head '||gmi.evaluation_tip(md5('ticket')::uuid);
SELECT 'fixture-entry '||((to_jsonb(e)-'content')||
    jsonb_build_object('content',encode(content,'hex')))::text
    FROM gmi.evaluation_entries e ORDER BY seq;
SELECT 'fixture-row '||record::text FROM (##PROJECTION##) s;
SELECT 'no redispatch after restart, late settlement, chain and three balances passed';
READBACK
"""


def probe(*, contacts: bool = False, gateway: bool = False) -> bytes:
    if gateway:
        contacts = True
    prefix, marker, _ = _TEST.partition("-- The following synthetic position")
    start = "CREATE TABLE public.positions"
    end = "CREATE FUNCTION public.fixture"
    if not marker or _PROBE.count(start) != 1 or _PROBE.count(end) != 1:
        raise ValueError("Offline fixture changed.")
    audit = prefix[prefix.index("DO $audit$") : prefix.index("-- Only the disposable")]
    if audit.count("<>15") != 1:
        raise ValueError("Review the expected table count.")
    template = _CASE
    ddl = evaluation_journal.definitions() + evaluation_actions.definitions()
    # The journal includes inventory endorsements and export receipts.
    tables = 19
    if contacts:
        from game_market_intel.storage.postgresql import (
            evaluation_contacts,
            evaluation_snapshot,
        )
        from tools.verification.experiment_contact_scenario import extend

        template = extend(template)
        ddl += evaluation_contacts.definitions() + evaluation_snapshot.definitions()
        tables += 1
    case = (
        template.replace("##DDL##", "##DDL##" if gateway else ddl)
        .replace("##AUDIT##", audit.replace("<>15", f"<>{tables}"))
        .replace("##SLOTS##", _PROBE[_PROBE.index(start) : _PROBE.index(end)])
    )
    record = registration(datetime.now(UTC))
    for idx, marker in enumerate(("##REQUESTS##", "##REPLIES##")):
        tokens = [fixture(i)[idx].model_dump_json().encode().hex() for i in range(1, 4)]
        case = case.replace(marker, ",".join(f"decode('{s}','hex')" for s in tokens))
    projection = (
        PROJECTION.replace(":owner", "md5('owner')::uuid")
        .replace(":study", "md5('study')::uuid")
        .replace(":approval", "'" + record.order.approval + "'")
    )
    case = case.replace("##PROJECTION##", projection)
    case = case.replace("##APPROVAL##", record.order.approval)
    if gateway:
        from tools.verification.experiment_gateway_scenario import install

        return scenario(record, install(prefix, case, ddl))
    return scenario(record, prefix + case)


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--contacts"], ["--gateway"]) or sys.stdout.isatty():
        raise SystemExit("Use an empty offline test container.")
    sys.stdout.buffer.write(
        probe(contacts=bool(sys.argv[1:]), gateway=sys.argv[1:] == ["--gateway"])
    )
