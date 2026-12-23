"""SC153. Historical metadata for the two paid answers and two source turns.

Keep the SC150 gap and SC152 citation fences. This predicate neither opens
a material reader nor endorses the unsigned comparison. The custodian checks
the canonical outputs, rebound collection, trace and ledger against the sealed
decision independently. Never parse model or supplier content here.
"""

from game_market_intel.storage.postgresql import observer_history
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once


def inventory(original: str, retry: str, observer: str, comparison: str) -> str:
    """Migration-owned references only. Count 8, 14, 22 or 24 physical permits."""
    return replace_once(
        observer_history.inventory(original, retry, observer),
        "HAVING count(*)=CASE WHEN",
        f"   OR c.sample::text={comparison}\n"
        f"        HAVING count(*)=CASE WHEN {comparison} IS NOT NULL THEN 24 WHEN",
    )


# Resolve the earlier 22 in the lookup query, where w is the SC147 window.
# Inside the nested observer query w is the different, SC151 window.
_PRIOR = observer_history.inventory(
    "w.sample", "win.sample::text", "lk.pins#>>'{observer,sample}'"
)

# One bounded scan in sequence order, including the zero-cost collection
# mark. All three links per answer are checked against the accounting rows.
_JOURNAL = """
JOIN LATERAL (
    SELECT array_agg(e.head ORDER BY e.seq) heads,
           array_agg(e.recorded ORDER BY e.seq) stamps,
           array_agg(e.evidence ORDER BY e.seq) proofs,
           array_agg(e.checksum ORDER BY e.seq) sums
    FROM gmi.evaluation_entries e
    WHERE e.ticket IN (ref1.ticket,ref2.ticket)
    HAVING array_agg(e.seq ORDER BY e.seq)=ARRAY[1,2,3,4,5,6,7]
       AND array_agg(e.kind ORDER BY e.seq)=ARRAY['collection',
            'request','dispatch','response','request','dispatch','response']
       AND array_agg(e.position ORDER BY e.seq)=ARRAY[0,1,1,1,2,2,2]
       AND array_agg(e.recorded ORDER BY e.seq)
            =array_agg(e.recorded ORDER BY e.recorded)
       AND array_agg(e.prior ORDER BY e.seq)=array_prepend(ref2.binding,
            (array_agg(e.head ORDER BY e.seq))[1:6])
       AND bool_and(e.ticket=ref2.ticket AND e.recorded>=signoff.approved
            AND e.recorded<ref2.deadline AND e.recorded<=ref2.stopped
            AND e.head=encode(sha256(convert_to('paired-entry-v1/'||e.ticket||'/'
              ||e.seq||'/'||e.prior||'/'||e.kind||'/'||e.position||'/'||e.evidence
              ||'/'||e.checksum||'/'||coalesce(e.worker::text,'-')||'/'
              ||coalesce(e.generation::text,'-'),'UTF8')),'hex'))
) journal ON journal.proofs[1]=mark.proof
    AND journal.sums[1]=encode(sha256(convert_to(mark.proof,'UTF8')),'hex')
    AND journal.stamps[1]<mark.checked+interval '180 seconds'
    AND journal.heads[7]=cp.pin->>'head'
    AND journal.stamps[7]=(cp.pin->>'completed')::timestamptz
"""

