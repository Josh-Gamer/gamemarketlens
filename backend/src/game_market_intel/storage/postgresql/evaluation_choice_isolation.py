"""SC168. Separate the spent R6 execution slot from two unresolved liabilities.

The independently authorized migration locks the predecessor and controls.
Neither historical operation becomes a vote or acquires settlement authority.
"""

import re

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.storage.postgresql import evaluation_panel_isolation as first
from game_market_intel.storage.postgresql.evaluation_panel_history import LEDGER, LEGACY
from game_market_intel.storage.postgresql.evaluation_panel_start import _SESSION
from game_market_intel.storage.postgresql.lookup_history import idle_guard
from game_market_intel.storage.postgresql.lookup_upgrade import STUDY_GUARD as ORIGINAL
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# The same source exceptions (including #47) still require their own proof.
# Only the first isolation is an admissible root for the joint proof.
STUDY_GUARD = replace_once(
    idle_guard(ORIGINAL),
    """OR EXISTS(SELECT FROM gmi.evaluation_holds h
              LEFT JOIN gmi.evaluation_results x USING(operation)
              WHERE x.operation IS NULL)""",
    """OR EXISTS(SELECT FROM gmi.evaluation_rosters WHERE stopped IS NULL)
    OR (SELECT count(*) FROM gmi.evaluation_holds h
        LEFT JOIN gmi.evaluation_results x USING(operation)
        WHERE x.operation IS NULL)<>2
    OR NOT EXISTS (SELECT FROM gmi.evaluation_panel_isolations i
        WHERE i.singleton=1
          AND gmi.evaluation_panel_isolated(i.owner_id,i.study,i.ticket) IS TRUE)""",
)


def _choice_chain() -> str:
    # Reuse the actual R1 dispatch, confirmation, queue, contact, risk and
    # closure proof. R6 starts with three non-billable transfer references.
    sql = first._CHAIN
    for old, new in (
        (
            f"""='{LEGACY}'
        AND convert_from(k.packet,'UTF8')::jsonb#>>'{{frozen,version}}'
            ='frozen-comparison-v1'""",
            f"='{CHOICE}'",
        ),
        (
            """v.position=1 AND v.slot=24 AND v.sample=r.samples[1]
        AND NOT EXISTS (SELECT FROM gmi.evaluation_positions extra
            WHERE extra.ticket=t.ticket AND extra.operation<>v.operation)""",
            """v.position=4 AND v.slot=27 AND v.sample=r.samples[1]
        AND (SELECT count(*) FROM gmi.evaluation_positions extra
             WHERE extra.ticket=t.ticket)=4""",
        ),
        (
            "JOIN gmi.evaluation_entries req ON req.ticket=t.ticket AND req.seq=2",
            """JOIN gmi.evaluation_entries tail ON tail.ticket=t.ticket
        AND tail.seq=4 AND tail.position=3 AND tail.kind='skip'
    JOIN gmi.evaluation_entries req ON req.ticket=t.ticket AND req.seq=5""",
        ),
        (
            "req.position=1 AND req.prior=a.head",
            "req.position=4 AND req.prior=tail.head",
        ),
        ("req.recorded BETWEEN a.recorded", "req.recorded BETWEEN tail.recorded"),
        ("sent.seq=3", "sent.seq=6"),
        ("sent.position=1", "sent.position=4"),
    ):
        sql = replace_once(sql, old, new)
    return sql


