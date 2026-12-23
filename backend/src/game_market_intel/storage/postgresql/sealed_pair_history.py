"""SC149. Reproducible proof of a completed first case and interrupted second.

Only the totals and immutable journal are evidence here. The custodian verifies
the separate canonical ledger, old case identity and new usage permit. A
continued case never reads the previous key-order document or renews its life.
"""

from game_market_intel.storage.postgresql import (
    evaluation_prefix,
    review_transfer_upgrade,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# The destination does not exist during the independent pre-decision read.
# The actual basis is checked against the inserted, stopped ticket in the
# same transaction, then again on each use through evaluation_prefix_count.
BASIS_QUERY = replace_once(
    evaluation_prefix.BASIS_QUERY,
    "JOIN gmi.evaluation_tickets k ON k.ticket=:destination",
    """JOIN (
    SELECT CAST(:destination AS uuid) ticket,CAST(:new_head AS text) binding,
        rr.study,1 AS lane,rr.opens,least(rr.deadline,rr.opens+
        (convert_from(kk.packet,'UTF8')::jsonb#>>'{order,rules,max_seconds}')
        ::integer*interval '1 second') AS deadline
    FROM gmi.evaluation_rosters rr JOIN gmi.evaluation_packets kk USING(study)
    WHERE rr.study=CAST(:new_study AS uuid)
) k ON true""",
)


def _books() -> str:
    """Require all five settlements, including the replacement English review."""
    sql = replace_once(
        review_transfer_upgrade._BOOKS,
        "ARRAY[4,5,6,7,8,9,10,11,12]",
        "ARRAY[19,20,21,22,23]",
    )
    sql = replace_once(sql, " FILTER (WHERE pos.slot<12)", "")
    sql = replace_once(sql, "pos.slot IN (9,10)", "false")
    sql = replace_once(
        sql,
        "CASE WHEN pos.slot=12 THEN 'invalid' ELSE 'answered' END",
        "'answered'",
    )
    sql = replace_once(sql, "cancelled.session_id", "finished.session_id")
    return replace_once(
        sql, "outcome.recorded<=b.withdrawn", "outcome.recorded<=n.stopped"
    )


# The second sample occupied exactly the initial eight permits. Its old
# projections and proposal are not transferable. Bind their metadata only.
_INTERRUPTED = """
JOIN gmi.evaluation_tickets other ON other.study=n.study AND other.lane=2
    AND other.stopped=b.withdrawn AND other.opens>=n.stopped
JOIN gmi.model_queue cancelled ON cancelled.kind='experiment'
    AND cancelled.operation_id=other.ticket AND cancelled.state='cancelled'
    AND cancelled.finished_at=b.withdrawn AND cancelled.owner_user_id=p_owner
JOIN gmi.evaluation_source_windows w ON w.sample=s.samples[2] AND w.study=b.study
    AND w.owner_id=b.owner_id AND w.trial_id=b.trial_id AND w.approval=s.approval
    AND w.activated_at>=other.opens AND w.stopped_at=b.withdrawn
JOIN gmi.evaluation_source_proposals z ON z.ticket=other.ticket
    AND z.kind='collection' AND z.prior=other.binding AND z.proposed<=b.withdrawn
    AND z.rights=completed.rights
JOIN LATERAL (
    SELECT jsonb_agg(jsonb_build_array(c.slot,c.permit,c.binding,c.issued,
        j.observed,j.status,j.received,j.complete,j.cost_nano) ORDER BY c.slot) trace
    FROM gmi.evaluation_source_calls c
    LEFT JOIN gmi.evaluation_source_results j USING(permit)
    WHERE c.sample=w.sample
    HAVING array_agg(c.slot ORDER BY c.slot)=ARRAY[42,43,44,45,46,47,48,49]
       AND bool_and((j.complete AND j.status=200 AND j.cost_nano=0
           AND c.issued>=w.activated_at AND j.observed BETWEEN c.issued AND z.checked)
           IS TRUE)
) calls ON true
JOIN LATERAL (
    SELECT encode(sha256(convert_to(string_agg(
        d.slot::text||'/'||encode(d.checksum,'hex'),',' ORDER BY d.slot),
        'UTF8')),'hex') AS inventory
    FROM gmi.evaluation_projections d WHERE d.ticket=other.ticket
    HAVING array_agg(d.slot ORDER BY d.slot)=ARRAY[42,43,47]
        AND bool_and((d.sample=w.sample AND d.prior=z.prior
            AND d.recorded<=z.proposed) IS TRUE)
) projections ON projections.inventory=z.inventory
"""

_CLOSED = """
    AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets t
        WHERE t.study=n.study AND t.lane NOT IN (1,2))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_leases l
        WHERE l.ticket IN (n.ticket,other.ticket) AND l.until_at>clock_timestamp())
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_windows sw
        WHERE sw.study=n.study AND sw.sample<>w.sample AND
          (sw.sample<>s.samples[1] OR sw.stopped_at IS NULL OR EXISTS (
           SELECT FROM gmi.evaluation_source_calls c WHERE c.sample=sw.sample)))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_endorsements y
        JOIN gmi.evaluation_source_proposals q USING(prior)
        WHERE q.ticket=other.ticket)
    AND (SELECT count(*) FROM gmi.evaluation_source_proposals q
        WHERE q.ticket=other.ticket)=1
    AND NOT EXISTS (SELECT FROM gmi.evaluation_positions v WHERE v.ticket=other.ticket)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_entries e WHERE e.ticket=other.ticket)
    AND (SELECT count(*) FROM gmi.evaluation_risk_checks h WHERE h.ticket=n.ticket)=16
    AND (SELECT count(*) FROM gmi.evaluation_entries e WHERE e.ticket=n.ticket)=20
    AND NOT EXISTS (SELECT FROM gmi.evaluation_entries e1
        LEFT JOIN gmi.evaluation_entries e0 ON e0.ticket=e1.ticket AND e0.seq=e1.seq-1
        WHERE e1.ticket=n.ticket AND (e1.seq>20 OR e1.recorded>n.stopped
           OR e1.prior IS DISTINCT FROM
              CASE WHEN e1.seq=1 THEN n.binding ELSE e0.head END
           OR e1.checksum<>encode(sha256(e1.content),'hex')))
"""

_BOUND = """
    AND b.withdrawn<=next_roster.opens AND n.study<>new_plan.study
    AND b.owner_id=p_owner AND s.owner_id=b.owner_id AND s.trial_id=b.trial_id
    AND new_plan.owner_id=p_owner AND new_plan.trial_id=b.trial_id
    AND next_roster.owner_id=p_owner AND next_roster.trial_id=b.trial_id
    AND next_roster.deadline=new_plan.deadline AND next_roster.approval<>s.approval
    AND next_roster.stopped IS NULL AND new_plan.withdrawn IS NULL
    AND NOT (next_roster.samples && s.samples)
    AND cardinality(next_roster.samples)=2 AND cardinality(s.samples)=2
    AND b.seal=encode(sha256(m.packet),'hex')
    AND new_plan.seal=encode(sha256(next_packet.packet),'hex')
    AND fresh->>'version'='paired-continuation-v1'
    AND fresh#>>'{continuation,ticket}'=p_task::text
    AND fresh#>>'{continuation,terms}'<>curr#>>'{continuation,terms}'
    AND fresh#>>'{continuation,allocation}'<>curr#>>'{continuation,allocation}'
    AND NOT (curr->'continuation' ? 'sealed')
    AND curr#>>'{continuation,ticket}'=n.ticket::text
    AND curr#>>'{continuation,acquisition_seconds}'='180'
    AND curr#>'{continuation,paths}'=
        '[[52,53,54,55,56,57],[42,43,44,45,46,47,48,49,52,53,54,55,56,57]]'::jsonb
    AND jsonb_typeof(curr#>'{continuation,recheck}')='object'
    AND (fresh->'continuation')-ARRAY['ticket','terms','allocation','until','sealed']
        =(curr->'continuation')-ARRAY['ticket','terms','allocation','until']
    AND fresh->'budget'=next_roster.budget AND curr->'budget'=s.budget
    AND new_plan.day_receipt IS DISTINCT FROM b.day_receipt
    AND s.budget#>'{daily,nano}' IS NOT DISTINCT FROM next_roster.budget#>'{daily,nano}'
    AND next_roster.budget-ARRAY['daily','study','scope','samples','approval',
        'research','total']=s.budget-ARRAY['daily','study','scope','samples','approval',
        'research','total']
    AND (next_roster.budget->>'research')::bigint+books.spent
        <=(s.budget->>'research')::bigint
    AND (next_roster.budget->>'total')::bigint+books.spent<=(s.budget->>'total')::bigint
    AND books.spent>0 AND (link->>'withdrawn')::timestamptz=b.withdrawn
    AND link=jsonb_build_object('ticket',n.ticket,'seal',b.seal,'head',pair.head,
        'operations',books.ops,'consumed',books.spent,'ledger',link->>'ledger',
        'case',link->>'case','usage',link->>'usage','withdrawn',link->>'withdrawn',
        'receipt',vote.pin)
    AND (SELECT count(DISTINCT value) FROM unnest(ARRAY[link->>'ledger',link->>'case',
        link->>'usage',p_head,p_rights,p_carry,p_basis,b.seal,new_plan.seal,pair.head])
        AS pins(value) WHERE value ~ '^[a-f0-9]{64}$' AND value<>repeat('0',64))=10
    AND p_head=encode(sha256(convert_to('sealed-pair-v1:'||new_plan.seal||':'
        ||pair.head||':'||(link->>'usage'),'UTF8')),'hex')
"""

# Pin the original verified chain by its immutable approved mapping. Never
# re-open the superseded stops or require the old limited use to still be live.
HISTORY = f"""
SELECT encode(sha256(convert_to(jsonb_build_array(
    'sealed-pair-history-v1',p_owner,b.trial_id,b.seal,n.ticket,n.binding,
    completed.history,completed.consent,completed.actor,completed.basis,
    completed.rights,completed.carry,completed.approved,completed.expires,
    vote.pin,vote.actor,vote.approved,inventory.head,inputs.head,books.ledger,
    pair.head,pair.evidence,pair.checksum,n.stopped,other.ticket,other.binding,
    w.sample,calls.trace,z.inventory,z.proof,z.proposed,withdrawal.request_id,
    withdrawal.actor,b.withdrawn,link,p_seal,p_task,p_head,p_basis,p_rights,p_carry
)::text,'UTF8')),'hex')
FROM gmi.evaluation_drafts completed
JOIN gmi.evaluation_tickets n ON n.ticket=completed.ticket AND n.lane=1
JOIN gmi.evaluation_plans b ON b.study=n.study
JOIN gmi.evaluation_rosters s ON s.study=n.study AND s.stopped=b.withdrawn
JOIN gmi.evaluation_packets m ON m.study=n.study
JOIN gmi.evaluation_decisions withdrawal ON withdrawal.study=n.study
    AND withdrawal.lane=-2 AND withdrawal.decided=b.withdrawn
JOIN gmi.model_queue finished ON finished.kind='experiment'
    AND finished.operation_id=n.ticket AND finished.state='finished'
    AND finished.finished_at=n.stopped AND finished.owner_user_id=p_owner
JOIN gmi.evaluation_attestations vote ON vote.ticket=n.ticket
JOIN gmi.evaluation_entries inventory ON inventory.ticket=n.ticket
    AND inventory.seq=3 AND inventory.kind='inventory' AND inventory.position=3
    AND inventory.prior=vote.prior AND inventory.evidence=vote.proof
    AND inventory.checksum=vote.checksum AND inventory.recorded>=vote.approved
JOIN gmi.evaluation_entries inputs ON inputs.ticket=n.ticket
    AND inputs.seq=4 AND inputs.kind='inputs' AND inputs.position=7
    AND inputs.prior=inventory.head
JOIN gmi.evaluation_entries pair ON pair.ticket=n.ticket
    AND pair.seq=20 AND pair.kind='pair' AND pair.position=23
JOIN gmi.evaluation_plans new_plan ON new_plan.seal=p_seal
JOIN gmi.evaluation_rosters next_roster ON next_roster.study=new_plan.study
JOIN gmi.evaluation_packets next_packet ON next_packet.study=new_plan.study
CROSS JOIN LATERAL (SELECT convert_from(next_packet.packet,'UTF8')::jsonb AS fresh,
    convert_from(m.packet,'UTF8')::jsonb AS curr) packets
CROSS JOIN LATERAL (SELECT fresh#>'{{continuation,sealed}}' AS link) sealed_info
{_books()}
{_INTERRUPTED}
WHERE n.ticket=p_previous AND completed.rechecked19 AND NOT completed.sealed_pair
    AND completed.approved<=vote.approved AND completed.expires>n.stopped
    AND n.stopped<n.deadline AND n.stopped<=b.withdrawn
    AND n.ticket<>p_task AND pair.recorded<=n.stopped
    {_CLOSED}
    {_BOUND}
"""

# One set of input names also works before either new reference row exists.
HISTORY_QUERY = f"""
SELECT h.fingerprint FROM (SELECT CAST(:owner AS uuid) AS p_owner,
    CAST(:task AS uuid) AS p_task,CAST(:previous AS uuid) AS p_previous,
    CAST(:head AS text) AS p_head,CAST(:seal AS text) AS p_seal,
    CAST(:rights AS text) AS p_rights,CAST(:carry AS text) AS p_carry,
    CAST(:basis AS text) AS p_basis) pins
CROSS JOIN LATERAL ({HISTORY}) h(fingerprint)
"""
