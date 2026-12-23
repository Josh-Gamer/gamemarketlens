"""SC152. Validate closed acquisition metadata and any separate citation."""

from game_market_intel.storage.postgresql import lookup_retry_upgrade as lookup
from game_market_intel.storage.postgresql import sealed_pair_history
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# The SC147 and SC151 second lanes stopped at exactly the same boundary.
# Reuse the checked slots, successful results and projection inventory. Return
# only historical permit identities and the original acquisition start time.
_INTERRUPTED = replace_once(
    sealed_pair_history._INTERRUPTED,
    "jsonb_agg(jsonb_build_array(c.slot,c.permit,c.binding,c.issued,\n"
    "        j.observed,j.status,j.received,j.complete,j.cost_nano) ORDER BY c.slot)"
    " trace",
    "array_agg(c.permit ORDER BY c.slot) permits,min(c.issued) started",
)
_INTERRUPTED = replace_once(
    _INTERRUPTED,
    "cancelled.owner_user_id=p_owner",
    "cancelled.owner_user_id=b.owner_id",
)
_INTERRUPTED = replace_once(
    _INTERRUPTED,
    "WHERE d.ticket=other.ticket",
    "WHERE d.ticket=other.ticket OR d.sample=w.sample",
)
_INTERRUPTED = replace_once(
    _INTERRUPTED,
    "d.sample=w.sample AND d.prior=z.prior",
    "d.ticket=other.ticket AND d.sample=w.sample AND d.prior=z.prior",
)

# Both the pre-registration reader and the installed decision use this
# predicate. Callers pin owner, trial, seal and the two cutoff comparisons
# (withdrawal and released) to their independently verified context.
CLOSED = f"""
FROM gmi.evaluation_plans b
JOIN gmi.evaluation_packets m ON m.study=b.study
    AND b.seal=encode(sha256(m.packet),'hex')
CROSS JOIN LATERAL (SELECT convert_from(m.packet,'UTF8')::jsonb doc) packet_data
JOIN gmi.evaluation_rosters s ON s.study=b.study AND s.stopped=b.withdrawn
    AND s.owner_id=b.owner_id AND s.trial_id=b.trial_id AND s.deadline=b.deadline
    AND cardinality(s.samples)=2
JOIN gmi.evaluation_decisions wd ON wd.study=b.study
    AND wd.lane=-2 AND wd.decided=b.withdrawn
JOIN gmi.evaluation_tickets n ON n.study=b.study AND n.lane=1
    AND n.ticket::text=doc#>>'{{continuation,ticket}}'
    AND n.opens=s.opens AND n.stopped<n.deadline
JOIN gmi.evaluation_drafts completed ON completed.ticket=n.ticket
    AND completed.sealed_pair AND completed.approved=n.stopped
    AND completed.expires=b.deadline
    AND (to_jsonb(completed)->>'lookup_retry')::boolean IS TRUE
    AND NOT coalesce((to_jsonb(completed)->>'observer_retry')::boolean,false)
JOIN gmi.evaluation_source_windows shut ON shut.study=b.study
    AND shut.sample=s.samples[1] AND shut.approval=s.approval
    AND shut.owner_id=b.owner_id AND shut.trial_id=b.trial_id
    AND shut.activated_at IS NULL AND shut.stopped_at=n.stopped
    AND shut.opens=n.opens AND shut.deadline=n.deadline
{_INTERRUPTED}
CROSS JOIN LATERAL (
    SELECT greatest(calls.started+interval '180 seconds',max(l.until_at)) released
    FROM gmi.evaluation_leases l WHERE l.ticket=other.ticket
) limits
WHERE doc->>'version'='paired-continuation-v1'
  AND doc#>>'{{continuation,acquisition_seconds}}'='180'
  AND doc#>>'{{targets,0,sample}}'=shut.sample::text
  AND doc#>>'{{targets,1,sample}}'=w.sample::text
  AND doc#>>'{{order,selections,1,target}}'=w.target
  AND z.proposed<calls.started+interval '180 seconds'
  AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets x
      WHERE x.study=b.study AND x.lane NOT IN (1,2))
  AND NOT EXISTS (SELECT FROM gmi.evaluation_decisions x
      WHERE x.study=b.study AND x.lane NOT IN (-2,-1,2))
  AND NOT EXISTS (SELECT FROM gmi.model_queue x WHERE x.operation_id=n.ticket)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_leases x WHERE x.ticket=n.ticket)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_source_calls x WHERE x.sample=shut.sample)
  AND NOT EXISTS (SELECT FROM gmi.evaluation_source_windows x
      WHERE x.study=b.study AND x.sample NOT IN (shut.sample,w.sample))
  AND NOT EXISTS (SELECT FROM gmi.evaluation_positions x
      WHERE x.ticket IN (n.ticket,other.ticket))
  AND NOT EXISTS (SELECT FROM gmi.evaluation_entries x
      WHERE x.ticket IN (n.ticket,other.ticket))
  AND NOT EXISTS (SELECT FROM gmi.source_turns x
      WHERE x.operation_id IN (n.ticket,other.ticket)
        AND x.state IN ('waiting','running'))
  AND (SELECT count(*) FROM gmi.evaluation_source_proposals x
      WHERE x.ticket IN (n.ticket,other.ticket))=1
  AND NOT EXISTS (SELECT FROM gmi.evaluation_source_endorsements x
      WHERE x.prior=z.prior)
"""

