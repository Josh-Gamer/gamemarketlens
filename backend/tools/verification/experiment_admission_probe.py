"""Offline registration, independent authorization and withdrawal probe.

Use the ledger probe's disconnected empty cluster and simulated dependencies.
The synthetic mandate is data. Admission definitions are unmodified.
The fixture operator is a separate login with exactly one inherited role.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from hashlib import sha256

from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_budget import (
    Budget,
    DailyCeiling,
)
from game_market_intel.research_reports.quality_pair.experiment_target import Target
from game_market_intel.storage.postgresql import (
    evaluation_admission,
    evaluation_lane,
    model_risk_schema,
)
from tools.verification.experiment_ledger_audit import _id, fixture
from tools.verification.experiment_ledger_probe import probe as ledger_probe


def registration(now: datetime) -> Registration:
    template = fixture(now - timedelta(minutes=5), now + timedelta(hours=8))
    targets = tuple(
        Target(
            version="paired-target-v1",
            sample=s.sample,
            title=f"Fixture {i}",
            steam=s.steam,
        )
        for i, s in enumerate(template.selections, 1)
    )
    selections = tuple(
        s.model_copy(update={"target": t.key})
        for s, t in zip(template.selections, targets, strict=True)
    )
    order = template.model_copy(update={"selections": selections}).validate_caps()
    return Registration(
        version="paired-registration-v1",
        trial=_id("trial"),
        deployment="c" * 40,
        order=order,
        targets=targets,
        scope=order.key,
        budget=Budget.quoted(
            order,
            daily=DailyCeiling(
                version="controlled-day-v1",
                receipt=sha256(b"daily").hexdigest(),
                nano=order.total_nano + 9,
            ),
        ),
    )


_TEST = r"""
-- Match the real policy function ACL on the ledger's simulated policy.
REVOKE ALL ON FUNCTION gmi.evaluation_policy_active() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.evaluation_policy_active() TO gmi_auth_function_owner;
SET test.member='yes';
INSERT INTO gmi.evaluation_mandates VALUES(
    md5('study')::uuid,md5('owner')::uuid,md5('trial')::uuid,'##SEAL##',
    '##SCOPE##','##BUDGET##'::jsonb,'##DEADLINE##');
ALTER TABLE gmi.model_queue ADD COLUMN finished_at timestamptz;
ALTER TABLE gmi.research_trial_sources
    ADD COLUMN requests_occupied bigint DEFAULT 1,
    ADD COLUMN bytes_occupied bigint DEFAULT 1,
    ADD COLUMN request_limit bigint,
    ADD COLUMN byte_limit bigint;
GRANT UPDATE(requests_occupied,bytes_occupied)
    ON gmi.research_trial_sources TO gmi_auth_function_owner;
UPDATE gmi.research_trial_sources SET
    request_limit=1+CASE provider WHEN 'igdb' THEN 64 WHEN 'steam' THEN 10 ELSE 8 END,
    byte_limit=1+CASE provider WHEN 'igdb' THEN 8667136
                    WHEN 'steam' THEN 6291456 ELSE 3014656 END;
RESET ROLE;
CREATE ROLE reviewer LOGIN;
GRANT gmi_operator_runtime TO reviewer WITH INHERIT TRUE, SET FALSE;
CREATE ROLE wrong_operator LOGIN;
GRANT gmi_operator_runtime TO wrong_operator WITH INHERIT TRUE, SET TRUE;
DO $audit$
DECLARE role_name text; exposed text;
BEGIN
  IF (SELECT count(*) FROM pg_class WHERE relnamespace='gmi'::regnamespace
      AND relname LIKE 'evaluation_%' AND relkind='r'
      AND relrowsecurity AND relforcerowsecurity)<>14
  THEN RAISE EXCEPTION 'incomplete RLS'; END IF;
  FOREACH role_name IN ARRAY ARRAY['reviewer','gmi_authenticated_runtime'] LOOP
    SELECT string_agg(proname,',') INTO exposed FROM pg_proc
        WHERE pronamespace='gmi'::regnamespace AND proname LIKE 'evaluation_%'
        AND has_function_privilege(role_name,oid,'EXECUTE');
    IF exposed IS NOT NULL OR EXISTS (
        SELECT FROM pg_class WHERE relnamespace='gmi'::regnamespace
        AND relname LIKE 'evaluation_%' AND relkind='r' AND
        (NOT relrowsecurity OR NOT relforcerowsecurity OR
          has_table_privilege(role_name,oid,'SELECT,INSERT,UPDATE,DELETE')))
    THEN RAISE EXCEPTION 'unrestricted internal access %',exposed; END IF;
  END LOOP;
