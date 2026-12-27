"""SC169. Durable launch intent before the independent panel checkpoint.

An authenticated instruction can outlive its browser. Neither an idle ticket
nor a lease proves that instruction. The intent cannot pay for a vote. The
separate checkpoint and fenced panel acceptance remain mandatory.
"""

from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.storage.postgresql import evaluation_panel_start as start
from game_market_intel.storage.postgresql.evaluation_gateway import (
    _TICKET,
    _Route,
    authenticated,
)
from game_market_intel.storage.postgresql.evaluation_source_journal import _protect
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

_TAIL = "p_history text,p_deadline timestamptz"
_LAUNCH = _Route(
    "panel_launch",
    f"{_TICKET},p_cursor text,{_TAIL},p_idle timestamptz",
    "boolean",
    "",
)
_PENDING = _Route("panel_pending", f"{_TICKET},{_TAIL}", "text", "", late=True)
_TAKE = _Route(
    "panel_launch_claim",
    f"{_TICKET},p_agent uuid,p_cursor text,{_TAIL},p_generation bigint",
    "jsonb",
    "",
)
ROUTES = (_LAUNCH, _PENDING, _TAKE)
WAKE = "study_panel_launch_wake(uuid,uuid,text,text)"
CLAIM = "study_claim(uuid,uuid,text,text,uuid,text,uuid)"
RENEW = "study_renew(uuid,uuid,text,text,uuid,text,uuid,bigint,uuid,text,uuid)"
ACCEPT = start._ACCEPT.signature

STORAGE = f"""
CREATE TABLE gmi.evaluation_panel_intents (
    ticket uuid PRIMARY KEY REFERENCES gmi.evaluation_panel_r2(ticket)
        REFERENCES gmi.evaluation_tickets(ticket),
    binding text NOT NULL REFERENCES gmi.evaluation_tickets(binding),
    request_hash text NOT NULL UNIQUE CHECK(request_hash ~ '^[a-f0-9]{{64}}$'
        AND request_hash<>repeat('0',64) AND request_hash<>binding),
    session_pin bytea NOT NULL CHECK(octet_length(session_pin)=32),
    session_deadline timestamptz NOT NULL CHECK(isfinite(session_deadline)),
    idle_deadline timestamptz NOT NULL CHECK(idle_deadline<=session_deadline),
    requested timestamptz NOT NULL CHECK(isfinite(requested)),
    auth_until timestamptz NOT NULL
        CHECK(requested<auth_until AND auth_until<=idle_deadline),
    issued_tx xid8 NOT NULL DEFAULT pg_current_xact_id()
);
{_protect("evaluation_panel_intents")}
"""

# Reuse the panel's immutable joins, session proof and live gates. At launch
# there is no worker and no checkpoint. Test optional state separately.
_CHECKPOINT = """e.kind='panel' AND e.position=0 AND e.prior=t.binding
      AND e.evidence=t.binding AND e.recorded BETWEEN t.opens AND clock_timestamp()"""
_INTENT = "LEFT JOIN gmi.evaluation_panel_intents j ON j.ticket=t.ticket"
_TARGET = replace_once(
    start._TARGET,
    "JOIN gmi.evaluation_leases l",
    f"{_INTENT}\n    LEFT JOIN gmi.evaluation_leases l",
)
_TARGET = replace_once(
    _TARGET, "JOIN gmi.evaluation_entries e", "LEFT JOIN gmi.evaluation_entries e"
)
_TARGET = replace_once(
    _TARGET, _CHECKPOINT, f"g.singleton=8 AND g.protocol_hash='{CHOICE}'"
)
_BOUND = replace_once(start._BOUND, " AND e.head=p_head", "")

