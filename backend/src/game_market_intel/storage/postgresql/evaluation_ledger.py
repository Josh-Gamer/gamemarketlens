"""Internal accounting for the approved fixed-input comparison protocol.

Install only as part of a reviewed catalog. No grant, queue insertion,
authentication, model dispatch, settlement evidence or network access is
supplied by this generator. A separate custody command must bind every
one-use request after evaluating the recorded prefix. Runtime roles cannot
call these functions or read a ballot, confirmation or ledger row.
"""

from game_market_intel.research_reports.quality_pair.experiment_batch import (
    charges,
    output_caps,
)
from game_market_intel.research_reports.quality_review_manifest import POSTREVIEW_POLICY
from game_market_intel.storage.postgresql import evaluation_budget, evaluation_risk
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.quality_study_commands import CLAIM_SQL
from game_market_intel.storage.postgresql.quality_study_schema import CONSUME_HOLD


def _study(start: str, end: str) -> str:
    """Use the same three balances, checks and mutations as quality studies."""
    if CLAIM_SQL.count(start) != 1 or CLAIM_SQL.count(end) != 1:
        raise ValueError("Review the changed cost contract.")
    i = CLAIM_SQL.index(start)
    return CLAIM_SQL[i : CLAIM_SQL.index(end, i)]


def _prices() -> str:
    caps = output_caps()
    return ",\n".join(
        f"({i},{cap},{held}::bigint)"
        for i, (cap, held) in enumerate(zip(caps, charges(), strict=True), 1)
    )


def policy_guard() -> str:
    """Fixed active policy, separate from the synthetic ledger harness."""
    return f"""
CREATE FUNCTION gmi.evaluation_policy_active() RETURNS boolean
LANGUAGE sql SECURITY INVOKER VOLATILE SET search_path=pg_catalog AS $policy$
    SELECT EXISTS (SELECT FROM gmi.uniform_research_control c
              JOIN gmi.uniform_research_policies p USING(revision)
              WHERE c.enabled AND p.revision=39 AND p.sha256='{POSTREVIEW_POLICY}'
                AND p.sha256=encode(sha256(p.content),'hex')
                AND p.policy->>'audience'='all_admitted'
                AND (p.policy->>'expires_at' IS NULL
                    OR (p.policy->>'expires_at')::timestamptz>clock_timestamp()))
$policy$;
REVOKE ALL ON FUNCTION gmi.evaluation_policy_active() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.evaluation_policy_active() TO gmi_auth_function_owner;
"""


def definitions() -> str:
    return policy_guard() + transactions()


