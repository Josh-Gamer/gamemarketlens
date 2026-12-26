"""Closed SQL for a separately admitted, two-game R2 panel.

Neither existing catalog installation nor a panel checkpoint grants work.
Independent admission must first verify both sealed research lanes, the R2
protocol and the history pin (including the separate unresolved liability).
The gate is empty on installation. Only an authenticated, fenced acceptance
can leave a receipt. Polling never claims a lease or dispatches a ballot.
"""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.evaluation_gateway import (
    _COMMON,
    _LEASE,
    _Route,
    authenticated,
)
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect

_ACCEPT = _Route(
    "panel_accept",
    f"{_LEASE},p_idle timestamptz,p_history text,p_deadline timestamptz",
    "boolean",
    "",
)
_STATUS = _Route(
    "panel_status",
    "p_task uuid,p_bound text,p_head text,p_history text,p_deadline timestamptz",
    "text",
    "",
    late=True,
)
ROUTES = (_ACCEPT, _STATUS)
WAKE = "study_panel_wake(uuid,uuid,text,text)"

# Enrollment is separate from the study mandate, operator decision and HTTP
# start. The ticket binding includes the actual opening time, so the receipt
# pins that value at acceptance rather than predicting it during enrollment.
STORAGE = f"""
CREATE TABLE gmi.evaluation_panel_r2 (
    singleton integer PRIMARY KEY DEFAULT 1 CHECK(singleton=1),
    study uuid NOT NULL UNIQUE REFERENCES gmi.evaluation_mandates(study),
    owner_id uuid NOT NULL REFERENCES gmi.users(user_id),
    ticket uuid NOT NULL UNIQUE CHECK(ticket<>'00000000-0000-0000-0000-000000000000'),
    seal text NOT NULL CHECK(seal ~ '^[a-f0-9]{{64}}$'),
    release text NOT NULL CHECK(release ~ '^[a-f0-9]{{40}}$'),
    approval text NOT NULL CHECK(approval ~ '^[a-f0-9]{{64}}$'),
    protocol_hash text NOT NULL CHECK(protocol_hash ~ '^[a-f0-9]{{64}}$'),
    history_pin text NOT NULL CHECK(history_pin ~ '^[a-f0-9]{{64}}$'),
    old_study uuid NOT NULL REFERENCES gmi.evaluation_mandates(study),
    old_task uuid NOT NULL REFERENCES gmi.evaluation_tickets(ticket),
    projection_pin text NOT NULL CHECK(projection_pin ~ '^[a-f0-9]{{64}}$'),
    ledger_pin text NOT NULL CHECK(ledger_pin ~ '^[a-f0-9]{{64}}$'),
    research_paid bigint NOT NULL CHECK(research_paid>0),
    CHECK(ledger_pin<>repeat('0',64) AND ledger_pin<>history_pin
          AND ledger_pin<>projection_pin),
    CHECK(old_study<>study AND old_task<>ticket AND projection_pin<>history_pin
          AND projection_pin<>repeat('0',64)),
    deadline timestamptz NOT NULL CHECK(isfinite(deadline)),
    CHECK(protocol_hash<>history_pin AND protocol_hash<>repeat('0',64)
          AND history_pin<>repeat('0',64))
);
ALTER TABLE gmi.evaluation_panel_r2 ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.evaluation_panel_r2 FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.evaluation_panel_r2 FROM PUBLIC;
GRANT SELECT ON gmi.evaluation_panel_r2 TO gmi_auth_function_owner;
CREATE POLICY evaluation_panel_r2_read ON gmi.evaluation_panel_r2
    FOR SELECT TO gmi_auth_function_owner USING (true);
CREATE POLICY evaluation_panel_r2_enroll ON gmi.evaluation_panel_r2
    FOR INSERT TO gmi_schema_owner WITH CHECK (true);
CREATE TABLE gmi.evaluation_panel_starts (
    ticket uuid PRIMARY KEY REFERENCES gmi.evaluation_panel_r2(ticket)
        REFERENCES gmi.evaluation_tickets(ticket),
    binding text NOT NULL REFERENCES gmi.evaluation_tickets(binding),
    checkpoint text NOT NULL REFERENCES gmi.evaluation_entries(head),
    protocol_hash text NOT NULL,
    history_pin text NOT NULL,
    worker uuid NOT NULL,
    generation bigint NOT NULL CHECK(generation>0),
    session_pin bytea NOT NULL CHECK(octet_length(session_pin)=32),
    session_deadline timestamptz NOT NULL CHECK(isfinite(session_deadline)),
    idle_deadline timestamptz NOT NULL CHECK(idle_deadline<=session_deadline),
    accepted timestamptz NOT NULL CHECK(isfinite(accepted)),
    auth_until timestamptz NOT NULL
        CHECK(accepted<auth_until AND auth_until<=idle_deadline)
);
{_protect("evaluation_panel_starts")}
"""

