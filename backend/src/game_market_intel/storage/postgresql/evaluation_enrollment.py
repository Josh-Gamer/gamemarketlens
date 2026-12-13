"""Stage one independently reviewed packet. No grant or execution follows.

Install the insert-only routine under the schema owner. It has a parsed,
relation-bound SQL body and no read, update, dynamic SQL or DDL. Only the
existing function owner can call it. Logins receive no table privilege.
Install the session gate separately as the function owner. A second role
must subsequently propose the exact digest and authorize each window.
"""

from game_market_intel.research_reports.quality_pair.experiment_admission import (
    MAX_BYTES,
)

_STORE = "evaluation_deposit(uuid,uuid,uuid,text,text,jsonb,timestamptz)"
STAGE = "study_stage(uuid,uuid,text,text,uuid,text,text,text,bytea)"


def storage() -> str:
    return f"""
CREATE UNIQUE INDEX evaluation_one_approval ON gmi.evaluation_mandates
    ((budget->>'approval'));
CREATE UNIQUE INDEX evaluation_one_day_decision ON gmi.evaluation_mandates
    ((budget#>>'{{daily,receipt}}'))
    WHERE budget#>>'{{daily,receipt}}' IS NOT NULL;
CREATE FUNCTION gmi.evaluation_deposit(
    s uuid,u uuid,t uuid,h text,k text,b jsonb,e timestamptz
) RETURNS void LANGUAGE sql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,pg_temp
BEGIN ATOMIC
    INSERT INTO gmi.evaluation_mandates(
        study,owner_id,trial_id,seal,scope,budget,deadline)
    VALUES(s,u,t,h,k,b,e);
END;
REVOKE ALL ON FUNCTION gmi.{_STORE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{_STORE} TO gmi_auth_function_owner;
"""


def gate() -> str:
    return f"""
CREATE FUNCTION gmi.study_stage(
    p_owner uuid,p_study uuid,p_seal text,p_release text,p_trial uuid,
    p_scope text,p_approval text,p_day text,p_packet bytea
) RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $stage$
DECLARE
    v jsonb; b jsonb; batch jsonb; stamp timestamptz;
    born timestamptz; finish timestamptz; n integer;
BEGIN
    IF current_setting('transaction_isolation')<>'read committed'
       OR p_owner IS NULL OR p_owner IS DISTINCT FROM
            nullif(current_setting('app.current_user_id',true),'')::uuid
       OR nullif(current_setting('app.password_session_id',true),'') IS NULL
       OR p_study IS NULL OR p_trial IS NULL
       OR p_study IN (p_owner,p_trial,'00000000-0000-0000-0000-000000000000'::uuid)
       OR p_release IS NULL OR p_release !~ '^[0-9a-f]{{40}}$'
       OR p_scope IS NULL OR p_scope !~ '^[0-9a-f]{{64}}$'
       OR p_approval IS NULL OR p_approval !~ '^[0-9a-f]{{64}}$'
       OR p_seal IS NULL OR p_packet IS NULL
       OR octet_length(p_packet) NOT BETWEEN 1 AND {MAX_BYTES}
       OR encode(sha256(p_packet),'hex') IS DISTINCT FROM p_seal
    THEN RAISE EXCEPTION 'Missing study authority'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    stamp:=clock_timestamp();
    IF gmi.password_business_guard(p_owner) IS DISTINCT FROM true
       OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
       OR gmi.private_research_member(p_owner,p_trial) IS DISTINCT FROM true
       OR gmi.evaluation_policy_active() IS DISTINCT FROM true
       OR NOT EXISTS (SELECT FROM gmi.research_cost_owners
           WHERE owner_user_id=p_owner AND eligible)
       OR EXISTS (SELECT FROM gmi.evaluation_plans
           WHERE owner_id=p_owner AND withdrawn IS NULL)
       OR EXISTS (SELECT FROM gmi.evaluation_mandates m
           WHERE m.owner_id=p_owner AND m.deadline>stamp
           AND NOT EXISTS (SELECT FROM gmi.evaluation_plans p
               WHERE p.study=m.study AND p.withdrawn IS NOT NULL))
    THEN RAISE EXCEPTION 'Unavailable enrollment'; END IF;

    -- Store only the immutable authorization coordinates. The independently
    -- confirmed proposal must match them before the actual registration.
    v:=convert_from(p_packet,'UTF8')::jsonb;
    batch:=v->'order'; b:=v->'budget';
    born:=(batch->>'opens')::timestamptz;
    finish:=(batch->>'closes')::timestamptz;
    n:=jsonb_array_length(batch->'selections');
    IF (v->>'version'='paired-registration-v1' AND v->>'scope'=p_scope
        AND v->>'deployment'=p_release AND v->>'trial'=p_trial::text
        AND batch->>'version'='serial-control-v1' AND batch->>'owner'=p_owner::text
        AND batch#>>'{{rules,study}}'=p_study::text AND batch->>'approval'=p_approval
        AND n BETWEEN 1 AND 64 AND jsonb_array_length(v->'targets')=n
        AND isfinite(born) AND isfinite(finish) AND born<=stamp AND finish>stamp
        AND finish<=born+(n+1)*interval '3 hours'
        AND b->>'version'='paired-budget-v1' AND b->>'owner'=p_owner::text
        AND b->>'study'=p_study::text AND b->>'scope'=p_scope
        AND b->>'approval'=p_approval AND jsonb_array_length(b->'samples')=n
        AND jsonb_array_length(b->'phases')=7 AND jsonb_array_length(b->'items')=41
        AND ((p_day IS NULL AND b->'daily'='null'::jsonb) OR
          (p_day IS NOT NULL AND p_day ~ '^[0-9a-f]{{64}}$'
            AND p_day NOT IN (p_seal,p_approval,p_scope)
            AND b#>>'{{daily,receipt}}'=p_day
            AND b#>>'{{daily,version}}'='controlled-day-v1'
            AND jsonb_typeof(b#>'{{daily,nano}}')='number'
            AND (b#>>'{{daily,nano}}')::bigint BETWEEN 1 AND 9000000000000000)))
       IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Different enrollment'; END IF;
    PERFORM gmi.evaluation_deposit(p_study,p_owner,p_trial,p_seal,p_scope,b,finish);
    RETURN true;
END
$stage$;
REVOKE ALL ON FUNCTION gmi.{STAGE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{STAGE} TO gmi_authenticated_runtime;
"""