_PAID = """
JOIN LATERAL (
    SELECT jsonb_agg(v.operation ORDER BY v.slot) ops,sum(x.consumed) spent
    FROM gmi.evaluation_positions v
    LEFT JOIN gmi.evaluation_holds h USING(operation)
    LEFT JOIN gmi.evaluation_results x USING(operation)
    LEFT JOIN gmi.evaluation_postings deb ON deb.operation=v.operation
        AND deb.reason='reserve'
    LEFT JOIN gmi.evaluation_postings paid ON paid.operation=v.operation
        AND paid.reason='settle'
    CROSS JOIN LATERAL (
        SELECT count(*)=max(c.ordinal)+1
           AND count(*) FILTER (WHERE c.status='completed')=1
           AND (array_agg(c.status ORDER BY c.ordinal DESC))[1]='completed'
           AND bool_and((c.head=journal.heads[3*v.slot]
               AND c.issued>=journal.stamps[3*v.slot] AND c.received<=x.recorded
               AND c.status IN ('queued','in_progress','completed')) IS TRUE) ok
        FROM gmi.evaluation_contacts c WHERE c.operation=v.operation
    ) seen
    WHERE v.ticket IN (ref1.ticket,ref2.ticket) OR v.sample=ANY(hist.samples)
    HAVING array_agg(v.slot ORDER BY v.slot)=ARRAY[1,2]
       AND bool_and((v.ticket=ref2.ticket AND v.sample=hist.samples[2]
            AND v.position=v.slot AND v.pin=journal.proofs[3*v.slot-1]
            AND v.pin=journal.proofs[3*v.slot]
            AND v.request=journal.sums[3*v.slot-1]
            AND journal.sums[3*v.slot]=encode(sha256(uuid_send(v.operation)
                  ||decode(v.request,'hex')),'hex')
            AND h.issued>=journal.stamps[3*v.slot-1]
            AND h.dispatched<=journal.stamps[3*v.slot]
            AND h.response_id IS NOT NULL AND h.reserved_session=job.session_id
            AND seen.ok AND x.state='answered'
            AND x.recorded BETWEEN h.dispatched AND journal.stamps[3*v.slot+1]
            AND x.evidence=journal.sums[3*v.slot+1]
            AND x.evidence=journal.proofs[3*v.slot+1]
            AND deb.account_day=h.account_day AND paid.account_day=h.account_day
            AND deb.held_change=(hist.budget->'items'->>(v.slot-1))::bigint
            AND deb.held_change>0 AND deb.spent_change=0
            AND paid.held_change=-deb.held_change AND paid.spent_change=x.consumed
            AND x.consumed<=deb.held_change
            AND NOT EXISTS (SELECT FROM gmi.evaluation_postings extra
                WHERE extra.operation=v.operation AND extra.reason='release')
            AND (SELECT count(*) FROM gmi.evaluation_risk_checks r
                WHERE r.ticket=ref2.ticket AND r.operation=v.operation)=3
        ) IS TRUE)
) charges ON charges.spent>0
"""

_REMAINING = """
    AND (nr.budget->>'research')::bigint+charges.spent
        <=(hist.budget->>'research')::bigint
    AND (nr.budget->>'total')::bigint+charges.spent<=(hist.budget->>'total')::bigint
"""

# A plan alone is not a dispatch. Reject any extra actual permit, projection
# or live turn, including those with no matching response.
_SOURCES = """
JOIN LATERAL (
    SELECT jsonb_agg(c.permit ORDER BY c.slot) permits,min(c.issued) started,
           jsonb_agg(encode(d.checksum,'hex') ORDER BY c.slot) checksums
    FROM gmi.evaluation_source_calls c
    LEFT JOIN gmi.evaluation_source_results x USING(permit)
    LEFT JOIN gmi.evaluation_projections d
        ON d.sample=c.sample AND d.slot=c.slot AND d.binding=c.binding
    WHERE c.sample=ANY(hist.samples)
    HAVING array_agg(c.slot ORDER BY c.slot)=ARRAY[52,53]
       AND count(DISTINCT c.binding)=2
       AND bool_and((c.sample=win2.sample AND d.ticket=ref2.ticket
           AND d.prior=journal.heads[7] AND c.issued>=journal.stamps[7]
           AND x.complete AND x.status=200 AND x.received>0 AND x.cost_nano=0
           AND x.observed BETWEEN c.issued AND d.recorded
           AND d.recorded<=ref2.stopped AND d.recorded<ref2.deadline) IS TRUE)
       AND max(d.recorded)<min(c.issued)+interval '180 seconds'
       AND max(d.recorded) FILTER (WHERE c.slot=52)
           <=max(c.issued) FILTER (WHERE c.slot=53)
       AND max(d.generation) FILTER (WHERE c.slot=52)
           <max(d.generation) FILTER (WHERE c.slot=53)
) turns ON turns.started+interval '180 seconds'<=nr.opens
"""

