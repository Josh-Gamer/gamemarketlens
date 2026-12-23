"""SC153. A receipt for one comparison task in the existing experiment queue.

The receipt never grants a source turn. A polling client can neither renew
a lease nor approve, seal, retry or claim a task. No session secret or
material is copied out of its original protected records.
"""

from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair.experiment_admission import (
    TRANSFER_ACQUISITION_SECONDS,
)
from game_market_intel.storage.postgresql.cost_input_schema import OPERATOR_GUARD
from game_market_intel.storage.postgresql.evaluation_gateway import (
    _COMMON,
    _LEASE,
    _Route,
    authenticated,
)
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.evaluation_source_review import inventory

_ACCEPT = _Route("comparison_accept", f"{_LEASE},p_request text", "boolean", "")
_PROGRESS = _Route("comparison_progress", "p_task uuid,p_request text", "text", "")
_RESUME = _Route(
    "comparison_resume",
    "p_task uuid,p_bound text,p_agent uuid,p_request text",
    "jsonb",
    "",
)
ROUTES = (_ACCEPT, _PROGRESS, _RESUME)

_STORAGE = f"""
CREATE TABLE gmi.evaluation_comparison_tasks (
    ticket uuid PRIMARY KEY REFERENCES gmi.evaluation_tickets(ticket),
    head text NOT NULL CHECK(head ~ '^[0-9a-f]{{64}}$'),
    request_hash text NOT NULL UNIQUE CHECK(request_hash ~ '^[0-9a-f]{{64}}$'),
    worker uuid NOT NULL,
    generation bigint NOT NULL CHECK(generation>0),
    accepted timestamptz NOT NULL CHECK(isfinite(accepted)),
    session_deadline timestamptz NOT NULL CHECK(isfinite(session_deadline)),
    auth_until timestamptz NOT NULL
        CHECK(auth_until>accepted AND auth_until<=session_deadline),
    ready_at timestamptz,
    trigger_before timestamptz,
    picked_at timestamptz,
    resume_epoch bigint CHECK(resume_epoch>generation),
    CHECK((ready_at IS NULL AND trigger_before IS NULL AND picked_at IS NULL) OR
          (ready_at IS NOT NULL AND trigger_before IS NOT NULL
           AND ready_at>=accepted AND trigger_before>ready_at
           AND trigger_before<=auth_until AND (picked_at IS NULL OR
                (picked_at>=ready_at AND picked_at<trigger_before))))
);
{
    _protect(
        "evaluation_comparison_tasks", "resume_epoch,ready_at,trigger_before,picked_at"
    )
}
"""


def _target(*, progress: bool = False) -> str:
    active = "w.stopped_at IS NULL"
    if progress:
        active = """(w.stopped_at IS NULL OR EXISTS (
            SELECT FROM gmi.evaluation_entries mark
            JOIN gmi.evaluation_source_proposals z
              ON z.ticket=mark.ticket AND z.prior=mark.prior AND z.kind=mark.kind
            JOIN gmi.evaluation_source_endorsements y ON y.prior=z.prior
            WHERE mark.ticket=t.ticket AND mark.kind='strategy'
              AND mark.prior=e.head AND mark.evidence=z.proof
              AND y.approved BETWEEN z.proposed AND w.stopped_at
              AND y.accepted_tx<>z.issued_tx AND w.stopped_at<=mark.recorded))"""
    return (
        """
    SELECT w.sample,e.head INTO STRICT subject,original_head
      FROM gmi.evaluation_tickets t
      JOIN gmi.evaluation_rosters r USING(study)
      JOIN gmi.evaluation_source_windows w USING(study)
      JOIN gmi.evaluation_packets k USING(study)
      JOIN gmi.evaluation_entries e ON e.ticket=t.ticket
        AND e.kind='collection' AND e.position=0 AND e.prior=t.binding
      WHERE t.ticket=p_task AND t.study=p_study AND t.lane=2
        AND t.binding=p_bound AND t.stopped IS NULL AND r.owner_id=p_owner
        AND w.sample=r.samples[2] AND w.owner_id=p_owner AND w.trial_id=r.trial_id
        AND w.approval=r.approval AND w.activated_at IS NOT NULL
        AND """
        + active
        + """ AND w.deadline>=t.deadline
        AND jsonb_typeof(convert_from(k.packet,'UTF8')::jsonb
            #>'{continuation,lookup_retry,comparison}')='object';
    IF p_request IS NULL OR p_request !~ '^[0-9a-f]{64}$'
       OR gmi.evaluation_source_steps(subject) IS DISTINCT FROM ARRAY[54,55,56,57]
    THEN RAISE EXCEPTION 'Invalid comparison request'; END IF;
"""
    )