# Avoid recursion through evaluation_ordered_history -> ... -> isolated.
# The first preview pins the original cell decision. Project only the three
# approved review seals. The full prior decisions are rechecked separately.
_CHOICE = f"""{_choice_chain()}
    JOIN gmi.evaluation_panel_r2 g ON g.singleton=6 AND g.ticket=t.ticket
        AND g.study=p.study AND g.owner_id=p.owner_id AND g.seal=p.seal
        AND g.approval=r.approval AND g.protocol_hash='{CHOICE}'
        AND g.deadline=p.deadline AND gmi.evaluation_panel_markers(g.owner_id,g.study)
    JOIN gmi.evaluation_panel_starts accepted ON accepted.ticket=t.ticket
        AND accepted.binding=t.binding AND accepted.checkpoint=a.head
        AND accepted.history_pin=g.history_pin
        AND accepted.protocol_hash=g.protocol_hash
        AND accepted.auth_until=least(accepted.idle_deadline,t.deadline,g.deadline)
        AND accepted.session_pin={_SESSION}
        AND accepted.accepted BETWEEN a.recorded AND h.issued
        AND (l.fence>accepted.generation OR
             (l.fence=accepted.generation AND l.worker=accepted.worker))
        AND (c.checked AT TIME ZONE 'UTC')::date=h.account_day
        AND c.checked+interval '30 seconds'<=accepted.auth_until
    JOIN gmi.evaluation_decisions permit ON permit.study=g.study
        AND permit.lane=0 AND permit.decided<=t.opens
    JOIN gmi.evaluation_panel_preview preview ON preview.singleton=2
        AND preview.owner_id=g.owner_id AND preview.ledger_pin=g.ledger_pin
        AND preview.release=g.release AND preview.born<=r.opens
        AND preview.study NOT IN (g.study,g.ticket)
        AND preview.ticket NOT IN (g.study,g.ticket)
        AND preview.seal<>g.seal AND preview.history_pin<>g.history_pin
        AND preview.projection_pin<>g.projection_pin
    JOIN gmi.evaluation_panel_preview original ON original.singleton=1
        AND original.owner_id=g.owner_id AND original.ledger_pin=g.ledger_pin
    JOIN gmi.evaluation_panel_r2 cell ON cell.singleton=3
        AND cell.owner_id=g.owner_id AND cell.protocol_hash='{ORDERED}'
        AND cell.old_study=g.old_study AND cell.old_task=g.old_task
        AND cell.ledger_pin=g.ledger_pin AND cell.research_paid=g.research_paid
        AND (SELECT count(*) FROM gmi.evaluation_positions ref
             JOIN gmi.evaluation_results done USING(operation)
             JOIN gmi.evaluation_entries skip ON skip.ticket=ref.ticket
                AND skip.position=ref.position AND skip.seq=ref.position+1
                AND skip.kind='skip' AND skip.evidence=ref.pin
                AND skip.content=convert_to(ref.pin,'UTF8')
             JOIN gmi.evaluation_entries prev ON prev.ticket=ref.ticket
                AND prev.seq=ref.position AND prev.head=skip.prior
             JOIN gmi.evaluation_entries source ON source.ticket=cell.ticket
                AND source.kind='response' AND source.position=ref.position
                AND source.seq=3*ref.position+1
             WHERE ref.ticket=t.ticket AND ref.sample=r.samples[1]
               AND ref.position BETWEEN 1 AND 3 AND ref.slot=23+ref.position
               AND ref.request IS NULL AND done.state='skipped'
               AND done.consumed=0 AND done.evidence=ref.pin
               AND skip.recorded BETWEEN accepted.accepted AND done.recorded
               AND done.recorded<=req.recorded
               AND ref.pin=encode(sha256(convert_to('gml-cell-v5:'||t.binding||':'
                   ||original.decision||':'||ref.position::text||':'||
                   (convert_from(source.content,'UTF8')::jsonb->>'review_seal'),
                   'UTF8')),'hex')
               AND NOT EXISTS (SELECT FROM gmi.evaluation_holds
                               WHERE operation=ref.operation)
               AND NOT EXISTS (SELECT FROM gmi.evaluation_contacts
                               WHERE operation=ref.operation)
               AND NOT EXISTS (SELECT FROM gmi.evaluation_postings
                               WHERE operation=ref.operation)
               AND NOT EXISTS (SELECT FROM gmi.evaluation_risk_checks
                               WHERE operation=ref.operation))=3
"""

_RECEIPT = """
    JOIN gmi.evaluation_panel_isolations i ON i.owner_id=p.owner_id
        AND i.study=p.study AND i.ticket=t.ticket AND i.operation=h.operation
        AND i.contact=c.contact AND i.head=sent.head AND i.checked=c.checked
        AND i.seal=p.seal AND i.withdrawn=p.withdrawn AND i.account_day=h.account_day
        AND i.before_balances=d.balances
"""

# Resolve both original days independently. A single live reservation may
# share either day, both days or neither. Count *all* unresolved operations,
# including those with missing or mismatched enrollment or posting evidence.
_BOUND_CHOICE = replace_once(
    _CHOICE,
    "FROM gmi.evaluation_plans p",
    """FROM (SELECT * FROM gmi.evaluation_plans
          WHERE owner_id=$1 AND study=(
              SELECT study FROM gmi.evaluation_panel_isolations
              WHERE singleton=2 AND owner_id=$1)) p""",
)