END
$audit$;
-- Only the disposable test harness exposes fixed synthetic inputs.
CREATE FUNCTION public.act(a text,l integer,deny text DEFAULT NULL,
    change text DEFAULT '') RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $test$
DECLARE
    owner_key uuid:=md5('owner')::uuid;
    study_id uuid:=md5('study')::uuid;
    ticket_id uuid:=md5('ticket')::uuid;
    chosen text:='##SEAL##';
    scope text:='##SCOPE##';
    packet bytea:=decode('##PACKET##','hex');
    ending timestamptz:='##DEADLINE##';
    allowed uuid:=md5('allow1')::uuid;
    binding text:=repeat('a',64);
    called boolean;
BEGIN
    IF change='owner' THEN owner_key:=md5('another')::uuid;
    ELSIF change='bytes' THEN packet:=packet||' '::bytea;
    ELSIF change='seal' THEN chosen:=repeat('d',64);
    ELSIF change='order' THEN scope:=repeat('e',64);
    ELSIF change='permission' THEN allowed:=md5('allow2')::uuid;
    ELSIF change='late' THEN ending:=ending+interval '5 minutes';
    END IF;
    BEGIN
        IF a='register' THEN
            called:=gmi.evaluation_register(owner_key,study_id,packet);
        ELSIF a='enter' THEN
            called:=gmi.evaluation_enter(owner_key,study_id,chosen,allowed,
                ticket_id,binding,clock_timestamp()) IS NOT NULL;
        ELSE
            called:=gmi.evaluation_control(md5(a||l)::uuid,study_id,owner_key,
                md5('trial')::uuid,chosen,scope,a,l,ending,
                CASE WHEN change='day' THEN NULL ELSE '##DAY##' END);
        END IF;
    EXCEPTION WHEN raise_exception OR no_data_found OR unique_violation THEN
        IF SQLSTATE=deny THEN RETURN; END IF;
        RAISE;
    END;
    IF deny IS NOT NULL OR called IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'wrong authorization result for %',a; END IF;