# One indivisible, four-page review turn. Before it enters the scheduler,
# only natural lease expiry permits takeover. Afterwards, only an intact
# projection under this exact fence and a closed turn permit a local replay.
_UNPROPOSED = """
    NOT EXISTS (SELECT FROM gmi.evaluation_source_proposals
                WHERE ticket=p_task AND kind='strategy')
"""
# A different, explicit sealing cursor. Never use a late collection request
# to take over a proposal which has since been reviewed and endorsed.
_ENDORSED = f"""
    p_request=encode(sha256(convert_to(
        '["comparison-seal-v1","'||a.request_hash||'"]','UTF8')),'hex')
    AND EXISTS (SELECT FROM gmi.evaluation_source_proposals z
        JOIN gmi.evaluation_source_endorsements y USING(prior)
        WHERE z.ticket=p_task AND z.prior=a.head AND z.kind='strategy'
          AND z.proposed>=a.accepted
          AND y.approved BETWEEN z.proposed AND clock_timestamp()
          AND y.accepted_tx<>z.issued_tx AND y.accepted_tx<>pg_current_xact_id()
          AND z.inventory=({inventory("subject", "original_head")}))
"""
_RECOVERABLE = f"""
    a.resume_epoch IS NULL AND (
        (l.fence=a.generation AND l.worker=a.worker)
        OR (l.fence=a.generation+1 AND l.worker<>a.worker)
    )
    AND NOT EXISTS (SELECT FROM gmi.source_turns WHERE operation_id=p_task
                    AND state IN ('waiting','running'))
    AND (
        (l.until_at<=clock_timestamp()
         AND NOT EXISTS (SELECT FROM gmi.source_turns WHERE operation_id=p_task)
         AND NOT EXISTS (SELECT FROM gmi.evaluation_source_plan WHERE sample=subject)
         AND NOT EXISTS (SELECT FROM gmi.evaluation_source_calls WHERE sample=subject)
         AND NOT EXISTS (SELECT FROM gmi.evaluation_projections WHERE sample=subject))
        OR EXISTS (
            SELECT FROM gmi.evaluation_projections d
            JOIN gmi.source_turns u ON u.operation_id=d.ticket
              AND u.owner_user_id=p_owner
              AND u.provider='steam' AND u.step='study-54' AND u.purpose='experiment'
              AND u.state='finished' AND u.finished_at BETWEEN a.accepted AND d.recorded
            WHERE d.ticket=p_task AND d.sample=subject AND d.prior=original_head
              AND d.worker=l.worker AND d.generation=l.fence AND d.slot=54
              AND d.recorded<=clock_timestamp() AND d.checksum=sha256(d.content)
              AND (SELECT array_agg(c.slot ORDER BY c.slot)=ARRAY[54,55,56,57]
                  AND bool_and(c.binding=d.binding AND x.permit IS NOT NULL
                      AND x.complete AND x.status=200 AND x.cost_nano=0
                      AND x.observed BETWEEN c.issued AND u.finished_at)
                  AND min(c.issued)>=u.granted_at
                  AND min(c.issued)+interval '{TRANSFER_ACQUISITION_SECONDS} seconds'
                      >clock_timestamp()
                  FROM gmi.evaluation_source_calls c
                  LEFT JOIN gmi.evaluation_source_results x USING(permit)
                  WHERE c.sample=subject)
        )
    )
"""


# Split independent observation from service pickup. Use the session digest
# already bound to the queue entry. No other session or task can be selected.
_FRESH = """
    a.ready_at IS NOT NULL AND a.picked_at IS NOT NULL
    AND a.picked_at BETWEEN a.ready_at AND clock_timestamp()
    AND clock_timestamp()<least(a.trigger_before,a.auth_until)
"""