STORAGE = f"""
ALTER TABLE gmi.evaluation_panel_isolations
    DROP CONSTRAINT evaluation_panel_isolations_singleton_check,
    ADD CONSTRAINT evaluation_panel_isolations_singleton_check
        CHECK(singleton IN (1,2));

CREATE OR REPLACE FUNCTION gmi.evaluation_panel_isolated(
    who uuid,old_study uuid,old_task uuid)
RETURNS boolean LANGUAGE sql VOLATILE SECURITY INVOKER SET search_path=pg_catalog
SET timezone='UTC' SET jit=off SET join_collapse_limit=4 SET from_collapse_limit=4
AS $isolated$
    WITH origin AS MATERIALIZED (
        SELECT i.*,p.trial_id
{first._CHAIN}
{_RECEIPT}
        WHERE i.singleton=1 AND p.owner_id=$1 AND p.study=$2 AND t.ticket=$3
    ), choice AS MATERIALIZED (
        SELECT i.*,g.ledger_pin,g.research_paid
{_BOUND_CHOICE}
{_RECEIPT}
        JOIN origin o ON g.owner_id=o.owner_id AND p.trial_id=o.trial_id
            AND g.old_study=o.study AND g.old_task=o.ticket
            AND o.isolated_at<=r.opens AND i.decision_pin<>o.decision_pin
        WHERE i.singleton=2
    ), pending AS MATERIALIZED (
        SELECT f.operation,f.account_day
        FROM gmi.evaluation_holds f
        WHERE NOT EXISTS (SELECT FROM gmi.evaluation_results x
                          WHERE x.operation=f.operation)
    )
    SELECT EXISTS (
        SELECT FROM origin o CROSS JOIN choice u
        JOIN LATERAL (
            SELECT count(*) AS n, bool_and((
                g.singleton=7 AND g.owner_id=$1 AND g.protocol_hash='{CHOICE}'
                AND g.old_study=$2 AND g.old_task=$3 AND g.ticket<>u.ticket
                AND g.ledger_pin=u.ledger_pin AND g.research_paid=u.research_paid
                AND t.study=g.study AND t.lane=0 AND t.stopped IS NULL
                AND t.opens>=u.isolated_at AND f.issued>=t.opens
                AND f.issued<least(g.deadline,t.deadline,a.auth_until)
                AND a.accepted<=f.issued AND a.binding=t.binding
                AND a.history_pin=g.history_pin AND a.protocol_hash=g.protocol_hash
                AND v.position BETWEEN 4 AND 36 AND v.slot BETWEEN 24 AND 41
                AND v.request IS NOT NULL AND d.reason='reserve'
                AND d.held_change={UNIT} AND d.spent_change=0
                AND d.account_day=f.account_day
                AND d.balances=gmi.evaluation_balances($1,f.account_day)
            ) IS TRUE) AS valid
            FROM pending x
            JOIN gmi.evaluation_holds f USING(operation)
            JOIN gmi.evaluation_positions v USING(operation)
            JOIN gmi.evaluation_tickets t USING(ticket)
            LEFT JOIN gmi.evaluation_panel_r2 g ON g.ticket=t.ticket
            LEFT JOIN gmi.evaluation_panel_starts a ON a.ticket=t.ticket
            LEFT JOIN gmi.evaluation_postings d ON d.operation=f.operation
            WHERE x.operation NOT IN (o.operation,u.operation)
        ) live ON live.n=0 OR (live.n=1 AND live.valid)
        CROSS JOIN LATERAL (SELECT gmi.evaluation_balances($1,u.account_day) AS b
                            OFFSET 0) now_book
        WHERE (b->0->>0)::bigint={UNIT}*(2+live.n)
          AND (b->1->>0)::bigint={UNIT}*(2+live.n)
          AND (b->0->>3)::bigint=live.n AND (b->1->>3)::bigint=live.n
          AND NOT EXISTS (
              SELECT FROM pending GROUP BY account_day
              HAVING (gmi.evaluation_balances($1,account_day)->2->>0)::bigint
                  IS DISTINCT FROM {UNIT}*count(*)))
$isolated$;
"""