def transactions() -> str:
    slots = charges()
    reserve = _study(
        "    IF gmi.research_cost_availability",
        "    UPDATE gmi.quality_study_cases SET reserved_at",
    )
    confirm = _study(
        "        IF d IS DISTINCT FROM r.account_day",
        "        UPDATE gmi.quality_study_cases SET invoked_at",
    )
    return f"""
CREATE TABLE gmi.evaluation_rosters (
    study uuid PRIMARY KEY,
    owner_id uuid NOT NULL REFERENCES gmi.users(user_id),
    trial_id uuid NOT NULL REFERENCES gmi.research_trials(trial_id),
    approval text NOT NULL UNIQUE CHECK(approval ~ '^[a-f0-9]{{64}}$'),
    samples uuid[] NOT NULL CHECK(array_ndims(samples)=1 AND array_lower(samples,1)=1
        AND cardinality(samples) BETWEEN 1 AND 64
        AND array_position(samples,NULL) IS NULL),
    research bigint NOT NULL
        CHECK(research=cardinality(samples)*{sum(slots[:23])}::bigint),
    review bigint NOT NULL CHECK(review=cardinality(samples)*{sum(slots[23:])}::bigint),
    opens timestamptz NOT NULL CHECK(isfinite(opens)),
    deadline timestamptz NOT NULL CHECK(isfinite(deadline) AND deadline>opens
        AND deadline<=opens+(cardinality(samples)+1)*interval '3 hours'),
    stopped timestamptz CHECK(isfinite(stopped)),
    day_receipt text UNIQUE CHECK(day_receipt ~ '^[a-f0-9]{{64}}$'),
    budget jsonb CHECK(jsonb_typeof(budget)='object'),
    CHECK(day_receipt IS NULL OR budget IS NOT NULL)
);
{_protect("evaluation_rosters", "stopped")}
{evaluation_budget.definitions()}
CREATE TABLE gmi.evaluation_tickets (
    ticket uuid PRIMARY KEY,
    study uuid NOT NULL REFERENCES gmi.evaluation_rosters(study),
    -- Lane 1..N is serial research. Lane 0 covers both review rounds.
    lane integer NOT NULL CHECK(lane BETWEEN 0 AND 64),
    binding text NOT NULL UNIQUE CHECK(binding ~ '^[a-f0-9]{{64}}$'),
    opens timestamptz NOT NULL CHECK(isfinite(opens)),
    deadline timestamptz NOT NULL CHECK(isfinite(deadline) AND deadline>opens
        AND deadline<=opens+interval '3 hours'),
    stopped timestamptz CHECK(isfinite(stopped)),
    UNIQUE(study,lane)
);
{_protect("evaluation_tickets", "stopped")}
CREATE TABLE gmi.evaluation_positions (
    operation uuid PRIMARY KEY,
    ticket uuid NOT NULL REFERENCES gmi.evaluation_tickets(ticket),
    position integer NOT NULL CHECK(position BETWEEN 1 AND 1152),
    sample uuid NOT NULL REFERENCES gmi.evaluation_source_windows(sample),
    slot integer NOT NULL CHECK(slot BETWEEN 1 AND 41),
    pin text NOT NULL CHECK(pin ~ '^[a-f0-9]{{64}}$'),
    request text CHECK(request ~ '^[a-f0-9]{{64}}$'),
    UNIQUE(ticket,position), UNIQUE(sample,slot),
    CHECK(request IS NOT NULL OR slot IN (9,10,17,18,19,20,21,22,23,26,29,32)
          OR slot BETWEEN 33 AND 41)
);
{_protect("evaluation_positions")}
CREATE TABLE gmi.evaluation_holds (
    operation uuid PRIMARY KEY REFERENCES gmi.evaluation_positions(operation),
    account_day date NOT NULL,
    issued timestamptz NOT NULL CHECK(isfinite(issued)
        AND account_day=(issued AT TIME ZONE 'UTC')::date),
    reserved_session uuid NOT NULL,
    confirmation uuid NOT NULL UNIQUE,
    dispatched timestamptz CHECK(isfinite(dispatched) AND dispatched>=issued),
    response_id text UNIQUE CHECK(response_id ~ '^resp_[A-Za-z0-9_-]{{1,160}}$'),
    transition_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    CHECK(response_id IS NULL OR dispatched IS NOT NULL)
);
{_protect("evaluation_holds", "dispatched, response_id, transition_xid")}
CREATE TABLE gmi.evaluation_results (
    operation uuid PRIMARY KEY REFERENCES gmi.evaluation_positions(operation),
    state text NOT NULL CHECK(state IN ('answered','invalid','skipped','released')),
    consumed bigint NOT NULL CHECK(consumed>=0),
    recorded timestamptz NOT NULL CHECK(isfinite(recorded)),
    bill jsonb CHECK(jsonb_typeof(bill)='object' AND octet_length(bill::text)<=2048),
    evidence text NOT NULL CHECK(evidence ~ '^[a-f0-9]{{64}}$'),
    CHECK((state IN ('answered','invalid'))=(bill IS NOT NULL)),
    CHECK(bill IS NOT NULL OR consumed=0)
);
{_protect("evaluation_results")}
CREATE TABLE gmi.evaluation_postings (
    operation uuid NOT NULL REFERENCES gmi.evaluation_positions(operation),
    reason text NOT NULL CHECK(reason IN ('reserve','settle','release')),
    account_day date NOT NULL,
    held_change bigint NOT NULL,
    spent_change bigint NOT NULL,
    prior jsonb NOT NULL CHECK(jsonb_typeof(prior)='array'
         AND jsonb_array_length(prior)=3),
    balances jsonb NOT NULL CHECK(jsonb_typeof(balances)='array'
         AND jsonb_array_length(balances)=3),
    PRIMARY KEY(operation,reason)
);
{_protect("evaluation_postings")}

CREATE FUNCTION gmi.evaluation_balances(who uuid,d date) RETURNS jsonb
LANGUAGE sql SECURITY INVOKER STABLE STRICT SET search_path=pg_catalog AS $bal$
    SELECT jsonb_build_array(
      jsonb_build_array(o.held_units,o.spent_units,o.assessed_units,o.active_count),
      jsonb_build_array(c.held_units,c.spent_units,c.assessed_units,c.active_count),
      jsonb_build_array(coalesce((p.usage->>'held_units')::bigint,0),
          coalesce((p.usage->>'spent_units')::bigint,0),
          coalesce((p.usage->>'assessed_units')::bigint,0)))
    FROM gmi.research_cost_owners o CROSS JOIN gmi.research_cost_control c
    LEFT JOIN gmi.daily_product_days p ON p.owner_user_id=who AND p.day=d
    WHERE c.singleton=1 AND o.owner_user_id=who
$bal$;
REVOKE ALL ON FUNCTION gmi.evaluation_balances(uuid,date) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.evaluation_balances(uuid,date) TO gmi_auth_function_owner;

{evaluation_risk.definitions()}

CREATE FUNCTION gmi.evaluation_money(
    p_owner uuid,p_ticket uuid,p_binding text,p_op uuid,p_pin text,a text,b jsonb
) RETURNS boolean LANGUAGE plpgsql SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $ledger$
DECLARE
    v gmi.evaluation_positions%ROWTYPE; r gmi.evaluation_holds%ROWTYPE;
    w gmi.evaluation_tickets%ROWTYPE; t gmi.evaluation_rosters%ROWTYPE;
    stamp timestamptz; d date; due bigint; amount bigint:=0;
    cap integer; ver text; limits jsonb; sid uuid; n integer; i integer;
    before_post jsonb; after_post jsonb; delta bigint; moved int;
    reason text; final_state text; proof text; bill jsonb; rid text;
BEGIN
    IF a IS NULL OR a NOT IN ('reserve','dispatch','bind','settle','skip','release')
        OR b IS NULL OR jsonb_typeof(b)<>'object' OR octet_length(b::text)>4096
        OR gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Invalid accounting command'; END IF;
    SELECT * INTO STRICT w FROM gmi.evaluation_tickets
        WHERE ticket=p_ticket AND binding=p_binding FOR UPDATE;
    SELECT * INTO STRICT t FROM gmi.evaluation_rosters
        WHERE study=w.study AND owner_id=p_owner FOR UPDATE;
    -- Positions are insert-only. The ticket lock serializes their consumption.
    SELECT * INTO STRICT v FROM gmi.evaluation_positions
        WHERE operation=p_op AND ticket=p_ticket AND pin=p_pin;
    SELECT * INTO r FROM gmi.evaluation_holds WHERE operation=p_op FOR UPDATE;
    IF r.transition_xid=pg_current_xact_id()
    THEN RAISE EXCEPTION 'Previous transition has not committed'; END IF;
    stamp:=clock_timestamp(); d:=stamp::date; n:=cardinality(t.samples);
    SELECT q.output_cap,q.risk INTO STRICT cap,due FROM (VALUES
{_prices()}
    ) AS q(num,output_cap,risk) WHERE q.num=v.slot;

    IF EXISTS (SELECT FROM gmi.evaluation_results WHERE operation=p_op)
        OR w.opens<t.opens OR w.deadline>t.deadline OR w.lane>n
        OR (SELECT count(DISTINCT x) FROM unnest(t.samples) x)<>n
        OR (w.lane>0 AND (v.slot>23 OR v.position<>v.slot
            OR v.sample IS DISTINCT FROM t.samples[w.lane]))
        OR (w.lane=0 AND (v.slot<24 OR v.position>18*n
            OR v.sample IS DISTINCT FROM t.samples[1+((v.position-1)/9)%n]
            OR v.slot<>24+(v.position-1)%9+9*((v.position-1)/(9*n))))
        OR NOT EXISTS (SELECT FROM gmi.evaluation_source_windows s
            WHERE s.sample=v.sample AND s.study=w.study AND s.owner_id=p_owner
            AND s.approval=t.approval AND s.trial_id=t.trial_id)
    THEN RAISE EXCEPTION 'Wrong position or closed operation'; END IF;

    IF a IN ('reserve','dispatch','skip') THEN
        sid:=nullif(current_setting('app.password_session_id',true),'')::uuid;
        IF w.stopped IS NOT NULL OR t.stopped IS NOT NULL OR stamp<w.opens
           OR stamp>=w.deadline OR sid IS NULL
           OR gmi.password_business_guard(p_owner) IS DISTINCT FROM true
           OR gmi.designated_test_account(p_owner) IS DISTINCT FROM true
           OR gmi.private_research_member(p_owner,t.trial_id) IS DISTINCT FROM true
           OR gmi.evaluation_policy_active() IS DISTINCT FROM true
           OR NOT EXISTS(SELECT FROM gmi.product_queue_control WHERE singleton=1
               AND accepting AND claiming)
           OR NOT EXISTS(SELECT FROM gmi.model_queue WHERE kind='experiment'
               AND operation_id=p_ticket AND owner_user_id=p_owner AND session_id=sid
               AND credential_digest=decode(nullif(current_setting(
                   'app.password_credential_digest',true),''),'hex')
               AND session_policy=nullif(current_setting(
                   'app.password_policy_version',true),'')
               AND state='ready' AND deadline=w.deadline FOR UPDATE)
           OR EXISTS(SELECT FROM gmi.model_queue
               WHERE state IN ('ready','running','recovering')
               AND (kind<>'experiment' OR operation_id<>p_ticket))
           OR EXISTS(SELECT FROM gmi.product_jobs WHERE closed_at IS NULL)
           OR EXISTS(SELECT FROM gmi.source_turns WHERE state IN ('waiting','running'))
           OR EXISTS(SELECT FROM gmi.paired_report_cases WHERE stopped_at IS NULL
                OR (reserved_at IS NOT NULL AND released_at IS NULL
                    AND settled_at IS NULL))
           OR EXISTS(SELECT FROM gmi.quality_study_cases WHERE stopped_at IS NULL
                OR (reserved_at IS NOT NULL AND released_at IS NULL
                    AND settled_at IS NULL))
           OR EXISTS(SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL
                OR (reserved_at IS NOT NULL AND released_at IS NULL
                    AND settled_at IS NULL))
        THEN RAISE EXCEPTION 'Dispatch unavailable'; END IF;

        -- An empty, failed, released or uncertain prefix never advances.
        IF (SELECT count(*) FROM gmi.evaluation_positions prior
            JOIN gmi.evaluation_results x USING(operation)
            WHERE prior.ticket=p_ticket AND prior.position<v.position
            AND x.state IN ('answered','skipped'))<>v.position-1
          OR (SELECT count(*) FROM gmi.evaluation_tickets earlier
            JOIN gmi.evaluation_positions pp USING(ticket)
            JOIN gmi.evaluation_results x USING(operation)
            WHERE earlier.study=w.study AND earlier.lane>0
              AND (w.lane=0 OR earlier.lane<w.lane)
              AND x.state IN ('answered','skipped'))<>
                 23*(CASE WHEN w.lane=0 THEN n ELSE w.lane-1 END)
          OR EXISTS (SELECT FROM gmi.evaluation_holds h
            LEFT JOIN gmi.evaluation_results x USING(operation)
            WHERE x.operation IS NULL AND h.operation<>p_op)
        THEN RAISE EXCEPTION 'Incomplete or interrupted position'; END IF;

        IF a='skip' THEN
            IF v.request IS NOT NULL OR r.operation IS NOT NULL OR b<>'{{}}'
            THEN RAISE EXCEPTION 'Not an authorized skip'; END IF;
            INSERT INTO gmi.evaluation_results
                VALUES(p_op,'skipped',0,stamp,NULL,p_pin);
            RETURN true;
        END IF;
        SELECT active_version INTO STRICT ver FROM gmi.daily_product_control
            WHERE singleton=1;
        limits:=gmi.evaluation_limits(p_owner,w.study,d,ver);
        IF jsonb_typeof(limits->'risk_units') IS DISTINCT FROM 'number'
           OR gmi.evaluation_within(p_owner,w.study,v.sample,v.slot,due)
                IS DISTINCT FROM true
           OR v.request IS NULL OR b->>'request' IS DISTINCT FROM v.request
        THEN RAISE EXCEPTION 'Unbound request or allowance'; END IF;
        IF a='dispatch' THEN
            IF r.operation IS NULL OR r.dispatched IS NOT NULL
               OR r.reserved_session<>sid
               OR b<>jsonb_build_object('confirmation',r.confirmation,
                    'request',v.request)
            THEN RAISE EXCEPTION 'No confirmed reservation'; END IF;
{confirm}
            UPDATE gmi.evaluation_holds SET dispatched=stamp,
                transition_xid=pg_current_xact_id() WHERE operation=p_op;
            PERFORM gmi.evaluation_risk(p_owner,p_ticket,p_op,'dispatch',due);
            RETURN true;
        END IF;
        IF r.operation IS NOT NULL OR b<>jsonb_build_object('request',v.request)
        THEN RAISE EXCEPTION 'Duplicate or changed reservation'; END IF;
        before_post:=gmi.evaluation_balances(p_owner,d);
{reserve}
        INSERT INTO gmi.evaluation_holds
            VALUES(p_op,d,stamp,sid,gen_random_uuid(),NULL,NULL);
        PERFORM gmi.evaluation_risk(p_owner,p_ticket,p_op,'reserve',due);
        delta:=due; moved:=1; reason:='reserve';
    ELSE
        -- A stopped or expired grant still owns its earlier liabilities.
        -- An independently bound response may settle, never dispatch again.
        IF r.operation IS NULL THEN RAISE EXCEPTION 'No reservation'; END IF;
        d:=r.account_day;
        rid:=b->>'response_id';
        IF a='bind' THEN
            IF r.dispatched IS NULL OR r.response_id IS NOT NULL OR rid IS NULL
               OR b<>jsonb_build_object('response_id',rid,'request',v.request)
               OR EXISTS(SELECT FROM gmi.paired_report_cases WHERE response_id=rid)
            THEN RAISE EXCEPTION 'Unbound or duplicate response'; END IF;
            UPDATE gmi.evaluation_holds SET response_id=rid,
                transition_xid=pg_current_xact_id() WHERE operation=p_op;
            RETURN true;
        END IF;
        IF a='release' THEN
            IF r.dispatched IS NOT NULL OR b<>'{{}}' OR
                (t.stopped IS NULL AND w.stopped IS NULL AND stamp<w.deadline)
            THEN RAISE EXCEPTION 'Cannot prove an unsent stopped operation'; END IF;
            reason:='release'; final_state:='released'; proof:=p_pin;
        ELSE
            final_state:=b->>'state'; proof:=b->>'evidence'; bill:=b->'bill';
            IF r.response_id IS NULL OR r.response_id IS DISTINCT FROM rid
                OR final_state IS NULL OR final_state NOT IN ('answered','invalid')
                OR proof IS NULL OR jsonb_typeof(bill) IS DISTINCT FROM 'object'
                OR b<>jsonb_build_object('response_id',rid,'request',v.request,
                     'state',final_state,'evidence',proof,'bill',bill)
            THEN RAISE EXCEPTION 'Unverified receipt'; END IF;
            amount:=gmi.paired_report_charge(bill,cap);
            IF amount IS NULL OR amount<0 OR amount>due
            THEN RAISE EXCEPTION 'Unverified amount'; END IF;
            reason:='settle';
        END IF;
        before_post:=gmi.evaluation_balances(p_owner,d);
{CONSUME_HOLD}
        INSERT INTO gmi.evaluation_results
            VALUES(p_op,final_state,amount,stamp,bill,proof);
        delta:=-due; moved:=-1;
    END IF;
    after_post:=gmi.evaluation_balances(p_owner,d);
    FOR i IN 0..2 LOOP
        IF (after_post->i->>0)::bigint IS DISTINCT FROM
              (before_post->i->>0)::bigint+delta
           OR (after_post->i->>1)::bigint IS DISTINCT FROM
              (before_post->i->>1)::bigint+amount
           OR (after_post->i->>2)::bigint IS DISTINCT FROM
              (before_post->i->>2)::bigint
           OR (i<2 AND (after_post->i->>3)::bigint IS DISTINCT FROM
              (before_post->i->>3)::bigint+moved)
        THEN RAISE EXCEPTION 'Budget readback differs'; END IF;
    END LOOP;
    INSERT INTO gmi.evaluation_postings
        VALUES(p_op,reason,d,delta,amount,before_post,after_post);
    RETURN true;
END
$ledger$;
REVOKE ALL ON FUNCTION gmi.evaluation_money(
    uuid,uuid,text,uuid,text,text,jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.evaluation_money(
    uuid,uuid,text,uuid,text,text,jsonb) TO gmi_auth_function_owner;
"""