# The observer decision is nested under the unchanged lookup risk decision.
# Recompute both inventories. A new reference cannot amend the original gap.
_PRIOR = lookup._inventory("w.sample", "win.sample::text")
_OBSERVER = f"""
      AND (NOT (lk.pins ? 'observer') OR (
        lk.pins#>>'{{observer,history}}'={_PRIOR}
        AND EXISTS (
            SELECT {CLOSED}
              AND b.seal=lk.pins#>>'{{observer,prior_seal}}'
              AND b.owner_id=np.owner_id AND b.trial_id=np.trial_id
              AND b.withdrawn<=nr.opens AND released<=nr.opens
              AND s.opens>=op.withdrawn AND s.approval NOT IN (rr.approval,nr.approval)
              AND NOT (s.samples && nr.samples OR s.samples && rr.samples)
              AND completed.predecessor=cited.predecessor
              AND completed.third_op=cited.third_op
              AND doc#>'{{continuation,paths}}'=nw.doc#>'{{continuation,paths}}'
              AND (doc#>'{{continuation,sealed}}')-ARRAY['usage','case','ledger']
                 =(nw.doc#>'{{continuation,sealed}}')-ARRAY['usage','case','ledger']
              AND doc#>'{{continuation,lookup_retry}}'=
                  jsonb_set(lk.pins-'observer','{{history}}',lk.pins#>'{{observer,history}}')
              AND (lk.pins->'observer')-'citation'=jsonb_build_object(
                  'prior_seal',b.seal,
                  'ticket',other.ticket,'sample',w.sample,'proposal',z.proof,
                  'authority',lk.pins#>>'{{observer,authority}}',
                  'history',lk.pins#>>'{{observer,history}}')
              AND (NOT (lk.pins->'observer' ? 'citation') OR EXISTS (
                  SELECT FROM (SELECT lk.pins#>'{{observer,citation}}' item) cite
                  WHERE item=jsonb_build_object(
                      'version','closed-projection-v1','scope',z.scope,
                      'receipt',z.receipt,'review',z.review,'proof',z.proof,
                      'inventory',z.inventory,'prior',z.prior,'check',item->>'check',
                      'checked',item->>'checked','cutoff',item->>'cutoff',
                      'until',item->>'until','checksums',(
                          SELECT jsonb_agg(encode(d.checksum,'hex') ORDER BY d.slot)
                          FROM gmi.evaluation_projections d
                          WHERE d.ticket=other.ticket AND d.sample=w.sample
                              AND d.prior=z.prior AND d.recorded<=z.checked))
                    AND item->>'check'<>lk.pins#>>'{{observer,authority}}'
                    AND (SELECT count(DISTINCT h) FROM unnest(ARRAY[
                            z.scope,z.receipt,z.review,z.proof,z.inventory,z.prior,
                            item->>'check',item#>>'{{checksums,0}}',
                            item#>>'{{checksums,1}}',item#>>'{{checksums,2}}'
                        ]) AS stamps(h) WHERE h ~ '^[0-9a-f]{{64}}$'
                          AND h<>repeat('0',64))=10
                    AND item->>'checked' ~ '(Z|[+]00:00)$'
                    AND item->>'cutoff' ~ '(Z|[+]00:00)$'
                    AND item->>'until' ~ '(Z|[+]00:00)$'
                    AND (item->>'checked')::timestamptz=z.checked
                    AND (item->>'cutoff')::timestamptz BETWEEN calls.started
                        AND z.checked
                    AND (item->>'until')::timestamptz=np.deadline
                    AND jsonb_array_length(item->'checksums')=3
                    AND (packet_data.doc#>'{{targets,1}}')-ARRAY['sample','notice']
                        =(nw.doc#>'{{targets,1}}')-ARRAY['sample','notice']
              ))
              AND (SELECT count(DISTINCT h) FROM unnest(ARRAY[b.seal,z.proof,
                  op.seal,np.seal,lk.pins->>'authority',lk.pins->>'history',
                  lk.pins#>>'{{observer,authority}}',lk.pins#>>'{{observer,history}}'])
                  AS pins(h) WHERE h ~ '^[0-9a-f]{{64}}$' AND h<>repeat('0',64))=8
        )))
"""


def eligible() -> str:
    """Keep the SC149 gap fence and exclude all but one matching successor."""
    sql = replace_once(
        lookup._ELIGIBLE,
        "WHERE lk.pins=jsonb_build_object",
        "WHERE (lk.pins-'observer')=jsonb_build_object",
    )
    return replace_once(
        sql,
        "AND xt.study<>np.study)",
        """AND xt.study<>np.study
            AND (used.observer_retry OR NOT (lk.pins ? 'observer')))
      AND cited.predecessor=completed.predecessor
      AND cited.third_op=completed.third_op"""
        + _OBSERVER,
    )


def inventory(original: str, retry: str, observer: str) -> str:
    """The second sample spent 8, 14 or 22 distinct non-transferable permits."""
    sql = replace_once(
        lookup._inventory(original, retry),
        "HAVING count(*)=CASE WHEN",
        f"   OR c.sample::text={observer}\n"
        f"        HAVING count(*)=CASE WHEN {observer} IS NOT NULL THEN 22 WHEN",
    )
    return sql