_PINNED = f"""
    j.binding=t.binding AND j.session_pin={start._SESSION}
    AND j.session_deadline=s.absolute_expires_at
    AND j.auth_until=least(g.deadline,t.deadline,j.idle_deadline)
    AND j.requested BETWEEN t.opens AND clock_timestamp()
    AND j.issued_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
"""
_LIVE = f"""
    {_PINNED}
    AND j.auth_until<=s.idle_expires_at AND clock_timestamp()<j.auth_until
"""
_INITIAL = """
    j.ticket IS NULL AND a.ticket IS NULL AND l.ticket IS NULL AND e.ticket IS NULL
"""
# Foreign keys require a position before a hold, contact, receipt or posting.
# Compare all three books to the actual admission day and recheck headroom
# on today's policy during acquisition. The locked claim also verifies the
# complete inherited journal, markers and both outstanding historical holds.
_CLEAN = f"""
    {start._EMPTY}
    AND NOT EXISTS (SELECT FROM gmi.evaluation_risk_checks
                    WHERE ticket=t.ticket AND reason<>'admit')
    AND EXISTS (SELECT FROM gmi.evaluation_risk_checks admit
        WHERE admit.ticket=t.ticket AND admit.reason='admit'
          AND admit.operation IS NULL AND admit.exposure=r.review
          AND admit.checked BETWEEN t.opens AND clock_timestamp()
          AND admit.balances=gmi.evaluation_balances(p_owner,admit.checked::date))
"""
# A crashed first claimant may have committed just its checkpoint. Never
# replace that entry. Never assign a third launch generation.
_PROGRESS = f"""
    (l.ticket IS NULL AND e.ticket IS NULL OR
      (l.fence IN (1,2) AND l.until_at>j.requested AND l.until_at<=t.deadline
       AND (e.ticket IS NULL OR ({_CHECKPOINT}
           AND e.recorded>=j.requested AND e.generation<=l.fence
           AND (e.generation<l.fence OR e.worker=l.worker)))))
"""
_RECOVERABLE = f"""
    {start._ACTIVE} AND {_LIVE} AND {_CLEAN}
    AND a.ticket IS NULL AND {_PROGRESS}
    AND (l.ticket IS NULL OR l.fence=1)
"""

_LOCK = """
    IF gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Inactive panel execution'; END IF;
    PERFORM 1 FROM gmi.evaluation_tickets
        WHERE ticket=p_task AND binding=p_bound AND study=p_study AND lane=0
        FOR UPDATE;
    IF NOT FOUND OR gmi.evaluation_active(p_owner,p_task,p_bound) IS NOT TRUE
    THEN RAISE EXCEPTION 'Inactive panel ticket'; END IF;
"""


def _launch() -> str:
    return f"""
{authenticated(_LAUNCH)}
{_LOCK}
    INSERT INTO gmi.evaluation_panel_intents(
        ticket,binding,request_hash,session_pin,session_deadline,
        idle_deadline,requested,auth_until)
    SELECT t.ticket,t.binding,p_cursor,{start._SESSION},s.absolute_expires_at,
           p_idle,clock_timestamp(),least(g.deadline,t.deadline,p_idle)
    {_TARGET}
      AND {_BOUND} AND {start._ACTIVE} AND {_INITIAL} AND {_CLEAN}
      AND isfinite(p_idle) AND p_idle<=least(s.idle_expires_at,s.absolute_expires_at)
      AND gmi.evaluation_panel_prior(p_owner,p_study,p_task) IS NOT NULL;
    IF NOT FOUND THEN RAISE EXCEPTION 'Unavailable panel intent'; END IF;
    RETURN true;"""


def _status() -> str:
    # Accepted is a custody fact. The separate status reader owns subsequent
    # progress, settlement, reconciliation and sealing.
    return f"""
{authenticated(_PENDING)}
    SELECT CASE
        WHEN a.ticket IS NOT NULL THEN
            CASE WHEN ({_PINNED} AND {start._INTACT} AND {_CHECKPOINT}
                AND a.accepted>=j.requested AND a.auth_until<=j.auth_until
                AND a.generation IN (1,2)) IS TRUE THEN 'accepted'
                ELSE 'reconcile' END
        WHEN ({start._ACTIVE}) IS NOT TRUE THEN 'inactive'
        WHEN ({_CLEAN}) IS NOT TRUE THEN 'reconcile'
        WHEN {_INITIAL} THEN 'absent'
        WHEN ({_PINNED} AND {_PROGRESS}) IS NOT TRUE THEN 'reconcile'
        WHEN ({_LIVE}) IS NOT TRUE THEN 'inactive'
        WHEN l.fence=2 AND l.until_at<=clock_timestamp() THEN 'reconcile'
        ELSE 'recovering' END INTO STRICT result
    {_TARGET}
      AND {_BOUND};
    RETURN result;"""


