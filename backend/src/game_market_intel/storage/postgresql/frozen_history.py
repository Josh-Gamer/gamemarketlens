"""SC161. Audit the closed control lane and its failed eighth position in place."""

from game_market_intel.research_reports.quality_pair.experiment_segments import (
    SEGMENT_REVIEW,
)
from game_market_intel.storage.postgresql import third_history
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Reuse the contact, no-release and three-book conservation tests for each
# physical operation. The three cited positions have no new postings here.
_POSTINGS = third_history._ACCOUNTING
_CLOSED = """
FROM gmi.evaluation_plans p
JOIN gmi.evaluation_packets k ON k.study=p.study
    AND encode(sha256(k.packet),'hex')=p.seal
CROSS JOIN LATERAL (SELECT convert_from(k.packet,'UTF8')::jsonb page OFFSET 0) archived
CROSS JOIN LATERAL (SELECT archived.page#>'{continuation,lookup_retry}' pins
    OFFSET 0) original
JOIN gmi.evaluation_rosters r ON r.study=p.study AND r.stopped=p.withdrawn
    AND r.owner_id=p.owner_id AND r.trial_id=p.trial_id AND r.deadline=p.deadline
    AND r.budget=archived.page->'budget' AND cardinality(r.samples)=2
JOIN gmi.evaluation_decisions stop ON stop.study=p.study AND stop.lane=-2
    AND stop.decided=p.withdrawn
JOIN gmi.evaluation_tickets first_lane ON first_lane.study=p.study AND first_lane.lane=1
    AND first_lane.ticket::text=archived.page#>>'{continuation,ticket}'
JOIN gmi.evaluation_drafts d ON d.ticket=first_lane.ticket AND d.third_retry
    AND NOT d.frozen_retry AND d.expires=p.deadline AND d.approved=first_lane.stopped
JOIN gmi.evaluation_tickets second160 ON second160.study=p.study AND second160.lane=2
    AND second160.opens>=first_lane.stopped AND second160.stopped=p.withdrawn
JOIN gmi.model_queue job ON job.operation_id=second160.ticket AND job.kind='experiment'
    AND job.owner_user_id=p.owner_id AND job.state='cancelled'
    AND job.finished_at=p.withdrawn AND job.deadline=second160.deadline
JOIN gmi.evaluation_source_windows w ON w.study=p.study AND w.sample=r.samples[2]
    AND w.owner_id=p.owner_id AND w.trial_id=p.trial_id AND w.approval=r.approval
    AND w.opens=second160.opens AND w.deadline=second160.deadline
JOIN gmi.evaluation_entries root ON root.ticket=second160.ticket AND root.seq=1
    AND root.kind='collection' AND root.position=0 AND root.prior=second160.binding
    AND root.evidence=original.pins#>>'{third,root}' AND root.generation=1
    AND root.content=convert_to(root.evidence,'UTF8') AND root.recorded>=w.stopped_at
JOIN gmi.evaluation_entries strategy ON strategy.ticket=second160.ticket
    AND strategy.seq=2
    AND strategy.kind='strategy' AND strategy.position=2 AND strategy.prior=root.head
    AND strategy.evidence=original.pins#>>'{third,strategy_proof}'
    AND strategy.content=convert_to(strategy.evidence,'UTF8')
    AND strategy.generation=1 AND strategy.worker=root.worker
JOIN gmi.evaluation_attestations a ON a.ticket=second160.ticket
    AND a.prior=strategy.head
    AND a.approved>=strategy.recorded AND a.pin=encode(sha256(a.document),'hex')
JOIN gmi.evaluation_entries rubric ON rubric.ticket=a.ticket AND rubric.seq=3
    AND rubric.kind='inventory' AND rubric.position=3 AND rubric.recorded>=a.approved
    AND rubric.prior=a.prior AND rubric.evidence=a.proof AND rubric.checksum=a.checksum
JOIN gmi.evaluation_entries fixed ON fixed.ticket=a.ticket AND fixed.seq=16
    AND fixed.kind='inputs' AND fixed.position=7 AND fixed.recorded>rubric.recorded
JOIN gmi.evaluation_entries last_entry ON last_entry.ticket=a.ticket
    AND last_entry.seq=19
    AND last_entry.recorded<second160.deadline AND last_entry.recorded<=p.withdrawn
WHERE p.owner_id=replacement.who AND p.trial_id=replacement.trial
    AND p.withdrawn<=replacement.opens AND p.seal=replacement.item->>'seal'
    AND p.study::text=replacement.item->>'study'
    AND (replacement.item->>'withdrawn')::timestamptz=p.withdrawn
    AND (replacement.item->>'completed')::timestamptz=last_entry.recorded
    AND replacement.item->>'ticket'=second160.ticket::text
    AND replacement.item->>'sample'=w.sample::text
    AND replacement.item->>'version'='frozen-comparison-v1'
    AND replacement.item->>'protocol'='@PROTOCOL@'
    AND replacement.item->>'inventory'=rubric.evidence
    AND replacement.item->>'signature'=a.pin
    AND replacement.item->>'collection'
        =convert_from(a.document,'UTF8')::jsonb#>>'{schedule,collection}'
    AND replacement.item->>'strategy'
        =convert_from(a.document,'UTF8')::jsonb#>>'{schedule,strategy}'
    AND replacement.item->>'head'=last_entry.head
    AND replacement.item->>'inputs'=fixed.evidence
    AND replacement.item->>'checksum'=fixed.checksum
    AND archived.page->>'version'='paired-continuation-v1'
    AND NOT (archived.page ? 'frozen') AND original.pins ? 'third'
    AND original.pins#>>'{third,authority}'
        <>replacement.pins#>>'{third,authority}'
    AND original.pins#>>'{comparison,authority}'
        <>replacement.pins#>>'{comparison,authority}'
    AND original.pins=jsonb_set(jsonb_set(jsonb_set(jsonb_set(
        replacement.pins,'{third,authority}',original.pins#>'{third,authority}'),
        '{comparison,authority}',
        original.pins#>'{comparison,authority}'),
        '{comparison,until}',original.pins#>'{comparison,until}'),
        '{observer,citation,until}',original.pins#>'{observer,citation,until}')
    AND (original.pins#>>'{comparison,until}')::timestamptz=p.deadline
    AND (original.pins#>>'{observer,citation,until}')::timestamptz=p.deadline
    AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets x
        WHERE x.study=p.study AND x.lane NOT IN (1,2))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_calls x
        WHERE x.sample=ANY(r.samples))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_proposals x
        WHERE x.ticket=a.ticket)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_leases x
        WHERE x.ticket=a.ticket AND x.until_at>replacement.opens)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_entries x
        LEFT JOIN gmi.evaluation_entries prev
            ON prev.ticket=x.ticket AND prev.seq=x.seq-1
        WHERE x.ticket=a.ticket AND (x.seq>19
            OR x.checksum<>encode(sha256(x.content),'hex')
            OR (x.seq>1 AND (prev.head IS DISTINCT FROM x.prior
                OR prev.recorded>x.recorded))
            OR x.head<>encode(sha256(convert_to('paired-entry-v1/'||x.ticket
              ||'/'||x.seq||'/'||x.prior||'/'||x.kind||'/'||x.position||'/'||x.evidence
              ||'/'||x.checksum||'/'||coalesce(x.worker::text,'-')||'/'
              ||coalesce(x.generation::text,'-'),'UTF8')),'hex')))
    AND (SELECT count(*) FROM gmi.evaluation_positions x WHERE x.ticket=a.ticket
        OR x.ticket=first_lane.ticket OR x.sample=ANY(r.samples))=5
    AND (SELECT count(DISTINCT op160.slot) FROM gmi.evaluation_positions op160
        JOIN gmi.evaluation_entries req ON req.ticket=op160.ticket
            AND req.seq=CASE WHEN op160.slot=8 THEN 17 ELSE op160.slot*3-8 END
            AND req.kind='request' AND req.position=op160.slot
            AND req.evidence=op160.pin AND req.checksum=op160.request
        JOIN gmi.evaluation_holds hold160 ON hold160.operation=op160.operation
            AND hold160.issued>=req.recorded AND hold160.reserved_session=job.session_id
            AND hold160.account_day=(hold160.dispatched AT TIME ZONE 'UTC')::date
        JOIN gmi.evaluation_entries sent160 ON sent160.ticket=op160.ticket
            AND sent160.seq=req.seq+1 AND sent160.kind='dispatch'
            AND sent160.position=op160.slot AND sent160.evidence=op160.pin
            AND sent160.recorded>=hold160.dispatched AND sent160.checksum=encode(
                sha256(uuid_send(op160.operation)||decode(op160.request,'hex')),'hex')
        JOIN gmi.evaluation_results result160 ON result160.operation=op160.operation
            AND result160.consumed>0 AND result160.bill IS NOT NULL
            AND result160.state=CASE WHEN op160.slot=8
                THEN 'invalid' ELSE 'answered' END
        JOIN gmi.evaluation_entries ans ON ans.ticket=op160.ticket
            AND ans.seq=req.seq+2 AND ans.kind='response' AND ans.position=op160.slot
            AND ans.checksum=result160.evidence AND ans.evidence=ans.checksum
            AND ans.recorded>=result160.recorded
        JOIN gmi.evaluation_postings debit160 ON debit160.operation=op160.operation
            AND debit160.reason='reserve' AND debit160.account_day=hold160.account_day
            AND debit160.spent_change=0 AND debit160.held_change>=result160.consumed
            AND debit160.held_change=(r.budget->'items'->>(op160.slot-1))::bigint
        JOIN gmi.evaluation_postings paid ON paid.operation=op160.operation
            AND paid.reason='settle' AND paid.account_day=hold160.account_day
            AND paid.held_change=-debit160.held_change
            AND paid.spent_change=result160.consumed
        WHERE op160.ticket=second160.ticket AND op160.sample=w.sample
          AND op160.position=op160.slot AND op160.slot BETWEEN 4 AND 8
          AND op160.operation::text=CASE WHEN op160.slot=8
              THEN replacement.item->>'failed'
              ELSE replacement.item->'operations'->>(op160.slot-4) END
          AND op160.request=replacement.item->'requests'->>(op160.slot-4)
          AND encode(sha256(convert_to(hold160.response_id,'UTF8')),'hex')
              =replacement.item->'responses'->>(op160.slot-4)
          AND result160.consumed=(replacement.item->'amounts'->>(op160.slot-4))::bigint
"""

