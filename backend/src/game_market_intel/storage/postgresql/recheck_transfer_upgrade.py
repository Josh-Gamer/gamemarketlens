"""SC147. One scoped language recheck after a paid citation rejection.

Keep the complete closed ledger in the proof. The service receives only
the old checkpoints and positions 13–18, never the rejected request or reply.
"""

from sqlalchemy import Connection

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_field_review import (
    SCOPED_REVIEW,
)
from game_market_intel.storage.postgresql import (
    evaluation_actions,
    evaluation_attestation,
    evaluation_budget,
    evaluation_draft,
    evaluation_lane,
    evaluation_prefix,
    evaluation_reference_read,
    evaluation_snapshot,
    intake_upgrade,
    inventory_transfer_upgrade,
    key_order_catalog,
    key_order_upgrade,
    review_transfer_upgrade,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v147-scoped-review"
PROTOCOL = SCOPED_REVIEW
RECHECKED = review_transfer_upgrade.REVIEWED.replace(
    "study_reviewed", "study_rechecked"
)

_STORAGE = """
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN rechecked19 boolean NOT NULL DEFAULT false
        CHECK (NOT rechecked19 OR verified12),
    DROP CONSTRAINT evaluation_drafts_verified_predecessor_key,
    DROP CONSTRAINT evaluation_drafts_verified_third_key,
    ADD CONSTRAINT evaluation_drafts_scoped_predecessor_key
        UNIQUE(predecessor,recheck,resumed,revisited,rebound,
               reviewed,verified12,rechecked19),
    ADD CONSTRAINT evaluation_drafts_scoped_third_key
        UNIQUE(third_op,recheck,resumed,revisited,rebound,
               reviewed,verified12,rechecked19)
"""


def _books() -> str:
    # Same closed ledger, settlement and terminal contact proof as SC145.
    sql = replace_once(
        review_transfer_upgrade._BOOKS,
        "ARRAY[4,5,6,7,8,9,10,11,12]",
        "ARRAY[13,14,15,16,17,18,19]",
    )
    sql = replace_once(sql, "pos.slot<12", "pos.slot<19")
    sql = replace_once(sql, "pos.slot IN (9,10)", "pos.slot=17")
    return replace_once(sql, "pos.slot=12", "pos.slot=19")


def _failure() -> str:
    # Four checkpoints, four deliveries, one skip, then two deliveries.
    sql = replace_once(review_transfer_upgrade._FAILURE, "e.seq=27", "e.seq=23")
    sql = replace_once(sql, "e.seq=25", "e.seq=21")
    sql = replace_once(sql, "failed_op.slot=12", "failed_op.slot=19")
    if sql.count("e.position=12") != 2:
        raise ValueError("Changed failed request or response.")
    return sql.replace("e.position=12", "e.position=19").replace("packet12", "packet19")


def _checks() -> str:
    """Recheck the previous consent, inventory, input, failure and residual caps."""
    prior = review_transfer_upgrade
    sql = replace_once(
        prior._CHECK,
        "AND completed.third_op=v.operation AND completed.approved<=vote.approved",
        "AND paid19.third_op=v.operation AND paid19.approved<=vote.approved",
    )
    sql = replace_once(sql, "completed.ticket<>successor.ticket", "n.ticket<>p_task")
    sql = replace_once(
        sql,
        "AND curr#>'{continuation,review}' IS NULL",
        """AND curr#>'{continuation,recheck}' IS NULL
    AND review_link=curr#>'{continuation,review}'
    AND fresh#>'{continuation,recovery}'=curr#>'{continuation,recovery}'
    AND stored12.proof=fresh#>'{continuation,recovery}'
    AND stored12.expires>=new_plan.deadline
    AND cardinality(next_roster.samples)=2""",
    )
    sql = replace_once(sql, "review_link->>'ledger' ~", "recheck_link->>'ledger' ~")
    sql = replace_once(sql, "review_link=jsonb_build", "recheck_link=jsonb_build")
    sql = replace_once(sql, "'ledger',review_link", "'ledger',recheck_link")
    sql = replace_once(sql, prior.PROTOCOL, PROTOCOL)
    sql = replace_once(sql, prior._ORIGINAL, key_order_upgrade.PROTOCOL)
    sql = replace_once(sql, "='final_review'", "='language_recheck'")
    sql = replace_once(sql, "signed.signing_pin", "original_vote.pin")
    sql = replace_once(sql, "last_reply.seq=27", "last_reply.seq=23")
    sql = replace_once(sql, "e1.seq>27", "e1.seq>23")
    reply = replace_once(key_order_upgrade._REPLY, "'fields'", "'citation'")
    return (sql + reply).replace("packet12", "packet19")


def _history() -> str:
    """Replay SC146 against its own destination before certifying the next one."""
    # Its full prior proof is a scalar, not a new admission under the old grant.
    # It includes the ordered-key recovery, both prior failures and the draft.
    original = replace_once(
        key_order_upgrade.HISTORY,
        "successor.ticket=p_task",
        "successor.ticket=paid19.ticket",
    )
    return f"""
SELECT encode(sha256(convert_to(jsonb_build_array(
    'scoped-review-transfer-v1',paid19.history,paid19.consent,paid19.actor,
    paid19.basis,paid19.rights,paid19.carry,paid19.approved,paid19.expires,
    withdrawal.request_id,withdrawal.actor,b.withdrawn,vote.pin,vote.actor,
    vote.approved,inventory.head,inputs.head,books.ledger,review_link,
    stored12.proof,recheck_link,new_plan.seal,successor.ticket,successor.binding
)::text,'UTF8')),'hex')
FROM gmi.evaluation_drafts paid19
JOIN gmi.evaluation_positions v ON v.operation=paid19.third_op
    AND v.ticket=paid19.predecessor AND v.slot=3 AND v.position=3
JOIN gmi.evaluation_tickets t ON t.ticket=v.ticket
JOIN gmi.evaluation_plans a ON a.study=t.study
JOIN gmi.evaluation_tickets n ON n.ticket=paid19.ticket
JOIN gmi.evaluation_plans b ON b.study=n.study
JOIN gmi.evaluation_rosters s ON s.study=n.study
JOIN gmi.evaluation_packets m ON m.study=n.study
JOIN gmi.evaluation_drafts paid12 ON paid12.predecessor=paid19.predecessor
    AND paid12.third_op=paid19.third_op AND paid12.reviewed AND NOT paid12.verified12
JOIN gmi.evaluation_attestations original_vote ON original_vote.ticket=paid12.ticket
JOIN gmi.evaluation_key_orders stored12 ON stored12.ticket=paid12.ticket
CROSS JOIN LATERAL (SELECT convert_from(m.packet,'UTF8')::jsonb AS curr) old_packet
CROSS JOIN LATERAL (SELECT curr#>'{{continuation,draft}}' AS saved) draft_link
{key_order_upgrade._BOUND}
CROSS JOIN LATERAL (SELECT fresh#>'{{continuation,recheck}}' AS recheck_link) link19
{_books()}
{_failure()}
WHERE paid19.predecessor=p_previous AND paid19.verified12 AND NOT paid19.rechecked19
    AND n.lane=1 AND paid19.history=({original})
    AND a.owner_id=p_owner AND b.owner_id=p_owner AND b.trial_id=a.trial_id
    AND b.seal=encode(sha256(m.packet),'hex')
    AND s.owner_id=p_owner AND s.trial_id=b.trial_id
    AND vote.pin=encode(sha256(vote.document),'hex')
    AND inputs.prior=inventory.head AND inputs.recorded>=inventory.recorded
    AND last_reply.recorded>=inputs.recorded AND failed_result.consumed>0
    AND (SELECT count(*) FROM gmi.evaluation_entries WHERE ticket=n.ticket)=23
    AND (SELECT count(*) FROM gmi.evaluation_risk_checks WHERE ticket=n.ticket)=19
    {_checks()}
"""


HISTORY = _history()


def _marker(sql: str) -> str:
    return replace_once(sql, key_order_catalog.CONTRACT, CONTRACT)


def _gateway(sql: str) -> str:
    # The predecessor lock, unique generation keys and original authority
    # checks stay in force. Missing links cannot revive the prior path.
    sql = replace_once(
        sql, "verified_next boolean;", "verified_next boolean; scoped_next boolean;"
    )
    sql = replace_once(
        sql,
        "WHERE predecessor=p_previous AND verified12)",
        "WHERE predecessor=p_previous AND rechecked19)",
    )
    sql = replace_once(
        sql,
        "IF verified_next IS DISTINCT FROM (SELECT",
        """SELECT EXISTS (SELECT FROM gmi.evaluation_drafts
        WHERE predecessor=p_previous AND verified12 AND NOT rechecked19)
        INTO scoped_next;
    IF scoped_next IS DISTINCT FROM (SELECT
        convert_from(k.packet,'UTF8')::jsonb#>'{continuation,recheck}' IS NOT NULL
        FROM gmi.evaluation_packets k JOIN gmi.evaluation_tickets t USING(study)
        WHERE t.ticket=p_task) OR (scoped_next AND NOT verified_next)
        OR verified_next IS DISTINCT FROM (SELECT""",
    )
    sql = replace_once(
        sql,
        "SELECT CASE WHEN verified_next THEN (",
        f"SELECT CASE WHEN scoped_next THEN ({HISTORY}) WHEN verified_next THEN (",
    )
    sql = replace_once(
        sql,
        "reviewed,verified12,third_op,history,",
        "reviewed,verified12,rechecked19,third_op,history,",
    )
    sql = replace_once(
        sql,
        "review_next,verified_next,(SELECT operation",
        "review_next,verified_next,scoped_next,(SELECT operation",
    )
    sql = replace_once(
        sql,
        "r.samples[1],CASE WHEN verified_next THEN 13",
        "r.samples[1],CASE WHEN scoped_next THEN 19 WHEN verified_next THEN 13",
    )
    return replace_once(
        sql,
        f"CASE WHEN verified_next THEN {charges()[12]}",
        f"CASE WHEN scoped_next THEN {charges()[18]} "
        f"WHEN verified_next THEN {charges()[12]}",
    )


def _credit(sql: str) -> str:
    sql = replace_once(
        sql,
        "SELECT CASE WHEN proof.verified12 THEN (",
        f"SELECT CASE WHEN proof.rechecked19 THEN ({HISTORY}) "
        "WHEN proof.verified12 THEN (",
    )
    anchor = "IF packet#>'{continuation,recovery}' IS NOT NULL AND ("
    sql = replace_once(
        sql,
        anchor,
        """IF packet#>'{continuation,recheck}' IS NOT NULL AND (
            packet#>'{continuation,recovery}' IS NULL
            OR NOT EXISTS (SELECT FROM gmi.evaluation_drafts
                WHERE ticket=first_ticket AND rechecked19)
            OR EXISTS (SELECT FROM gmi.evaluation_positions
                WHERE ticket=first_ticket AND (slot<19 OR position<19)))
        THEN RAISE EXCEPTION 'Unbound recheck prefix'; END IF;
    """
        + anchor,
    )
    return replace_once(
        sql,
        "THEN RETURN CASE WHEN lane_no<>1 THEN 0",
        """THEN RETURN CASE WHEN lane_no<>1 THEN 0
                WHEN packet#>'{continuation,recheck}' IS NOT NULL THEN 18""",
    )


def _reference(sql: str) -> str:
    return replace_once(sql, "NOT IN (2,3,11,12)", "NOT IN (2,3,11,12,18)")


def _enter(sql: str) -> str:
    sql = replace_once(
        sql,
        "position_no:=CASE\n              WHEN packet#>'{continuation,recovery}'",
        """IF packet#>'{continuation,recheck}' IS NOT NULL AND (
                packet#>'{continuation,recovery}' IS NULL
                OR jsonb_typeof(packet#>'{continuation,recheck}')<>'object')
            THEN RAISE EXCEPTION 'Missing recovery predecessor'; END IF;
            position_no:=CASE
              WHEN packet#>'{continuation,recheck}' IS NOT NULL THEN 19
              WHEN packet#>'{continuation,recovery}'""",
    )
    return replace_once(
        sql,
        f"WHEN 13 THEN {charges()[12]} ELSE",
        f"WHEN 13 THEN {charges()[12]} WHEN 19 THEN {charges()[18]} ELSE",
    )


def _within(sql: str) -> str:
    # Debit both paid attempts in their original phase. The total and
    # research ceilings are already residual, so do not subtract twice.
    sql = replace_once(sql, "period.lo IN (4,8,11)", "period.lo IN (4,8,11,17)")
    return replace_once(
        sql,
        "AND former.rebound AND NOT former.verified12",
        """AND former.rebound AND NOT former.rechecked19
               AND (NOT former.verified12 OR dest.rechecked19)""",
    )


def _parent(sql: str) -> str:
    return replace_once(
        sql,
        "AND original.reviewed=dest.verified12 AND NOT original.verified12",
        """AND original.reviewed=dest.verified12
    AND original.verified12=dest.rechecked19 AND NOT original.rechecked19""",
    )


def _checkpoint(sql: str) -> str:
    return replace_once(
        _parent(sql),
        "AND former.reviewed=dest.verified12 AND NOT former.verified12",
        """AND former.reviewed=dest.verified12
                AND former.verified12=dest.rechecked19 AND NOT former.rechecked19""",
    )


# The previous English revision request (position 18, seq 18) still holds
# the readings before editing. Position 19 has the complete revised readings.
# Reproduce the ordered delta, not an arbitrary subset of the original targets.
# The application independently enforces graph, allowed edits and full schema.
_MATERIAL = """
    IF w.lane=1 AND pos=19 AND EXISTS (SELECT FROM gmi.evaluation_drafts
        WHERE ticket=task AND rechecked19) AND NOT EXISTS (
        SELECT FROM gmi.evaluation_drafts dest
        JOIN gmi.evaluation_drafts former ON former.predecessor=dest.predecessor
            AND former.third_op=dest.third_op
            AND former.verified12 AND NOT former.rechecked19
        CROSS JOIN LATERAL (
            SELECT e.content FROM gmi.evaluation_entries e
            WHERE e.ticket=former.ticket AND e.kind='request'
              AND e.position=18 AND e.seq=18 OFFSET 0
        ) before_edit
        CROSS JOIN LATERAL (
            SELECT e.content FROM gmi.evaluation_entries e
            WHERE e.ticket=former.ticket AND e.kind='request'
              AND e.position=19 AND e.seq=21 OFFSET 0
        ) old
        CROSS JOIN LATERAL (SELECT convert_from(old.content,'UTF8')::jsonb src,
            convert_from(payload,'UTF8')::jsonb dst,
            (convert_from(before_edit.content,'UTF8')::jsonb
                #>>'{envelope,input}')::jsonb initial) pair
        CROSS JOIN LATERAL (SELECT (src#>>'{envelope,input}')::jsonb prior_input,
            (dst#>>'{envelope,input}')::jsonb new_input) material
        CROSS JOIN LATERAL (
            SELECT jsonb_agg(new_row.obj->'unit_id' ORDER BY id)
                FILTER (WHERE old_row.obj<>new_row.obj) AS changed
            FROM jsonb_array_elements(initial->'readings')
                WITH ORDINALITY old_row(obj,id)
            FULL JOIN jsonb_array_elements(prior_input->'readings')
                WITH ORDINALITY new_row(obj,id) USING(id)
            HAVING bool_and((old_row.obj->>'unit_id'=new_row.obj->>'unit_id'
                AND old_row.obj->'unit_id'=prior_input->'targets'->(id-1)::integer)
                IS TRUE)
        ) delta
        WHERE dest.ticket=task AND dest.rechecked19 AND step=19
          AND request_hash IS NOT NULL
          AND convert_from(payload,'UTF8') IS JSON OBJECT WITH UNIQUE KEYS
          AND (dst#>>'{envelope,input}') IS JSON OBJECT WITH UNIQUE KEYS
          AND src#>>'{envelope,metadata,gml_operation_id}'<>op::text
          AND src#>>'{envelope,metadata,gml_request_sha256}'
             <>dst#>>'{envelope,metadata,gml_request_sha256}'
          AND dst#>>'{envelope,metadata,gml_request_sha256}' ~ '^[a-f0-9]{64}$'
          AND initial->>'language'='en' AND initial->>'task'='language_revision'
          AND NOT (prior_input ? 'checked_spans')
          AND prior_input-'targets'=new_input-'targets'-'checked_spans'
          AND new_input->'checked_spans'=(
            SELECT jsonb_agg(jsonb_build_object(
                'unit_id',vote.obj->'unit_id','checks',(
                    SELECT jsonb_agg(jsonb_build_object(
                        'evidence',ref.obj->'evidence','role',ref.obj->'role',
                        'start',ref.obj->'start','end',ref.obj->'end',
                        'excerpt',substr(prior_input#>>ARRAY[
                            'sources',ref.obj->>'evidence','statement'],
                            (ref.obj->>'start')::integer+1,
                            (ref.obj->>'end')::integer-(ref.obj->>'start')::integer)
                    ) ORDER BY ref.seq)
                    FROM jsonb_array_elements(vote.obj->'checked')
                        WITH ORDINALITY ref(obj,seq)
                )
            ) ORDER BY vote.seq)
            FROM gmi.evaluation_drafts original
            JOIN gmi.evaluation_key_orders stored ON stored.ticket=original.ticket
            CROSS JOIN LATERAL jsonb_array_elements(
                convert_from(stored.document,'UTF8')::jsonb->'decisions')
                WITH ORDINALITY vote(obj,seq)
            WHERE original.predecessor=former.predecessor
              AND original.third_op=former.third_op
              AND original.reviewed AND NOT original.verified12
              AND stored.expires>clock_timestamp()
              AND changed ? (vote.obj->>'unit_id')
          )
          AND new_input->'targets'=changed AND jsonb_array_length(changed)>0
          AND dst#>'{envelope,text,format,schema,properties,decisions,minItems}'
              =to_jsonb(jsonb_array_length(changed))
          AND dst#>'{envelope,text,format,schema,properties,decisions,maxItems}'
              =to_jsonb(jsonb_array_length(changed))
          AND src #- '{envelope,metadata,gml_operation_id}'
                  #- '{envelope,metadata,gml_request_sha256}'
                  #- '{envelope,instructions}' #- '{envelope,text,format,schema}'
                  #- '{envelope,input}'
             =dst #- '{envelope,metadata,gml_operation_id}'
                  #- '{envelope,metadata,gml_request_sha256}'
                  #- '{envelope,instructions}' #- '{envelope,text,format,schema}'
                  #- '{envelope,input}'
    ) THEN RAISE EXCEPTION 'Different recheck material'; END IF;
"""


def _reserve(sql: str) -> str:
    sql = replace_once(
        sql,
        "IF w.lane=1 AND (pos<12 OR step<12",
        """IF w.lane=1 AND (pos<12 OR step<12
            OR ((pos<19 OR step<19) AND EXISTS (SELECT FROM gmi.evaluation_drafts
                WHERE ticket=task AND rechecked19))""",
    )
    sql = replace_once(
        sql,
        f"THEN '{key_order_upgrade.PROTOCOL}'",
        f"""THEN CASE WHEN EXISTS (
                           SELECT FROM gmi.evaluation_drafts d
                           JOIN gmi.evaluation_tickets first ON first.ticket=d.ticket
                           WHERE first.study=w.study AND first.lane=1 AND d.rechecked19)
                        THEN '{PROTOCOL}' ELSE '{key_order_upgrade.PROTOCOL}' END""",
    )
    anchor = "INSERT INTO gmi.evaluation_positions VALUES(op,task,pos,subject,step,"
    return replace_once(sql, anchor, _MATERIAL + anchor)


def _frames() -> str:
    """Return a coherent prefix ending at the last accepted reply, not slot 19."""
    sql = replace_once(
        evaluation_snapshot.frame_rows(cited=True),
        "JOIN gmi.evaluation_positions v USING(ticket)\n    ), statement_rows",
        """JOIN gmi.evaluation_positions v USING(ticket)
            WHERE v.slot BETWEEN 13 AND 18
    ), statement_rows""",
    )
    sql = replace_once(
        sql,
        "WHERE e.ticket=t.ticket ORDER BY e.seq DESC LIMIT 1",
        "WHERE e.ticket=t.ticket AND e.seq=20",
    )
    sql = replace_once(
        sql,
        "WHERE e.ticket=t.ticket)),NULL FROM tickets t",
        "WHERE e.ticket=t.ticket AND e.seq<=20)),NULL FROM tickets t",
    )
    sql = replace_once(
        sql,
        "e.content FROM tickets t JOIN gmi.evaluation_entries e USING(ticket)",
        """e.content FROM tickets t JOIN gmi.evaluation_entries e USING(ticket)
            WHERE e.seq<=20 AND e.position<=18""",
    )
    return replace_once(
        sql,
        "JOIN tickets t USING(ticket) LEFT JOIN positions v USING(operation)",
        """JOIN tickets t USING(ticket) LEFT JOIN positions v USING(operation)
            WHERE c.operation IS NULL OR v.operation IS NOT NULL""",
    )


def _reader() -> str:
    # Reuse both authenticated worker fences, scope, expiry, original IDs
    # and independent endorsement from the paid-review reader. Never widen it.
    sql = review_transfer_upgrade._reader().replace("study_reviewed", "study_rechecked")
    sql = replace_once(
        sql,
        "dest.ticket=x.ticket AND dest.reviewed",
        "dest.ticket=x.ticket AND dest.rechecked19",
    )
    sql = replace_once(
        sql,
        "former.rebound AND NOT former.reviewed",
        "former.verified12 AND NOT former.rechecked19",
    )
    return replace_once(sql, evaluation_snapshot.frame_rows(cited=True), _frames())


def install(c: Connection) -> None:
    """Install only on the accepted idle SC146 database in one transaction."""
    sql = c.exec_driver_sql
    options = dict(no_parameters=True)
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    key_order_catalog.admit_catalog(c)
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
