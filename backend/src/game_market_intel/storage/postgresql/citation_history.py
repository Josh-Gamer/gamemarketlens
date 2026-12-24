"""SC154. Pin the withdrawn no-send window without reopening any old ticket."""

from game_market_intel.storage.postgresql import comparison_resume_upgrade as prior
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Bind the whole old packet, the inactive inherited first ticket, and the
# unsigned second citation. Only the comparison grant and two use end dates
# are window-specific. No original source or reply is selected.
CLOSED = """
FROM gmi.evaluation_plans abandoned
JOIN gmi.evaluation_packets archive ON archive.study=abandoned.study
    AND encode(sha256(archive.packet),'hex')=abandoned.seal
CROSS JOIN LATERAL (SELECT convert_from(archive.packet,'UTF8')::jsonb doc
    OFFSET 0) archived
CROSS JOIN LATERAL (SELECT archived.doc#>'{continuation,lookup_retry}' pins) saved
JOIN gmi.evaluation_rosters abandoned_set ON abandoned_set.study=abandoned.study
    AND abandoned_set.owner_id=abandoned.owner_id
    AND abandoned_set.trial_id=abandoned.trial_id
    AND abandoned_set.stopped=abandoned.withdrawn
    AND abandoned_set.deadline=abandoned.deadline
    AND cardinality(abandoned_set.samples)=2
JOIN gmi.evaluation_decisions withdrawal154 ON withdrawal154.study=abandoned.study
    AND withdrawal154.lane=-2 AND withdrawal154.decided=abandoned.withdrawn
JOIN gmi.evaluation_tickets inherited154 ON inherited154.study=abandoned.study
    AND inherited154.lane=1 AND inherited154.stopped<inherited154.deadline
    AND inherited154.ticket::text=archived.doc#>>'{continuation,ticket}'
JOIN gmi.evaluation_drafts prior154 ON prior154.ticket=inherited154.ticket
    AND prior154.comparison_retry AND prior154.approved=inherited154.stopped
    AND prior154.expires=abandoned.deadline
    AND NOT coalesce((to_jsonb(prior154)->>'citation_retry')::boolean,false)
JOIN gmi.evaluation_tickets abort ON abort.study=abandoned.study AND abort.lane=2
    AND abort.stopped=abandoned.withdrawn AND abort.opens>=inherited154.stopped
JOIN gmi.model_queue cancelled ON cancelled.operation_id=abort.ticket
    AND cancelled.owner_user_id=abandoned.owner_id AND cancelled.kind='experiment'
    AND cancelled.state='cancelled' AND cancelled.finished_at=abort.stopped
JOIN gmi.evaluation_source_windows dormant ON dormant.study=abandoned.study
    AND dormant.sample=abandoned_set.samples[1] AND dormant.activated_at IS NULL
    AND dormant.stopped_at=inherited154.stopped
JOIN gmi.evaluation_source_windows expired154 ON expired154.study=abandoned.study
    AND expired154.sample=abandoned_set.samples[2]
    AND expired154.activated_at>=abort.opens AND expired154.stopped_at=abort.stopped
JOIN gmi.evaluation_source_proposals unsigned154 ON unsigned154.ticket=abort.ticket
    AND unsigned154.kind='collection' AND unsigned154.prior=abort.binding
    AND unsigned154.rights=prior154.rights
    AND unsigned154.checked>=expired154.activated_at
    AND unsigned154.proposed<=abort.stopped
    AND unsigned154.checked+interval '180 seconds'<=abort.stopped
    AND unsigned154.scope=saved.pins#>>'{observer,citation,scope}'
    AND unsigned154.receipt=saved.pins#>>'{observer,citation,receipt}'
    AND unsigned154.review=saved.pins#>>'{observer,citation,review}'
    AND unsigned154.proof=saved.pins#>>'{observer,citation,proof}'
    AND unsigned154.inventory=saved.pins#>>'{observer,citation,inventory}'
WHERE abandoned.seal=replacement.pins->>'citation_retry'
    AND abandoned.owner_id=replacement.who AND abandoned.trial_id=replacement.trial
    AND abandoned.withdrawn<=replacement.opens
    AND replacement.pins ? 'comparison'
    AND saved.pins=jsonb_set(jsonb_set(jsonb_set(replacement.pins-'citation_retry',
        '{comparison,authority}',saved.pins#>'{comparison,authority}'),
        '{comparison,until}',saved.pins#>'{comparison,until}'),
        '{observer,citation,until}',saved.pins#>'{observer,citation,until}')
    AND (saved.pins#>>'{comparison,until}')::timestamptz=abandoned.deadline
    AND (saved.pins#>>'{observer,citation,until}')::timestamptz=abandoned.deadline
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_endorsements x
        WHERE x.prior=unsigned154.prior)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets x
        WHERE x.study=abandoned.study AND x.lane NOT IN (1,2))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_decisions x
        WHERE x.study=abandoned.study AND x.lane NOT IN (-2,-1,2))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_windows x
        WHERE x.study=abandoned.study AND (x.sample<>ALL(abandoned_set.samples)
            OR x.owner_id<>abandoned.owner_id OR x.trial_id<>abandoned.trial_id
            OR x.approval<>abandoned_set.approval))
    AND NOT EXISTS (SELECT FROM gmi.model_queue x
        WHERE x.operation_id=inherited154.ticket)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_leases x
        WHERE x.ticket=inherited154.ticket
           OR (x.ticket=abort.ticket AND x.until_at>replacement.opens))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_positions x
        WHERE x.ticket IN (inherited154.ticket,abort.ticket)
           OR x.sample=ANY(abandoned_set.samples))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_entries x
        WHERE x.ticket IN (inherited154.ticket,abort.ticket))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_plan x
        WHERE x.sample=ANY(abandoned_set.samples))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_projections x
        WHERE x.ticket IN (inherited154.ticket,abort.ticket)
           OR x.sample=ANY(abandoned_set.samples))
    AND NOT EXISTS (SELECT FROM gmi.source_turns x
        WHERE x.operation_id IN (inherited154.ticket,abort.ticket))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_comparison_tasks x
        WHERE x.ticket IN (inherited154.ticket,abort.ticket))
    AND (SELECT count(*) FROM gmi.evaluation_source_proposals x
        WHERE x.ticket IN (inherited154.ticket,abort.ticket))=1
"""