END
$test$;
ALTER FUNCTION public.act(text,integer,text,text) OWNER TO gmi_auth_function_owner;
SELECT public.session_fixture();
SELECT public.act('register',1,'P0002');
SELECT public.act('propose',-1,'P0001');
SET SESSION AUTHORIZATION wrong_operator;
SELECT public.act('propose',-1,'P0001');
RESET SESSION AUTHORIZATION;
SET SESSION AUTHORIZATION reviewer;
SELECT public.act('propose',-1,'P0001','owner');
SELECT public.act('propose',-1,'P0001','day');
SELECT public.act('propose',-1,'P0001','seal');
SELECT public.act('propose',-1);
SELECT public.act('propose',-1,'23505');
SELECT public.act('allow',1,'P0002');
RESET SESSION AUTHORIZATION;
SET ROLE gmi_auth_function_owner;
SELECT public.act('register',1,'P0001','owner');
SELECT public.act('register',1,'P0002','bytes');
SET test.active='no';
SELECT public.act('register',1,'P0001');
SET test.active='yes';
SELECT public.act('register',1);
SELECT public.act('register',1,'P0001');
SELECT public.act('enter',1,'P0002');
RESET ROLE;
SELECT 'registration, wrong account, unapproved bytes and role isolation passed';
SET SESSION AUTHORIZATION reviewer;
SELECT public.act('allow',1,'P0002','order');
SELECT public.act('allow',1,'P0002','late');
SELECT public.act('allow',2,'P0001');
SELECT public.act('allow',0,'P0001');
SELECT public.act('allow',1);
SELECT public.act('allow',1,'23505');
RESET SESSION AUTHORIZATION;
SET ROLE gmi_auth_function_owner;
SELECT public.act('enter',1,'P0002','permission');
SELECT public.act('enter',1,'P0002','seal');
SET test.policy='closed';
SELECT public.act('enter',1,'P0001');
SET test.policy='open';
SET ROLE gmi_schema_owner;
UPDATE gmi.product_queue_control SET claiming=false;
SET ROLE gmi_auth_function_owner;
SELECT public.act('enter',1,'P0001');
SET ROLE gmi_schema_owner;
UPDATE gmi.product_queue_control SET claiming=true;
SET test.unknown='no';
SET test.max='1000';
SET ROLE gmi_auth_function_owner;
SELECT public.act('enter',1,'P0001');
SET ROLE gmi_schema_owner;
UPDATE gmi.research_cost_owners SET limit_units=20498440028;
SET ROLE gmi_auth_function_owner;
SELECT public.act('enter',1,'P0001');
SET ROLE gmi_schema_owner;
UPDATE gmi.research_cost_control SET limit_units=20498440084;
SET ROLE gmi_auth_function_owner;
BEGIN;
UPDATE gmi.daily_product_days SET usage=jsonb_set(usage,'{assessed_units}','2');
SELECT public.act('enter',1,'P0001');
ROLLBACK;
SET test.member='no';
SELECT public.act('enter',1,'P0001');
SET test.member='yes';
SET ROLE gmi_schema_owner;
UPDATE gmi.model_risk_control SET max_held_units=200000000;
SET ROLE gmi_auth_function_owner;
SELECT public.act('enter',1,'P0001');
SET ROLE gmi_schema_owner;
UPDATE gmi.model_risk_control SET max_held_units=500000000;
SET ROLE gmi_auth_function_owner;
SET test.unknown='yes';
SELECT public.act('enter',1,'P0001');
SET test.unknown='no';
UPDATE gmi.research_trial_sources SET requests_occupied=2 WHERE provider='igdb';
SELECT public.act('enter',1,'P0001');
UPDATE gmi.research_trial_sources SET requests_occupied=1 WHERE provider='igdb';
UPDATE gmi.research_trial_sources SET bytes_occupied=2 WHERE provider='itad';
SELECT public.act('enter',1,'P0001');
UPDATE gmi.research_trial_sources SET bytes_occupied=1 WHERE provider='itad';
SELECT public.act('enter',1);
SELECT 'three budgets, request, byte and unresolved boundaries passed';
SELECT public.act('enter',1,'P0001');
DO $check$
BEGIN
    IF gmi.evaluation_active(md5('owner')::uuid,md5('ticket')::uuid,
        repeat('a',64)) IS DISTINCT FROM true OR
       gmi.evaluation_active(md5('owner')::uuid,md5('ticket')::uuid,
        repeat('b',64)) IS DISTINCT FROM false OR
       (SELECT sample FROM gmi.evaluation_source_windows)
          IS DISTINCT FROM md5('study/sample/1')::uuid
    THEN RAISE EXCEPTION 'wrong activated sample'; END IF;
    PERFORM set_config('app.password_session_id',gen_random_uuid()::text,true);
    IF gmi.evaluation_active(md5('owner')::uuid,md5('ticket')::uuid,
        repeat('a',64)) IS DISTINCT FROM false
    THEN RAISE EXCEPTION 'foreign session'; END IF;
END
$check$;
SELECT 'independent operator, queue, session and exact first lane passed';
-- The following synthetic position stands in for the custody/worker layer.
INSERT INTO gmi.evaluation_positions VALUES(md5('study/1/1')::uuid,
    md5('ticket')::uuid,1,md5('study/sample/1')::uuid,1,
    repeat('e',64),repeat('d',64));
-- Daily exposure must be checked after admission and again before dispatch.
BEGIN;
UPDATE gmi.daily_product_days
   SET usage=jsonb_set(usage,'{spent_units}','20498440009');
SELECT public.step('study',1,1,'reserve','',true);
ROLLBACK;
SELECT public.step('study',1,1,'reserve');
BEGIN;
UPDATE gmi.daily_product_days
   SET usage=jsonb_set(usage,'{assessed_units}','20498440009');