def _take() -> str:
    # Lock first, then compare the fresh pre-claim generation, tip and money.
    # A competing or late worker cannot race us between proof and rotation.
    return f"""
{authenticated(_TAKE)}
{_LOCK}
    SELECT coalesce(e.head,t.binding),j.auth_until INTO STRICT previous,cutoff
    {_TARGET}
      AND {_BOUND} AND {_RECOVERABLE}
      AND j.request_hash=p_cursor AND coalesce(l.fence,0)=p_generation
      AND (l.ticket IS NULL OR l.until_at<=clock_timestamp())
      AND gmi.evaluation_headroom(p_owner,p.trial_id,0,r.review,NULL,p_study) IS TRUE;
    lease:=gmi.evaluation_claim(p_owner,p_task,p_bound,p_agent);
    IF (lease->>'fence')::bigint IS DISTINCT FROM p_generation+1
       OR lease->>'head' IS DISTINCT FROM previous
       OR clock_timestamp()>=least(cutoff,(lease->>'until')::timestamptz)
    THEN RAISE EXCEPTION 'Changed panel launch'; END IF;
    RETURN lease;"""


_READY = f"""
    SELECT t.ticket,j.request_hash,j.requested,j.auth_until,
           coalesce(l.until_at,j.requested) AS until_at,coalesce(l.fence,0) AS epoch,
           q.session_id,q.session_policy,q.credential_digest,
           j.session_deadline,j.idle_deadline,t.binding,g.approval,
           g.protocol_hash,g.history_pin,g.deadline AS registered_deadline,
           t.deadline AS ticket_deadline INTO pending
    {_TARGET}
      AND {_RECOVERABLE};
"""


def _wake() -> str:
    # Keep the dedicated guard and repeat the entire lookup after session
    # verification. No worker permit, ballot or request contents are returned.
    sql = start._wake()
    if sql.count(start._PENDING) != 2:
        raise ValueError("Unexpected panel reader.")
    sql = sql.replace(start._PENDING, _READY)
    sql = replace_once(
        sql, "'accepted',pending.accepted", "'accepted',pending.requested"
    )
    return replace_once(
        sql,
        "'checkpoint',pending.checkpoint",
        "'cursor',pending.request_hash,'generation',pending.epoch",
    )


def gateway() -> str:
    declarations = (
        "",
        "DECLARE result text;",
        "DECLARE previous text; cutoff timestamptz; lease jsonb;",
    )
    routes = zip(ROUTES, declarations, (_launch(), _status(), _take()), strict=True)
    return "".join(
        start._function(r.signature, "," + r.fields, r.result, declare, sql)
        for r, declare, sql in routes
    ) + start._function(
        WAKE,
        "",
        "jsonb",
        "DECLARE pending record; job gmi.product_jobs%ROWTYPE; auth text;",
        _wake(),
    )


# The existing generic claim and renewal paths must not be an alternative
# way to mint a pre-acceptance lease, even after a first lease expires.
_GUARD = """
    IF EXISTS (SELECT FROM gmi.evaluation_panel_r2 g
        WHERE g.singleton=8 AND g.ticket=p_task
          AND NOT EXISTS (SELECT FROM gmi.evaluation_panel_starts a
                          WHERE a.ticket=p_task))
    THEN RAISE EXCEPTION 'Separate launch claim required'; END IF;
"""


def claim(sql: str) -> str:
    anchor = "    RETURN gmi.evaluation_claim(p_owner,p_task,p_bound,p_agent);"
    return replace_once(sql, anchor, _GUARD + anchor)


def renew(sql: str) -> str:
    anchor = "    RETURN gmi.evaluation_renew("
    return replace_once(sql, anchor, _GUARD + anchor)


def accept(sql: str) -> str:
    anchor = (
        "AND e.generation<=l.fence AND (e.generation<l.fence OR e.worker=l.worker);"
    )
    return replace_once(
        sql,
        anchor,
        anchor[:-1]
        + f"""
      AND (g.singleton<>8 OR (p_epoch IN (1,2) AND EXISTS (
          SELECT FROM gmi.evaluation_panel_intents j
          WHERE j.ticket=t.ticket AND {_LIVE}
            AND j.requested<=e.recorded AND p_idle<=j.auth_until)));""",
    )