# Recheck the queue identity without storing a second session credential.
_SESSION = """sha256(uuid_send(q.session_id)||q.credential_digest||
                convert_to(q.session_policy,'UTF8'))"""

_TARGET = """
    FROM gmi.evaluation_panel_r2 g
    JOIN gmi.evaluation_tickets t ON t.ticket=g.ticket AND t.study=g.study
    JOIN gmi.evaluation_plans p ON p.study=t.study AND p.owner_id=g.owner_id
    JOIN gmi.evaluation_rosters r ON r.study=t.study AND r.owner_id=g.owner_id
    JOIN gmi.evaluation_mandates m ON m.study=t.study AND m.owner_id=g.owner_id
    JOIN gmi.evaluation_packets k ON k.study=t.study
    JOIN gmi.evaluation_decisions d ON d.study=t.study AND d.lane=0
    JOIN gmi.evaluation_leases l ON l.ticket=t.ticket
    JOIN gmi.evaluation_entries e ON e.ticket=t.ticket AND e.seq=1
    JOIN gmi.model_queue q ON q.kind='experiment' AND q.operation_id=t.ticket
    JOIN gmi.application_sessions s ON s.session_id=q.session_id
        AND s.user_id=q.owner_user_id
    LEFT JOIN gmi.evaluation_panel_starts a ON a.ticket=t.ticket
    WHERE g.owner_id=p_owner AND g.study=p_study AND g.seal=p_seal
      AND g.release=p_release AND p.seal=g.seal AND p.seal=m.seal
      AND p.trial_id=r.trial_id AND p.trial_id=m.trial_id AND p.scope=m.scope
      AND m.budget=r.budget AND p.day_receipt IS NOT DISTINCT FROM r.day_receipt
      AND p.deadline=m.deadline AND r.deadline=p.deadline AND t.deadline<=p.deadline
      AND t.deadline<=g.deadline
      AND g.approval=r.approval AND cardinality(r.samples)=2
      AND encode(sha256(k.packet),'hex')=g.seal
      AND convert_from(k.packet,'UTF8')::jsonb->>'deployment'=g.release
      AND convert_from(k.packet,'UTF8')::jsonb#>>'{order,rules,review_protocol}'
            =g.protocol_hash
      AND t.lane=0 AND d.decided<=t.opens AND r.opens<=t.opens
      AND (SELECT count(*) FROM gmi.evaluation_tickets prior
           WHERE prior.study=t.study AND prior.lane IN (1,2)
             AND prior.stopped<=t.opens)=2
      AND e.kind='panel' AND e.position=0 AND e.prior=t.binding
      AND e.evidence=t.binding AND e.recorded BETWEEN t.opens AND clock_timestamp()
      AND q.owner_user_id=p_owner AND q.deadline=t.deadline
      AND s.revoked_at IS NULL AND s.session_token_hash=q.credential_digest
      AND gmi.designated_test_account(p_owner) IS TRUE
      AND gmi.private_research_member(p_owner,p.trial_id) IS TRUE
      AND gmi.evaluation_policy_active() IS TRUE
"""

_BOUND = """
    g.history_pin=p_history AND g.deadline=p_deadline
    AND t.ticket=p_task AND t.binding=p_bound AND e.head=p_head
    AND q.session_id=current_setting('app.password_session_id')::uuid
    AND q.credential_digest=decode(current_setting(
        'app.password_credential_digest'),'hex')
    AND q.session_policy=current_setting('app.password_policy_version')
    AND s.absolute_expires_at=current_setting('app.password_deadline')::timestamptz
"""
_ACTIVE = """
    p.withdrawn IS NULL AND r.stopped IS NULL AND t.stopped IS NULL
    AND q.state='ready' AND q.finished_at IS NULL
    AND clock_timestamp()<least(g.deadline,t.deadline,
        s.idle_expires_at,s.absolute_expires_at)
    AND EXISTS (SELECT FROM gmi.product_queue_control
                WHERE singleton=1 AND accepting AND claiming)
"""
_INTACT = f"""
    a.binding=t.binding AND a.checkpoint=e.head AND a.accepted>=e.recorded
    AND a.protocol_hash=g.protocol_hash AND a.history_pin=g.history_pin
    AND a.session_pin={_SESSION}
    AND a.session_deadline=s.absolute_expires_at
    AND a.auth_until=least(g.deadline,t.deadline,a.idle_deadline)
    AND a.accepted<=clock_timestamp()
    AND (l.fence>a.generation OR (l.fence=a.generation AND l.worker=a.worker))
"""
_EMPTY = """
    NOT EXISTS (SELECT FROM gmi.evaluation_positions WHERE ticket=t.ticket)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_entries
                    WHERE ticket=t.ticket AND seq>1)
"""
_FRESH = """
    IF current_setting('transaction_isolation')<>'read committed'
       OR pg_current_xact_id_if_assigned() IS NOT NULL
    THEN RAISE EXCEPTION 'Independent panel transaction required'; END IF;
"""