# The independent preflight can verify the closed book before a new budget
# exists. The live eligibility query must also apply _REMAINING below.
PAID_METADATA = _JOURNAL + _PAID + _SOURCES

# Correlate with the SC151 witness already verified by observer_history.
# Restore exactly its SC152 successor's inventory and original citation end.
_CLOSED = """
FROM (SELECT lk.pins->'comparison' pin) cp
JOIN gmi.evaluation_plans prev ON prev.seal=cp.pin->>'prior_seal'
    AND prev.owner_id=np.owner_id AND prev.trial_id=np.trial_id
    AND prev.withdrawn<=nr.opens
JOIN gmi.evaluation_rosters hist ON hist.study=prev.study
    AND hist.stopped=prev.withdrawn AND hist.deadline=prev.deadline
    AND hist.owner_id=prev.owner_id AND hist.trial_id=prev.trial_id
    AND b.withdrawn<=hist.opens AND limits.released<=hist.opens
    AND cardinality(hist.samples)=2
    AND NOT (hist.samples && nr.samples OR hist.samples && s.samples
        OR hist.samples && rr.samples)
JOIN gmi.evaluation_packets pk ON pk.study=prev.study
    AND prev.seal=encode(sha256(pk.packet),'hex')
CROSS JOIN LATERAL (
    SELECT convert_from(pk.packet,'UTF8')::jsonb page OFFSET 0
) archived
CROSS JOIN LATERAL (
    SELECT archived.page#>'{continuation,lookup_retry}' retry
) old_link
JOIN gmi.evaluation_decisions stopped ON stopped.study=prev.study
    AND stopped.lane=-2 AND stopped.decided=prev.withdrawn
JOIN gmi.evaluation_tickets ref1 ON ref1.study=prev.study AND ref1.lane=1
    AND ref1.ticket::text=archived.page#>>'{continuation,ticket}'
    AND ref1.opens=hist.opens AND ref1.stopped<ref1.deadline
JOIN gmi.evaluation_drafts inherited ON inherited.ticket=ref1.ticket
    AND inherited.sealed_pair AND inherited.approved=ref1.stopped
    AND inherited.expires=prev.deadline
    AND (to_jsonb(inherited)->>'observer_retry')::boolean IS TRUE
    AND NOT coalesce((to_jsonb(inherited)->>'comparison_retry')::boolean,false)
    AND inherited.predecessor=completed.predecessor
    AND inherited.third_op=completed.third_op
JOIN gmi.evaluation_source_windows win1 ON win1.study=prev.study
    AND win1.sample=hist.samples[1] AND win1.approval=hist.approval
    AND win1.owner_id=prev.owner_id AND win1.trial_id=prev.trial_id
    AND win1.activated_at IS NULL AND win1.stopped_at=ref1.stopped
    AND win1.opens=ref1.opens AND win1.deadline=ref1.deadline
JOIN gmi.evaluation_tickets ref2 ON ref2.study=prev.study AND ref2.lane=2
    AND ref2.opens>=ref1.stopped AND ref2.stopped=prev.withdrawn
    AND ref2.deadline<=prev.deadline
JOIN gmi.model_queue job ON job.kind='experiment' AND job.operation_id=ref2.ticket
    AND job.state='cancelled' AND job.finished_at=prev.withdrawn
    AND job.owner_user_id=prev.owner_id
JOIN gmi.evaluation_source_windows win2 ON win2.study=prev.study
    AND win2.sample=hist.samples[2] AND win2.approval=hist.approval
    AND win2.owner_id=prev.owner_id AND win2.trial_id=prev.trial_id
    AND win2.activated_at>=ref2.opens AND win2.stopped_at=prev.withdrawn
    AND win2.opens=ref2.opens AND win2.deadline=ref2.deadline
JOIN gmi.evaluation_source_proposals mark ON mark.ticket=ref2.ticket
    AND mark.kind='collection' AND mark.prior=ref2.binding
    AND mark.rights=inherited.rights AND mark.checked>=win2.activated_at
    AND mark.proof=z.proof AND mark.scope=z.scope AND mark.receipt=z.receipt
    AND mark.inventory=z.inventory AND mark.review=z.review
JOIN gmi.evaluation_source_endorsements signoff ON signoff.prior=mark.prior
    AND signoff.approved>=mark.proposed AND signoff.accepted_tx<>mark.issued_tx
"""