_COLD = """
    SELECT a.ticket,a.request_hash,t.binding,w.sample,a.head,
           a.generation,a.ready_at,a.trigger_before,a.auth_until,
           a.session_deadline,q.session_id,q.credential_digest,q.session_policy
      INTO pending
      FROM gmi.evaluation_comparison_tasks a
      JOIN gmi.evaluation_tickets t USING(ticket)
      JOIN gmi.evaluation_rosters r USING(study)
      JOIN gmi.evaluation_plans p USING(study)
      JOIN gmi.evaluation_packets k USING(study)
      JOIN gmi.evaluation_source_windows w USING(study)
      JOIN gmi.model_queue q ON q.operation_id=a.ticket AND q.kind='experiment'
     WHERE t.study=p_study AND t.lane=2 AND t.stopped IS NULL
       AND p.seal=p_seal AND p.owner_id=p_owner AND r.owner_id=p_owner
       AND r.stopped IS NULL AND p.withdrawn IS NULL AND p.deadline>=t.deadline
       AND w.sample=r.samples[2] AND w.owner_id=p_owner AND w.approval=r.approval
       AND w.activated_at IS NOT NULL AND w.stopped_at IS NULL
       AND w.deadline>=t.deadline AND a.auth_until>clock_timestamp()
       AND q.owner_user_id=p_owner AND q.state='ready' AND q.deadline=t.deadline
       AND a.resume_epoch IS NULL AND a.picked_at IS NULL
       AND encode(sha256(k.packet),'hex')=p_seal
       AND convert_from(k.packet,'UTF8')::jsonb->>'deployment'=p_release
       AND gmi.evaluation_source_steps(w.sample)=ARRAY[54,55,56,57]
       AND gmi.evaluation_tip(t.ticket)=a.head
       AND gmi.evaluation_policy_active() IS TRUE
       AND gmi.designated_test_account(p_owner) IS TRUE
       AND gmi.private_research_member(p_owner,p.trial_id) IS TRUE
       AND NOT EXISTS (SELECT FROM gmi.evaluation_source_proposals z
                        WHERE z.ticket=a.ticket AND z.kind='strategy')
       AND NOT EXISTS (SELECT FROM gmi.evaluation_source_calls h
              LEFT JOIN gmi.evaluation_source_results x USING(permit)
              WHERE h.sample=w.sample AND (x.permit IS NULL OR NOT x.complete
                    OR x.status<>200 OR x.cost_nano<>0))
       AND EXISTS (SELECT FROM gmi.product_queue_control
                   WHERE singleton=1 AND accepting AND claiming)
       AND a.xmin<>pg_current_xact_id()::xid
"""
_ELIGIBLE = f"""
    SELECT FROM gmi.evaluation_comparison_tasks a
      JOIN gmi.evaluation_leases l USING(ticket)
      WHERE a.ticket=p_task AND {_RECOVERABLE}
"""