# Verify all 24 earlier permits, all claims and the old gap using exactly
# the SC153 predicate. Only the additional predecessor pointer is removed.
_HAS = "((nw.doc#>'{continuation,lookup_retry}' ? 'citation_retry') IS TRUE)"
_BASE = replace_once(
    prior._HISTORY,
    "SELECT nw.doc#>'{continuation,lookup_retry}' pins",
    "SELECT (nw.doc#>'{continuation,lookup_retry}')-'citation_retry' pins",
)
HISTORY = replace_once(
    _BASE,
    "AND (used.comparison_retry OR NOT (lk.pins ? 'comparison')))",
    "AND (used.comparison_retry OR NOT (lk.pins ? 'comparison'))"
    f" AND (used.citation_retry OR NOT {_HAS}))",
) + (
    """
    AND (NOT ((fresh#>'{continuation,lookup_retry}' ? 'citation_retry') IS TRUE)
      OR EXISTS (
        SELECT FROM (SELECT fresh#>'{continuation,lookup_retry}' pins,
            new_plan.owner_id who,new_plan.trial_id trial,next_roster.opens) replacement
        CROSS JOIN LATERAL (SELECT prior154.predecessor,prior154.third_op,
           abandoned_set.samples,archived.doc
"""
    + CLOSED
    + """
        ) old154
        WHERE old154.predecessor=completed.predecessor
          AND old154.third_op=completed.third_op
          AND NOT (old154.samples && next_roster.samples)
          AND (old154.doc#>'{continuation,sealed}')-ARRAY['usage','case','ledger']
              =link-ARRAY['usage','case','ledger']
          AND old154.doc#>'{continuation,paths}'=fresh#>'{continuation,paths}'
          AND (old154.doc#>'{targets,1}')-ARRAY['sample','notice']
              =(fresh#>'{targets,1}')-ARRAY['sample','notice']))
"""
)
HISTORY_QUERY = replace_once(prior.HISTORY_QUERY, prior._READER, HISTORY)