# Only the migration can add slot 2. After the compare-and-set, rerun the
# complete historical chain (which calls the joint proof above), original
# ledger and three-book checks inside the same transaction. Fail atomically.
_ISOLATE = f"""
DO $role$ BEGIN
    IF current_user<>'gmi_auth_function_owner'
       OR current_setting('transaction_isolation')<>'read committed'
    THEN RAISE EXCEPTION 'Unexpected isolation migration context'; END IF;
END $role$;
SET LOCAL TIME ZONE 'UTC';
SET LOCAL DateStyle='ISO, MDY';
SET LOCAL jit=off;
SET LOCAL join_collapse_limit=4;
SET LOCAL from_collapse_limit=4;
SET LOCAL ROLE gmi_schema_owner;
GRANT INSERT ON gmi.evaluation_panel_isolations TO gmi_auth_function_owner;
CREATE POLICY evaluation_choice_write ON gmi.evaluation_panel_isolations
    FOR INSERT TO gmi_auth_function_owner WITH CHECK (singleton=2
        AND seal=current_setting('gmi.choice_seal')
        AND decision_pin=current_setting('gmi.choice_decision'));
SET LOCAL ROLE gmi_auth_function_owner;
DO $isolate$
DECLARE
    previous_owner text:=current_setting('app.current_user_id',true);
    v_seal text:=current_setting('gmi.choice_seal');
    v_decision text:=current_setting('gmi.choice_decision');
    v_owner uuid; original_row gmi.evaluation_panel_isolations%ROWTYPE;
    evidence record; before_post jsonb; after_post jsonb; open_count bigint;
BEGIN
    SELECT * INTO STRICT original_row FROM gmi.evaluation_panel_isolations;
    v_owner:=original_row.owner_id;
    PERFORM set_config('app.current_user_id',v_owner::text,true);
    IF original_row.singleton<>1 OR original_row.decision_pin=v_decision
       OR gmi.lock_daily_product_execution(v_owner) IS DISTINCT FROM true
       OR EXISTS (SELECT FROM gmi.research_cost_owners
           WHERE owner_user_id<>v_owner AND (active_count<>0 OR held_units<>0))
       OR EXISTS (SELECT FROM gmi.evaluation_tickets WHERE stopped IS NULL)
       OR NOT EXISTS (SELECT FROM gmi.product_queue_control
           WHERE singleton=1 AND NOT accepting AND NOT claiming)
       OR EXISTS (SELECT FROM gmi.product_jobs WHERE closed_at IS NULL)
       OR EXISTS (SELECT FROM gmi.model_queue
           WHERE state IN ('waiting','ready','running','recovering'))
       OR EXISTS (SELECT FROM gmi.source_turns WHERE state IN ('waiting','running'))
       OR EXISTS (SELECT FROM gmi.model_recovery_jobs WHERE state='leased')
       OR EXISTS (SELECT FROM gmi.evaluation_panel_r2 WHERE singleton=7)
    THEN RAISE EXCEPTION 'Unexpected choice isolation state'; END IF;

    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    SELECT p.study,t.ticket,h.operation,c.contact,sent.head,h.account_day,c.checked,
           p.withdrawn,d.balances,d.prior,g.ledger_pin,g.research_paid,
           preview.decision,preview.old_seal INTO STRICT evidence
{_CHOICE}
    WHERE p.owner_id=v_owner AND p.seal=v_seal
      AND g.old_study=original_row.study AND g.old_task=original_row.ticket
      AND g.xmin<>pg_current_xact_id()::xid AND stop.xmin<>pg_current_xact_id()::xid
      AND c.transition_xid<>pg_current_xact_id()
    FOR UPDATE OF p,r,t,h,c,l;

    PERFORM 1 FROM gmi.evaluation_holds pending
        WHERE NOT EXISTS (SELECT FROM gmi.evaluation_results x
            WHERE x.operation=pending.operation) FOR UPDATE;
    GET DIAGNOSTICS open_count = ROW_COUNT;
    IF open_count<>2
    THEN RAISE EXCEPTION 'Unexpected outstanding exposure'; END IF;
    PERFORM 1 FROM gmi.research_cost_owners WHERE owner_user_id=v_owner FOR UPDATE;
    PERFORM 1 FROM gmi.daily_product_days
        WHERE owner_user_id=v_owner AND day IN (original_row.account_day,
                                               evidence.account_day)
        ORDER BY day FOR UPDATE;
    before_post:=gmi.evaluation_balances(v_owner,evidence.account_day);
    IF before_post IS DISTINCT FROM evidence.balances
       OR (before_post->2->>0)::bigint IS DISTINCT FROM
          {UNIT}*(1+(original_row.account_day=evidence.account_day)::int)
       OR evidence.prior IS DISTINCT FROM jsonb_build_array(
           jsonb_build_array({UNIT},before_post->0->1,before_post->0->2,0),
           jsonb_build_array({UNIT},before_post->1->1,before_post->1->2,0),
           jsonb_build_array((before_post->2->>0)::bigint-{UNIT},
               before_post->2->1,before_post->2->2))
    THEN RAISE EXCEPTION 'Choice exposure differs'; END IF;

    UPDATE gmi.research_cost_control SET active_count=0
        WHERE singleton=1 AND NOT enabled AND active_count=1 AND held_units={2 * UNIT};
    IF NOT FOUND THEN RAISE EXCEPTION 'Site execution differs'; END IF;
    UPDATE gmi.research_cost_owners SET active_count=0
        WHERE owner_user_id=v_owner AND active_count=1 AND held_units={2 * UNIT};
    IF NOT FOUND THEN RAISE EXCEPTION 'Account execution differs'; END IF;
    after_post:=gmi.evaluation_balances(v_owner,evidence.account_day);
    INSERT INTO gmi.evaluation_panel_isolations
        (singleton,owner_id,study,ticket,operation,contact,seal,head,account_day,
         checked,withdrawn,isolated_at,decision_pin,before_balances,after_balances)
    VALUES (2,v_owner,evidence.study,evidence.ticket,evidence.operation,
        evidence.contact,v_seal,evidence.head,evidence.account_day,evidence.checked,
        evidence.withdrawn,clock_timestamp(),v_decision,before_post,after_post);

    IF gmi.evaluation_panel_isolated(v_owner,original_row.study,original_row.ticket)
          IS DISTINCT FROM true
        OR NOT EXISTS (SELECT FROM gmi.evaluation_panel_r2 prior
            WHERE prior.singleton=5 AND prior.owner_id=v_owner
              AND prior.old_study=original_row.study
              AND prior.old_task=original_row.ticket
              AND prior.ledger_pin=evidence.ledger_pin AND prior.seal=evidence.old_seal
              AND prior.research_paid=evidence.research_paid
              AND gmi.evaluation_citation_excluded(v_owner,prior.old_study,
                  prior.old_task)->>'decision'=evidence.decision)
        OR evidence.ledger_pin IS DISTINCT FROM (SELECT ({LEDGER})
            FROM (SELECT v_owner AS who,original_row.study AS prior_study,
                original_row.ticket AS prior_task,
                evidence.research_paid AS expected_paid) pins)
    THEN RAISE EXCEPTION 'Invalid choice isolation or historical books'; END IF;
    PERFORM set_config('app.current_user_id',coalesce(previous_owner,''),true);
    PERFORM set_config('gmi.choice_seal','',true);
    PERFORM set_config('gmi.choice_decision','',true);
END
$isolate$;
SET LOCAL ROLE gmi_schema_owner;
DROP POLICY evaluation_choice_write ON gmi.evaluation_panel_isolations;
REVOKE INSERT ON gmi.evaluation_panel_isolations FROM gmi_auth_function_owner;
SET LOCAL ROLE gmi_auth_function_owner;
"""


def isolate(c: Connection, seal: str, decision_pin: str) -> None:
    """Run once after locked catalog admission and installation of STORAGE."""
    if (
        any(
            type(pin) is not str
            or not re.fullmatch("[a-f0-9]{64}", pin)
            or pin == "0" * 64
            for pin in (seal, decision_pin)
        )
        or seal == decision_pin
        or not c.in_transaction()
    ):
        raise ValueError("Expected distinct bound choice pins and a transaction.")
    c.execute(
        text(
            "SELECT set_config('gmi.choice_seal',:seal,true),"
            "set_config('gmi.choice_decision',:decision,true)"
        ),
        {"seal": seal, "decision": decision_pin},
    )
    c.exec_driver_sql(_ISOLATE, execution_options={"no_parameters": True})