_GUARDS = """
WHERE archived.page->>'version'='paired-continuation-v1'
    AND archived.page->'budget'=hist.budget
    AND archived.page#>>'{targets,0,sample}'=win1.sample::text
    AND archived.page#>>'{targets,1,sample}'=win2.sample::text
    AND archived.page#>>'{order,selections,0,target}'=win1.target
    AND archived.page#>>'{order,selections,1,target}'=win2.target
    AND (archived.page#>'{targets,1}')-ARRAY['sample','notice']
        =(nw.doc#>'{targets,1}')-ARRAY['sample','notice']
    AND (archived.page#>'{targets,0}')-ARRAY['sample','notice']
        =(nw.doc#>'{targets,0}')-ARRAY['sample','notice']
    AND archived.page#>>'{continuation,acquisition_seconds}'='180'
    AND archived.page#>'{continuation,paths}'=nw.doc#>'{continuation,paths}'
    AND (archived.page#>'{continuation,sealed}')-ARRAY['usage','case','ledger']
        =(nw.doc#>'{continuation,sealed}')-ARRAY['usage','case','ledger']
    AND old_link.retry#>>'{observer,citation,until}' ~ '(Z|[+]00:00)$'
    AND (old_link.retry#>>'{observer,citation,until}')::timestamptz=prev.deadline
    AND old_link.retry=jsonb_set(jsonb_set(lk.pins-'comparison',
        '{history}',cp.pin->'history'),'{observer,citation,until}',
        old_link.retry#>'{observer,citation,until}')
    AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets t
        WHERE t.study=prev.study AND t.lane NOT IN (1,2))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_decisions r
        WHERE r.study=prev.study AND r.lane NOT IN (-2,-1,2))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_windows r
        WHERE r.study=prev.study AND r.sample NOT IN (win1.sample,win2.sample))
    AND NOT EXISTS (SELECT FROM gmi.model_queue r WHERE r.operation_id=ref1.ticket)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_leases r WHERE r.ticket=ref1.ticket
        OR (r.ticket=ref2.ticket AND r.until_at>nr.opens))
    AND NOT EXISTS (SELECT FROM gmi.source_turns r
        WHERE r.operation_id IN (ref1.ticket,ref2.ticket)
        AND r.state IN ('waiting','running'))
    AND (SELECT count(*) FROM gmi.evaluation_source_proposals r
        WHERE r.ticket IN (ref1.ticket,ref2.ticket))=1
    AND (SELECT count(*) FROM gmi.evaluation_projections r
        WHERE r.ticket IN (ref1.ticket,ref2.ticket) OR r.sample=ANY(hist.samples))=2
"""