def _accept() -> str:
    return f"""
{authenticated(_ACCEPT)}
    IF p_idle IS NULL OR NOT isfinite(p_idle)
       OR gmi.evaluation_fence({_COMMON}) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Inactive panel worker'; END IF;
    INSERT INTO gmi.evaluation_panel_starts (
        ticket,binding,checkpoint,protocol_hash,history_pin,worker,generation,
        session_pin,session_deadline,idle_deadline,accepted,auth_until)
    SELECT t.ticket,t.binding,e.head,g.protocol_hash,g.history_pin,p_agent,p_epoch,
           {_SESSION},s.absolute_expires_at,p_idle,clock_timestamp(),
           least(g.deadline,t.deadline,p_idle)
    {_TARGET}
      AND {_BOUND}
      AND a.ticket IS NULL AND {_EMPTY}
      AND {_ACTIVE}
      AND p_idle<=least(s.idle_expires_at,s.absolute_expires_at)
      AND l.worker=p_agent AND l.fence=p_epoch AND l.until_at>clock_timestamp()
      AND e.generation<=l.fence AND (e.generation<l.fence OR e.worker=l.worker);
    IF NOT FOUND OR NOT EXISTS (
        SELECT FROM gmi.evaluation_panel_starts a
        JOIN gmi.evaluation_leases l USING(ticket)
        WHERE a.ticket=p_task AND clock_timestamp()<least(a.auth_until,l.until_at))
    THEN RAISE EXCEPTION 'Unavailable panel acceptance'; END IF;
    RETURN true;"""


# Only the private queue consumer may restore proof. The session guard can
# wait for a lock. Re-read eligibility afterwards in a fresh statement.
_PENDING = f"""
    SELECT t.ticket,a.checkpoint,a.accepted,a.auth_until,l.until_at,
           q.session_id,q.session_policy,q.credential_digest,
           a.session_deadline,a.idle_deadline,t.binding,g.approval,
           g.protocol_hash,g.history_pin,g.deadline AS registered_deadline,
           t.deadline AS ticket_deadline INTO pending
    {_TARGET}
      AND {_ACTIVE}
      AND {_INTACT}
      AND a.auth_until<=s.idle_expires_at AND clock_timestamp()<a.auth_until;
"""


def _wake() -> str:
    return f"""
    IF nullif(current_setting('app.current_user_id',true),'') IS NOT NULL
       OR nullif(current_setting('app.password_session_id',true),'') IS NOT NULL
    THEN RAISE EXCEPTION 'Dedicated panel reader required'; END IF;
{_PENDING}
    IF NOT FOUND THEN RETURN NULL; END IF;
    job.owner_user_id:=p_owner;
    job.session_id:=pending.session_id;
    job.session_policy:=pending.session_policy;
    job.credential_digest:=pending.credential_digest;
    job.session_deadline:=pending.session_deadline;
    auth:=gmi.product_job_authorization_state(job,false);
    IF auth IS NULL OR auth NOT IN ('authorized','verification_required')
    THEN RETURN NULL; END IF;
{_PENDING}
    IF NOT FOUND OR pending.session_id IS DISTINCT FROM job.session_id
       OR pending.session_policy IS DISTINCT FROM job.session_policy
       OR pending.credential_digest IS DISTINCT FROM job.credential_digest
       OR pending.session_deadline IS DISTINCT FROM job.session_deadline
       OR clock_timestamp()>=pending.auth_until
    THEN RETURN NULL; END IF;
    RETURN jsonb_build_object(
        'owner',p_owner,'study',p_study,'release',p_release,'seal',p_seal,
        'approval',pending.approval,'history_pin',pending.history_pin,
        'protocol_hash',pending.protocol_hash,'binding',pending.binding,
        'ticket',pending.ticket,'checkpoint',pending.checkpoint,
        'registered_deadline',pending.registered_deadline,
        'ticket_deadline',pending.ticket_deadline,
        'accepted',pending.accepted,'until',pending.auth_until,
        'session_id',job.session_id,'session_policy',job.session_policy,
        'credential_digest',encode(job.credential_digest,'hex'),
        'session_deadline',job.session_deadline,
        'session_idle_deadline',pending.idle_deadline,
        'occupied_until',pending.until_at,'auth',auth);"""


