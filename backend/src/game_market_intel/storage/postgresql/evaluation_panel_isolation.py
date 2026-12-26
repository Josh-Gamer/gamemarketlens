"""Isolate execution capacity for one withdrawn R1 ballot under migration locks.

The external admission must independently authenticate the exact predecessor,
decision and absence of outstanding execution. Confirmation alone cannot prove
delivery or cost. The original contact, posting and liability remain intact.
"""

import re

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.storage.postgresql.evaluation_panel_history import LEGACY

ISOLATED = "evaluation_panel_isolated(uuid,uuid,uuid)"

# Revalidate the same evidence at installation and on every later admission.
# A contradictory late observation invalidates the proof. Isolated tickets
# cannot post or bind. New evidence requires independent reconciliation.
# SC161's frozen path samples the final contact clock again after risk().
_CHAIN = f"""
    FROM gmi.evaluation_plans p
    JOIN gmi.evaluation_mandates m USING(study,owner_id,trial_id,seal,scope,deadline)
    JOIN gmi.evaluation_packets k ON k.study=p.study
        AND sha256(k.packet)=decode(p.seal,'hex')
        AND convert_from(k.packet,'UTF8')::jsonb#>>'{{order,rules,review_protocol}}'
            ='{LEGACY}'
        AND convert_from(k.packet,'UTF8')::jsonb#>>'{{frozen,version}}'
            ='frozen-comparison-v1'
    JOIN gmi.evaluation_decisions stop ON stop.study=p.study AND stop.lane=-2
        AND stop.decided=p.withdrawn AND p.withdrawn<=clock_timestamp()
    JOIN gmi.evaluation_rosters r ON r.study=p.study AND r.owner_id=p.owner_id
        AND r.trial_id=p.trial_id AND r.stopped=p.withdrawn AND r.deadline=p.deadline
        AND r.budget=m.budget AND cardinality(r.samples)=2
        AND r.samples[1]<>r.samples[2]
        AND (r.budget->'items'->>23)::bigint={UNIT} AND r.review=36::bigint*{UNIT}
    JOIN gmi.evaluation_tickets t ON t.study=p.study AND t.lane=0
        AND t.stopped=p.withdrawn AND t.opens>=r.opens AND t.deadline<=r.deadline
        AND (SELECT count(*) FROM gmi.evaluation_tickets prior
            WHERE prior.study=p.study AND prior.lane IN (1,2)
              AND prior.stopped<=t.opens)=2
    JOIN gmi.evaluation_positions v ON v.ticket=t.ticket
        AND v.position=1 AND v.slot=24 AND v.sample=r.samples[1]
        AND NOT EXISTS (SELECT FROM gmi.evaluation_positions extra
            WHERE extra.ticket=t.ticket AND extra.operation<>v.operation)
    JOIN gmi.evaluation_holds h ON h.operation=v.operation AND h.issued>=t.opens
        AND h.dispatched IS NOT NULL AND h.response_id IS NULL
        AND NOT EXISTS (SELECT FROM gmi.evaluation_results x
            WHERE x.operation=h.operation)
    JOIN gmi.model_queue q ON q.kind='experiment' AND q.operation_id=t.ticket
        AND q.owner_user_id=p.owner_id AND q.session_id=h.reserved_session
        AND q.state='cancelled' AND q.finished_at=p.withdrawn AND q.deadline=t.deadline
    JOIN gmi.evaluation_entries a ON a.ticket=t.ticket AND a.seq=1
        AND a.kind='panel' AND a.position=0 AND a.prior=t.binding
        AND a.evidence=t.binding AND a.recorded>=t.opens
    JOIN gmi.evaluation_entries req ON req.ticket=t.ticket AND req.seq=2
        AND req.kind='request' AND req.position=1 AND req.prior=a.head
        AND req.checksum=v.request AND req.evidence=v.pin
        AND req.recorded BETWEEN a.recorded AND h.issued
    JOIN gmi.evaluation_entries sent ON sent.ticket=t.ticket AND sent.seq=3
        AND sent.kind='dispatch' AND sent.position=1 AND sent.prior=req.head
        AND sent.evidence=v.pin
        AND sent.content=uuid_send(h.operation)||decode(v.request,'hex')
        AND sent.recorded>=h.dispatched AND sent.head=gmi.evaluation_tip(t.ticket)
    JOIN gmi.evaluation_contacts c ON c.operation=h.operation AND c.ordinal=0
        AND c.head=sent.head AND c.worker=sent.worker AND c.generation=sent.generation
        AND c.issued>=sent.recorded AND c.checked IS NOT NULL AND c.checked<=p.withdrawn
        AND c.checked+interval '30 seconds'
            <=least(t.deadline,h.dispatched+interval '240 seconds')
        AND least(t.deadline,h.dispatched+interval '240 seconds')<=clock_timestamp()
        AND c.transition_xid<>h.transition_xid
        AND c.received IS NULL AND c.status IS NULL AND c.fingerprint IS NULL
        AND NOT EXISTS (SELECT FROM gmi.evaluation_contacts extra
            WHERE extra.operation=h.operation AND extra.ordinal<>0)
    JOIN gmi.evaluation_leases l ON l.ticket=t.ticket AND l.worker=c.worker
        AND l.fence=c.generation AND l.until_at>c.checked
        AND l.until_at<=clock_timestamp()
    JOIN gmi.evaluation_postings d ON d.operation=h.operation AND d.reason='reserve'
        AND d.account_day=h.account_day AND d.held_change={UNIT} AND d.spent_change=0
        AND NOT EXISTS (SELECT FROM gmi.evaluation_postings extra
            WHERE extra.operation=h.operation AND extra.reason<>'reserve')
    JOIN gmi.evaluation_risk_checks admit ON admit.ticket=t.ticket
        AND admit.reason='admit' AND admit.exposure=r.review
        AND admit.checked BETWEEN t.opens AND h.issued
        AND EXISTS (
            SELECT FROM gmi.evaluation_risk_checks risk
            WHERE risk.operation=h.operation
                OR (risk.ticket=t.ticket AND risk.reason<>'admit')
            HAVING array_agg(risk.reason ORDER BY risk.reason)
                =ARRAY['confirm','dispatch','reserve']
              AND bool_and((risk.operation=h.operation AND risk.ticket=t.ticket
                  AND risk.exposure={UNIT} AND risk.balances=d.balances
                  AND risk.checked BETWEEN h.issued AND p.withdrawn
                  AND CASE risk.reason
                    WHEN 'reserve' THEN risk.checked<=h.dispatched
                    WHEN 'dispatch' THEN risk.checked
                        BETWEEN h.dispatched AND sent.recorded
                    WHEN 'confirm' THEN risk.checked
                        BETWEEN c.issued AND c.checked END) IS TRUE))
"""