# The 14 comparison pins and seven inherited pins must remain distinct.
# Inputs are exact request checksums. Outputs are independently normalized
# values, not the hashes of the full settlement envelopes in the journal.
_DECISION = """
    AND cp.pin=jsonb_build_object('version','comparison-prefix-v1',
        'prior_seal',prev.seal,'ticket',ref2.ticket,'sample',win2.sample,
        'authority',cp.pin->>'authority','history',cp.pin->>'history',
        'operations',charges.ops,'permits',turns.permits,'checksums',turns.checksums,
        'head',journal.heads[7],'ledger',cp.pin->>'ledger',
        'collection',cp.pin->>'collection',
        'inputs',jsonb_build_array(journal.sums[2],journal.sums[5]),
        'outputs',jsonb_build_array(cp.pin#>>'{outputs,0}',cp.pin#>>'{outputs,1}'),
        'receipt',cp.pin->>'receipt','check',cp.pin->>'check',
        'completed',cp.pin->>'completed','consumed',charges.spent,
        'until',cp.pin->>'until')
    AND cp.pin->>'completed' ~ '(Z|[+]00:00)$'
    AND cp.pin->>'until' ~ '(Z|[+]00:00)$'
    AND (cp.pin->>'until')::timestamptz=np.deadline
    AND cp.pin->>'collection'<>z.scope
    AND (SELECT count(DISTINCT h) FROM unnest(ARRAY[
        prev.seal,cp.pin->>'authority',cp.pin->>'history',
        cp.pin#>>'{checksums,0}',cp.pin#>>'{checksums,1}',journal.heads[7],
        cp.pin->>'ledger',cp.pin->>'collection',journal.sums[2],journal.sums[5],
        cp.pin#>>'{outputs,0}',cp.pin#>>'{outputs,1}',cp.pin->>'receipt',
        cp.pin->>'check',op.seal,lk.pins->>'authority',lk.pins->>'history',
        b.seal,z.proof,lk.pins#>>'{observer,authority}',lk.pins#>>'{observer,history}'
    ]) AS hashes(h) WHERE h ~ '^[0-9a-f]{64}$' AND h NOT IN (repeat('0',64),np.seal))=21
    AND (SELECT count(DISTINCT id) FROM unnest(ARRAY[
        ref2.ticket::text,win2.sample::text,cp.pin#>>'{operations,0}',
        cp.pin#>>'{operations,1}',cp.pin#>>'{permits,0}',cp.pin#>>'{permits,1}',
        snd.ticket::text,win.sample::text,gap.permit::text,
        other.ticket::text,w.sample::text
    ]) AS ids(id) WHERE id<>'00000000-0000-0000-0000-000000000000')=11
"""


def eligible() -> str:
    """Extend the old nested proofs without changing what their packets signed."""
    sql = replace_once(
        observer_history.eligible(),
        "WHERE (lk.pins-'observer')=",
        "WHERE (lk.pins-ARRAY['observer','comparison'])=",
    )
    sql = replace_once(
        sql,
        "jsonb_set(lk.pins-'observer',",
        "jsonb_set(lk.pins-ARRAY['observer','comparison'],",
    )
    sql = replace_once(
        sql,
        "AND (used.observer_retry OR NOT (lk.pins ? 'observer')))",
        """AND (used.observer_retry OR NOT (lk.pins ? 'observer'))
            AND (used.comparison_retry OR NOT (lk.pins ? 'comparison')))""",
    )
    sql = replace_once(
        sql,
        "AND cited.third_op=completed.third_op",
        f"""AND cited.third_op=completed.third_op
      AND (NOT (lk.pins ? 'comparison') OR (
            lk.pins#>>'{{observer,citation,version}}'='closed-projection-v1'
            AND lk.pins#>>'{{comparison,history}}'={_PRIOR}))""",
    )
    anchor = "AND s.opens>=op.withdrawn"
    return replace_once(
        sql,
        anchor,
        "AND (NOT (lk.pins ? 'comparison') OR EXISTS (SELECT "
        + _CLOSED
        + PAID_METADATA
        + _GUARDS
        + _REMAINING
        + _DECISION
        + "))\n              "
        + anchor,
    )
