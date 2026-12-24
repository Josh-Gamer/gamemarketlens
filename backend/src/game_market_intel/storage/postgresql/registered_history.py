"""SC156. Bind one withdrawn, already registered comparison to its successor.

The earlier target was signed and checkpointed. The expired comparison was
not signed. Neither is a new call, a live approval or a charge. Continue to
prove the paid answers, the four original pages and the SC154 reversal.
"""

from game_market_intel.storage.postgresql import citation_handoff, dispatch_history
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# This fragment also serves the independent reader. Bind the unsigned
# proposal to the actual SC154 inventory, without reading any projection.
CLOSED = (
    """
FROM gmi.evaluation_plans plan156
JOIN gmi.evaluation_packets packet156 ON packet156.study=plan156.study
    AND encode(sha256(packet156.packet),'hex')=plan156.seal
CROSS JOIN LATERAL (SELECT convert_from(packet156.packet,'UTF8')::jsonb page
    OFFSET 0) oldpage156
CROSS JOIN LATERAL (SELECT oldpage156.page#>'{continuation,lookup_retry}' pins
    OFFSET 0) original156
JOIN gmi.evaluation_rosters roster156 ON roster156.study=plan156.study
    AND roster156.owner_id=plan156.owner_id AND roster156.trial_id=plan156.trial_id
    AND roster156.stopped=plan156.withdrawn AND roster156.deadline=plan156.deadline
    AND cardinality(roster156.samples)=2
JOIN gmi.evaluation_decisions stop156 ON stop156.study=plan156.study
    AND stop156.lane=-2 AND stop156.decided=plan156.withdrawn
JOIN gmi.evaluation_tickets first156 ON first156.study=plan156.study
    AND first156.lane=1 AND first156.stopped<first156.deadline
    AND first156.ticket::text=oldpage156.page#>>'{continuation,ticket}'
JOIN gmi.evaluation_drafts link156 ON link156.ticket=first156.ticket
    AND link156.dispatch_retry AND NOT link156.registered_retry
    AND link156.approved=first156.stopped AND link156.expires=plan156.deadline
JOIN gmi.evaluation_source_windows dormant156 ON dormant156.study=plan156.study
    AND dormant156.sample=roster156.samples[1] AND dormant156.activated_at IS NULL
    AND dormant156.stopped_at=first156.stopped
JOIN gmi.evaluation_tickets second156 ON second156.study=plan156.study
    AND second156.lane=2 AND second156.opens>=first156.stopped
    AND second156.stopped=plan156.withdrawn
JOIN gmi.model_queue job156 ON job156.operation_id=second156.ticket
    AND job156.owner_user_id=plan156.owner_id AND job156.kind='experiment'
    AND job156.state='cancelled' AND job156.finished_at=plan156.withdrawn
JOIN gmi.evaluation_source_windows win156 ON win156.study=plan156.study
    AND win156.sample=roster156.samples[2] AND win156.activated_at>=second156.opens
    AND win156.stopped_at=second156.stopped AND win156.deadline=second156.deadline
    AND win156.target=oldpage156.page#>>'{order,selections,1,target}'
JOIN """
    + citation_handoff.EFFECTIVE
    + """ cited156
    ON cited156.ticket=second156.ticket AND cited156.kind='collection'
    AND cited156.prior=second156.binding AND cited156.rights=link156.rights
    AND cited156.checked>=win156.activated_at
    AND cited156.scope=original156.pins#>>'{observer,citation,scope}'
    AND cited156.receipt=original156.pins#>>'{observer,citation,receipt}'
    AND cited156.review=original156.pins#>>'{observer,citation,review}'
    AND cited156.proof=original156.pins#>>'{observer,citation,proof}'
    AND cited156.inventory=original156.pins#>>'{observer,citation,inventory}'
JOIN gmi.evaluation_source_endorsements vote156 ON vote156.prior=cited156.prior
    AND vote156.approved>=cited156.proposed AND vote156.accepted_tx<>cited156.issued_tx
JOIN gmi.evaluation_entries root156 ON root156.ticket=second156.ticket
    AND root156.seq=1 AND root156.kind='collection' AND root156.position=0
    AND root156.prior=cited156.prior AND root156.evidence=cited156.proof
    AND root156.recorded>=vote156.approved AND root156.recorded<second156.deadline
    AND root156.recorded<cited156.checked+interval '180 seconds'
    AND root156.content=convert_to(root156.evidence,'UTF8')
    AND root156.checksum=encode(sha256(root156.content),'hex')
JOIN gmi.evaluation_source_proposals strategy156 ON strategy156.ticket=second156.ticket
    AND strategy156.kind='strategy' AND strategy156.prior=root156.head
    AND strategy156.rights=link156.rights AND strategy156.checked>=root156.recorded
    AND strategy156.proposed<second156.deadline
    AND strategy156.checked+interval '180 seconds'<=plan156.withdrawn
JOIN gmi.evaluation_plans pages156 ON pages156.seal=original156.pins->>'dispatch_retry'
    AND pages156.owner_id=plan156.owner_id AND pages156.trial_id=plan156.trial_id
    AND pages156.withdrawn<=roster156.opens
JOIN gmi.evaluation_tickets source156 ON source156.study=pages156.study
    AND source156.lane=2 AND source156.stopped=pages156.withdrawn
JOIN gmi.evaluation_source_proposals signed156 ON signed156.ticket=source156.ticket
    AND signed156.kind='strategy' AND signed156.receipt=strategy156.receipt
    AND signed156.inventory=strategy156.inventory
WHERE plan156.seal=replacement.pins->>'registered_retry'
    AND plan156.owner_id=replacement.who AND plan156.trial_id=replacement.trial
    AND plan156.withdrawn<=replacement.opens AND replacement.pins ? 'dispatch_retry'
    AND original156.pins=jsonb_set(jsonb_set(jsonb_set(
        replacement.pins-'registered_retry',
        '{comparison,authority}',original156.pins#>'{comparison,authority}'),
        '{comparison,until}',original156.pins#>'{comparison,until}'),
        '{observer,citation,until}',original156.pins#>'{observer,citation,until}')
    AND (original156.pins#>>'{comparison,until}')::timestamptz=plan156.deadline
    AND (original156.pins#>>'{observer,citation,until}')::timestamptz=plan156.deadline
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_endorsements x
        WHERE x.prior=strategy156.prior)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets x
        WHERE x.study=plan156.study AND x.lane NOT IN (1,2))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_decisions x
        WHERE x.study=plan156.study AND x.lane NOT IN (-2,-1,2))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_windows x
        WHERE x.study=plan156.study AND (x.sample<>ALL(roster156.samples)
            OR x.owner_id<>plan156.owner_id OR x.trial_id<>plan156.trial_id
            OR x.approval<>roster156.approval))
    AND NOT EXISTS (SELECT FROM gmi.model_queue x WHERE x.operation_id=first156.ticket)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_leases x
        WHERE x.ticket=first156.ticket OR
            (x.ticket=second156.ticket AND x.until_at>replacement.opens))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_positions x
        WHERE x.ticket IN (first156.ticket,second156.ticket)
            OR x.sample=ANY(roster156.samples))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_entries x
        WHERE x.ticket=first156.ticket OR (x.ticket=second156.ticket AND x.seq<>1))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_plan x
        WHERE x.sample=ANY(roster156.samples))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_calls x
        WHERE x.sample=ANY(roster156.samples))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_projections x
        WHERE x.ticket IN (first156.ticket,second156.ticket)
            OR x.sample=ANY(roster156.samples))
    AND NOT EXISTS (SELECT FROM gmi.source_turns x
        WHERE x.operation_id IN (first156.ticket,second156.ticket))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_comparison_tasks x
        WHERE x.ticket IN (first156.ticket,second156.ticket))
    AND (SELECT count(*) FROM gmi.evaluation_source_proposals x
        WHERE x.ticket IN (first156.ticket,second156.ticket))=2
"""
)