def _restart() -> str:
    return f"""
CREATE FUNCTION gmi.study_comparison_ready(
    p_owner uuid,p_study uuid,p_seal text,p_release text,p_task uuid,
    p_cursor text,p_generation bigint,p_trigger timestamptz)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $ready$
DECLARE
    p_request uuid:=p_task; pending record; subject uuid; original_head text;
    stamp timestamptz;
BEGIN
{OPERATOR_GUARD}
    IF current_setting('transaction_isolation')<>'read committed'
       OR p_trigger IS NULL OR NOT isfinite(p_trigger)
    THEN RAISE EXCEPTION 'Invalid observer trigger'; END IF;
{_COLD} FOR UPDATE OF a;
    IF NOT FOUND OR pending.ticket IS DISTINCT FROM p_task
       OR pending.request_hash IS DISTINCT FROM p_cursor
       OR pending.generation IS DISTINCT FROM p_generation
       OR pending.ready_at IS NOT NULL
    THEN RAISE EXCEPTION 'Unconfirmed comparison task'; END IF;
    subject:=pending.sample;
    original_head:=pending.head;
    IF NOT EXISTS ({_ELIGIBLE})
    THEN RAISE EXCEPTION 'Unconfirmed observation boundary'; END IF;
    stamp:=clock_timestamp();
    UPDATE gmi.evaluation_comparison_tasks
       SET ready_at=stamp,trigger_before=least(
            p_trigger,stamp+interval '15 seconds',auth_until)
     WHERE ticket=p_task AND ready_at IS NULL AND picked_at IS NULL
       AND stamp<least(p_trigger,auth_until);
    IF NOT FOUND THEN RAISE EXCEPTION 'Observer expired'; END IF;
    RETURN true;
END
$ready$;
REVOKE ALL ON FUNCTION gmi.study_comparison_ready(
    uuid,uuid,text,text,uuid,text,bigint,timestamptz) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.study_comparison_ready(
    uuid,uuid,text,text,uuid,text,bigint,timestamptz) TO gmi_operator_runtime;

CREATE FUNCTION gmi.study_comparison_wake(
    p_owner uuid,p_study uuid,p_seal text,p_release text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $wake$
DECLARE
    pending record; subject uuid; original_head text; p_task uuid;
    job gmi.product_jobs%ROWTYPE; stamp timestamptz; auth text;
BEGIN
    IF current_setting('transaction_isolation')<>'read committed'
       OR pg_current_xact_id_if_assigned() IS NOT NULL
    THEN RAISE EXCEPTION 'Independent comparison pickup required'; END IF;
    -- Poll committed readiness without contending with the observer. The
    -- conditional UPDATE below is the sole pickup for that exact signal.
{_COLD};
    IF NOT FOUND THEN RETURN NULL; END IF;
    IF pending.ready_at IS NULL THEN RETURN jsonb_build_object('waiting',true); END IF;
    p_task:=pending.ticket;
    subject:=pending.sample;
    original_head:=pending.head;
    IF pending.trigger_before<=clock_timestamp() OR NOT EXISTS ({_ELIGIBLE})
    THEN RETURN NULL; END IF;
    job.owner_user_id:=p_owner;
    job.session_id:=pending.session_id;
    job.credential_digest:=pending.credential_digest;
    job.session_policy:=pending.session_policy;
    job.session_deadline:=pending.session_deadline;
    auth:=gmi.product_job_authorization_state(job,false);
    IF auth IS NULL OR auth NOT IN ('authorized','verification_required')
    THEN RETURN NULL; END IF;
    stamp:=clock_timestamp();
    UPDATE gmi.evaluation_comparison_tasks SET picked_at=stamp
     WHERE ticket=p_task AND picked_at IS NULL AND ready_at<=stamp
       AND ready_at=pending.ready_at AND trigger_before=pending.trigger_before
       AND resume_epoch IS NULL AND request_hash=pending.request_hash
       AND stamp<least(trigger_before,auth_until)
       AND clock_timestamp()<least(trigger_before,auth_until);
    IF NOT FOUND THEN RETURN NULL; END IF;
    RETURN jsonb_build_object(
        'ticket',p_task,'cursor',pending.request_hash,'auth',auth,
        'session_id',job.session_id,'session_policy',job.session_policy,
        'credential_digest',encode(job.credential_digest,'hex'),
        'session_deadline',job.session_deadline,
        'session_idle_deadline',pending.auth_until,
        'trigger_before',pending.trigger_before);
END
$wake$;
REVOKE ALL ON FUNCTION gmi.study_comparison_wake(uuid,uuid,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.study_comparison_wake(uuid,uuid,text,text)
    TO gmi_authenticated_runtime;
"""


def _gateway(route: _Route, declarations: str, body: str) -> str:
    return f"""
CREATE FUNCTION gmi.study_{route.name}(p_owner uuid,p_study uuid,
    p_seal text,p_release text,{route.fields})
RETURNS {route.result} LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $comparison$
DECLARE
    subject uuid; original_head text;
    {declarations}
BEGIN
{body}
END
$comparison$;
REVOKE ALL ON FUNCTION gmi.{route.signature} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{route.signature} TO gmi_authenticated_runtime;
"""