SELECT public.step('study',1,1,'dispatch','',true);
ROLLBACK;
SELECT 'day guard repeated at reserve and dispatch passed';
SET test.member='no';
SELECT public.step('study',1,1,'dispatch','',true);
SET test.member='yes';
SELECT public.step('study',1,1,'dispatch');
RESET ROLE;
SET SESSION AUTHORIZATION reviewer;
SELECT public.act('stop',-2,'P0002','seal');
SET test.policy='closed';
SET test.member='no';
SELECT public.act('stop',-2);
SELECT public.act('stop',-2,'P0002');
SET test.policy='open';
SELECT public.act('allow',1,'P0001');
SET test.member='yes';
SELECT public.act('allow',1,'P0002');
RESET SESSION AUTHORIZATION;
SET ROLE gmi_auth_function_owner;
SELECT public.act('enter',1,'P0002');
SELECT public.step('study',1,1,'dispatch','',true);
SELECT public.step('study',1,1,'release','',true);
SETUP
ps <<'READBACK'
SET ROLE gmi_auth_function_owner;
SELECT public.session_fixture();
DO $audit$
BEGIN
    IF (SELECT count(*) FROM gmi.evaluation_decisions)<>3
       OR (SELECT encode(sha256(packet),'hex') FROM gmi.evaluation_packets)
            IS DISTINCT FROM '##SEAL##'
       OR (SELECT state FROM gmi.model_queue) IS DISTINCT FROM 'cancelled'
       OR (SELECT count(*) FROM gmi.evaluation_source_windows
              WHERE stopped_at IS NOT NULL)<>1
       OR (SELECT count(*) FROM gmi.evaluation_tickets WHERE stopped IS NOT NULL)<>1
       OR gmi.evaluation_active(md5('owner')::uuid,md5('ticket')::uuid,
            repeat('a',64)) IS DISTINCT FROM false
       OR (SELECT count(*) FROM gmi.evaluation_holds WHERE dispatched IS NOT NULL)<>1
       OR EXISTS(SELECT FROM gmi.evaluation_results)
    THEN RAISE EXCEPTION 'lost stop or uncertain operation'; END IF;
END
$audit$;
SELECT 'independent readback of withdrawal and unknown retained passed';
SELECT public.step('study',1,1,'bind');
SELECT public.step('study',1,1,'settle');
SELECT public.step('study',1,1,'settle','',true);
DO $audit$
BEGIN
    IF gmi.evaluation_balances(md5('owner')::uuid,
           (clock_timestamp() AT TIME ZONE 'UTC')::date)
          IS DISTINCT FROM
          '[[3,15023,2,0],[37,15042,5,0],[1,15007,1]]'::jsonb
    THEN RAISE EXCEPTION 'wrong late charge'; END IF;
END
$audit$;
SELECT 'one late settlement, no duplicate and all three balances passed';
READBACK
"""


def scenario(record: Registration, statements: str) -> bytes:
    """Render a private synthetic case for the disconnected cluster only."""
    base, marker, _ = (
        ledger_probe()
        .decode("ascii")
        .partition(
            "SET ROLE gmi_auth_function_owner;\nSELECT public.session_fixture();"
        )
    )
    if not marker or base.count("RESET ROLE;") != 1:
        raise ValueError("Ledger probe setup changed.")
    packet = record.pack()
    if record.budget.daily is None:
        raise ValueError("No synthetic day authorization.")
    sql = evaluation_admission.definitions()
    sql += evaluation_lane.definitions()
    sql += "\nDROP FUNCTION gmi.model_risk_availability(uuid,bigint);\n"
    sql += model_risk_schema.AVAILABILITY
    test = (
        statements.replace("##SEAL##", record.seal)
        .replace("##SCOPE##", record.scope)
        .replace("##DAY##", record.budget.daily.receipt)
        .replace("##BUDGET##", record.budget.model_dump_json())
        .replace("##DEADLINE##", record.order.closes.isoformat())
        .replace("##PACKET##", packet.hex())
    )
    return (base + "SET ROLE gmi_schema_owner;\n" + sql + test).encode("ascii")


def probe() -> bytes:
    return scenario(registration(datetime.now(UTC)), _TEST)


if __name__ == "__main__":
    if len(sys.argv) != 1 or sys.stdout.isatty():
        raise SystemExit("Use an empty offline test container.")
    sys.stdout.buffer.write(probe())
