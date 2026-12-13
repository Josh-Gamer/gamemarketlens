"""One independently allowed research or panel ticket at a time.

Internal functions only. The trusted service must restore the approved packet,
verify the complete prior custody, source and model headroom and derive the
lookup or panel binding before issuing this transaction. The lane occupies
the same model queue as ordinary work, without opening its public API.
"""

from game_market_intel.research_reports.quality_pair.experiment_batch import (
    charges,
    source_limits,
)

HEADROOM = "evaluation_headroom(uuid,uuid,integer,bigint,uuid,uuid)"


def _headroom() -> str:
    limits = ",\n".join(
        f"('{name}',{len(amounts)},{sum(amounts)}::bigint)"
        for name, amounts in source_limits().items()
    )
    return f"""
CREATE FUNCTION gmi.evaluation_headroom(
    who uuid,trial uuid,remaining integer,exposure bigint,subject uuid,study_id uuid
) RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $capacity$
DECLARE
    d date:=clock_timestamp()::date;
    limits jsonb; ver text; spec record; spent bigint;
    allowance gmi.research_trial_sources%ROWTYPE;
BEGIN
    IF remaining IS NULL OR remaining NOT BETWEEN 0 AND 64
       OR exposure IS NULL OR exposure<=0 OR who IS NULL OR trial IS NULL
       OR NOT EXISTS (SELECT FROM gmi.research_cost_owners
            WHERE owner_user_id=who AND eligible AND (limit_units IS NULL
              OR limit_units-held_units-spent_units-assessed_units>=exposure))
       OR NOT EXISTS (SELECT FROM gmi.research_cost_control
            WHERE singleton=1 AND enabled AND (limit_units IS NULL
              OR limit_units-held_units-spent_units-assessed_units>=exposure))
    THEN RETURN false; END IF;
    SELECT active_version INTO STRICT ver FROM gmi.daily_product_control
        WHERE singleton=1;
    limits:=gmi.evaluation_limits(who,study_id,d,ver);
    SELECT (usage->>'held_units')::bigint+(usage->>'spent_units')::bigint
        +coalesce((usage->>'assessed_units')::bigint,0) INTO spent
        FROM gmi.daily_product_days WHERE owner_user_id=who AND day=d;
    IF NOT FOUND THEN spent:=0; END IF;
    IF spent IS NULL OR spent<0
       OR jsonb_typeof(limits->'risk_units') IS DISTINCT FROM 'number'
       OR (limits->>'risk_units')::bigint-exposure<spent
    THEN RETURN false; END IF;
    IF remaining=0 THEN RETURN subject IS NULL; END IF;
    IF subject IS NULL THEN RETURN false; END IF;
    FOR spec IN SELECT * FROM (VALUES
{limits}
    ) AS s(name,calls,bytes) ORDER BY s.name LOOP
        SELECT * INTO STRICT allowance FROM gmi.research_trial_sources
            WHERE trial_id=trial AND provider=spec.name FOR UPDATE;
        IF (allowance.request_limit-allowance.requests_occupied>=remaining*spec.calls
            AND allowance.byte_limit-allowance.bytes_occupied>=remaining*spec.bytes
            AND allowance.permission_snapshot @>
                '{{"overage_exposure":false,"incremental_spend_ceiling":0}}')
                IS DISTINCT FROM true
            OR gmi.source_provider_unknown(trial,spec.name,subject)
                IS DISTINCT FROM false
        THEN RETURN false; END IF;
    END LOOP;
    RETURN true;
END
$capacity$;
REVOKE ALL ON FUNCTION gmi.{HEADROOM} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{HEADROOM} TO gmi_auth_function_owner;
"""


ENTER = "evaluation_enter(uuid,uuid,text,uuid,uuid,text,timestamptz)"
ACTIVE = "evaluation_active(uuid,uuid,text)"


