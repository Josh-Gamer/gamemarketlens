"""SC163. Require the first settled invalid review and the original liability.

Only immutable accounting metadata crosses this boundary. No response body,
request text, credential or prior anonymous mapping is exposed.
"""

from game_market_intel.research_reports.quality_pair.experiment_panel_relations import (
    PROTOCOL,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_risk import (
    COMBINED_LIMIT,
    PRIOR_FEE,
    TOTAL_LIMIT,
    UNIT,
)
from game_market_intel.storage.postgresql import evaluation_panel_history as history
from game_market_intel.storage.postgresql import evaluation_panel_start as start
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

# Same accounting verification as research, for exactly one initial review.
_BOOK = replace_once(
    history._BOOKS,
    "t.lane IN (1,2) AND v.position=v.slot AND v.slot BETWEEN 1 AND 23",
    """t.lane=0 AND v.position=1 AND v.slot=24
        AND contacts.n=1 AND x.state='invalid'""",
)

# This same projection is available to an independent pre-upgrade reader.
# Do not depend on the new function, a live session or a still-active lease.
OBSERVED = f"""
WITH source AS MATERIALIZED (
    SELECT g.*,p.trial_id trial,p.withdrawn,v.operation,v.pin,v.request,
        encode(sha256(convert_to(h.response_id,'UTF8')),'hex') AS response,
        e.head,x.consumed,x.evidence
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
        AND v.sample=r.samples[1] AND v.position=1 AND v.slot=24
    JOIN gmi.evaluation_holds h ON h.operation=v.operation
        AND h.issued>=a.accepted AND h.response_id IS NOT NULL
    JOIN gmi.model_queue q ON q.operation_id=t.ticket AND q.kind='experiment'
        AND q.owner_user_id=g.owner_id AND q.session_id=h.reserved_session
        AND q.state='cancelled' AND q.finished_at=p.withdrawn
        AND q.deadline=t.deadline AND a.session_pin={start._SESSION}
    JOIN gmi.evaluation_entries f ON f.ticket=t.ticket AND f.seq=1 AND f.kind='panel'
        AND f.head=a.checkpoint AND f.evidence=t.binding AND f.prior=t.binding
        AND f.position=0 AND f.recorded<=a.accepted
    JOIN gmi.evaluation_entries b ON b.ticket=t.ticket AND b.seq=2 AND b.kind='request'
        AND b.prior=f.head AND b.evidence=v.pin
        AND b.checksum=v.request AND b.position=1
    JOIN gmi.evaluation_entries z ON z.ticket=t.ticket AND z.seq=3 AND z.kind='dispatch'
        AND z.prior=b.head AND z.evidence=v.pin AND z.position=1
    JOIN gmi.evaluation_contacts c ON c.operation=v.operation AND c.ordinal=0
        AND c.worker=z.worker AND c.generation=z.generation AND c.head=z.head
        AND c.status='completed' AND c.issued>=z.recorded
    JOIN gmi.evaluation_results x ON x.operation=v.operation AND x.state='invalid'
        AND x.consumed={PRIOR_FEE} AND x.recorded<a.auth_until
    JOIN gmi.evaluation_entries e ON e.ticket=t.ticket AND e.seq=4
        AND e.kind='response' AND e.position=1 AND e.prior=c.head
        AND e.evidence=x.evidence AND e.checksum=x.evidence
        AND e.head=gmi.evaluation_tip(t.ticket) AND e.recorded<=t.stopped
    JOIN gmi.evaluation_postings d ON d.operation=v.operation AND d.reason='reserve'
        AND d.held_change={UNIT}
    JOIN gmi.evaluation_risk_checks admit ON admit.ticket=t.ticket
        AND admit.reason='admit' AND admit.exposure=r.review
    WHERE g.singleton=1 AND g.protocol_hash='{PROTOCOL}'
        AND g.research_paid+{COMBINED_LIMIT}::bigint<={TOTAL_LIMIT}::bigint
        AND gmi.evaluation_panel_isolated(g.owner_id,g.old_study,g.old_task) IS TRUE
        AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets extra
            JOIN gmi.evaluation_positions pos ON pos.ticket=extra.ticket
            WHERE extra.study=g.study AND pos.operation<>v.operation)
), addresses AS (SELECT operation FROM source),
books AS MATERIALIZED ({_BOOK})
SELECT jsonb_build_object(
    'study',s.study,'ticket',s.ticket,'seal',s.seal,'closed',s.withdrawn,
    'operation',s.operation,'request',s.request,'pin',s.pin,'response',s.response,
    'paid',s.consumed,'decision',encode(sha256(convert_to(
        jsonb_build_array('excluded-v3',to_jsonb(s),b.item)::text,'UTF8')),'hex'))
FROM source s JOIN books b USING(operation)
WHERE s.owner_id=who AND s.old_study=origin_study AND s.old_task=origin_task
"""

SIGNATURE = "evaluation_panel_excluded(uuid,uuid,uuid)"
DEFINITION = f"""
CREATE FUNCTION gmi.evaluation_panel_excluded(
    who uuid,origin_study uuid,origin_task uuid)
RETURNS jsonb LANGUAGE sql VOLATILE STRICT PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC'
SET datestyle='ISO, MDY' SET jit=off SET join_collapse_limit=4 SET from_collapse_limit=4
AS $closed$
{OBSERVED}
$closed$;
REVOKE ALL ON FUNCTION gmi.{SIGNATURE} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{SIGNATURE} TO gmi_auth_function_owner;
"""
