"""Generate offline ledger tests for the same empty, disposable source probe.

The exact policy check gets a negative test. Positive accounting uses explicit
synthetic substitutes for that dependency, login, allowance, risk and queue.
No target, shell, database connection or provider is accepted as input.
"""

from __future__ import annotations

import sys

from game_market_intel.storage.postgresql import evaluation_ledger as ledger
from game_market_intel.storage.postgresql import evaluation_source_journal as sources
from game_market_intel.storage.postgresql.daily_product_operation_schema import LOCK
from game_market_intel.storage.postgresql.evaluation_statement import PROJECTION
from game_market_intel.storage.postgresql.paired_report_schema import statement
from tools.verification.experiment_source_probe import _PROBE

_SETUP = r"""
BEGIN;
CREATE TABLE gmi.uniform_research_control(revision integer, enabled boolean);
CREATE TABLE gmi.uniform_research_policies(revision integer,sha256 text,
    content bytea,policy jsonb);
INSERT INTO gmi.uniform_research_control VALUES(39,true);
INSERT INTO gmi.uniform_research_policies
    VALUES(39,encode(sha256('fixture'::bytea),'hex'),'fixture',
        '{"audience":"all_admitted"}');
##GUARD##
DO $guard$
BEGIN
    IF gmi.evaluation_policy_active() IS DISTINCT FROM false
    THEN RAISE EXCEPTION 'accepted foreign policy'; END IF;
END
$guard$;
ROLLBACK;
SELECT 'foreign policy refused';
CREATE FUNCTION gmi.evaluation_policy_active() RETURNS boolean
    LANGUAGE sql AS $$SELECT current_setting('test.policy',true)='open'$$;
CREATE FUNCTION gmi.designated_test_account(uuid) RETURNS boolean LANGUAGE sql AS
    $$SELECT $1=md5('owner')::uuid AND current_setting('test.member',true)='yes'$$;
CREATE FUNCTION gmi.password_policy_lock() RETURNS void
    LANGUAGE sql AS $$SELECT pg_advisory_xact_lock(18413,5)$$;
CREATE TABLE gmi.product_queue_control(singleton int,accepting bool,claiming bool);
INSERT INTO gmi.product_queue_control VALUES(1,true,true);
CREATE TABLE gmi.product_jobs(closed_at timestamptz);
CREATE TABLE gmi.source_turns(state text);
CREATE TABLE gmi.paired_report_cases(stopped_at timestamptz,reserved_at timestamptz,
    released_at timestamptz,settled_at timestamptz,response_id text);
CREATE TABLE gmi.quality_study_cases(LIKE gmi.paired_report_cases);
CREATE TABLE gmi.paired_followup_cases(LIKE gmi.paired_report_cases);
CREATE TABLE gmi.model_queue(kind text,operation_id uuid,owner_user_id uuid,
    session_id uuid,credential_digest bytea,session_policy text,
    state text,deadline timestamptz);
CREATE TABLE gmi.daily_product_control(singleton int,active_version text);
INSERT INTO gmi.daily_product_control VALUES(1,'fixture');
CREATE TABLE gmi.daily_product_days(owner_user_id uuid,day date,usage jsonb,
    PRIMARY KEY(owner_user_id,day));
CREATE TABLE gmi.research_cost_control(singleton int PRIMARY KEY,enabled bool,
    max_active int,active_count int,held_units bigint,spent_units bigint,
    assessed_units bigint,limit_units bigint);
CREATE TABLE gmi.research_cost_owners(owner_user_id uuid PRIMARY KEY,eligible bool,
    max_active int,active_count int,held_units bigint,spent_units bigint,
    assessed_units bigint,limit_units bigint);
CREATE TABLE gmi.model_risk_control(singleton int,enabled bool,max_active int,
    max_held_units bigint,max_unresolved int);
CREATE TABLE gmi.model_risk_isolations(owner_user_id uuid,resolved_at timestamptz);
INSERT INTO gmi.model_risk_control VALUES(1,true,2,500000000,2);
INSERT INTO gmi.research_cost_control VALUES(1,true,2,0,37,42,5,500000000);
INSERT INTO gmi.research_cost_owners
    VALUES(md5('owner')::uuid,true,1,0,3,23,2,500000000);
INSERT INTO gmi.daily_product_days VALUES(md5('owner')::uuid,
    (clock_timestamp() AT TIME ZONE 'UTC')::date,
    '{"held_units":1,"spent_units":7,"assessed_units":1,"paid_attempts":2}');
CREATE FUNCTION gmi.research_cost_availability(uuid) RETURNS text
    LANGUAGE sql AS $$SELECT 'available'::text$$;
CREATE FUNCTION gmi.model_risk_availability(uuid,bigint) RETURNS text
    LANGUAGE sql AS $$SELECT 'available'::text$$;
CREATE FUNCTION gmi.read_owned_daily_product_allowance(uuid,date,text)
    RETURNS jsonb LANGUAGE sql AS $$SELECT jsonb_build_object('limits',
      jsonb_build_object('risk_units',current_setting('test.max')::bigint))$$;
GRANT SELECT, INSERT, UPDATE ON gmi.model_queue TO gmi_auth_function_owner;
GRANT SELECT, UPDATE ON gmi.research_cost_control,
    gmi.research_cost_owners TO gmi_auth_function_owner;
GRANT SELECT, INSERT, UPDATE ON gmi.daily_product_days TO gmi_auth_function_owner;
GRANT SELECT ON gmi.product_queue_control,gmi.model_risk_control,
    gmi.model_risk_isolations,gmi.daily_product_control,gmi.source_turns,
    gmi.product_jobs,gmi.paired_report_cases,gmi.quality_study_cases,
    gmi.paired_followup_cases TO gmi_auth_function_owner;
##LOCK##
##CHARGE##
##SOURCE##
##LEDGER##
RESET ROLE;
DO $check$
DECLARE r text;
BEGIN
  IF (SELECT count(*) FROM pg_class WHERE relnamespace='gmi'::regnamespace
     AND relname LIKE 'evaluation_%' AND relkind='r'
     AND relrowsecurity AND relforcerowsecurity)<>11
     THEN RAISE EXCEPTION 'rls'; END IF;
  FOREACH r IN ARRAY ARRAY['gmi_operator_runtime','gmi_authenticated_runtime'] LOOP
    IF EXISTS (SELECT FROM pg_proc WHERE pronamespace='gmi'::regnamespace
       AND proname IN ('evaluation_balances','evaluation_money')
       AND has_function_privilege(r,oid,'EXECUTE')) OR
      EXISTS (SELECT FROM pg_class WHERE relnamespace='gmi'::regnamespace
         AND relname LIKE 'evaluation_%' AND relkind='r'
         AND has_table_privilege(r,oid,'SELECT,INSERT,UPDATE,DELETE'))
      THEN RAISE EXCEPTION 'runtime access'; END IF;
  END LOOP;
END
$check$;
SELECT 'forced RLS and no direct accounting access passed';

CREATE FUNCTION public.seed(tag text, subjects int) RETURNS void
    LANGUAGE plpgsql AS $seed$
DECLARE owner_key uuid:=md5('owner')::uuid; trial uuid:=md5('trial')::uuid;
    birth timestamptz:=clock_timestamp()-interval '1 minute';
    batch uuid:=md5(tag)::uuid; approved text:=encode(sha256(tag::bytea),'hex');
    samples uuid[]; j int; k int; lane_id int; slot_id int; ticket_id uuid;
BEGIN
    SELECT array_agg(md5(tag||'/sample/'||i)::uuid ORDER BY i) INTO samples
      FROM generate_series(1,subjects) i;
    INSERT INTO gmi.evaluation_rosters VALUES(batch,owner_key,trial,approved,
        samples,subjects*5657852000::bigint,subjects*4591368000::bigint,
        birth,birth+interval '3 hours',NULL);
    FOR j IN 1..subjects LOOP
        INSERT INTO gmi.evaluation_source_windows VALUES(samples[j],batch,
            owner_key,trial,approved,encode(sha256(samples[j]::text::bytea),'hex'),
            birth,birth+interval '2 hours',
            birth,clock_timestamp());
    END LOOP;
    FOR lane_id IN 0..subjects LOOP
        ticket_id:=md5(tag||'/ticket/'||lane_id)::uuid;
        INSERT INTO gmi.evaluation_tickets VALUES(ticket_id,batch,lane_id,
            encode(sha256(ticket_id::text::bytea),'hex'),birth,
            birth+interval '2 hours',NULL);
        FOR j IN 1..(CASE WHEN lane_id>0 THEN 23 ELSE subjects*18 END) LOOP
            k:=CASE WHEN lane_id>0 THEN lane_id ELSE 1+((j-1)/9)%subjects END;
            slot_id:=CASE WHEN lane_id>0 THEN j ELSE
                24+(j-1)%9+9*((j-1)/(9*subjects)) END;
            INSERT INTO gmi.evaluation_positions VALUES(
                md5(tag||'/'||lane_id||'/'||j)::uuid,ticket_id,j,samples[k],
                slot_id,approved,CASE WHEN slot_id IN (9,10,17,18,19,20,21,
                  22,23,26,29,32,35,38,41) THEN NULL ELSE
                   encode(sha256((ticket_id::text||'/'||j)::bytea),'hex') END);
        END LOOP;
    END LOOP;
END
$seed$;
CREATE FUNCTION public.activate(tag text,lane_id int) RETURNS void
LANGUAGE plpgsql AS $enable$
BEGIN
    UPDATE gmi.model_queue SET state='finished' WHERE state='ready';
    INSERT INTO gmi.model_queue
        SELECT 'experiment',ticket,md5('owner')::uuid,md5('login')::uuid,
            sha256('test'::bytea),'fixture','ready',deadline
            FROM gmi.evaluation_tickets
            WHERE study=md5(tag)::uuid AND lane=lane_id;
END
$enable$;
CREATE FUNCTION public.step(tag text,lane_id int,j int,what text,
    bad text DEFAULT '',deny boolean DEFAULT false) RETURNS void
LANGUAGE plpgsql AS $step$
DECLARE
    op uuid:=md5(tag||'/'||lane_id||'/'||j)::uuid;
    who uuid:=md5('owner')::uuid;
    w gmi.evaluation_tickets%ROWTYPE; v gmi.evaluation_positions%ROWTYPE;
    proof uuid; rid text:='resp_'||replace(op::text,'-','');
    body jsonb; usage_doc jsonb; called bool;
BEGIN
    SELECT * INTO STRICT v FROM gmi.evaluation_positions WHERE operation=op;
    SELECT * INTO STRICT w FROM gmi.evaluation_tickets WHERE ticket=v.ticket;
    SELECT confirmation INTO proof FROM gmi.evaluation_holds WHERE operation=op;
    IF bad='ticket' THEN proof:=gen_random_uuid(); END IF;
    IF bad='id' THEN rid:='resp_unrelated'; END IF;
    usage_doc:='{"model":"gpt-6-luna","service_tier":"default","usage":{
        "input_tokens":100,"output_tokens":10,"total_tokens":110,
        "input_tokens_details":{"cached_tokens":0,"cache_write_tokens":0},
        "output_tokens_details":{"reasoning_tokens":0}}}';
    IF bad='cost' THEN usage_doc:='{}'; END IF;
    body:=CASE what
        WHEN 'reserve' THEN jsonb_build_object('request',v.request)
        WHEN 'dispatch' THEN jsonb_build_object('request',v.request,
             'confirmation',proof)
        WHEN 'bind' THEN jsonb_build_object('request',v.request,'response_id',rid)
        WHEN 'settle' THEN jsonb_build_object('request',v.request,'response_id',rid,
             'state',CASE WHEN bad='invalid' THEN 'invalid' ELSE 'answered' END,
             'bill',usage_doc,'evidence',v.pin)
        ELSE '{}'::jsonb END;
    BEGIN
        called:=gmi.evaluation_money(
            CASE WHEN bad='caller' THEN gen_random_uuid() ELSE who END,
            w.ticket,w.binding,op,CASE WHEN bad='pin' THEN repeat('c',64)
            ELSE v.pin END,what,body);
    EXCEPTION WHEN raise_exception OR no_data_found THEN
        IF deny THEN RETURN; END IF;
        RAISE;
    END;
    IF deny OR called IS DISTINCT FROM true THEN RAISE EXCEPTION 'unexpected %',what;
    END IF;
END
$step$;
CREATE FUNCTION public.session_fixture() RETURNS void LANGUAGE plpgsql AS $start$
BEGIN
    PERFORM set_config('app.current_user_id',md5('owner')::uuid::text,false);
    PERFORM set_config('app.password_session_id',md5('login')::uuid::text,false);
    PERFORM set_config('app.password_credential_digest',
        encode(sha256('test'::bytea),'hex'),false);
    PERFORM set_config('app.password_policy_version','fixture',false);
    PERFORM set_config('test.max','500000000',false);
    PERFORM set_config('test.member','yes',false);
    PERFORM set_config('test.active','yes',false);
    PERFORM set_config('test.policy','open',false);
END
$start$;
SET ROLE gmi_auth_function_owner;
SELECT public.session_fixture();
SELECT public.seed('study',2);
SELECT public.activate('study',0);
SELECT public.step('study',0,1,'reserve','',true);
SELECT public.activate('study',2);
SELECT public.step('study',2,1,'reserve','',true);
SELECT public.activate('study',1);
SELECT public.step('study',1,2,'reserve','',true);
SELECT public.step('study',1,1,'reserve','caller',true);
SELECT public.step('study',1,1,'reserve','pin',true);
SELECT public.step('study',1,1,'skip','',true);
SET test.policy='revoked';
SELECT public.step('study',1,1,'reserve','',true);
SET test.policy='open';
SET test.member='no';
SELECT public.step('study',1,1,'reserve','',true);
SET test.member='yes';
SET test.max='233572000';
SELECT public.step('study',1,1,'reserve','',true);
SET test.max='500000000';
UPDATE gmi.research_cost_owners SET limit_units=233572000;
SELECT public.step('study',1,1,'reserve','',true);
UPDATE gmi.research_cost_owners SET limit_units=500000000;
UPDATE gmi.research_cost_control SET limit_units=233572000;
SELECT public.step('study',1,1,'reserve','',true);
UPDATE gmi.research_cost_control SET limit_units=500000000;
SELECT 'order, owner, policy and three independent ceilings passed';
RESET ROLE;
CREATE PROCEDURE public.charge_steps() LANGUAGE plpgsql AS $all$
DECLARE v gmi.evaluation_positions%ROWTYPE;
BEGIN
    FOR v IN SELECT p.* FROM gmi.evaluation_positions p
         JOIN gmi.evaluation_tickets w USING(ticket)
         WHERE w.study=md5('study')::uuid
         ORDER BY CASE WHEN w.lane=0 THEN 3 ELSE w.lane END,p.position
    LOOP
        DECLARE k int;
        BEGIN
            SELECT lane INTO STRICT k FROM gmi.evaluation_tickets
              WHERE ticket=v.ticket;
            IF v.position=1 THEN PERFORM public.activate('study',k); END IF;
            IF v.request IS NULL THEN
                PERFORM public.step('study',k,v.position,'reserve','',true);
                PERFORM public.step('study',k,v.position,'skip');
            ELSE
                PERFORM public.step('study',k,v.position,'reserve');
                PERFORM public.step('study',k,v.position,'dispatch','',true);
                COMMIT;
                PERFORM public.step('study',k,v.position,'reserve','',true);
                PERFORM public.step('study',k,v.position,'dispatch','ticket',true);
                PERFORM public.step('study',k,v.position,'dispatch');
                PERFORM public.step('study',k,v.position,'bind','',true);
                COMMIT;
                PERFORM public.step('study',k,v.position,'dispatch','',true);
                PERFORM public.step('study',k,v.position,'release','',true);
                PERFORM public.step('study',k,v.position,'bind');
                PERFORM public.step('study',k,v.position,'settle','',true);
                COMMIT;
                PERFORM public.step('study',k,v.position,'settle','id',true);
                PERFORM public.step('study',k,v.position,'settle','cost',true);
                PERFORM public.step('study',k,v.position,'settle');
                PERFORM public.step('study',k,v.position,'settle','',true);
            END IF;
        END;
        COMMIT;
    END LOOP;
END
$all$;
SET ROLE gmi_auth_function_owner;
CALL public.charge_steps();
SELECT 'same transaction transitions denied, separate commits passed';
SETUP
ps <<'AUDIT'
SET ROLE gmi_auth_function_owner;
SELECT public.session_fixture();
DO $audit$
DECLARE b jsonb;
BEGIN
    b:=gmi.evaluation_balances(md5('owner')::uuid,
        (clock_timestamp() AT TIME ZONE 'UTC')::date);
    IF b IS DISTINCT FROM '[[3,780023,2,0],[37,780042,5,0],[1,780007,1]]'::jsonb
        OR (SELECT count(*) FROM gmi.evaluation_postings)<>104
        OR (SELECT count(*) FROM gmi.evaluation_results WHERE state='skipped')<>30
        OR (SELECT count(*) FROM gmi.evaluation_results
            WHERE state='answered' AND consumed=15000)<>52
        OR EXISTS(SELECT operation FROM gmi.evaluation_postings
             GROUP BY operation HAVING count(*)<>2 OR sum(held_change)<>0
               OR sum(spent_change)<>15000)
        OR (SELECT usage->>'paid_attempts' FROM gmi.daily_product_days)<>'2'
    THEN RAISE EXCEPTION 'paired charges differ'; END IF;
END
$audit$;
SELECT 'two samples, 82 slots, 30 skips, 52 charges and 104 postings passed';
SET timezone='UTC';
SELECT 'fixture-window '||jsonb_build_array(opens,deadline)::text
    FROM gmi.evaluation_rosters WHERE study=md5('study')::uuid;
SELECT 'fixture-clock '||jsonb_build_array(operation,issued,dispatched)::text
    FROM gmi.evaluation_holds ORDER BY operation;
SELECT 'fixture-row '||record::text FROM (
##READBACK##
) AS synthetic;

SELECT public.seed('cancel',1);
SELECT public.activate('cancel',1);
SELECT public.step('cancel',1,1,'reserve');
SELECT public.step('cancel',1,1,'release','',true);
UPDATE gmi.evaluation_tickets SET stopped=clock_timestamp()
    WHERE study=md5('cancel')::uuid;
SELECT public.step('cancel',1,1,'dispatch','',true);
SELECT public.step('cancel',1,1,'release');
SELECT public.step('cancel',1,1,'release','',true);
SELECT 'revoked unsent released only once';

-- Synthetic prior-day opening liability. Never change the clock or a receipt.
SELECT public.seed('late',1);
INSERT INTO gmi.evaluation_holds VALUES(md5('late/1/1')::uuid,current_date-1,
    (current_date-1)::timestamptz,md5('login')::uuid,gen_random_uuid(),
    (current_date-1)::timestamptz,NULL);
INSERT INTO gmi.daily_product_days VALUES(md5('owner')::uuid,current_date-1,
    '{"held_units":233572000,"spent_units":10,"assessed_units":12}');
UPDATE gmi.research_cost_control SET active_count=1,held_units=held_units+233572000;
UPDATE gmi.research_cost_owners SET active_count=1,held_units=held_units+233572000;
UPDATE gmi.evaluation_tickets SET stopped=clock_timestamp()
    WHERE study=md5('late')::uuid;
SELECT public.step('late',1,1,'release','',true);
SELECT public.step('late',1,1,'bind');
SELECT public.step('late',1,1,'settle','invalid');
DO $audit$
BEGIN
    IF gmi.evaluation_balances(md5('owner')::uuid,current_date-1)
       IS DISTINCT FROM '[[3,795023,2,0],[37,795042,5,0],[0,15010,12]]'::jsonb
       OR (SELECT usage->>'spent_units' FROM gmi.daily_product_days
            WHERE day=current_date)<>'780007'
       OR (SELECT count(*) FROM gmi.evaluation_results WHERE state='invalid')<>1
    THEN RAISE EXCEPTION 'late invalid charge'; END IF;
END
$audit$;
SELECT 'late invalid reply charged against original UTC day';
SELECT public.seed('race',1);
SELECT public.activate('race',1);
AUDIT
cat >/tmp/compete.sql <<'RACE'
SET ROLE gmi_auth_function_owner;
SELECT public.session_fixture();
SELECT public.step('race',1,1,'reserve');
RACE
ps -f /tmp/compete.sql >/tmp/a 2>&1 & p1=$!
ps -f /tmp/compete.sql >/tmp/b 2>&1 & p2=$!
a=0; b=0; wait "$p1" || a=$?; wait "$p2" || b=$?
test "$((a+b))" -eq 3
grep -q 'Duplicate or changed reservation' /tmp/a /tmp/b
ps <<'DISPATCH'
SET ROLE gmi_auth_function_owner;
SELECT public.session_fixture();
SELECT public.step('race',1,1,'dispatch');
DISPATCH
ps <<'READBACK'
SET ROLE gmi_auth_function_owner;
SELECT public.session_fixture();
UPDATE gmi.evaluation_rosters SET stopped=clock_timestamp()
    WHERE study=md5('race')::uuid;
SELECT public.step('race',1,1,'dispatch','',true);
SELECT public.step('race',1,1,'release','',true);
SELECT public.seed('other',1);
SELECT public.activate('other',1);
SELECT public.step('other',1,1,'reserve','',true);
DO $audit$
BEGIN
    IF (SELECT count(*) FROM gmi.evaluation_holds h
        LEFT JOIN gmi.evaluation_results r USING(operation)
        WHERE h.dispatched IS NOT NULL AND r.operation IS NULL)<>1
       OR gmi.evaluation_balances(md5('owner')::uuid,current_date)
          IS DISTINCT FROM
          '[[233572003,795023,2,1],[233572037,795042,5,1],[233572001,780007,1]]'
          ::jsonb
    THEN RAISE EXCEPTION 'lost unknown'; END IF;
END
$audit$;
SELECT 'concurrent reserve, confirmed dispatch, unknown held and readback passed';
READBACK
"""


def probe() -> bytes:
    prefix, marker, _ = _PROBE.partition("##JOURNAL_SQL##")
    if not marker or not prefix.endswith("$$;\n"):
        raise ValueError("Disposable cluster setup changed.")
    payload = prefix + _SETUP
    for name, ddl in (
        ("GUARD", ledger.policy_guard()),
        ("LOCK", LOCK),
        ("CHARGE", statement("charge")),
        ("SOURCE", sources.definitions()),
        ("LEDGER", ledger.transactions()),
        (
            "READBACK",
            PROJECTION.replace(":study", "md5('study')::uuid")
            .replace(":owner", "md5('owner')::uuid")
            .replace(":approval", "encode(sha256('study'::bytea),'hex')"),
        ),
    ):
        placeholder = "##" + name + "##"
        if payload.count(placeholder) != 1:
            raise ValueError("Unexpected test layout.")
        payload = payload.replace(placeholder, ddl)
    return payload.encode("ascii")


if __name__ == "__main__":
    if len(sys.argv) != 1 or sys.stdout.isatty():
        raise SystemExit("Use an empty offline test container.")
    sys.stdout.buffer.write(probe())
