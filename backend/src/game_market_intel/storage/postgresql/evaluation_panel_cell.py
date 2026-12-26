"""SC165. Immutable five-entry R4 history and the sole transferable cell."""

from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    CITATION_LIMIT,
    CITATION_TOTAL,
    ORDERED_FEES,
    UNIT,
)
from game_market_intel.storage.postgresql import evaluation_panel_closed as closed
from game_market_intel.storage.postgresql import evaluation_panel_history as history
from game_market_intel.storage.postgresql import evaluation_panel_start as start
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

_BOOK = replace_once(
    history._BOOKS,
    "t.lane IN (1,2) AND v.position=v.slot AND v.slot BETWEEN 1 AND 23",
    """t.lane=0 AND v.position BETWEEN 1 AND 5 AND v.slot=23+v.position
        AND contacts.n=1""",
)
_BOOK = replace_once(
    _BOOK, "SELECT trial FROM source", "SELECT DISTINCT trial FROM source"
)

OBSERVED = f"""
WITH source AS MATERIALIZED (
    SELECT g.*,p.trial_id trial,p.withdrawn,v.operation,v.pin,v.request,
        encode(sha256(convert_to(h.response_id,'UTF8')),'hex') AS response,
        e.head,x.consumed,x.evidence,t.binding,t.opens AS opened,v.position,
        CASE WHEN v.position<=3 THEN convert_from(e.content,'UTF8')::jsonb
            ->>'review_seal' END AS review_seal
    FROM gmi.evaluation_panel_r2 g
    JOIN gmi.evaluation_plans p ON p.study=g.study AND p.seal=g.seal
        AND p.owner_id=g.owner_id AND p.withdrawn<=clock_timestamp()
    JOIN gmi.evaluation_plans base ON base.study=g.old_study
        AND base.trial_id=p.trial_id AND base.owner_id=g.owner_id
    JOIN gmi.evaluation_rosters r ON r.study=g.study AND r.owner_id=g.owner_id
        AND r.trial_id=p.trial_id AND r.stopped=p.withdrawn AND r.approval=g.approval
    JOIN gmi.evaluation_packets k ON k.study=g.study
        AND sha256(k.packet)=decode(g.seal,'hex')
        AND convert_from(k.packet,'UTF8')::jsonb#>>'{{order,rules,review_protocol}}'
            =g.protocol_hash
    JOIN gmi.evaluation_decisions stop ON stop.study=g.study AND stop.lane=-2
        AND stop.decided=p.withdrawn
    JOIN gmi.evaluation_panel_marker_receipts mr ON mr.study=g.study
    JOIN gmi.evaluation_tickets m1 ON m1.study=g.study AND m1.lane=1
        AND m1.ticket=mr.first_ticket AND m1.stopped=r.opens AND m1.opens=r.opens
    JOIN gmi.evaluation_tickets m2 ON m2.study=g.study AND m2.lane=2
        AND m2.ticket=mr.second_ticket AND m2.stopped=r.opens AND m2.opens=r.opens
    JOIN gmi.evaluation_tickets t ON t.study=g.study AND t.ticket=g.ticket
        AND t.lane=0 AND t.stopped=p.withdrawn AND t.opens>=r.opens
    JOIN gmi.evaluation_panel_starts a ON a.ticket=t.ticket AND a.binding=t.binding
        AND a.protocol_hash=g.protocol_hash AND a.history_pin=g.history_pin
        AND a.auth_until=least(a.idle_deadline,t.deadline,g.deadline)
    JOIN gmi.evaluation_positions v ON v.ticket=t.ticket
        AND v.sample=r.samples[1]
        AND v.position BETWEEN 1 AND 5 AND v.slot=23+v.position
    JOIN gmi.evaluation_holds h ON h.operation=v.operation
        AND h.issued>=a.accepted AND h.response_id IS NOT NULL
    JOIN gmi.model_queue q ON q.operation_id=t.ticket AND q.kind='experiment'
        AND q.owner_user_id=g.owner_id AND q.session_id=h.reserved_session
        AND q.state='cancelled' AND q.finished_at=p.withdrawn
        AND q.deadline=t.deadline AND a.session_pin={start._SESSION}
    JOIN gmi.evaluation_entries f ON f.ticket=t.ticket AND f.seq=1 AND f.kind='panel'
        AND f.head=a.checkpoint AND f.evidence=t.binding AND f.prior=t.binding
        AND f.position=0 AND f.recorded<=a.accepted
    JOIN gmi.evaluation_entries last_step ON last_step.ticket=t.ticket
        AND last_step.seq=3*v.position-2
    JOIN gmi.evaluation_entries b ON b.ticket=t.ticket
        AND b.seq=3*v.position-1 AND b.kind='request'
        AND b.prior=last_step.head AND b.evidence=v.pin
        AND b.checksum=v.request AND b.position=v.position
    JOIN gmi.evaluation_entries z ON z.ticket=t.ticket AND z.seq=3*v.position
        AND z.kind='dispatch'
        AND z.prior=b.head AND z.evidence=v.pin AND z.position=v.position
    JOIN gmi.evaluation_contacts c ON c.operation=v.operation AND c.ordinal=0
        AND c.worker=z.worker AND c.generation=z.generation AND c.head=z.head
        AND c.status='completed' AND c.issued>=z.recorded
    JOIN gmi.evaluation_results x ON x.operation=v.operation
        AND x.state=CASE WHEN v.position=5 THEN 'invalid' ELSE 'answered' END
        AND x.consumed=(ARRAY{list(ORDERED_FEES)}::bigint[])[v.position]
        AND x.recorded<a.auth_until
    JOIN gmi.evaluation_entries e ON e.ticket=t.ticket AND e.seq=1+3*v.position
        AND e.kind='response' AND e.position=v.position AND e.prior=c.head
        AND e.evidence=x.evidence AND e.checksum=x.evidence
        AND (v.position<5 OR e.head=gmi.evaluation_tip(t.ticket))
        AND e.recorded<=t.stopped
    JOIN gmi.evaluation_postings d ON d.operation=v.operation AND d.reason='reserve'
        AND d.held_change={UNIT}
    JOIN gmi.evaluation_risk_checks admit ON admit.ticket=t.ticket
        AND admit.reason='admit' AND admit.exposure=r.review
    WHERE g.singleton=3 AND g.protocol_hash='{ORDERED}'
        AND g.research_paid+{CITATION_LIMIT}::bigint<={CITATION_TOTAL}::bigint
        AND gmi.evaluation_combined_excluded(g.owner_id,g.old_study,g.old_task)
            IS NOT NULL
        AND (SELECT count(*) FROM gmi.evaluation_panel_r2 older
             JOIN gmi.evaluation_plans plan ON plan.study=older.study
             WHERE older.singleton IN (1,2) AND older.owner_id=g.owner_id
               AND older.old_study=g.old_study AND older.old_task=g.old_task
               AND older.ledger_pin=g.ledger_pin AND older.research_paid=g.research_paid
               AND plan.withdrawn<=r.opens)=2
        AND (SELECT count(*) FROM gmi.evaluation_tickets extra
            JOIN gmi.evaluation_positions pos ON pos.ticket=extra.ticket
            WHERE extra.study=g.study)=5
), addresses AS (SELECT operation FROM source),
books AS MATERIALIZED ({_BOOK})
SELECT jsonb_build_object(
    'study',s.study,'ticket',s.ticket,'seal',s.seal,'closed',s.withdrawn,
    'opened',s.opened,'binding',s.binding,
    'entries',jsonb_agg(jsonb_build_object(
        'operation',s.operation,'request',s.request,'pin',s.pin,'response',s.response,
        'paid',s.consumed,'evidence',s.evidence,'review_seal',s.review_seal)
        ORDER BY s.position),
    'decision',encode(sha256(convert_to(jsonb_agg(jsonb_build_array(
        'cell-v5',to_jsonb(s),b.item) ORDER BY s.position)::text,'UTF8')),'hex'))
FROM source s JOIN books b USING(operation)
WHERE s.owner_id=who AND s.old_study=origin_study AND s.old_task=origin_task
GROUP BY s.study,s.ticket,s.seal,s.withdrawn,s.opened,s.binding
HAVING count(*)=5 AND count(DISTINCT s.position)=5 AND count(DISTINCT s.response)=5
    AND count(DISTINCT s.review_seal)=3
    AND bool_and(s.review_seal IS NULL OR s.review_seal ~ '^[a-f0-9]{{64}}$')
"""

SIGNATURE = "evaluation_ordered_history(uuid,uuid,uuid)"
DEFINITION = replace_once(closed.DEFINITION, closed.OBSERVED, OBSERVED)
DEFINITION = replace_once(
    DEFINITION,
    "CREATE FUNCTION gmi.evaluation_panel_excluded(",
    "CREATE FUNCTION gmi.evaluation_ordered_history(",
).replace(closed.SIGNATURE, SIGNATURE)
