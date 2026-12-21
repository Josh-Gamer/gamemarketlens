"""SC140. Link exactly one sealed, paid draft to a new first research lane.

Derive the ordinary predecessor checks from the immutable SC138 definitions.
No new source permit, approval reuse, settlement or update to a closed ticket.
"""

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.storage.postgresql import (
    evaluation_source_review,
    evaluation_transfer,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

RETAIN = evaluation_transfer.TRANSFER.replace("study_transfer", "study_retain")


def storage() -> str:
    """Same role separation and table protections, no general table grants."""
    raw = evaluation_transfer.storage()
    table, _, _ = raw.partition("CREATE FUNCTION gmi.evaluation_resolved")
    table = replace_once(
        table.replace("evaluation_transfers", "evaluation_drafts"),
        "REFERENCES gmi.evaluation_prefixes,",
        """REFERENCES gmi.evaluation_transfers,
    third_op uuid NOT NULL UNIQUE REFERENCES gmi.evaluation_positions,""",
    )
    return table


def resolve(sql: str) -> str:
    anchor = "JOIN gmi.evaluation_prefixes x ON x.ticket=d.predecessor"
    return replace_once(
        sql,
        anchor,
        anchor
        + """
    UNION ALL
    SELECT z.ticket,x.original,x.first_op,x.second_op,z.consent,z.basis,z.rights,
        z.carry,z.actor,z.approved,z.expires,z.approved_tx
    FROM gmi.evaluation_drafts z
    JOIN gmi.evaluation_transfers d ON d.ticket=z.predecessor
    JOIN gmi.evaluation_prefixes x ON x.ticket=d.predecessor""",
    )


# Body-free and reproducible in an independent UTC audit. Preserve the
# original trace, grant, reviewer, withdrawal, three books and observed day.
HISTORY = f"""
SELECT encode(sha256(convert_to(jsonb_build_array(
    'retained-draft-v1',a.owner_id,a.trial_id,a.seal,a.withdrawn,d.request_id,d.actor,
    x.ticket,x.consent,x.basis,x.rights,x.carry,x.first_op,x.second_op,t.binding,
    e.head,z.prior,z.proof,z.inventory,z.proposed,z.checked,z.scope,z.review,z.receipt,
    y.approved,y.request,y.actor,w.sample,w.approval,calls.trace,
    v.operation,v.pin,v.request,req.head,sent.head,ans.head,ans.recorded,
    h.account_day,h.issued,h.dispatched,result.evidence,result.consumed,result.bill,
    debit.prior,debit.balances,paid.prior,paid.balances,contacts.trace,
    b.seal,n.ticket,n.binding
)::text,'UTF8')),'hex')
FROM gmi.evaluation_transfers u
JOIN gmi.evaluation_prefixes x ON x.ticket=u.predecessor
JOIN gmi.evaluation_tickets t ON t.ticket=u.ticket
JOIN gmi.evaluation_plans a ON a.study=t.study
JOIN gmi.evaluation_rosters r ON r.study=a.study
JOIN gmi.evaluation_packets k ON k.study=a.study
JOIN gmi.evaluation_decisions d ON d.study=t.study AND d.lane=-2
JOIN gmi.evaluation_source_windows w ON w.sample=r.samples[1] AND w.study=a.study
JOIN gmi.evaluation_entries e ON e.ticket=t.ticket AND e.seq=1
JOIN gmi.evaluation_source_proposals z ON z.ticket=t.ticket AND z.prior=e.head
JOIN gmi.evaluation_source_endorsements y ON y.prior=z.prior
JOIN gmi.evaluation_entries mark ON mark.ticket=t.ticket AND mark.seq=2
JOIN gmi.evaluation_entries req ON req.ticket=t.ticket AND req.seq=3
JOIN gmi.evaluation_entries sent ON sent.ticket=t.ticket AND sent.seq=4
JOIN gmi.evaluation_entries ans ON ans.ticket=t.ticket AND ans.seq=5
JOIN gmi.evaluation_positions v ON v.ticket=t.ticket AND v.sample=w.sample
JOIN gmi.evaluation_results result ON result.operation=v.operation
JOIN gmi.evaluation_holds h ON h.operation=v.operation
JOIN gmi.evaluation_postings debit
    ON debit.operation=v.operation AND debit.reason='reserve'
JOIN gmi.evaluation_postings paid ON paid.operation=v.operation AND paid.reason='settle'
JOIN gmi.model_queue q ON q.operation_id=t.ticket AND q.kind='experiment'
JOIN gmi.evaluation_tickets n ON n.ticket=p_task
JOIN gmi.evaluation_plans b ON b.study=n.study
JOIN gmi.evaluation_rosters s ON s.study=b.study
JOIN gmi.evaluation_packets m ON m.study=b.study
CROSS JOIN LATERAL (SELECT convert_from(k.packet,'UTF8')::jsonb AS prev,
    convert_from(m.packet,'UTF8')::jsonb AS curr) pk
CROSS JOIN LATERAL (SELECT curr#>'{{continuation,draft}}' AS saved) link
CROSS JOIN LATERAL (
    SELECT min(c.issued) started,array_agg(c.slot ORDER BY c.slot) slots,
        bool_and(coalesce(j.complete AND j.status=200 AND j.cost_nano=0 AND
            j.observed BETWEEN c.issued AND z.checked,false)) ok,
        jsonb_agg(jsonb_build_array(c.slot,c.permit,c.binding,c.issued,
            j.observed,j.status,j.received,j.complete,j.cost_nano)
            ORDER BY c.slot) trace
    FROM gmi.evaluation_source_calls c
    LEFT JOIN gmi.evaluation_source_results j USING(permit)
    WHERE c.sample=w.sample
) calls
CROSS JOIN LATERAL (
    SELECT jsonb_agg(jsonb_build_array(c.ordinal,c.contact,c.head,c.issued,c.checked,
        c.received,c.status,c.fingerprint) ORDER BY c.ordinal) trace
    FROM gmi.evaluation_contacts c WHERE c.operation=v.operation
    HAVING min(c.ordinal)=0 AND count(*)=max(c.ordinal)+1
        AND bool_and(c.head=sent.head AND c.received IS NOT NULL)
        AND count(*) FILTER (WHERE c.status='completed')=1
        AND (array_agg(c.status ORDER BY c.ordinal DESC))[1]='completed'
) contacts
WHERE u.ticket=p_previous AND x.original=p_origin
    AND x.first_op=p_first AND x.second_op=p_second
    AND u.basis=gmi.evaluation_prefix_basis(
        p_owner,a.trial_id,p_origin,p_previous,p_first,p_second)
    AND a.owner_id=p_owner AND a.trial_id=b.trial_id AND b.owner_id=p_owner
    AND r.owner_id=a.owner_id AND r.trial_id=a.trial_id
    AND s.owner_id=b.owner_id AND s.trial_id=b.trial_id
    AND t.lane=1 AND t.stopped=a.withdrawn AND r.stopped=a.withdrawn
    AND a.withdrawn=d.decided AND a.withdrawn<=s.opens AND s.opens<=clock_timestamp()
    AND q.owner_user_id=p_owner AND q.state='cancelled' AND q.finished_at=a.withdrawn
    AND b.study<>a.study AND n.lane=1 AND b.seal<>a.seal
    AND r.approval<>s.approval AND NOT (r.samples && s.samples)
    AND a.seal=encode(sha256(k.packet),'hex') AND b.seal=encode(sha256(m.packet),'hex')
    AND prev#>'{{continuation,draft}}' IS NULL
    AND prev#>>'{{continuation,acquisition_seconds}}'='180'
    AND curr#>>'{{continuation,acquisition_seconds}}'='180'
    AND prev#>'{{continuation,paths}}'=curr#>'{{continuation,paths}}'
    AND prev#>'{{continuation,allocation}}'<>curr#>'{{continuation,allocation}}'
    AND curr#>>'{{continuation,ticket}}'=n.ticket::text
    AND saved->>'version'='settled-draft-v1' AND saved->>'previous'=t.ticket::text
    AND saved->>'seal'=a.seal AND saved->>'head'=ans.head
    AND saved->>'root'=e.evidence AND saved->>'strategy_proof'=z.proof
    AND saved->>'trace'=z.receipt AND saved->>'operation'=v.operation::text
    AND saved->>'ledger' ~ '^[a-f0-9]{{64}}$'
    AND (saved->>'consumed')::bigint=result.consumed
    AND (saved->>'completed')::timestamptz=ans.recorded
    AND saved->>'response_hash'=encode(sha256(convert_to(h.response_id,'UTF8')),'hex')
    AND r.budget-ARRAY['daily','study','scope','samples','approval','research','total']
      = s.budget-ARRAY['daily','study','scope','samples','approval','research','total']
    AND (s.budget->>'research')::bigint+result.consumed<=(r.budget->>'research')::bigint
    AND (s.budget->>'total')::bigint+result.consumed<=(r.budget->>'total')::bigint
    AND r.budget#>'{{daily,nano}}' IS NOT DISTINCT FROM s.budget#>'{{daily,nano}}'
    AND a.day_receipt IS DISTINCT FROM b.day_receipt
    AND e.kind='collection' AND e.position=0 AND e.prior=t.binding
    AND z.kind='strategy' AND z.rights=u.rights AND z.checked>=e.recorded
    AND z.inventory=({evaluation_source_review.inventory("w.sample", "e.head")})
    AND y.approved BETWEEN z.proposed AND mark.recorded
    AND mark.kind='strategy' AND mark.position=2 AND mark.prior=e.head
    AND mark.evidence=z.proof AND mark.recorded<calls.started+interval '180 seconds'
    AND w.stopped_at<=a.withdrawn AND w.owner_id=p_owner
    AND w.trial_id=a.trial_id AND w.approval=r.approval
    AND calls.started>=e.recorded AND calls.ok
    AND to_jsonb(calls.slots)=prev#>'{{continuation,paths,0}}'
    AND v.position=3 AND v.slot=3 AND result.state='answered'
    AND req.kind='request' AND req.position=3 AND req.prior=mark.head
    AND req.checksum=v.request AND req.evidence=v.pin AND req.recorded>=mark.recorded
    AND sent.kind='dispatch' AND sent.position=3 AND sent.prior=req.head
    AND ans.kind='response' AND ans.position=3 AND ans.prior=sent.head
    AND ans.checksum=result.evidence AND ans.evidence=result.evidence
    AND ans.recorded BETWEEN sent.recorded AND a.withdrawn
    AND h.dispatched<=result.recorded AND result.recorded<=a.withdrawn
    AND h.response_id IS NOT NULL AND debit.account_day=h.account_day
    AND paid.account_day=h.account_day AND debit.held_change>0
    AND debit.held_change=-paid.held_change AND debit.spent_change=0
    AND paid.spent_change=result.consumed AND result.consumed<=debit.held_change
    AND (SELECT count(*) FROM gmi.evaluation_postings WHERE operation=v.operation)=2
    AND (SELECT count(*) FROM gmi.evaluation_positions WHERE ticket=t.ticket)=1
    AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets
        WHERE study=a.study AND ticket<>t.ticket)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_entries
        WHERE ticket=t.ticket AND seq>5)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_leases
        WHERE ticket=t.ticket AND until_at>clock_timestamp())
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_windows other
        WHERE other.study=a.study AND other.sample<>w.sample AND
        (other.activated_at IS NOT NULL OR EXISTS (
            SELECT FROM gmi.evaluation_source_calls WHERE sample=other.sample)))
"""


def gateway() -> str:
    """Use the original operator gate and lock, never renew either old decision."""
    source = evaluation_transfer.gateway()
    source = replace_once(source, evaluation_transfer.HISTORY, HISTORY)
    source = replace_once(
        source,
        "INSERT INTO gmi.evaluation_transfers",
        """IF EXISTS (SELECT FROM gmi.evaluation_transfers WHERE ticket=p_task
        OR consent=p_request OR basis=p_basis OR carry=p_carry OR rights=p_rights)
       OR p_request=p_previous
       OR EXISTS (SELECT FROM gmi.evaluation_positions WHERE operation=p_request)
    THEN RAISE EXCEPTION 'Reused acquisition decision'; END IF;
    INSERT INTO gmi.evaluation_drafts""",
    )
    source = replace_once(
        source,
        "(ticket,predecessor,history,consent,basis,rights,carry,actor,approved,expires)"
        "\n        VALUES(p_task,p_previous,p_history,",
        """(ticket,predecessor,third_op,history,consent,basis,rights,carry,actor,
         approved,expires)
        VALUES(p_task,p_previous,(SELECT operation FROM gmi.evaluation_positions
            WHERE ticket=p_previous AND position=3),p_history,""",
    )
    source = replace_once(
        source,
        f"r.samples[1],3,{charges()[2]}::bigint",
        f"r.samples[1],4,{charges()[3]}::bigint",
    )
    if source.count(evaluation_transfer.TRANSFER) != 2:
        raise ValueError("Changed transfer grants.")
    return replace_once(
        source.replace(evaluation_transfer.TRANSFER, RETAIN),
        "CREATE FUNCTION gmi.study_transfer(",
        "CREATE FUNCTION gmi.study_retain(",
    )


def credit(sql: str) -> str:
    # Verify linked metadata against the original ledger before any new work.
    anchor = "RETURN CASE WHEN lane_no=1 THEN 2 ELSE 0 END;"
    return replace_once(
        sql,
        anchor,
        f"""IF packet#>'{{continuation,draft}}' IS NOT NULL THEN
        IF EXISTS (SELECT FROM gmi.evaluation_positions
            WHERE ticket=first_ticket AND (slot<4 OR position<4))
          OR NOT EXISTS (
            SELECT FROM gmi.evaluation_drafts proof
            CROSS JOIN LATERAL (SELECT proof.predecessor p_previous,
                row_data.original p_origin,who p_owner,first_ticket p_task,
                row_data.first_op p_first,row_data.second_op p_second) pins
            CROSS JOIN LATERAL ({HISTORY}) fingerprint(value)
            WHERE proof.ticket=first_ticket AND proof.history=fingerprint.value
              AND proof.third_op::text=packet#>>'{{continuation,draft,operation}}'
          )
        THEN RAISE EXCEPTION 'Unconfirmed third answer'; END IF;
        RETURN CASE WHEN lane_no=1 THEN 3 ELSE 0 END;
    END IF;
    {anchor}""",
    )


def ordinary(sql: str) -> str:
    gate = "AND convert_from(k.packet,'UTF8')::jsonb->>'deployment'=p_release"
    return replace_once(
        sql,
        gate,
        gate + "\n          AND convert_from(k.packet,'UTF8')::jsonb"
        "#>'{continuation,draft}' IS NULL",
    )


def within(sql: str) -> str:
    return replace_once(
        sql,
        "JOIN gmi.evaluation_results r ON r.operation IN (x.first_op,x.second_op)",
        """LEFT JOIN gmi.evaluation_drafts draft ON draft.ticket=x.ticket
          JOIN gmi.evaluation_results r
            ON r.operation IN (x.first_op,x.second_op,draft.third_op)""",
    )
