"""SC145. Cite one closed first lane up to its paid, invalid final review.

Keep the failed observation and all debits on the original ticket. Only the
new ticket can use the field-bound review and only after a fresh endorsement.
"""

from sqlalchemy import Connection

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.storage.postgresql import (
    evaluation_actions,
    evaluation_attestation,
    evaluation_budget,
    evaluation_cited,
    evaluation_draft,
    evaluation_lane,
    evaluation_prefix,
    evaluation_reference_read,
    evaluation_retained,
    evaluation_snapshot,
    intake_upgrade,
    inventory_transfer_catalog,
    inventory_transfer_upgrade,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.evaluation_gateway import (
    _COMMON,
    _Route,
    authenticated,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v145-review-transfer"
PROTOCOL = "7457ce04fc2ed682c7ce64984077abdb348bf65e54b358a3dfff959ff89839e4"
_ORIGINAL = "ab59b84a2b442fb0c8f322172aecf6dc67a49ac70b970a83639182ab743a320d"
_ROUTE = _Route(
    "reviewed", evaluation_cited._FIELDS, evaluation_cited._ROUTE.result, ""
)
REVIEWED = _ROUTE.signature

_STORAGE = """
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN reviewed boolean NOT NULL DEFAULT false CHECK (NOT reviewed OR rebound),
    DROP CONSTRAINT evaluation_drafts_predecessor_recheck_resumed_revisited_reb_key,
    DROP CONSTRAINT evaluation_drafts_third_op_recheck_resumed_revisited_reboun_key,
    ADD CONSTRAINT evaluation_drafts_review_predecessor_key
        UNIQUE(predecessor,recheck,resumed,revisited,rebound,reviewed),
    ADD CONSTRAINT evaluation_drafts_review_third_key
        UNIQUE(third_op,recheck,resumed,revisited,rebound,reviewed)
"""

# All original rows must be final. No new operation, cost or copied result is
# created. Include both the zero-call skips and the unusable terminal response.
_BOOKS = """
JOIN LATERAL (
    SELECT jsonb_agg(pos.operation ORDER BY pos.slot) FILTER (WHERE pos.slot<12) ops,
        sum(outcome.consumed) spent,
        jsonb_agg(jsonb_build_array(pos.slot,pos.operation,pos.pin,pos.request,
            outcome.state,outcome.recorded,outcome.bill,outcome.consumed,
            outcome.evidence,hold.issued,hold.dispatched,hold.account_day,
            deb.prior,deb.balances,paid.prior,paid.balances,visits.trace)
            ORDER BY pos.slot) ledger
    FROM gmi.evaluation_positions pos
    LEFT JOIN gmi.evaluation_results outcome USING(operation)
    LEFT JOIN gmi.evaluation_holds hold USING(operation)
    LEFT JOIN gmi.evaluation_postings deb ON deb.operation=pos.operation
        AND deb.reason='reserve'
    LEFT JOIN gmi.evaluation_postings paid ON paid.operation=pos.operation
        AND paid.reason='settle'
    LEFT JOIN gmi.evaluation_entries doc ON doc.ticket=pos.ticket
        AND doc.position=pos.position AND doc.kind='response'
    LEFT JOIN gmi.evaluation_entries delivery ON delivery.ticket=pos.ticket
        AND delivery.position=pos.position AND delivery.kind='dispatch'
    LEFT JOIN gmi.evaluation_entries prepared ON prepared.ticket=pos.ticket
        AND prepared.position=pos.position AND prepared.kind IN ('request','skip')
    CROSS JOIN LATERAL (
        SELECT count(*) attempts, max(c.ordinal) last,
            count(*) FILTER (WHERE c.status='completed') completed,
            (array_agg(c.status ORDER BY c.ordinal DESC))[1] terminal,
            bool_and(c.head=delivery.head AND c.received IS NOT NULL
                AND c.status IN ('queued','in_progress','completed')) valid,
            jsonb_agg(jsonb_build_array(c.ordinal,c.contact,c.issued,c.checked,
                c.received,c.status,c.fingerprint) ORDER BY c.ordinal) trace
        FROM gmi.evaluation_contacts c WHERE c.operation=pos.operation
    ) visits
    WHERE pos.ticket=n.ticket
    HAVING array_agg(pos.slot ORDER BY pos.slot)=ARRAY[4,5,6,7,8,9,10,11,12]
       AND bool_and((pos.sample=s.samples[1] AND pos.slot=pos.position
         AND prepared.evidence=pos.pin AND outcome.recorded<=b.withdrawn
         AND NOT EXISTS (SELECT FROM gmi.evaluation_postings h
            WHERE h.operation=pos.operation AND h.reason='release')
         AND CASE WHEN pos.slot IN (9,10) THEN
            prepared.kind='skip' AND prepared.content=convert_to(pos.pin,'UTF8')
            AND pos.request IS NULL AND outcome.state='skipped'
            AND outcome.evidence=pos.pin AND hold.operation IS NULL
            AND deb.operation IS NULL AND paid.operation IS NULL AND visits.attempts=0
         ELSE
            prepared.kind='request' AND prepared.checksum=pos.request
            AND hold.issued>=prepared.recorded
            AND hold.reserved_session=cancelled.session_id
            AND hold.dispatched<=outcome.recorded AND hold.response_id IS NOT NULL
            AND outcome.state=CASE WHEN pos.slot=12 THEN 'invalid' ELSE 'answered' END
            AND delivery.prior=prepared.head AND delivery.evidence=pos.pin
            AND doc.prior=delivery.head AND doc.checksum=outcome.evidence
            AND doc.evidence=outcome.evidence AND doc.recorded<=b.withdrawn
            AND visits.valid AND visits.completed=1 AND visits.terminal='completed'
            AND visits.attempts=visits.last+1
            AND deb.account_day=hold.account_day AND paid.account_day=hold.account_day
            AND deb.held_change=(s.budget->'items'->>(pos.slot-1))::bigint
            AND deb.held_change>0 AND deb.spent_change=0
            AND paid.held_change=-deb.held_change AND paid.spent_change=outcome.consumed
            AND outcome.consumed<=deb.held_change
         END) IS TRUE)
) books ON true
"""

# Retain only the null-valued failure wrapper for the twelfth operation.
# The API response itself is never a field of this document.
_FAILURE = """
JOIN gmi.evaluation_positions failed_op ON failed_op.ticket=n.ticket
    AND failed_op.slot=12
JOIN gmi.evaluation_results failed_result ON failed_result.operation=failed_op.operation
JOIN gmi.evaluation_holds failed_hold ON failed_hold.operation=failed_op.operation
JOIN gmi.evaluation_contacts terminal ON terminal.operation=failed_op.operation
    AND terminal.status='completed' AND terminal.received IS NOT NULL
-- Dispatch frames are binary. Keep text conversion outside both bounded
-- scans so a reordered predicate cannot decode unrelated ledger entries.
CROSS JOIN LATERAL (
    SELECT e.head,e.seq,e.recorded,e.content FROM gmi.evaluation_entries e
    WHERE e.ticket=n.ticket AND e.seq=27 AND e.kind='response' AND e.position=12
    OFFSET 0
) last_reply
CROSS JOIN LATERAL (
    SELECT e.content FROM gmi.evaluation_entries e
    WHERE e.ticket=n.ticket AND e.seq=25 AND e.kind='request' AND e.position=12
    OFFSET 0
) last_request
CROSS JOIN LATERAL (
    SELECT convert_from(last_request.content,'UTF8')::jsonb->'envelope' AS packet12
) submitted
"""

_NULL_REPLY = """
    AND convert_from(last_reply.content,'UTF8') IS JSON OBJECT WITH UNIQUE KEYS
    AND convert_from(last_reply.content,'UTF8')::jsonb=jsonb_build_object(
        'value',NULL,'bill',failed_result.bill,'remote',jsonb_build_object(
            'response_id',failed_hold.response_id,
            'response_sha256',terminal.fingerprint,
            'status','completed','binding',jsonb_build_object(
                'operation_id',failed_op.operation,'stage','synthesis',
                'model',packet12->>'model',
                'request_sha256',packet12#>>'{metadata,gml_request_sha256}')))
"""

_BOUND = """
JOIN gmi.evaluation_decisions withdrawal ON withdrawal.study=n.study
    AND withdrawal.lane=-2 AND withdrawal.decided=b.withdrawn
JOIN gmi.model_queue cancelled ON cancelled.kind='experiment'
    AND cancelled.operation_id=n.ticket AND cancelled.state='cancelled'
    AND cancelled.finished_at=b.withdrawn AND cancelled.owner_user_id=p_owner
JOIN gmi.evaluation_attestations vote ON vote.ticket=n.ticket
JOIN gmi.evaluation_entries inventory ON inventory.ticket=n.ticket
    AND inventory.seq=3 AND inventory.kind='inventory' AND inventory.position=3
    AND inventory.prior=vote.prior AND inventory.evidence=vote.proof
    AND inventory.checksum=vote.checksum AND inventory.recorded>=vote.approved
JOIN gmi.evaluation_entries inputs ON inputs.ticket=n.ticket
    AND inputs.kind='inputs' AND inputs.position=7 AND inputs.seq=16
JOIN gmi.evaluation_tickets successor ON successor.ticket=p_task AND successor.lane=1
JOIN gmi.evaluation_plans new_plan ON new_plan.study=successor.study
JOIN gmi.evaluation_rosters next_roster ON next_roster.study=successor.study
JOIN gmi.evaluation_packets next_packet ON next_packet.study=successor.study
CROSS JOIN LATERAL (SELECT convert_from(next_packet.packet,'UTF8')::jsonb AS fresh) reg
CROSS JOIN LATERAL (SELECT fresh#>'{continuation,review}' AS review_link) transfer
"""

_CHECK = f"""
    AND completed.third_op=v.operation AND completed.approved<=vote.approved
    AND n.stopped=b.withdrawn AND s.stopped=b.withdrawn
    AND b.withdrawn<=next_roster.opens AND b.withdrawn>=last_reply.recorded
    AND completed.ticket<>successor.ticket AND n.study<>successor.study
    AND new_plan.owner_id=p_owner AND new_plan.trial_id=a.trial_id
    AND next_roster.owner_id=p_owner AND next_roster.trial_id=a.trial_id
    AND new_plan.seal=encode(sha256(next_packet.packet),'hex')
    AND new_plan.seal<>b.seal AND next_roster.approval<>s.approval
    AND NOT (next_roster.samples && s.samples)
    AND cardinality(next_roster.samples)=cardinality(s.samples)
    AND fresh#>>'{{continuation,ticket}}'=successor.ticket::text
    AND fresh#>'{{continuation,paths}}'=curr#>'{{continuation,paths}}'
    AND fresh#>'{{continuation,allocation}}'<>curr#>'{{continuation,allocation}}'
    AND fresh#>'{{continuation,draft}}'=saved
    AND fresh#>>'{{continuation,acquisition_seconds}}'='180'
    AND curr#>'{{continuation,review}}' IS NULL
    AND fresh->'budget'=next_roster.budget
    AND fresh->>'version'='paired-continuation-v1'
    AND new_plan.day_receipt IS DISTINCT FROM b.day_receipt
    AND (next_roster.budget->>'research')::bigint+books.spent
        <=(s.budget->>'research')::bigint
    AND (next_roster.budget->>'total')::bigint+books.spent<=(s.budget->>'total')::bigint
    AND next_roster.budget-ARRAY['daily','study','scope','samples','approval',
        'research','total']=s.budget-ARRAY['daily','study','scope','samples','approval',
        'research','total']
    AND s.budget#>'{{daily,nano}}' IS NOT DISTINCT FROM
        next_roster.budget#>'{{daily,nano}}'
    AND review_link->>'ledger' ~ '^[a-f0-9]{{64}}$'
    AND review_link=jsonb_build_object('ticket',n.ticket,'seal',b.seal,
        'head',last_reply.head,'failed',failed_op.operation,'protocol','{PROTOCOL}',
        'operations',books.ops,'ledger',review_link->>'ledger','consumed',books.spent)
    AND encode(sha256(convert_to(packet12->>'instructions','UTF8')),'hex')='{_ORIGINAL}'
    AND packet12#>>'{{metadata,gml_operation_id}}'=failed_op.operation::text
    AND packet12#>>'{{metadata,gml_stage}}'='synthesis'
    AND (packet12->>'input')::jsonb->>'task'='final_review'
    AND (packet12->>'input')::jsonb->>'language'='en'
    AND jsonb_array_length(convert_from(vote.document,'UTF8')::jsonb
        #>'{{schedule,items}}')=39
    AND convert_from(vote.document,'UTF8')::jsonb->>'inherited_from'=signed.signing_pin
    AND last_reply.seq=27
    AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets
        WHERE study=n.study AND ticket<>n.ticket)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_leases
        WHERE ticket=n.ticket AND until_at>clock_timestamp())
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_windows other
        WHERE other.study=n.study AND EXISTS (SELECT FROM gmi.evaluation_source_calls
            WHERE sample=other.sample))
    AND NOT EXISTS (SELECT FROM gmi.evaluation_entries e1
        LEFT JOIN gmi.evaluation_entries e0 ON e0.ticket=e1.ticket AND e0.seq=e1.seq-1
        WHERE e1.ticket=n.ticket AND (e1.seq>27 OR e1.recorded>b.withdrawn
           OR e1.prior IS DISTINCT FROM
              CASE WHEN e1.seq=1 THEN n.binding ELSE e0.head END
           OR e1.checksum<>encode(sha256(e1.content),'hex')))
"""


def _history() -> str:
    """Recheck SC144 against its own budget, then deduct every later settlement."""
    previous = inventory_transfer_upgrade.HISTORY
    expression, sep, _ = (
        previous.strip()
        .removeprefix("SELECT ")
        .partition("\nFROM gmi.evaluation_transfers u")
    )
    if not sep:
        raise ValueError("Changed inventory history.")
    sql = replace_once(
        previous,
        "JOIN gmi.evaluation_tickets n ON n.ticket=p_task",
        """JOIN gmi.evaluation_drafts completed ON completed.predecessor=u.ticket
    AND completed.rebound AND NOT completed.reviewed
JOIN gmi.evaluation_tickets n ON n.ticket=completed.ticket""",
    )
    sql = replace_once(
        sql,
        "free4.prior,free4.balances) AS settled,",
        "free4.prior,free4.balances) AS settled,att.pin AS signing_pin,",
    )
    anchor = "WHERE u.ticket=p_previous AND x.original=p_origin"
    sql = replace_once(sql, anchor, _BOUND + _BOOKS + _FAILURE + anchor)
    return (
        replace_once(
            sql,
            expression,
            """encode(sha256(convert_to(jsonb_build_array(
    'paid-review-transfer-v1',completed.history,completed.consent,completed.actor,
    completed.basis,completed.rights,completed.carry,withdrawal.request_id,
    withdrawal.actor,b.withdrawn,vote.pin,vote.actor,vote.approved,inventory.head,
    inputs.head,books.ledger,review_link,new_plan.seal,successor.ticket,
    successor.binding)::text,'UTF8')),'hex')""",
        )
        + "\n    AND completed.history="
        + expression
        + _CHECK
        + _NULL_REPLY
    )


HISTORY = _history()


def _marker(sql: str) -> str:
    return replace_once(sql, inventory_transfer_catalog.CONTRACT, CONTRACT)


def _gateway(sql: str) -> str:
    sql = replace_once(
        sql, "inherit_vote boolean;", "inherit_vote boolean; review_next boolean;"
    )
    sql = replace_once(
        sql,
        "    IF (resumed_slot AND NOT again)",
        """    SELECT EXISTS (SELECT FROM gmi.evaluation_drafts
        WHERE predecessor=p_previous AND rebound AND NOT reviewed) INTO review_next;
    IF review_next IS DISTINCT FROM (SELECT
        convert_from(k.packet,'UTF8')::jsonb#>'{continuation,review}' IS NOT NULL
        FROM gmi.evaluation_packets k JOIN gmi.evaluation_tickets t USING(study)
        WHERE t.ticket=p_task) OR (review_next AND NOT inherit_vote)
        OR (resumed_slot AND NOT again)""",
    )
    sql = replace_once(
        sql,
        "WHERE predecessor=p_previous AND rebound)",
        "WHERE predecessor=p_previous AND reviewed)",
    )
    sql = replace_once(
        sql,
        "SELECT CASE WHEN inherit_vote THEN (",
        f"SELECT CASE WHEN review_next THEN ({HISTORY}) WHEN inherit_vote THEN (",
    )
    sql = replace_once(
        sql,
        "revisited,rebound,third_op,history,",
        "revisited,rebound,reviewed,third_op,history,",
    )
    sql = replace_once(
        sql,
        "resumed_slot,revisit,inherit_vote,(SELECT operation",
        "resumed_slot,revisit,inherit_vote,review_next,(SELECT operation",
    )
    return replace_once(
        sql,
        f"r.samples[1],4,{charges()[3]}::bigint",
        f"""r.samples[1],CASE WHEN review_next THEN 12 ELSE 4 END,
        CASE WHEN review_next THEN {charges()[11]} ELSE {charges()[3]} END::bigint""",
    )


def _credit(sql: str) -> str:
    sql = replace_once(
        sql,
        "SELECT CASE WHEN proof.rebound THEN (",
        f"SELECT CASE WHEN proof.reviewed THEN ({HISTORY}) WHEN proof.rebound THEN (",
    )
    anchor = "RETURN CASE WHEN lane_no=1 THEN 3 ELSE 0 END;"
    return replace_once(
        sql,
        anchor,
        """IF packet#>'{continuation,review}' IS NOT NULL THEN
            IF NOT EXISTS (SELECT FROM gmi.evaluation_drafts
                WHERE ticket=first_ticket AND reviewed)
               OR EXISTS (SELECT FROM gmi.evaluation_positions
                  WHERE ticket=first_ticket AND (slot<12 OR position<12))
            THEN RAISE EXCEPTION 'Unbound paid prefix'; END IF;
            IF EXISTS (SELECT FROM gmi.evaluation_entries
                WHERE ticket=first_ticket AND kind='inputs' AND seq=4 AND position=7)
            THEN RETURN CASE WHEN lane_no=1 THEN 11 ELSE 0 END; END IF;
        END IF;
        """
        + anchor,
    )


def _reference(sql: str) -> str:
    return replace_once(
        sql,
        "coalesce(gmi.evaluation_prefix_count(p_owner,first_ticket),0) NOT IN (2,3)",
        "coalesce(gmi.evaluation_prefix_count(p_owner,first_ticket),0) NOT IN (2,3,11)",
    )


def _enter(sql: str) -> str:
    sql = replace_once(
        sql,
        "position_no:=CASE WHEN packet#>'{continuation,draft}' "
        "IS NULL THEN 3 ELSE 4 END;",
        """position_no:=CASE WHEN packet#>'{continuation,review}' IS NOT NULL THEN 12
              WHEN packet#>'{continuation,draft}' IS NULL THEN 3 ELSE 4 END;""",
    )
    return replace_once(
        sql,
        f"WHEN 4 THEN {charges()[3]} ELSE",
        f"WHEN 4 THEN {charges()[3]} WHEN 12 THEN {charges()[11]} ELSE",
    )


def _within(sql: str) -> str:
    # The new total and research caps are residual. Phase ceilings still
    # span both studies, including the invalid English review in phase 11-16.
    anchor = "RETURN (due <="
    return replace_once(
        sql,
        anchor,
        """IF subject=roster.samples[1] AND period.lo IN (4,8,11) THEN
        section:=section+coalesce((
            SELECT sum(result.consumed)
            FROM gmi.evaluation_tickets t
            JOIN gmi.evaluation_drafts dest ON dest.ticket=t.ticket AND dest.reviewed
            JOIN gmi.evaluation_drafts former ON former.predecessor=dest.predecessor
               AND former.third_op=dest.third_op
               AND former.rebound AND NOT former.reviewed
            JOIN gmi.evaluation_positions item ON item.ticket=former.ticket
            JOIN gmi.evaluation_results result ON result.operation=item.operation
            WHERE t.study=study_id AND t.lane=1
              AND item.slot BETWEEN period.lo AND period.hi),0);
    END IF;
    """
        + anchor,
    )


# A new citation refers directly to the inventory actually used by its
# predecessor. SC144 still refers to the earlier unsent ticket as before.
def _parent(sql: str) -> str:
    return replace_once(
        sql,
        "AND original.revisited AND NOT original.rebound",
        "AND original.revisited AND original.rebound=dest.reviewed "
        "AND NOT original.reviewed",
    )


def _text_parent(sql: str, seq: int, kind: str) -> str:
    # SC144 also reads inventory and request frames from the mixed ledger.
    return replace_once(
        sql,
        f"""JOIN gmi.evaluation_entries parent ON parent.ticket=original.ticket
            AND parent.seq={seq} AND parent.kind='{kind}'""",
        f"""CROSS JOIN LATERAL (
            SELECT e.content,e.checksum FROM gmi.evaluation_entries e
            WHERE e.ticket=original.ticket AND e.seq={seq}
              AND e.kind='{kind}' AND e.position={seq} OFFSET 0
        ) parent""",
    )


def _checkpoint(sql: str) -> str:
    anchor = "IF required IS NULL OR cnt<>required"
    return replace_once(
        _text_parent(_parent(sql), 3, "inventory"),
        anchor,
        """
    IF tag='inputs' AND EXISTS (SELECT FROM gmi.evaluation_drafts
        WHERE ticket=task AND reviewed)
    THEN
        IF cnt<>3 OR NOT EXISTS (
            SELECT FROM gmi.evaluation_drafts dest
            JOIN gmi.evaluation_drafts former ON former.predecessor=dest.predecessor
                AND former.rebound AND NOT former.reviewed
                AND former.third_op=dest.third_op
            JOIN gmi.evaluation_tickets archived ON archived.ticket=former.ticket
            CROSS JOIN LATERAL (
                SELECT e.content FROM gmi.evaluation_entries e
                WHERE e.ticket=former.ticket AND e.kind='inputs'
                  AND e.position=7 AND e.seq=16 OFFSET 0
            ) old
            JOIN gmi.evaluation_entries verified ON verified.ticket=dest.ticket
                AND verified.seq=3 AND verified.kind='inventory'
                AND verified.head=expected
            CROSS JOIN LATERAL (SELECT convert_from(old.content,'UTF8')::jsonb src,
                convert_from(payload,'UTF8')::jsonb dst) pair
            WHERE dest.ticket=task AND dest.reviewed
              AND src-ARRAY['lineage','spec']=dst-ARRAY['lineage','spec']
              AND (src->'spec')-ARRAY['study','sample']
                 =(dst->'spec')-ARRAY['study','sample']
              AND src#>>'{spec,study}'=archived.study::text
              AND dst#>>'{spec,study}'=t.study::text
              AND dst#>>'{spec,sample}'=target_id::text
              AND dst->>'lineage' ~ '^[a-f0-9]{64}$'
              AND dst->>'lineage'<>src->>'lineage'
        ) THEN RAISE EXCEPTION 'Changed comparison inputs'; END IF;
        cnt:=7;
    END IF;
    """
        + anchor,
    )


def _reserve(sql: str) -> str:
    # Only new field-bound final reviews have a changed prompt/schema. The
    # application also recreates the exact schema from each ordered inventory.
    anchor = "INSERT INTO gmi.evaluation_positions VALUES(op,task,pos,subject,step,"
    return replace_once(
        _text_parent(sql, 4, "request"),
        anchor,
        f"""
    IF w.lane>0 AND EXISTS (SELECT FROM gmi.evaluation_drafts d
        JOIN gmi.evaluation_tickets first ON first.ticket=d.ticket
        WHERE first.study=w.study AND first.lane=1 AND d.reviewed)
    THEN
        IF w.lane=1 AND (pos<12 OR step<12 OR NOT EXISTS (
            SELECT FROM gmi.evaluation_entries WHERE ticket=task AND seq=4
                 AND kind='inputs' AND position=7))
        THEN RAISE EXCEPTION 'Historical position cannot be sent'; END IF;
        IF step IN (12,14,16) AND request_hash IS NULL THEN
            RAISE EXCEPTION 'Required language review cannot be skipped';
        ELSIF step IN (12,14,16,19,21,23) AND request_hash IS NOT NULL THEN
            IF NOT EXISTS (
                SELECT FROM (SELECT convert_from(payload,'UTF8')::jsonb->'envelope'
                    AS wire) review
                WHERE step=pos AND wire#>>'{{metadata,gml_operation_id}}'=op::text
                  AND wire#>>'{{metadata,gml_stage}}'='synthesis'
                  AND encode(sha256(convert_to(wire->>'instructions','UTF8')),'hex')=
                      '{PROTOCOL}'
                  AND (wire->>'input')::jsonb->>'task'=CASE WHEN step<17
                      THEN 'final_review' ELSE 'language_recheck' END
                  AND (wire->>'input')::jsonb->>'language'=CASE WHEN step IN (12,19)
                      THEN 'en' WHEN step IN (14,21) THEN 'zh-CN' ELSE 'zh-TW' END
                  AND wire#>>'{{text,format,name}}'='FieldJudgments'
                  AND wire#>>'{{text,format,type}}'='json_schema'
                  AND wire#>'{{text,format,strict}}'='true'::jsonb
                  AND wire#>>'{{text,format,schema,type}}'='object'
                  AND wire#>'{{text,format,schema,additionalProperties}}'='false'::jsonb
            ) THEN RAISE EXCEPTION 'Different final review protocol'; END IF;
        END IF;
        IF w.lane=1 AND pos=12 AND NOT EXISTS (
            SELECT FROM gmi.evaluation_drafts dest
            JOIN gmi.evaluation_drafts former ON former.predecessor=dest.predecessor
                AND former.rebound AND NOT former.reviewed
                AND former.third_op=dest.third_op
            CROSS JOIN LATERAL (
                SELECT e.content FROM gmi.evaluation_entries e
                WHERE e.ticket=former.ticket AND e.kind='request'
                  AND e.position=12 AND e.seq=25 OFFSET 0
            ) old
            CROSS JOIN LATERAL (SELECT convert_from(old.content,'UTF8')::jsonb src,
                convert_from(payload,'UTF8')::jsonb dst) pair
            WHERE dest.ticket=task AND dest.reviewed AND step=12
              AND request_hash IS NOT NULL
              AND (src#>>'{{envelope,metadata,gml_operation_id}}')<>op::text
              AND src#>>'{{envelope,metadata,gml_request_sha256}}'
                     <>dst#>>'{{envelope,metadata,gml_request_sha256}}'
              AND dst#>>'{{envelope,metadata,gml_request_sha256}}' ~ '^[a-f0-9]{{64}}$'
              AND src#>>'{{envelope,input}}'=dst#>>'{{envelope,input}}'
              AND src #- '{{envelope,metadata,gml_operation_id}}'
                      #- '{{envelope,metadata,gml_request_sha256}}'
                      #- '{{envelope,instructions}}' #- '{{envelope,text,format,name}}'
                      #- '{{envelope,text,format,schema}}'
                 =dst #- '{{envelope,metadata,gml_operation_id}}'
                      #- '{{envelope,metadata,gml_request_sha256}}'
                      #- '{{envelope,instructions}}' #- '{{envelope,text,format,name}}'
                      #- '{{envelope,text,format,schema}}'
        ) THEN RAISE EXCEPTION 'Different paid review material'; END IF;
    END IF;
    """
        + anchor,
    )


def _reader() -> str:
    """Only the active lease can cite the immutable closed lane. No projections."""
    signed = replace_once(
        evaluation_retained._REVIEWED, "att.ticket=p_task", "att.ticket=first.ticket"
    )
    return f"""
CREATE FUNCTION gmi.study_reviewed(p_owner uuid,p_study uuid,
    p_seal text,p_release text,{_ROUTE.fields})
RETURNS {_ROUTE.result} LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY DEFINER
SET search_path=pg_catalog,gmi,pg_temp SET timezone='UTC' AS $reviewed$
DECLARE
    approved text; original_study uuid; prior_seal text; previous_ticket uuid;
BEGIN
{authenticated(_ROUTE)}
    IF p_until IS NULL OR NOT isfinite(p_until) OR p_until>p_expires
       OR p_until<=clock_timestamp()
       OR gmi.evaluation_fence({_COMMON}) IS DISTINCT FROM true
    THEN RAISE EXCEPTION 'Unavailable review custody'; END IF;
    SELECT ot.study,r.approval,p.seal,ot.ticket
      INTO STRICT original_study,approved,prior_seal,previous_ticket
    FROM gmi.evaluation_resolved() x
    JOIN gmi.evaluation_drafts dest ON dest.ticket=x.ticket AND dest.reviewed
    JOIN gmi.evaluation_drafts former ON former.predecessor=dest.predecessor
        AND former.third_op=dest.third_op AND former.rebound AND NOT former.reviewed
    JOIN gmi.evaluation_tickets ot ON ot.ticket=former.ticket AND ot.lane=1
    JOIN gmi.evaluation_tickets first ON first.ticket=x.ticket AND first.lane=1
    JOIN gmi.evaluation_tickets t ON t.study=first.study AND t.ticket=p_task
    JOIN gmi.evaluation_tickets root ON root.ticket=x.original
    JOIN gmi.evaluation_plans source ON source.study=root.study
    JOIN gmi.evaluation_rosters r ON r.study=ot.study
    JOIN gmi.evaluation_plans p ON p.study=ot.study
    JOIN gmi.evaluation_leases l ON l.ticket=t.ticket
    WHERE t.study=p_study AND t.binding=p_bound AND t.stopped IS NULL
        AND t.opens<=clock_timestamp() AND x.original=p_origin
        AND x.first_op=p_first AND x.second_op=p_second AND x.consent=p_consent
        AND x.basis=p_basis AND x.rights=p_rights AND x.carry=p_carry
        AND x.expires=p_expires
        AND p_until<=least(l.until_at,t.deadline) AND p_until>clock_timestamp()
        AND x.approved_tx IS DISTINCT FROM pg_current_xact_id_if_assigned()
        AND source.seal=p_old AND source.owner_id=p_owner
        AND root.stopped=source.withdrawn AND r.owner_id=p_owner AND p.owner_id=p_owner
        AND ot.stopped=p.withdrawn AND r.stopped=p.withdrawn
        AND first.ticket=p_task AND t.lane=1 AND first.stopped IS NULL
        {signed}
        FOR SHARE OF ot,r,p;
    RETURN QUERY WITH roster AS MATERIALIZED (
        SELECT p.study,p.scope,p.seal,p.day_receipt,k.packet,r.samples
        FROM gmi.evaluation_plans p JOIN gmi.evaluation_packets k USING(study)
        JOIN gmi.evaluation_rosters r USING(study)
        WHERE p.study=original_study AND p.owner_id=p_owner AND r.owner_id=p_owner
          AND p.seal=prior_seal AND r.approval=approved AND r.stopped=p.withdrawn
          AND encode(sha256(k.packet),'hex')=prior_seal AND p_until>clock_timestamp()
    ), tickets AS MATERIALIZED (
        SELECT t.* FROM gmi.evaluation_tickets t JOIN roster r USING(study)
        WHERE t.ticket=previous_ticket AND t.lane=1 AND t.stopped IS NOT NULL
    ), {evaluation_snapshot.frame_rows(cited=True)}
    IF NOT FOUND OR gmi.evaluation_fence({_COMMON}) IS DISTINCT FROM true
       OR p_until<=clock_timestamp()
    THEN RAISE EXCEPTION 'Expired review custody'; END IF;
END
$reviewed$;
REVOKE ALL ON FUNCTION gmi.{REVIEWED} FROM PUBLIC;
GRANT EXECUTE ON FUNCTION gmi.{REVIEWED} TO gmi_authenticated_runtime;
"""


def install(c: Connection) -> None:
    sql = c.exec_driver_sql
    options = dict(no_parameters=True)
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    inventory_transfer_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            evaluation_draft.RETAIN: _gateway,
            evaluation_attestation.ENDORSE: _parent,
            evaluation_reference_read.REFERENCE: _reference,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(
        c,
        {
            evaluation_prefix.CREDIT: _credit,
            evaluation_actions.CHECKPOINT: _checkpoint,
            evaluation_actions.RESERVE: _reserve,
            evaluation_budget.WITHIN: _within,
            evaluation_lane.ENTER: _enter,
        },
    )
    sql(
        ";\n".join(
            (
                _STORAGE,
                *internal,
                *inventory_transfer_upgrade._planning(evaluation_prefix.CREDIT),
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                _reader(),
                *inventory_transfer_upgrade._planning(evaluation_draft.RETAIN),
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