STORAGE = f"""
CREATE TABLE gmi.evaluation_panel_isolations (
    singleton integer PRIMARY KEY DEFAULT 1 CHECK(singleton=1),
    owner_id uuid NOT NULL REFERENCES gmi.users(user_id),
    study uuid NOT NULL UNIQUE REFERENCES gmi.evaluation_plans(study),
    ticket uuid NOT NULL UNIQUE REFERENCES gmi.evaluation_tickets(ticket),
    operation uuid NOT NULL UNIQUE REFERENCES gmi.evaluation_holds(operation),
    contact uuid NOT NULL UNIQUE REFERENCES gmi.evaluation_contacts(contact),
    seal text NOT NULL REFERENCES gmi.evaluation_plans(seal),
    head text NOT NULL REFERENCES gmi.evaluation_entries(head),
    account_day date NOT NULL,
    checked timestamptz NOT NULL,
    withdrawn timestamptz NOT NULL CHECK(checked<=withdrawn),
    isolated_at timestamptz NOT NULL
        CHECK(isfinite(isolated_at) AND withdrawn<=isolated_at),
    decision_pin text NOT NULL CHECK(decision_pin ~ '^[a-f0-9]{{64}}$'
        AND decision_pin<>repeat('0',64) AND decision_pin<>seal),
    before_balances jsonb NOT NULL,
    after_balances jsonb NOT NULL CHECK(after_balances=
        jsonb_set(jsonb_set(before_balances,'{{0,3}}','0'),'{{1,3}}','0'))
);
ALTER TABLE gmi.evaluation_panel_isolations ENABLE ROW LEVEL SECURITY;
ALTER TABLE gmi.evaluation_panel_isolations FORCE ROW LEVEL SECURITY;
REVOKE ALL ON gmi.evaluation_panel_isolations FROM PUBLIC;
GRANT SELECT ON gmi.evaluation_panel_isolations TO gmi_auth_function_owner;
CREATE POLICY evaluation_panel_isolations_read ON gmi.evaluation_panel_isolations
    FOR SELECT TO gmi_auth_function_owner USING (true);

CREATE FUNCTION gmi.evaluation_panel_isolated(who uuid,old_study uuid,old_task uuid)
RETURNS boolean LANGUAGE sql VOLATILE SECURITY INVOKER SET search_path=pg_catalog
SET timezone='UTC' SET jit=off SET join_collapse_limit=4 SET from_collapse_limit=4
AS $isolated$
    SELECT EXISTS (SELECT
{_CHAIN}
    JOIN gmi.evaluation_panel_isolations i ON i.owner_id=p.owner_id
        AND i.study=p.study AND i.ticket=t.ticket AND i.operation=h.operation
        AND i.contact=c.contact AND i.head=sent.head AND i.checked=c.checked
        AND i.seal=p.seal AND i.withdrawn=p.withdrawn AND i.account_day=h.account_day
        AND i.before_balances=d.balances
    -- Only a single separate R2 reservation may coexist with the old hold.
    JOIN LATERAL (
        SELECT count(*) AS n,
            count(*) FILTER (WHERE f.account_day=i.account_day) AS same_day,
            bool_and((g.old_study=i.study AND g.old_task=i.ticket
                AND g.owner_id=i.owner_id AND g.study<>i.study AND g.ticket<>i.ticket
                AND nt.study=g.study AND nt.lane=0 AND nt.stopped IS NULL
                AND nt.opens<=f.issued AND f.issued<nt.deadline AND nv.slot>=24
                AND nd.reason='reserve' AND nd.account_day=f.account_day
                AND nd.held_change={UNIT} AND nd.spent_change=0
                AND f.issued>=i.isolated_at
                AND (f.account_day=i.account_day OR
                    (gmi.evaluation_balances(who,f.account_day)->2->>0)::bigint
                        ={UNIT})) IS TRUE) AS valid
        FROM gmi.evaluation_holds f
        JOIN gmi.evaluation_positions nv ON nv.operation=f.operation
        JOIN gmi.evaluation_tickets nt ON nt.ticket=nv.ticket
        LEFT JOIN gmi.evaluation_panel_r2 g ON g.ticket=nt.ticket
        LEFT JOIN gmi.evaluation_postings nd ON nd.operation=f.operation
        WHERE f.operation<>i.operation AND NOT EXISTS (
            SELECT FROM gmi.evaluation_results x WHERE x.operation=f.operation)
    ) x ON x.n=0 OR (x.n=1 AND x.valid)
    CROSS JOIN LATERAL (SELECT gmi.evaluation_balances(who,i.account_day) AS b) live
    WHERE p.owner_id=who AND p.study=old_study AND t.ticket=old_task
      AND (live.b->0->>0)::bigint={UNIT}*(1+x.n)
      AND (live.b->1->>0)::bigint={UNIT}*(1+x.n)
      AND (live.b->2->>0)::bigint={UNIT}*(1+x.same_day)
      AND (live.b->0->>3)::bigint=x.n AND (live.b->1->>3)::bigint=x.n)
$isolated$;
REVOKE ALL ON FUNCTION gmi.{ISOLATED} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{ISOLATED} TO gmi_auth_function_owner;
"""