# Locate only a receipt already bound to the authenticated session. A first
# visit can precede staging or enrollment. Never open a historical snapshot
# to discover whether a comparison exists. A hit still passes the full gate.
_SESSION_SETTING = "app.password_session_id"
_LOCATE = f"""
    IF p_task IS NULL AND p_request IS NULL THEN
        SELECT t.ticket,t.binding,a.request_hash INTO p_task,p_bound,p_request
          FROM gmi.evaluation_tickets t
          JOIN gmi.evaluation_comparison_tasks a USING(ticket)
          JOIN gmi.evaluation_plans p USING(study)
          JOIN gmi.model_queue q ON q.operation_id=t.ticket AND q.kind='experiment'
         WHERE t.study=p_study AND t.lane=2 AND t.stopped IS NULL
           AND p.owner_id=p_owner AND p.seal=p_seal AND q.owner_user_id=p_owner
           AND q.session_id=nullif(current_setting('{_SESSION_SETTING}',true),'')::uuid
           AND q.credential_digest=decode(nullif(current_setting(
               'app.password_credential_digest',true),''),'hex')
           AND q.session_policy=nullif(current_setting(
               'app.password_policy_version',true),'');
        IF NOT FOUND THEN RETURN 'absent'; END IF;
    ELSE
        SELECT binding INTO p_bound FROM gmi.evaluation_tickets
            WHERE study=p_study AND ticket=p_task AND lane=2;
    END IF;
"""