def _history() -> str:
    # Older checks must see their own wire shape. SC155 and SC156 share
    # the same 28 permits, so no change to the inventory or exposure.
    sql = replace_once(
        dispatch_history.HISTORY,
        "-ARRAY['citation_retry','dispatch_retry'] pins",
        "-ARRAY['citation_retry','dispatch_retry','registered_retry'] pins",
    )
    sql = replace_once(
        sql,
        "jsonb_set((fresh#>'{continuation,lookup_retry}')-'dispatch_retry',",
        "jsonb_set((fresh#>'{continuation,lookup_retry}')"
        "-ARRAY['dispatch_retry','registered_retry'],",
    )
    sql = replace_once(
        sql,
        "SELECT fresh#>'{continuation,lookup_retry}' pins,",
        "SELECT (fresh#>'{continuation,lookup_retry}')-'registered_retry' pins,",
    )
    prior = f"AND (used.dispatch_retry OR NOT {dispatch_history._HAS}))"
    return replace_once(
        sql,
        prior,
        prior[:-1] + " AND (used.registered_retry OR NOT "
        "((nw.doc#>'{continuation,lookup_retry}' ? 'registered_retry') IS TRUE)))",
    )


HISTORY = (
    _history()
    + """
    AND (NOT ((fresh#>'{continuation,lookup_retry}' ? 'registered_retry') IS TRUE)
      OR EXISTS (
        SELECT FROM (SELECT fresh#>'{continuation,lookup_retry}' pins,
            new_plan.owner_id who,new_plan.trial_id trial,next_roster.opens) replacement
        CROSS JOIN LATERAL (SELECT link156.predecessor,link156.third_op,
            roster156.samples,oldpage156.page
"""
    + CLOSED
    + """
        ) prior156
        WHERE prior156.predecessor=completed.predecessor
          AND prior156.third_op=completed.third_op
          AND NOT (prior156.samples && next_roster.samples)
          AND (prior156.page#>'{continuation,sealed}')-ARRAY['usage','case','ledger']
              =link-ARRAY['usage','case','ledger']
          AND prior156.page#>'{continuation,paths}'=fresh#>'{continuation,paths}'
          AND (prior156.page#>'{targets,1}')-ARRAY['sample','notice']
              =(fresh#>'{targets,1}')-ARRAY['sample','notice']))
"""
)
HISTORY_QUERY = replace_once(
    dispatch_history.HISTORY_QUERY, dispatch_history.HISTORY, HISTORY
)