def definitions() -> str:
    return (
        _headroom()
        + f"""
CREATE FUNCTION gmi.evaluation_active(who uuid,task uuid,bound text)
RETURNS boolean LANGUAGE sql SECURITY INVOKER VOLATILE
SET search_path=pg_catalog,gmi,pg_temp AS $active$
    SELECT EXISTS (
        SELECT FROM gmi.evaluation_tickets t
        JOIN gmi.evaluation_rosters r USING(study)
        JOIN gmi.evaluation_plans p USING(study)
        JOIN gmi.evaluation_decisions d ON d.study=t.study AND d.lane=t.lane
        JOIN gmi.model_queue q ON q.kind='experiment' AND q.operation_id=t.ticket
        WHERE t.ticket=task AND t.binding=bound AND t.stopped IS NULL
          AND p.withdrawn IS NULL AND r.stopped IS NULL
          AND r.owner_id=who AND p.owner_id=who AND q.owner_user_id=who
          AND who=nullif(current_setting('app.current_user_id',true),'')::uuid
          AND q.state='ready' AND q.deadline=t.deadline
          AND q.session_id=nullif(current_setting(
              'app.password_session_id',true),'')::uuid
          AND q.credential_digest=decode(nullif(current_setting(
              'app.password_credential_digest',true),''),'hex')
          AND q.session_policy=nullif(current_setting(
              'app.password_policy_version',true),'')
          AND clock_timestamp()>=t.opens AND clock_timestamp()<t.deadline
          AND gmi.password_business_guard(who) IS TRUE
          AND gmi.designated_test_account(who) IS TRUE
          AND gmi.private_research_member(who,p.trial_id) IS TRUE
          AND gmi.evaluation_policy_active() IS TRUE
          AND EXISTS (SELECT FROM gmi.product_queue_control
              WHERE singleton=1 AND accepting AND claiming))
$active$;
REVOKE ALL ON FUNCTION gmi.{ACTIVE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{ACTIVE} TO gmi_auth_function_owner;

CREATE FUNCTION gmi.evaluation_enter(
    who uuid,study_id uuid,expected text,permission uuid,task uuid,bound text,
    started timestamptz
) RETURNS timestamptz LANGUAGE plpgsql VOLATILE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $enter$
DECLARE
    plan gmi.evaluation_plans%ROWTYPE;
    roster gmi.evaluation_rosters%ROWTYPE;
    approved gmi.evaluation_decisions%ROWTYPE;
    packet jsonb;
    n integer; k integer; stamp timestamptz; finish timestamptz; cap interval;
BEGIN
    IF current_setting('transaction_isolation') <> 'read committed'
       OR gmi.lock_daily_product_execution(who) IS DISTINCT FROM true
       OR gmi.password_business_guard(who) IS DISTINCT FROM true
       OR gmi.designated_test_account(who) IS DISTINCT FROM true
       OR gmi.evaluation_policy_active() IS DISTINCT FROM true
       OR task IS NULL OR task='00000000-0000-0000-0000-000000000000'::uuid
       OR started IS NULL OR NOT isfinite(started)
    THEN RAISE EXCEPTION 'Unavailable ticket'; END IF;
    SELECT * INTO STRICT plan FROM gmi.evaluation_plans WHERE study=study_id
        AND seal=expected AND owner_id=who AND withdrawn IS NULL FOR UPDATE;
    SELECT * INTO STRICT roster FROM gmi.evaluation_rosters WHERE study=study_id
        AND owner_id=who AND trial_id=plan.trial_id AND stopped IS NULL FOR UPDATE;
    SELECT * INTO STRICT approved FROM gmi.evaluation_decisions
        WHERE study=study_id AND request_id=permission AND lane>=0;
    SELECT convert_from(e.packet,'UTF8')::jsonb INTO STRICT packet
        FROM gmi.evaluation_packets e WHERE e.study=study_id
        AND encode(sha256(e.packet),'hex')=expected;
    cap:=((packet->'order'->'rules'->>'max_seconds')::integer)*interval '1 second';
    n:=cardinality(roster.samples);
    k:=approved.lane;
    finish:=least(plan.deadline, started+cap);
    IF k>0 THEN finish:=least(finish,roster.opens+n*cap); END IF;
    stamp:=clock_timestamp();
    IF started<approved.decided OR started>stamp OR stamp>=finish OR k>n
       OR gmi.private_research_member(who,roster.trial_id) IS DISTINCT FROM true
       OR gmi.research_cost_availability(who) IS DISTINCT FROM 'available'
       OR gmi.model_risk_availability(who,
           CASE WHEN k=0 THEN {max(charges()[23:])} ELSE {max(charges())} END)
              IS DISTINCT FROM 'available'
       OR NOT EXISTS (SELECT FROM gmi.product_queue_control
                WHERE singleton=1 AND accepting AND claiming)
       OR EXISTS (SELECT FROM gmi.evaluation_tickets WHERE stopped IS NULL)
       OR EXISTS (SELECT FROM gmi.evaluation_holds
            LEFT JOIN gmi.evaluation_results x USING(operation)
            WHERE x.operation IS NULL)
       OR EXISTS (SELECT FROM gmi.model_queue
            WHERE state IN ('waiting','ready','running','recovering'))
       OR EXISTS (SELECT FROM gmi.product_jobs WHERE closed_at IS NULL)
       OR EXISTS (SELECT FROM gmi.source_turns WHERE state IN ('waiting','running'))
       OR EXISTS (SELECT FROM gmi.paired_report_cases WHERE stopped_at IS NULL
            OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
       OR EXISTS (SELECT FROM gmi.quality_study_cases WHERE stopped_at IS NULL
            OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
       OR EXISTS (SELECT FROM gmi.paired_followup_cases WHERE stopped_at IS NULL
            OR (reserved_at IS NOT NULL AND released_at IS NULL AND settled_at IS NULL))
       OR EXISTS (SELECT FROM gmi.evaluation_tickets t WHERE t.study=study_id
            AND t.stopped>started)
    THEN RAISE EXCEPTION 'Study unavailable'; END IF;
    -- Check each balance independently, including the remaining research
    -- and the complete review ceiling. This does not reserve or debit quota.
    IF roster.budget IS NULL OR roster.budget IS DISTINCT FROM packet->'budget'
       OR gmi.evaluation_within(who,study_id,roster.samples[greatest(k,1)],
           CASE WHEN k=0 THEN 24 ELSE 1 END,
           CASE WHEN k=0 THEN {charges()[23]} ELSE {charges()[0]} END)
           IS DISTINCT FROM true
       OR gmi.evaluation_headroom(who,plan.trial_id,
           CASE WHEN k=0 THEN 0 ELSE n-k+1 END,
           roster.review+CASE WHEN k=0 THEN 0 ELSE roster.research/n*(n-k+1) END,
           roster.samples[k],study_id) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Insufficient study coverage'; END IF;
    INSERT INTO gmi.evaluation_tickets VALUES(
        task,study_id,k,bound,started,finish,NULL);
    PERFORM gmi.evaluation_risk(who,task,NULL,'admit',
        roster.review+CASE WHEN k=0 THEN 0 ELSE roster.research/n*(n-k+1) END);
    INSERT INTO gmi.model_queue(kind,operation_id,owner_user_id,session_id,
        credential_digest,session_policy,state,deadline)
        VALUES('experiment',task,who,
            nullif(current_setting('app.password_session_id',true),'')::uuid,
            decode(nullif(current_setting('app.password_credential_digest',true),
                ''),'hex'),
            nullif(current_setting('app.password_policy_version',true),''),
            'ready',finish);
    IF k>0 THEN
        INSERT INTO gmi.evaluation_source_windows VALUES(roster.samples[k],
            study_id,who,roster.trial_id,roster.approval,
            packet->'order'->'selections'->(k-1)->>'target',
            started,finish,stamp,NULL);
    END IF;
    IF gmi.evaluation_active(who,task,bound) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Ticket not active'; END IF;
    RETURN finish;
END
$enter$;
REVOKE ALL ON FUNCTION gmi.{ENTER} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{ENTER} TO gmi_auth_function_owner;
"""
    )