CLOSED = replace_once(_CLOSED, "@PROTOCOL@", SEGMENT_REVIEW) + _POSTINGS + ")=5\n"

_BOUND = (
    """
    AND (NOT (fresh ? 'frozen') OR EXISTS (
        SELECT FROM (SELECT fresh->'frozen' item,
            fresh#>'{continuation,lookup_retry}' pins,
            new_plan.owner_id who,new_plan.trial_id trial,next_roster.opens) replacement
        CROSS JOIN LATERAL (SELECT d.predecessor,d.third_op,r.samples,
            archived.page,r.budget,first_lane.ticket
"""
    + CLOSED
    + """
        ) old161
        CROSS JOIN LATERAL (SELECT sum(v::bigint) amount,count(*) n
            FROM jsonb_array_elements_text(replacement.item->'amounts') v) history161
        WHERE old161.predecessor=completed.predecessor
          AND old161.third_op=completed.third_op AND old161.ticket<>p_task
          AND history161.n=5 AND history161.amount>0
          AND (next_roster.budget->>'research')::bigint+history161.amount
              <=(old161.budget->>'research')::bigint
          AND (next_roster.budget->>'total')::bigint+history161.amount
              <=(old161.budget->>'total')::bigint
          AND NOT (old161.samples && next_roster.samples)
          AND (old161.page#>'{continuation,sealed}')-ARRAY['usage','case','ledger']
              =link-ARRAY['usage','case','ledger']
          AND old161.page#>'{continuation,paths}'=fresh#>'{continuation,paths}'
          AND (old161.page#>'{targets,1}')-ARRAY['sample','notice']
              =(fresh#>'{targets,1}')-ARRAY['sample','notice']))
"""
)


def _history() -> str:
    parent = (
        "(used.third_retry OR NOT "
        "((nw.doc#>'{continuation,lookup_retry}' ? 'third') IS TRUE))"
    )
    return (
        replace_once(
            third_history.HISTORY,
            parent + ")",
            parent + " AND (used.frozen_retry OR NOT (nw.doc ? 'frozen')))",
        )
        + _BOUND
    )


HISTORY = _history()
HISTORY_QUERY = replace_once(
    third_history.HISTORY_QUERY, third_history.HISTORY, HISTORY
)