def gateway() -> str:
    accept = _gateway(
        _ACCEPT,
        "",
        f"""
{authenticated(_ACCEPT)}
    IF gmi.evaluation_fence({_COMMON}) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Inactive comparison worker'; END IF;
{_target()}
    IF original_head IS DISTINCT FROM p_head
        OR EXISTS (SELECT FROM gmi.evaluation_source_calls WHERE sample=subject)
        OR EXISTS (SELECT FROM gmi.evaluation_source_proposals
                   WHERE ticket=p_task AND kind='strategy')
    THEN RAISE EXCEPTION 'Comparison requires reconciliation'; END IF;
    INSERT INTO gmi.evaluation_comparison_tasks
        (ticket,head,request_hash,worker,generation,accepted,session_deadline,auth_until)
    SELECT p_task,p_head,p_request,p_agent,p_epoch,clock_timestamp(),
           current_setting('app.password_deadline')::timestamptz,
           least(t.deadline,s.idle_expires_at,s.absolute_expires_at,
                 current_setting('app.password_deadline')::timestamptz)
      FROM gmi.application_sessions s CROSS JOIN gmi.evaluation_tickets t
     WHERE s.session_id=current_setting('app.password_session_id')::uuid
       AND s.user_id=p_owner AND t.ticket=p_task;
    IF NOT FOUND THEN RAISE EXCEPTION 'No current session'; END IF;
    RETURN true;""",
    )
    progress = _gateway(
        _PROGRESS,
        "p_bound text; result text;",
        f"""
    IF pg_current_xact_id_if_assigned() IS NOT NULL
    THEN RAISE EXCEPTION 'Independent comparison read required'; END IF;
{authenticated(_PROGRESS, lookup=_LOCATE)}
{_target(progress=True)}
    IF gmi.evaluation_active(p_owner,p_task,p_bound) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Inactive comparison ticket'; END IF;
    SELECT CASE
        WHEN a.request_hash<>p_request OR a.head<>original_head THEN NULL
        WHEN mark.head IS NOT NULL AND y.approved IS NOT NULL
            AND mark.evidence=z.proof THEN 'sealed'
        WHEN gmi.evaluation_tip(p_task) IS DISTINCT FROM original_head THEN 'unknown'
        WHEN y.approved IS NOT NULL THEN 'approved'
        WHEN l.fence<coalesce(a.resume_epoch,a.generation) THEN 'unknown'
        WHEN {_UNPROPOSED} AND {_RECOVERABLE} THEN
            CASE WHEN {_FRESH} THEN 'resumable'
                 WHEN a.picked_at IS NULL AND a.auth_until>clock_timestamp()
                   AND (a.ready_at IS NULL OR a.trigger_before>clock_timestamp())
                    THEN 'observing'
                 ELSE 'unknown' END
        WHEN l.until_at<=clock_timestamp() THEN 'unknown'
        WHEN z.prior IS NOT NULL THEN 'proposed'
        ELSE 'running' END INTO result
      FROM gmi.evaluation_comparison_tasks a
      JOIN gmi.evaluation_leases l USING(ticket)
      LEFT JOIN gmi.evaluation_source_proposals z ON z.ticket=a.ticket
        AND z.kind='strategy' AND z.prior=a.head AND z.proposed>=a.accepted
      LEFT JOIN gmi.evaluation_source_endorsements y ON y.prior=z.prior
        AND y.approved>=z.proposed AND y.accepted_tx<>z.issued_tx
      LEFT JOIN gmi.evaluation_entries mark ON mark.ticket=a.ticket
        AND mark.kind='strategy' AND mark.prior=a.head
      WHERE a.ticket=p_task;
    IF NOT FOUND AND NOT EXISTS (SELECT FROM gmi.evaluation_comparison_tasks
                                  WHERE ticket=p_task)
       AND NOT EXISTS (SELECT FROM gmi.evaluation_source_calls WHERE sample=subject)
       AND NOT EXISTS (SELECT FROM gmi.evaluation_source_proposals
                       WHERE ticket=p_task AND kind='strategy')
       AND gmi.evaluation_tip(p_task)=original_head
    THEN RETURN 'ready'; END IF;
    IF result IS NULL THEN RAISE EXCEPTION 'Unconfirmed comparison'; END IF;
    RETURN result;""",
    )
    resume = _gateway(
        _RESUME,
        "previous bigint; next_lease jsonb; accepted_request text;",
        f"""
{authenticated(_RESUME)}
    IF gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Comparison unavailable'; END IF;
    PERFORM 1 FROM gmi.evaluation_tickets
        WHERE ticket=p_task AND binding=p_bound FOR UPDATE;
{_target()}
    IF gmi.evaluation_active(p_owner,p_task,p_bound) IS DISTINCT FROM true
       OR gmi.evaluation_tip(p_task) IS DISTINCT FROM original_head
    THEN RAISE EXCEPTION 'Comparison not active'; END IF;
    SELECT l.fence,a.request_hash INTO STRICT previous,accepted_request
        FROM gmi.evaluation_comparison_tasks a
        JOIN gmi.evaluation_leases l ON l.ticket=a.ticket
        WHERE a.ticket=p_task AND a.head=original_head
          AND a.worker<>p_agent AND a.xmin<>pg_current_xact_id()::xid
          AND a.auth_until>clock_timestamp()
          AND ((a.request_hash=p_request AND {_UNPROPOSED} AND {_FRESH})
               OR ({_ENDORSED}))
          AND {_RECOVERABLE}
        FOR UPDATE OF a,l;
    -- Only the completed projection branch can reach this with a live fence.
    -- All four permits are consumed. Invalidate that one fence atomically
    -- with a normal new claim and the single recovery marker.
    UPDATE gmi.evaluation_leases SET until_at=least(until_at,clock_timestamp())
        WHERE ticket=p_task AND fence=previous;
    IF NOT FOUND THEN RAISE EXCEPTION 'Changed comparison fence'; END IF;
    next_lease:=gmi.evaluation_claim(p_owner,p_task,p_bound,p_agent);
    IF (next_lease->>'fence')::bigint IS DISTINCT FROM previous+1
       OR next_lease->>'head' IS DISTINCT FROM original_head
    THEN RAISE EXCEPTION 'Changed comparison claim'; END IF;
    UPDATE gmi.evaluation_comparison_tasks SET resume_epoch=previous+1
        WHERE ticket=p_task AND head=original_head AND request_hash=accepted_request
          AND resume_epoch IS NULL AND clock_timestamp()<auth_until
          AND (p_request<>accepted_request OR clock_timestamp()<trigger_before);
    IF NOT FOUND THEN RAISE EXCEPTION 'Comparison already recovered'; END IF;
    RETURN next_lease;""",
    )
    return accept + progress + resume + _restart()


def install(c: Connection) -> None:
    c.exec_driver_sql(
        f"""SET LOCAL ROLE gmi_schema_owner;
{_STORAGE}
GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner;
SET LOCAL ROLE gmi_auth_function_owner;
{gateway()}
SET LOCAL ROLE gmi_schema_owner;
REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner;
RESET ROLE""",
        execution_options={"no_parameters": True},
    )