# A closed ticket can report its seal to the original authenticated session.
# This reports custody only. Ballots and voting outcomes stay private.
_SEALED = """
    q.state='finished' AND q.finished_at=t.stopped
    AND t.stopped<a.auth_until AND t.stopped<=clock_timestamp()
    AND EXISTS (SELECT FROM gmi.evaluation_entries final
        WHERE final.ticket=t.ticket AND final.kind='review' AND final.position=36
          AND final.recorded BETWEEN a.accepted AND t.stopped
          AND NOT EXISTS (SELECT FROM gmi.evaluation_entries later
              WHERE later.ticket=t.ticket AND later.seq>final.seq))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_positions
                    WHERE ticket=t.ticket AND position>36)
    AND (SELECT count(*) FROM gmi.evaluation_positions v
        JOIN gmi.evaluation_results x USING(operation)
        WHERE v.ticket=t.ticket AND v.position BETWEEN 1 AND 36
          AND x.state IN ('answered','skipped')
          AND x.recorded BETWEEN a.accepted AND t.stopped)=36
"""


def _status() -> str:
    return f"""
{authenticated(_STATUS)}
    SELECT CASE
        WHEN a.ticket IS NULL THEN
            CASE WHEN NOT ({_EMPTY}) THEN 'reconcile'
                 WHEN {_ACTIVE} THEN 'absent' ELSE 'inactive' END
        WHEN ({_INTACT}) IS DISTINCT FROM true THEN 'reconcile'
        WHEN p.withdrawn IS NOT NULL OR r.stopped IS NOT NULL THEN 'inactive'
        WHEN {_SEALED} THEN 'sealed'
        WHEN q.state='finished' OR EXISTS (
            SELECT FROM gmi.evaluation_positions v
            LEFT JOIN gmi.evaluation_results x USING(operation)
            LEFT JOIN gmi.evaluation_holds h USING(operation)
            WHERE v.ticket=t.ticket AND (v.position>36
                OR x.state IN ('invalid','released')
                OR (x.state IS NULL AND (h.operation IS NULL
                    OR h.dispatched IS NOT NULL)))) THEN 'reconcile'
        WHEN {_ACTIVE} AND a.auth_until<=s.idle_expires_at
            AND clock_timestamp()<a.auth_until THEN 'accepted'
        ELSE 'inactive' END INTO STRICT result
    {_TARGET}
      AND {_BOUND};
    RETURN result;"""


def _function(signature: str, args: str, result: str, declare: str, code: str) -> str:
    name = signature.split("(")[0]
    return f"""
CREATE FUNCTION gmi.{name}(p_owner uuid,p_study uuid,p_seal text,p_release text{args})
RETURNS {result} LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC'
SET join_collapse_limit=4 SET from_collapse_limit=4 SET jit=off AS $panel$
{declare}
BEGIN
{_FRESH}
{code}
END
$panel$;
REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime;
"""


def gateway() -> str:
    return (
        _function(_ACCEPT.signature, "," + _ACCEPT.fields, "boolean", "", _accept())
        + _function(
            _STATUS.signature,
            "," + _STATUS.fields,
            "text",
            "DECLARE result text;",
            _status(),
        )
        + _function(
            WAKE,
            "",
            "jsonb",
            "DECLARE pending record; job gmi.product_jobs%ROWTYPE; auth text;",
            _wake(),
        )
    )


def install(c: Connection) -> None:
    """For isolated rehearsal and a separately reviewed future catalog only."""
    c.exec_driver_sql(
        f"""SET LOCAL ROLE gmi_schema_owner;
{STORAGE}
GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner;
SET LOCAL ROLE gmi_auth_function_owner;
{gateway()}
SET LOCAL ROLE gmi_schema_owner;
REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner;
RESET ROLE""",
        execution_options={"no_parameters": True},
    )