# INSERT exists only inside the migration transaction. The auth function
# owner retains SELECT only, with no callable mutation routine.
_ISOLATE = f"""
DO $role$ BEGIN
    IF current_user<>'gmi_auth_function_owner'
       OR current_setting('transaction_isolation')<>'read committed'
    THEN RAISE EXCEPTION 'Unexpected isolation migration context'; END IF;
END $role$;
SET LOCAL ROLE gmi_schema_owner;
GRANT INSERT ON gmi.evaluation_panel_isolations TO gmi_auth_function_owner;
CREATE POLICY evaluation_panel_write ON gmi.evaluation_panel_isolations
    FOR INSERT TO gmi_auth_function_owner WITH CHECK (true);
SET LOCAL ROLE gmi_auth_function_owner;
DO $isolate$
DECLARE
    previous_owner text:=current_setting('app.current_user_id',true);
    v_seal text:=current_setting('gmi.panel_seal');
    v_owner uuid; v_operation uuid; evidence record;
    before_post jsonb; after_post jsonb;
BEGIN
    SELECT owner_id INTO STRICT v_owner FROM gmi.evaluation_plans
        WHERE seal=v_seal AND withdrawn IS NOT NULL;
    PERFORM set_config('app.current_user_id',v_owner::text,true);
    IF gmi.lock_daily_product_execution(v_owner) IS DISTINCT FROM true
       OR EXISTS (SELECT FROM gmi.evaluation_panel_isolations)
       OR EXISTS (SELECT FROM gmi.research_cost_owners
           WHERE owner_user_id<>v_owner AND (active_count<>0 OR held_units<>0))
       OR EXISTS (SELECT FROM gmi.evaluation_tickets WHERE stopped IS NULL)
       OR NOT EXISTS (SELECT FROM gmi.product_queue_control
           WHERE singleton=1 AND NOT accepting AND NOT claiming)
       OR EXISTS (SELECT FROM gmi.product_jobs WHERE closed_at IS NULL)
       OR EXISTS (SELECT FROM gmi.model_queue
           WHERE state IN ('waiting','ready','running','recovering'))
    THEN RAISE EXCEPTION 'Unsafe panel isolation state'; END IF;

    SELECT pending.operation INTO STRICT v_operation FROM gmi.evaluation_holds pending
        WHERE NOT EXISTS (SELECT FROM gmi.evaluation_results x
            WHERE x.operation=pending.operation) FOR UPDATE;
    SELECT p.study,t.ticket,h.operation,c.contact,sent.head,h.account_day,c.checked,
           p.withdrawn,d.balances,d.prior INTO STRICT evidence
{_CHAIN}
    WHERE p.seal=v_seal AND p.owner_id=v_owner AND h.operation=v_operation
      AND c.transition_xid<>pg_current_xact_id()
    FOR UPDATE OF p,r,t,c,l;
    PERFORM 1 FROM gmi.research_cost_owners WHERE owner_user_id=v_owner FOR UPDATE;
    PERFORM 1 FROM gmi.daily_product_days
        WHERE owner_user_id=v_owner AND day=evidence.account_day FOR UPDATE;
    before_post:=gmi.evaluation_balances(v_owner,evidence.account_day);
    IF before_post IS DISTINCT FROM evidence.balances
       OR (before_post->2->>0)::bigint IS DISTINCT FROM {UNIT}
       OR evidence.prior IS DISTINCT FROM jsonb_build_array(
           jsonb_build_array(0,before_post->0->1,before_post->0->2,0),
           jsonb_build_array(0,before_post->1->1,before_post->1->2,0),
           jsonb_build_array(0,before_post->2->1,before_post->2->2))
    THEN RAISE EXCEPTION 'Panel exposure differs'; END IF;

    UPDATE gmi.research_cost_control SET active_count=0
        WHERE singleton=1 AND NOT enabled AND active_count=1 AND held_units={UNIT};
    IF NOT FOUND THEN RAISE EXCEPTION 'Site execution differs'; END IF;
    UPDATE gmi.research_cost_owners SET active_count=0
        WHERE owner_user_id=v_owner AND active_count=1 AND held_units={UNIT};
    IF NOT FOUND THEN RAISE EXCEPTION 'Account execution differs'; END IF;
    after_post:=gmi.evaluation_balances(v_owner,evidence.account_day);
    INSERT INTO gmi.evaluation_panel_isolations
        (owner_id,study,ticket,operation,contact,seal,head,account_day,checked,
         withdrawn,isolated_at,decision_pin,before_balances,after_balances)
    VALUES (v_owner,evidence.study,evidence.ticket,v_operation,evidence.contact,
        v_seal,evidence.head,evidence.account_day,evidence.checked,evidence.withdrawn,
        clock_timestamp(),current_setting('gmi.panel_decision'),before_post,after_post);
    IF gmi.evaluation_panel_isolated(v_owner,evidence.study,evidence.ticket)
        IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Panel isolation readback differs'; END IF;
    PERFORM set_config('app.current_user_id',coalesce(previous_owner,''),true);
    PERFORM set_config('gmi.panel_seal','',true);
    PERFORM set_config('gmi.panel_decision','',true);
END
$isolate$;
SET LOCAL ROLE gmi_schema_owner;
DROP POLICY evaluation_panel_write ON gmi.evaluation_panel_isolations;
REVOKE INSERT ON gmi.evaluation_panel_isolations FROM gmi_auth_function_owner;
SET LOCAL ROLE gmi_auth_function_owner;
"""


def isolate(c: Connection, seal: str, decision_pin: str) -> None:
    """After lock_controls, inside the independently authorized upgrade only."""
    if (
        any(
            not isinstance(value, str)
            or not re.fullmatch("[0-9a-f]{64}", value)
            or value == "0" * 64
            for value in (seal, decision_pin)
        )
        or seal == decision_pin
        or not c.in_transaction()
    ):
        raise ValueError("Expected a bound panel isolation decision and transaction.")
    c.execute(
        text(
            "SELECT set_config('gmi.panel_seal',:seal,true),"
            "set_config('gmi.panel_decision',:decision,true)"
        ),
        {"seal": seal, "decision": decision_pin},
    )
    c.exec_driver_sql(_ISOLATE, execution_options={"no_parameters": True})
