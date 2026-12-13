"""Closed registration and independent lane decisions.

Compose with the source and ledger definitions under the schema owner. Only
the reviewed catalog may expose a control or session-bound entry point.
A receipt permits exactly one packet. A registered roster alone cannot start
any source, research or review work.
"""

from game_market_intel.research_reports.quality_pair.experiment_admission import (
    MAX_BYTES,
)
from game_market_intel.research_reports.quality_pair.experiment_batch import quote_key
from game_market_intel.research_reports.quality_pair.experiment_freeze import pricing
from game_market_intel.research_reports.quality_pair.experiment_protocol import MAXIMUM
from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect

CONTROL = (
    "evaluation_control(uuid,uuid,uuid,uuid,text,text,text,integer,timestamptz,text)"
)
REGISTER = "evaluation_register(uuid,uuid,bytea)"


def definitions() -> str:
    return f"""
-- Reviewed deployment data, never supplied by an account or operator route.
-- No active mandate is installed with the catalog.
CREATE TABLE gmi.evaluation_mandates (
    study uuid PRIMARY KEY,
    owner_id uuid NOT NULL REFERENCES gmi.users(user_id),
    trial_id uuid NOT NULL REFERENCES gmi.research_trials(trial_id),
    seal text NOT NULL UNIQUE CHECK(seal ~ '^[a-f0-9]{{64}}$'),
    scope text NOT NULL UNIQUE CHECK(scope ~ '^[a-f0-9]{{64}}$'),
    budget jsonb NOT NULL CHECK(jsonb_typeof(budget)='object'
        AND octet_length(budget::text)<=8192),
    deadline timestamptz NOT NULL CHECK(isfinite(deadline))
);
ALTER TABLE gmi.evaluation_mandates ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.evaluation_mandates FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.evaluation_mandates FROM PUBLIC;
GRANT SELECT ON gmi.evaluation_mandates TO gmi_auth_function_owner;
CREATE POLICY evaluation_mandates_read ON gmi.evaluation_mandates
    FOR SELECT TO gmi_auth_function_owner USING (true);
CREATE POLICY evaluation_mandates_enroll ON gmi.evaluation_mandates
    FOR INSERT TO gmi_schema_owner WITH CHECK (true);
CREATE TABLE gmi.evaluation_plans (
    study uuid PRIMARY KEY REFERENCES gmi.evaluation_mandates(study),
    owner_id uuid NOT NULL REFERENCES gmi.users(user_id),
    trial_id uuid NOT NULL REFERENCES gmi.research_trials(trial_id),
    seal text NOT NULL UNIQUE CHECK(seal ~ '^[a-f0-9]{{64}}$'),
    scope text NOT NULL UNIQUE CHECK(scope ~ '^[a-f0-9]{{64}}$'),
    deadline timestamptz NOT NULL CHECK(isfinite(deadline)),
    withdrawn timestamptz CHECK(isfinite(withdrawn)),
    day_receipt text UNIQUE CHECK(day_receipt ~ '^[a-f0-9]{{64}}$')
);
{_protect("evaluation_plans", "withdrawn")}
CREATE UNIQUE INDEX evaluation_current_plan ON gmi.evaluation_plans(owner_id)
    WHERE withdrawn IS NULL;
CREATE TABLE gmi.evaluation_packets (
    study uuid PRIMARY KEY REFERENCES gmi.evaluation_plans(study),
    registered timestamptz NOT NULL CHECK(isfinite(registered)),
    packet bytea NOT NULL CHECK(octet_length(packet) BETWEEN 1 AND {MAX_BYTES})
);
{_protect("evaluation_packets")}
CREATE TABLE gmi.evaluation_decisions (
    request_id uuid PRIMARY KEY,
    study uuid NOT NULL REFERENCES gmi.evaluation_plans(study),
    lane integer NOT NULL CHECK(lane BETWEEN -2 AND 64),
    actor text NOT NULL CHECK(actor ~ '^[a-f0-9]{{64}}$'),
    decided timestamptz NOT NULL CHECK(isfinite(decided)),
    UNIQUE(study,lane)
);
{_protect("evaluation_decisions")}

CREATE FUNCTION gmi.evaluation_control(
    p_request uuid,p_study uuid,p_owner uuid,p_trial uuid,p_seal text,
    p_scope text,p_action text,p_lane integer,p_until timestamptz,p_day text
) RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $control$
DECLARE
    plan gmi.evaluation_plans%ROWTYPE;
    roster gmi.evaluation_rosters%ROWTYPE;
    stamp timestamptz;
    n integer;
BEGIN
{OPERATOR_GUARD}
    IF current_setting('transaction_isolation') <> 'read committed'
       OR p_action IS NULL OR p_lane IS NULL OR p_study IS NULL
       OR p_study='00000000-0000-0000-0000-000000000000'::uuid
       OR p_owner IS NULL
       OR p_trial IS NULL OR p_until IS NULL OR NOT isfinite(p_until)
       OR NOT ((p_action='propose' AND p_lane=-1)
            OR (p_action='stop' AND p_lane=-2)
            OR (p_action='allow' AND p_lane BETWEEN 0 AND 64))
    THEN RAISE EXCEPTION 'Invalid study decision'; END IF;
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    stamp:=clock_timestamp();
    IF p_action<>'stop' AND (p_until<=stamp
       OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
       OR gmi.evaluation_policy_active() IS DISTINCT FROM true)
    THEN RAISE EXCEPTION 'Inactive study policy'; END IF;
    IF p_action='propose' THEN
        IF NOT EXISTS (SELECT FROM gmi.evaluation_mandates
              WHERE study=p_study AND owner_id=p_owner AND trial_id=p_trial
                AND seal=p_seal AND scope=p_scope AND deadline=p_until
                AND budget#>>'{{daily,receipt}}' IS NOT DISTINCT FROM p_day)
        THEN RAISE EXCEPTION 'No independent study mandate'; END IF;
        INSERT INTO gmi.evaluation_plans
            VALUES(p_study,p_owner,p_trial,p_seal,p_scope,p_until,NULL,p_day);
    ELSE
        SELECT * INTO STRICT plan FROM gmi.evaluation_plans
            WHERE study=p_study AND seal=p_seal AND scope=p_scope
              AND owner_id=p_owner AND trial_id=p_trial AND deadline=p_until
              AND withdrawn IS NULL AND (p_action='stop'
                    OR day_receipt IS NOT DISTINCT FROM p_day) FOR UPDATE;
        IF p_action='stop' THEN
            -- Revocation is always possible, including before registration or
            -- after expiry. It never releases a hold or rewrites an observation.
            UPDATE gmi.evaluation_plans SET withdrawn=stamp WHERE study=p_study;
            UPDATE gmi.evaluation_rosters SET stopped=stamp
                WHERE study=p_study AND stopped IS NULL;
            UPDATE gmi.evaluation_tickets SET stopped=stamp
                WHERE study=p_study AND stopped IS NULL;
            UPDATE gmi.evaluation_source_windows SET stopped_at=stamp
                WHERE study=p_study AND stopped_at IS NULL;
            UPDATE gmi.model_queue q SET state='cancelled',finished_at=stamp
                WHERE q.kind='experiment' AND q.state='ready'
                  AND q.owner_user_id=p_owner AND EXISTS (
                    SELECT FROM gmi.evaluation_tickets t WHERE t.study=p_study
                      AND t.ticket=q.operation_id);
        ELSE
            SELECT * INTO STRICT roster FROM gmi.evaluation_rosters
                WHERE study=p_study AND owner_id=p_owner AND trial_id=p_trial
                    AND stopped IS NULL AND opens<=stamp AND deadline=p_until
                FOR UPDATE;
            n:=cardinality(roster.samples);
            IF p_lane>n OR NOT EXISTS (
                    SELECT FROM gmi.evaluation_packets WHERE study=p_study
                      AND encode(sha256(packet),'hex')=p_seal)
               OR EXISTS (SELECT FROM gmi.evaluation_tickets
                    WHERE study=p_study AND stopped IS NULL)
               OR EXISTS (SELECT FROM gmi.evaluation_holds
                    LEFT JOIN gmi.evaluation_results x USING(operation)
                    WHERE x.operation IS NULL)
               OR (SELECT count(*) FROM gmi.evaluation_tickets t
                   JOIN gmi.evaluation_positions v USING(ticket)
                   JOIN gmi.evaluation_results x USING(operation)
                   WHERE t.study=p_study AND t.lane>0 AND t.stopped IS NOT NULL
                       AND (t.lane<p_lane OR p_lane=0)
                       AND x.state IN ('answered','skipped'))
                  <>23*(CASE WHEN p_lane=0 THEN n ELSE p_lane-1 END)
            THEN RAISE EXCEPTION 'Incomplete study prefix'; END IF;
        END IF;
    END IF;
    INSERT INTO gmi.evaluation_decisions VALUES(p_request,p_study,p_lane,
        encode(sha256(convert_to(session_user::text,'UTF8')),'hex'),stamp);
    RETURN true;
END
$control$;
REVOKE ALL ON FUNCTION gmi.{CONTROL} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{CONTROL} TO gmi_auth_function_owner;

CREATE FUNCTION gmi.evaluation_register(p_owner uuid,p_study uuid,p_packet bytea)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $register$
DECLARE
    plan gmi.evaluation_plans%ROWTYPE;
    stamp timestamptz; born timestamptz;
    wire jsonb; batch jsonb; rules jsonb; part jsonb; target jsonb;
    n integer; ids uuid[]; seconds int;
BEGIN
    IF p_packet IS NULL OR octet_length(p_packet) NOT BETWEEN 1 AND {MAX_BYTES}
       OR current_setting('transaction_isolation') <> 'read committed'
       OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
       OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
       OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
       OR gmi.evaluation_policy_active() IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Inactive registration'; END IF;
    SELECT * INTO STRICT plan FROM gmi.evaluation_plans
        WHERE study=p_study AND owner_id=p_owner AND withdrawn IS NULL
          AND seal=encode(sha256(p_packet),'hex') FOR UPDATE;
    stamp:=clock_timestamp();
    IF plan.deadline<=stamp
       OR gmi.private_research_member(p_owner,plan.trial_id) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Expired or unavailable plan'; END IF;
    -- Only parse the exact independently approved bytes. The worker also
    -- restores the typed packet and checks the scope and release before use.
    wire:=convert_from(p_packet,'UTF8')::jsonb;
    batch:=wire->'order'; rules:=batch->'rules';
    born:=(batch->>'opens')::timestamptz;
    seconds:=(rules->>'max_seconds')::integer;
    n:=jsonb_array_length(batch->'selections');
    IF NOT EXISTS (SELECT FROM gmi.evaluation_mandates m
        WHERE m.study=p_study AND m.owner_id=p_owner AND m.trial_id=plan.trial_id
         AND m.seal=plan.seal AND m.scope=plan.scope AND m.deadline=plan.deadline
         AND m.budget=wire->'budget'
         AND m.budget->>'version'='paired-budget-v1'
         AND m.budget->>'owner'=p_owner::text AND m.budget->>'study'=p_study::text
         AND m.budget->>'scope'=plan.scope AND m.budget->>'approval'=batch->>'approval'
         AND jsonb_array_length(m.budget->'items')=41
         AND jsonb_array_length(m.budget->'phases')=7
         AND (m.budget->>'research')::bigint BETWEEN 1
             AND (batch->>'research_nano')::bigint
         AND (m.budget->>'review')::bigint BETWEEN 1 AND (batch->>'review_nano')::bigint
         AND (m.budget->>'total')::bigint BETWEEN 1
             AND (m.budget->>'research')::bigint+(m.budget->>'review')::bigint
         AND ((plan.day_receipt IS NULL AND m.budget->'daily'='null'::jsonb)
          OR (plan.day_receipt IS NOT NULL
            AND m.budget#>>'{{daily,version}}'='controlled-day-v1'
            AND m.budget#>>'{{daily,receipt}}'=plan.day_receipt
            AND (m.budget#>>'{{daily,nano}}')::bigint BETWEEN 1 AND 9000000000000000
            AND plan.day_receipt NOT IN (plan.scope,batch->>'approval'))))
    THEN RAISE EXCEPTION 'Budget authority mismatch'; END IF;
    IF (wire->>'version'='paired-registration-v1' AND wire->>'trial'=plan.trial_id::text
        AND wire->>'scope'=plan.scope AND wire->>'deployment' ~ '^[0-9a-f]{{40}}$'
        AND batch->>'version'='serial-control-v1' AND batch->>'owner'=p_owner::text
        AND batch->>'quote'='{quote_key()}'
        AND rules->>'version'='paired-assessment-v1' AND rules->>'study'=p_study::text
        AND rules->>'quote'='{pricing()}'
        AND rules->>'max_per_sample'='{MAXIMUM}'
        AND (batch->>'closes')::timestamptz=plan.deadline
        AND seconds BETWEEN 1 AND 10800 AND born<=stamp
        AND plan.deadline<=born+((n+1)*seconds)*interval '1 second'
        AND n BETWEEN 1 AND 64 AND jsonb_array_length(wire->'targets')=n
        AND (batch->>'total_nano')::bigint=(batch->>'review_nano')::bigint
                                        +(batch->>'research_nano')::bigint)
        IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Invalid registration scope'; END IF;
    FOR j IN 0..n-1 LOOP
        part:=batch->'selections'->j; target:=wire->'targets'->j;
        IF (target->>'version'='paired-target-v1'
            AND part->>'sample'=target->>'sample'
            AND (part->>'sample')::uuid NOT IN (p_owner,p_study,plan.trial_id,
                  '00000000-0000-0000-0000-000000000000'::uuid)
            AND part->>'steam'=target->>'steam'
            AND (part->>'steam')::bigint BETWEEN 1 AND 4294967295
            AND part->>'target' ~ '^[a-f0-9]{{64}}$'
            AND part->>'unseen' ~ '^[a-f0-9]{{64}}$'
            AND part->>'evidence_rights' ~ '^[a-f0-9]{{64}}$')
            IS DISTINCT FROM true
        THEN RAISE EXCEPTION 'Invalid pending target'; END IF;
        ids:=array_append(ids,(part->>'sample')::uuid);
    END LOOP;
    IF (SELECT count(DISTINCT x) FROM unnest(ids) x)<>n
       OR wire#>'{{budget,samples}}' IS DISTINCT FROM to_jsonb(ids)
       OR (SELECT count(DISTINCT (s->>'steam')::bigint)
           FROM jsonb_array_elements(batch->'selections') s)<>n
       OR EXISTS (SELECT FROM gmi.evaluation_rosters WHERE samples && ids)
    THEN RAISE EXCEPTION 'Repeated registration'; END IF;
    INSERT INTO gmi.evaluation_rosters VALUES(p_study,p_owner,plan.trial_id,
        batch->>'approval',ids,(batch->>'research_nano')::bigint,
        (batch->>'review_nano')::bigint,born,plan.deadline,NULL,
        plan.day_receipt,wire->'budget');
    INSERT INTO gmi.evaluation_packets VALUES(p_study,stamp,p_packet);
    RETURN true;
END
$register$;
REVOKE ALL ON FUNCTION gmi.{REGISTER} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{REGISTER} TO gmi_auth_function_owner;
"""
