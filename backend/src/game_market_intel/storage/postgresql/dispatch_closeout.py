"""SC155 migration only. Close a proven pre-wire registration on SC154.

The caller verifies the independent no-send decision and predecessor catalog,
locks the shared controls and checks full quiescence after this transaction step.
No executable exception is installed and no original contact is rewritten.
"""

import re

from sqlalchemy import Connection, text

from game_market_intel.storage.postgresql import continuation_upgrade, evaluation_ledger
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.quality_study_schema import CONSUME_HOLD
from game_market_intel.storage.postgresql.source_schedule_upgrade import body


def _posting(c: Connection) -> str:
    """Reuse the exact three mutations, result insert, checks and posting.

    Only splice reviewed source, never execute a string taken from the database.
    The enclosing reserve/consume branch is unnecessary for a single release.
    """
    canonical = evaluation_ledger.transactions()
    start = canonical.index(CONSUME_HOLD)
    end = canonical.index("    RETURN true;\nEND\n$ledger$", start)
    fragment = canonical[start:end]
    if body(c, continuation_upgrade._MONEY).count(fragment) != 1:
        raise ValueError("Unexpected study accounting definition.")
    return replace_once(fragment, "    END IF;\n    after_post", "    after_post")


_CLOSE = """
DO $closeout$
DECLARE
    previous_owner text:=current_setting('app.current_user_id',true);
    v_predecessor_seal text:=current_setting('gmi.closeout_seal');
    p_owner uuid; p_ticket uuid; p_op uuid; proof text; closed timestamptz;
    r gmi.evaluation_holds%ROWTYPE; debit gmi.evaluation_postings%ROWTYPE;
    stamp timestamptz; d date; due constant bigint:=242788000;
    final_state constant text:='released'; reason constant text:='release';
    amount constant bigint:=0; bill jsonb;
    before_post jsonb; after_post jsonb; delta bigint; moved int;
BEGIN
    IF current_user<>'gmi_auth_function_owner'
       OR current_setting('transaction_isolation')<>'read committed'
    THEN RAISE EXCEPTION 'Unexpected migration context'; END IF;

    SELECT owner_id INTO STRICT p_owner FROM gmi.evaluation_plans
        WHERE seal=v_predecessor_seal AND withdrawn IS NOT NULL;
    PERFORM set_config('app.current_user_id',p_owner::text,true);
    IF gmi.lock_daily_product_execution(p_owner) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Missing reservation lock'; END IF;

    -- Fence the very same ticket as dispatch, confirmation and late observation.
    SELECT t.ticket,p.withdrawn INTO STRICT p_ticket,closed
    FROM gmi.evaluation_plans p
    JOIN gmi.evaluation_mandates m USING(study,owner_id,trial_id,seal,scope,deadline)
    JOIN gmi.evaluation_packets k ON k.study=p.study AND sha256(k.packet)
        =decode(p.seal,'hex')
    JOIN gmi.evaluation_decisions stop ON stop.study=p.study AND stop.lane=-2
        AND stop.decided=p.withdrawn
    JOIN gmi.evaluation_rosters batch ON batch.study=p.study
        AND batch.owner_id=p.owner_id AND batch.trial_id=p.trial_id
        AND batch.stopped=p.withdrawn AND batch.deadline=p.deadline
        AND batch.budget=m.budget AND cardinality(batch.samples)=2
        AND batch.samples[1]<>batch.samples[2]
        AND (batch.budget->'items'->>2)::bigint=due
    JOIN gmi.evaluation_tickets first_lane ON first_lane.study=p.study
        AND first_lane.lane=1
    JOIN gmi.evaluation_drafts inherited ON inherited.ticket=first_lane.ticket
        AND inherited.citation_retry AND inherited.approved=first_lane.stopped
    JOIN gmi.evaluation_tickets t ON t.study=p.study AND t.lane=2
        AND t.stopped=p.withdrawn AND t.opens>=first_lane.stopped
        AND t.opens>=batch.opens AND t.deadline<=batch.deadline
    WHERE p.seal=v_predecessor_seal AND p.owner_id=p_owner
        AND p.withdrawn<=clock_timestamp()
        AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets other
            WHERE other.study=p.study AND other.lane NOT IN (1,2))
    FOR UPDATE OF p,batch,t;

    -- Exactly one unresolved study hold anywhere, even across owner/day changes.
    SELECT h.* INTO STRICT r FROM gmi.evaluation_holds h
        WHERE NOT EXISTS (SELECT FROM gmi.evaluation_results x
                          WHERE x.operation=h.operation) FOR UPDATE;
    p_op:=r.operation; d:=r.account_day;
    SELECT v.pin INTO STRICT proof
    FROM gmi.evaluation_tickets t
    JOIN gmi.evaluation_rosters batch USING(study)
    JOIN gmi.evaluation_positions v ON v.ticket=t.ticket AND v.operation=p_op
        AND v.sample=batch.samples[2] AND v.slot=3 AND v.position=3
    JOIN gmi.evaluation_source_windows s ON s.study=t.study AND s.sample=v.sample
        AND s.owner_id=p_owner AND s.trial_id=batch.trial_id
        AND s.approval=batch.approval AND s.stopped_at<=r.issued
    JOIN gmi.model_queue q ON q.kind='experiment' AND q.operation_id=t.ticket
        AND q.owner_user_id=p_owner AND q.session_id=r.reserved_session
        AND q.state='cancelled' AND q.finished_at=closed AND q.deadline=t.deadline
    JOIN gmi.evaluation_entries a ON a.ticket=t.ticket AND a.seq=1
        AND a.kind='collection' AND a.position=0 AND a.prior=t.binding
    JOIN gmi.evaluation_entries b ON b.ticket=t.ticket AND b.seq=2
        AND b.kind='strategy' AND b.position=2 AND b.prior=a.head
        AND b.recorded>=a.recorded
    JOIN gmi.evaluation_entries req ON req.ticket=t.ticket AND req.seq=3
        AND req.kind='request' AND req.position=3 AND req.prior=b.head
        AND req.checksum=v.request AND req.evidence=v.pin
        AND req.recorded BETWEEN b.recorded AND r.issued
    JOIN gmi.evaluation_entries sent ON sent.ticket=t.ticket AND sent.seq=4
        AND sent.kind='dispatch' AND sent.position=3 AND sent.prior=req.head
        AND sent.evidence=v.pin
        AND sent.content=uuid_send(p_op)||decode(v.request,'hex')
        AND sent.recorded>=r.dispatched AND sent.head=gmi.evaluation_tip(t.ticket)
    JOIN gmi.evaluation_contacts c ON c.operation=p_op AND c.ordinal=0
        AND c.head=sent.head AND c.worker=sent.worker AND c.generation=sent.generation
        AND c.issued BETWEEN sent.recorded AND closed AND c.issued<t.deadline
        AND c.transition_xid=r.transition_xid AND c.transition_xid<>pg_current_xact_id()
        AND c.checked IS NULL AND c.received IS NULL
        AND c.status IS NULL AND c.fingerprint IS NULL
    JOIN gmi.evaluation_leases l ON l.ticket=t.ticket AND l.worker=c.worker
        AND l.fence=c.generation AND l.until_at>c.issued
        AND l.until_at<=clock_timestamp()
    WHERE t.ticket=p_ticket AND r.dispatched IS NOT NULL AND r.response_id IS NULL
        AND r.issued>=t.opens AND NOT EXISTS (
            SELECT FROM gmi.evaluation_positions extra
            WHERE (extra.ticket=t.ticket OR extra.sample=ANY(batch.samples))
              AND extra.operation<>p_op)
        AND NOT EXISTS (SELECT FROM gmi.evaluation_contacts extra
            WHERE extra.operation=p_op AND extra.ordinal<>0)
    FOR UPDATE OF c,l;

    SELECT * INTO STRICT debit FROM gmi.evaluation_postings WHERE operation=p_op;
    IF debit.reason<>'reserve' OR debit.account_day<>d
       OR debit.held_change<>due OR debit.spent_change<>0
       OR debit.balances IS DISTINCT FROM gmi.evaluation_balances(p_owner,d)
       OR (debit.balances->0->>3)::bigint IS DISTINCT FROM 1
       OR (debit.balances->1->>3)::bigint IS DISTINCT FROM 1
       OR NOT EXISTS (
          SELECT FROM gmi.evaluation_risk_checks risk
          WHERE risk.operation=p_op OR (risk.ticket=p_ticket AND risk.reason<>'admit')
          HAVING array_agg(risk.reason ORDER BY risk.reason)=ARRAY['dispatch','reserve']
             AND bool_and((risk.operation=p_op AND risk.ticket=p_ticket
                 AND risk.exposure=due AND risk.balances=debit.balances
                 AND risk.checked BETWEEN r.issued AND closed) IS TRUE))
    THEN RAISE EXCEPTION 'Inconsistent study exposure or confirmation'; END IF;

    stamp:=clock_timestamp();
    before_post:=debit.balances;
    -- canonical ledger posting
    IF after_post IS DISTINCT FROM debit.prior
    THEN RAISE EXCEPTION 'Reservation reversal differs'; END IF;
    PERFORM set_config('app.current_user_id',coalesce(previous_owner,''),true);
    PERFORM set_config('gmi.closeout_seal','',true);
END
$closeout$;
"""


def close_unconfirmed(c: Connection, seal: str | None) -> None:
    """Run only for an independently approved exact predecessor in this migration."""
    if seal is None:
        return
    if not isinstance(seal, str) or not re.fullmatch("[0-9a-f]{64}", seal):
        raise ValueError("Invalid closeout seal.")
    sql = replace_once(_CLOSE, "    -- canonical ledger posting", _posting(c))
    c.execute(text("SELECT set_config('gmi.closeout_seal',:seal,true)"), {"seal": seal})
    c.exec_driver_sql(sql, execution_options={"no_parameters": True})
