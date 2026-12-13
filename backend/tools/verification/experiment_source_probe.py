"""Synthetic PostgreSQL 18.7 probe for the supplemental source journal.

Generate an isolated container input on stdout. No shell, database connection,
application credential, Docker daemon or external transport is invoked here.
The caller supplies an empty offline PostgreSQL container per the runbook.
Trial membership, password guard and prior unknowns are controlled substitutes.
"""

from __future__ import annotations

import sys

from game_market_intel.storage.postgresql.evaluation_source_journal import definitions

_PROBE = r"""set -eu
export LC_ALL=C
test -f /.dockerenv
test "$(id -un)" = postgres
test "$(ls /sys/class/net)" = lo
test "$(postgres --version | cut -d ' ' -f 3)" = 18.7
grep -q ' /var/lib/postgresql tmpfs ' /proc/mounts
grep -q ' /tmp tmpfs ' /proc/mounts
d=/var/lib/postgresql/test
test ! -e "$d"
test ! -e /tmp/.s.PGSQL.5432
unset PGHOST PGHOSTADDR PGPORT PGDATABASE PGUSER PGPASSFILE PGPASSWORD \
  PGSERVICE PGSERVICEFILE PGOPTIONS
initdb -D "$d" --no-locale -E UTF8 --auth-host=reject --auth-local=peer > /dev/null
pg_ctl -D "$d" -o "-k /tmp -h '' -c shared_buffers=16MB -c max_connections=12" \
  -l /tmp/gml-pg.log -w start >/dev/null
trap 'pg_ctl -D "$d" -m fast -w stop >/dev/null' EXIT
ps(){ psql -X -qAt -v ON_ERROR_STOP=1 -h /tmp -U postgres -d postgres "$@"; }
ps <<'SETUP'
SELECT version();
CREATE ROLE gmi_schema_owner;
CREATE ROLE gmi_auth_function_owner;
CREATE ROLE gmi_authenticated_runtime;
CREATE ROLE gmi_operator_runtime;
CREATE SCHEMA gmi AUTHORIZATION gmi_schema_owner;
SET ROLE gmi_schema_owner;
GRANT USAGE ON SCHEMA gmi TO gmi_auth_function_owner,
   gmi_authenticated_runtime,gmi_operator_runtime;
CREATE TABLE gmi.users(user_id uuid PRIMARY KEY);
CREATE TABLE gmi.research_trials(trial_id uuid PRIMARY KEY);
INSERT INTO gmi.users VALUES(md5('owner')::uuid);
INSERT INTO gmi.research_trials VALUES(md5('trial')::uuid),(md5('race-test')::uuid);
CREATE TABLE gmi.research_trial_sources(trial_id uuid,provider text,
   permission_snapshot jsonb);
INSERT INTO gmi.research_trial_sources
 SELECT md5('trial')::uuid,
    p,'{"overage_exposure":false,"incremental_spend_ceiling":0}'::jsonb
    FROM unnest(ARRAY['igdb','steam','itad']) p;
INSERT INTO gmi.research_trial_sources
   SELECT md5('race-test')::uuid,provider,permission_snapshot
   FROM gmi.research_trial_sources;
GRANT SELECT ON gmi.research_trial_sources TO gmi_auth_function_owner;
CREATE FUNCTION gmi.password_business_guard(uuid) RETURNS boolean
   LANGUAGE sql AS $$SELECT current_setting('test.active',true)='yes'$$;
CREATE FUNCTION gmi.private_research_member(uuid,uuid) RETURNS boolean
   LANGUAGE sql AS $$SELECT $1=md5('owner')::uuid
   AND $2 IN (md5('trial')::uuid,md5('race-test')::uuid)$$;
CREATE FUNCTION gmi.source_provider_unknown(uuid,text,uuid) RETURNS boolean
   LANGUAGE sql AS $$SELECT current_setting('test.unknown',true)<>'no'$$;
##JOURNAL_SQL##
RESET ROLE;
DO $check$
DECLARE r text;
BEGIN
  IF (SELECT count(*) FROM pg_class WHERE relnamespace='gmi'::regnamespace
     AND relname LIKE 'evaluation_source_%' AND relkind='r'
     AND relrowsecurity AND relforcerowsecurity)<>4
     THEN RAISE EXCEPTION 'rls'; END IF;
  FOREACH r IN ARRAY ARRAY['gmi_operator_runtime','gmi_authenticated_runtime'] LOOP
    IF EXISTS (SELECT FROM pg_proc WHERE pronamespace='gmi'::regnamespace
       AND proname LIKE '%evaluation_source'
       AND has_function_privilege(r,oid,'EXECUTE')) OR
      EXISTS (SELECT FROM pg_class WHERE relnamespace='gmi'::regnamespace
         AND relname LIKE 'evaluation_source_%' AND relkind='r'
         AND has_table_privilege(r,oid,'SELECT,INSERT,UPDATE,DELETE'))
      THEN RAISE EXCEPTION 'runtime access'; END IF;
  END LOOP;
END
$check$;
SELECT 'closed runtime and operator / forced RLS passed';
CREATE TABLE public.positions(slot integer PRIMARY KEY,provider text,
   grp int,stage text,cap integer);
INSERT INTO public.positions
SELECT a+i, 'igdb', g, (ARRAY['token','validate','games','revoke'])[i+1],
 (ARRAY[8192,8192,CASE WHEN g=1 THEN 262144 ELSE 524288 END,1024])[i+1]
FROM (VALUES(1,0),(5,1),(17,2),(21,3),(25,4),(29,5),(33,6),(37,7)) x(a,g)
 CROSS JOIN generate_series(0,3) i;
INSERT INTO public.positions VALUES
 (9,'steam',0,'store',1048576),(10,'steam',0,'english_positive',524288),
 (11,'steam',0,'english_negative',524288),(12,'steam',0,'schinese_positive',524288),
 (13,'steam',0,'schinese_negative',524288),(14,'itad',0,'lookup',65536),
 (15,'itad',0,'info',262144),(16,'itad',0,'prices',131072),
    (41,'itad',0,'history',1048576);
GRANT SELECT ON public.positions TO gmi_auth_function_owner;
CREATE FUNCTION public.binding(s text, n int) RETURNS text
   LANGUAGE sql IMMUTABLE AS $binding$
 SELECT md5(s) || md5(CASE WHEN n<5 THEN 'identity' WHEN n<14 THEN 'scope'
     WHEN n<17 THEN 'prices' WHEN n=41 THEN 'history' ELSE ((n-17)/4)::text END)
$binding$;
CREATE FUNCTION public.fixture(s text) RETURNS void LANGUAGE plpgsql AS $start$
BEGIN
 INSERT INTO gmi.evaluation_source_windows(sample,study,
    owner_id,trial_id,approval,target,opens,deadline)
 VALUES(md5(s)::uuid,md5('study')::uuid,md5('owner')::uuid,
    md5(CASE WHEN s='interrupted' THEN 'race-test' ELSE 'trial' END)::uuid,
    repeat('a',64),md5(s)||md5(s),
    now()-interval '1 minute',now()+interval '2 hours');
 INSERT INTO gmi.evaluation_source_plan
    SELECT md5(s)::uuid,slot,public.binding(s,slot) FROM public.positions
 WHERE s<>'short' OR slot<=20 OR slot=41;
END
$start$;
CREATE FUNCTION public.claim(s text,n int,delta int DEFAULT 0)
   RETURNS boolean LANGUAGE sql AS $claim$
 SELECT gmi.fence_evaluation_source(
    md5('owner')::uuid,md5('study')::uuid,md5(s)::uuid,
    repeat('a',64),n,provider,grp,stage,cap+delta,
    public.binding(s,n),md5(s||':'||n)::uuid)
 FROM public.positions WHERE slot=n
$claim$;
CREATE FUNCTION public.observe(s text,n int,amount int DEFAULT 2,
   code int DEFAULT 200) RETURNS boolean LANGUAGE sql AS $result$
 SELECT gmi.record_evaluation_source(md5('owner')::uuid,md5(s)::uuid,
    md5(s||':'||n)::uuid,code,amount,true,0)
$result$;
CREATE FUNCTION public.deny(s text,n int,delta int DEFAULT 0)
   RETURNS void LANGUAGE plpgsql AS $no$
BEGIN
 BEGIN
  IF public.claim(s,n,delta) IS NOT TRUE THEN RETURN; END IF;
 EXCEPTION WHEN no_data_found OR unique_violation OR raise_exception THEN RETURN;
 END;
 RAISE EXCEPTION 'Unexpected source permitted %',n;
END
$no$;
SET ROLE gmi_auth_function_owner;
SELECT public.fixture('first');
SELECT public.fixture('second');
SELECT public.fixture('interrupted');
SELECT public.fixture('revoke');
SELECT public.fixture('next');
SELECT public.fixture('early');
SELECT public.fixture('short');
SET test.active='yes';
SET test.unknown='no';
SELECT set_config('app.current_user_id',md5('owner')::uuid::text,false) IS NOT NULL;
SELECT public.deny('first',1);
UPDATE gmi.evaluation_source_windows SET activated_at=clock_timestamp()
   WHERE sample=md5('first')::uuid;
SELECT public.deny('first',1,1);
SELECT public.deny('first',2);
SELECT public.deny('first',4);
SELECT public.deny('first',17);
SET test.unknown='yes';
SELECT public.deny('first',1);
SET test.unknown='no';
SET test.active='no';
SELECT public.deny('first',1);
SET test.active='yes';
SELECT set_config('app.current_user_id',md5('other')::uuid::text,false) IS NOT NULL;
SELECT public.deny('first',1);
SELECT set_config('app.current_user_id',md5('owner')::uuid::text,false) IS NOT NULL;
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT public.deny('first',1);
ROLLBACK;
DO $success$
DECLARE s text; n int;
BEGIN
 FOREACH s IN ARRAY ARRAY['first','second'] LOOP
   IF s='second' THEN UPDATE gmi.evaluation_source_windows
      SET activated_at=clock_timestamp()
      WHERE sample=md5(s)::uuid; END IF;
   FOR n IN SELECT slot FROM public.positions
      ORDER BY CASE WHEN slot BETWEEN 14 AND 16 THEN slot-10
      WHEN slot BETWEEN 5 AND 13 THEN slot+3 ELSE slot END LOOP
    IF n=14 THEN
      PERFORM public.deny(s,5);
      PERFORM public.deny(s,15);
      PERFORM public.deny(s,16);
      BEGIN
        PERFORM gmi.fence_evaluation_source(
           md5('owner')::uuid,md5('study')::uuid,md5(s)::uuid,
         repeat('a',64),14,'itad',0,'lookup',65536,
            public.binding('foreign',14),md5('x')::uuid);
        RAISE EXCEPTION 'cross binding allowed' USING ERRCODE='23514';
      EXCEPTION WHEN raise_exception THEN NULL; END;
    END IF;
    IF n=5 THEN PERFORM public.deny(s,9); END IF;
    IF n=21 THEN PERFORM public.deny(s,41); END IF;
    IF public.claim(s,n) IS NOT TRUE THEN RAISE EXCEPTION 'missing grant'; END IF;
    IF n=1 THEN
      PERFORM set_config('app.current_user_id',md5('wrong')::uuid::text,true);
      BEGIN
        PERFORM public.observe(s,n);
        RAISE EXCEPTION 'cross owner allowed' USING ERRCODE='23514';
      EXCEPTION WHEN raise_exception THEN NULL; END;
      PERFORM set_config('app.current_user_id',md5('owner')::uuid::text,true);
    END IF;
    IF n=7 THEN
      BEGIN PERFORM public.observe(s,n,262145);
         RAISE EXCEPTION 'test incorrectly allowed bytes' USING ERRCODE='23514';
      EXCEPTION WHEN raise_exception THEN NULL; END;
    END IF;
    IF public.observe(s,n) IS NOT TRUE THEN
       RAISE EXCEPTION 'missing observation'; END IF;
    PERFORM public.deny(s,n);
   END LOOP;
   UPDATE gmi.evaluation_source_windows SET stopped_at=clock_timestamp()
      WHERE sample=md5(s)::uuid;
 END LOOP;
 IF (SELECT count(*) FROM gmi.evaluation_source_calls
    JOIN gmi.evaluation_source_results USING(permit))<>82
    THEN RAISE EXCEPTION 'wrong count'; END IF;
END
$success$;
SELECT '82 separate calls + results / order / cross binding / caller ' ||
    '/ limits / duplicates passed';
UPDATE gmi.evaluation_source_windows SET activated_at=clock_timestamp()
   WHERE sample=md5('short')::uuid;
DO $short$
DECLARE n int;
BEGIN
 FOREACH n IN ARRAY ARRAY[1,2,3,4,14,15,16,5,6,7,8,9,10,11,12,13,17,18,19,20,41] LOOP
   IF public.claim('short',n) IS NOT TRUE THEN
      RAISE EXCEPTION 'short path failed'; END IF;
   IF public.observe('short',n) IS NOT TRUE THEN
      RAISE EXCEPTION 'short observation failed'; END IF;
 END LOOP;
 PERFORM public.deny('short',21);
 PERFORM public.deny('short',41);
END $short$;
UPDATE gmi.evaluation_source_windows SET stopped_at=clock_timestamp()
   WHERE sample=md5('short')::uuid;
SELECT 'no extra profiles / fixed history slot passed';
UPDATE gmi.evaluation_source_windows SET activated_at=clock_timestamp()
   WHERE sample=md5('early')::uuid;
SELECT public.claim('early',1);
SELECT public.observe('early',1);
SELECT public.claim('early',4);
SELECT public.observe('early',4);
SELECT public.deny('early',2);
SELECT public.deny('early',5);
UPDATE gmi.evaluation_source_windows SET stopped_at=clock_timestamp()
   WHERE sample=md5('early')::uuid;
UPDATE gmi.evaluation_source_windows SET activated_at=clock_timestamp()
   WHERE sample=md5('revoke')::uuid;
SELECT public.claim('revoke',1);
SELECT public.observe('revoke',1);
SELECT public.claim('revoke',2);
UPDATE gmi.evaluation_source_windows SET stopped_at=clock_timestamp()
   WHERE sample=md5('revoke')::uuid;
SET test.active='no';
SET test.unknown='yes';
SELECT public.deny('revoke',3);
SELECT public.claim('revoke',4);
SELECT public.observe('revoke',4);
SELECT public.deny('revoke',4);
SELECT public.deny('revoke',5);
SET test.active='yes';
SET test.unknown='no';
UPDATE gmi.evaluation_source_windows SET activated_at=clock_timestamp()
   WHERE sample=md5('next')::uuid;
SELECT public.deny('next',1);
DO $s$ BEGIN
 IF (SELECT count(*) FROM gmi.evaluation_source_calls
    WHERE sample=md5('revoke')::uuid)<>3
    THEN RAISE EXCEPTION 'cleanup missing'; END IF;
END $s$;
SELECT 'early cleanup / one unobserved validate ' ||
    '/ cleanup once / same trial blocked passed';
UPDATE gmi.evaluation_source_windows SET activated_at=clock_timestamp()
   WHERE sample=md5('interrupted')::uuid;
SETUP
cat > /tmp/race.sql <<'RACE'
SET ROLE gmi_auth_function_owner;
SET test.active='yes';
SET test.unknown='no';
SELECT set_config('app.current_user_id',md5('owner')::uuid::text,false) IS NOT NULL;
BEGIN;
SELECT public.claim('interrupted',1);
SELECT pg_sleep(0.4);
COMMIT;
RACE
ps -f /tmp/race.sql >/tmp/race1 2>&1 & p1=$!
ps -f /tmp/race.sql >/tmp/race2 2>&1 & p2=$!
a=0; b=0; wait "$p1" || a=$?; wait "$p2" || b=$?
test "$((a+b))" -eq 3
grep -Eq 'dispatch unavailable|duplicate key' /tmp/race1 /tmp/race2
ps <<'READBACK'
SET ROLE gmi_auth_function_owner;
SET test.active='yes';
SET test.unknown='no';
SELECT set_config('app.current_user_id',md5('owner')::uuid::text,false) IS NOT NULL;
SELECT public.deny('interrupted',1);
SELECT public.deny('interrupted',2);
SELECT public.deny('interrupted',4);
DO $x$
BEGIN
 IF (SELECT count(*) FROM gmi.evaluation_source_calls c
    LEFT JOIN gmi.evaluation_source_results r USING(permit) WHERE r.permit IS NULL)<>2
 OR (SELECT count(*) FROM gmi.evaluation_source_calls
    WHERE sample=md5('interrupted')::uuid)<>1
    THEN RAISE EXCEPTION 'unknown incorrectly released'; END IF;
END
$x$;
SELECT 'concurrent race / fresh session / two unknown preserved passed';
READBACK
"""


def probe() -> bytes:
    if _PROBE.count("##JOURNAL_SQL##") != 1:
        raise ValueError("Expected one installation in an empty test instance.")
    return _PROBE.replace("##JOURNAL_SQL##", definitions()).encode("ascii")


if __name__ == "__main__":
    if len(sys.argv) != 1 or sys.stdout.isatty():
        raise SystemExit("Pipe the synthetic input to a new isolated test container.")
    sys.stdout.buffer.write(probe())
