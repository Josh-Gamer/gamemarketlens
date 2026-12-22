"""SC146. Cite one independently verified review on the same paid prefix.

Both failed results and both debits stay on their respective closed tickets.
The new generation has no position 12. Its credit starts only after the new
inventory endorsement and the comparison input checkpoint.
"""

from sqlalchemy import Connection

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.storage.postgresql import (
    evaluation_actions,
    evaluation_attestation,
    evaluation_budget,
    evaluation_draft,
    evaluation_lane,
    evaluation_prefix,
    evaluation_reference_read,
    intake_upgrade,
    inventory_transfer_upgrade,
    key_order_product,
    review_transfer_catalog,
    review_transfer_upgrade,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v146-key-order"
PROTOCOL = key_order_product.PROTOCOL

_STORAGE = """
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN verified12 boolean NOT NULL DEFAULT false
        CHECK (NOT verified12 OR reviewed),
    DROP CONSTRAINT evaluation_drafts_review_predecessor_key,
    DROP CONSTRAINT evaluation_drafts_review_third_key,
    ADD CONSTRAINT evaluation_drafts_verified_predecessor_key
        UNIQUE(predecessor,recheck,resumed,revisited,rebound,reviewed,verified12),
    ADD CONSTRAINT evaluation_drafts_verified_third_key
        UNIQUE(third_op,recheck,resumed,revisited,rebound,reviewed,verified12)
"""

# The SC145 ticket contains three inherited checkpoints and the inputs,
# then exactly one request, dispatch and response. Reuse the full settlement,
# contact and null-response checks, with that ticket's own sequence numbers.
_BOOKS = replace_once(
    review_transfer_upgrade._BOOKS, "ARRAY[4,5,6,7,8,9,10,11,12]", "ARRAY[12]"
)
_FAILURE = replace_once(
    replace_once(review_transfer_upgrade._FAILURE, "e.seq=27", "e.seq=7"),
    "e.seq=25",
    "e.seq=5",
)
_BOUND = replace_once(review_transfer_upgrade._BOUND, "inputs.seq=16", "inputs.seq=4")
_REPLY = replace_once(
    review_transfer_upgrade._NULL_REPLY,
    "'value',NULL,'bill',failed_result.bill,",
    """'failure',jsonb_build_object('code','fields'),
        'value',NULL,'bill',failed_result.bill,""",
)


def _checks() -> str:
    """Bind the original request protocol and a separately verified product."""
    prior = review_transfer_upgrade
    # SC144 already binds the eight usable positions, two of them skips.
    # Preserve its review link verbatim. Only the new recovery link can
    # reference the later paid attempt and the normalized decision.
    start = prior._CHECK.index("    AND review_link->>'ledger'")
    end = prior._CHECK.index("    AND packet12#>>'{metadata,gml_operation_id}'")
    checked = replace_once(
        prior._CHECK,
        prior._CHECK[start:end],
        f"""    AND review_link=curr#>'{{continuation,review}}'
    AND recovery_link=jsonb_build_object(
        'ticket',n.ticket,'seal',b.seal,'head',last_reply.head,
        'operation',failed_op.operation,'consumed',failed_result.consumed,
        'response',encode(sha256(convert_to(failed_hold.response_id,'UTF8')),'hex'),
        'request',failed_op.request,'observation',terminal.fingerprint,
        'protocol','{PROTOCOL}','product',recovery_link->>'product',
        'output',recovery_link->>'output','decision',recovery_link->>'decision')
    AND recovery_link->>'decision' IN ('usable','returned','disputed')
    AND (SELECT count(DISTINCT value) FROM jsonb_each_text(
            recovery_link-ARRAY['ticket','operation','consumed','decision'])
        WHERE value ~ '^[a-f0-9]{{64}}$' AND value<>repeat('0',64))=8
    AND failed_result.consumed>0 AND failed_result.consumed=books.spent
    AND failed_op.operation<>n.ticket
    AND encode(sha256(convert_to(packet12->>'instructions','UTF8')),'hex')
        ='{prior.PROTOCOL}'
    AND ({key_order_product.VERIFIED})
""",
    )
    checked = replace_once(
        checked,
        "AND curr#>'{continuation,review}' IS NULL",
        "AND curr#>'{continuation,recovery}' IS NULL",
    )
    checked = replace_once(
        checked,
        "AND completed.third_op=v.operation AND completed.approved<=vote.approved",
        "AND paid12.third_op=v.operation AND paid12.approved<=vote.approved",
    )
    checked = replace_once(checked, "signed.signing_pin", "original_vote.pin")
    checked = replace_once(checked, "last_reply.seq=27", "last_reply.seq=7")
    return replace_once(checked, "e1.seq>27", "e1.seq>7") + _REPLY


def _history() -> str:
    """Verify the old digest against SC145, then bind SC146 and its residual caps."""
    prior = review_transfer_upgrade.HISTORY
    digest, sep, _ = (
        prior.strip()
        .removeprefix("SELECT ")
        .partition("\nFROM gmi.evaluation_transfers u")
    )
    if not sep:
        raise ValueError("Changed review history.")
    prior = replace_once(
        prior,
        "JOIN gmi.evaluation_tickets successor ON successor.ticket=p_task",
        """JOIN gmi.evaluation_drafts paid12 ON paid12.predecessor=u.ticket
    AND paid12.third_op=completed.third_op AND paid12.rebound
    AND paid12.reviewed AND NOT paid12.verified12
JOIN gmi.evaluation_tickets successor ON successor.ticket=paid12.ticket""",
    )
    # Keep SC144's joins in the outer query for independent audit of every
    # generation. The inner proof uses SC145 as source and p_task as destination.
    recovered = f"""
JOIN LATERAL (
    SELECT encode(sha256(convert_to(jsonb_build_array(
        'verified-review-transfer-v1',paid12.history,paid12.consent,paid12.actor,
        paid12.basis,paid12.rights,paid12.carry,paid12.approved,paid12.expires,
        withdrawal.request_id,withdrawal.actor,b.withdrawn,vote.pin,vote.actor,
        vote.approved,inventory.head,inputs.head,books.ledger,review_link,
        recovery_link,stored12.request_id,stored12.authority,stored12.actor,
        stored12.reviewed_at,stored12.expires,new_plan.seal,successor.ticket,
        successor.binding
    )::text,'UTF8')),'hex') fingerprint
    FROM gmi.evaluation_tickets n
    JOIN gmi.evaluation_plans b ON b.study=n.study
    JOIN gmi.evaluation_rosters s ON s.study=n.study
    JOIN gmi.evaluation_packets m ON m.study=n.study
    JOIN gmi.evaluation_key_orders stored12 ON stored12.ticket=n.ticket
    JOIN gmi.evaluation_attestations original_vote
        ON original_vote.ticket=completed.ticket
    CROSS JOIN LATERAL (SELECT convert_from(m.packet,'UTF8')::jsonb AS curr) old_packet
    {_BOUND}
    CROSS JOIN LATERAL (
        SELECT fresh#>'{{continuation,recovery}}' AS recovery_link
    ) link12
    {_BOOKS}
    {_FAILURE}
    WHERE n.ticket=paid12.ticket AND n.lane=1
      AND paid12.ticket<>successor.ticket
      AND b.owner_id=p_owner AND b.trial_id=a.trial_id
      AND b.seal=encode(sha256(m.packet),'hex')
      AND s.owner_id=p_owner AND s.trial_id=b.trial_id
      AND vote.pin=encode(sha256(vote.document),'hex')
      AND inputs.prior=inventory.head AND inputs.recorded>=inventory.recorded
      AND last_reply.recorded>=inputs.recorded
      {_checks()}
    OFFSET 0
) recovery ON true
"""
    anchor = "WHERE u.ticket=p_previous AND x.original=p_origin"
    return (
        replace_once(
            replace_once(prior, digest, "recovery.fingerprint"),
            anchor,
            recovered + anchor,
        )
        + "\n    AND paid12.history="
        + digest
    )


HISTORY = _history()


def _marker(sql: str) -> str:
    return replace_once(sql, review_transfer_catalog.CONTRACT, CONTRACT)


def _gateway(sql: str) -> str:
    # The predecessor lock and the two unique generation keys guard the
    # decision even if a second operator races with a missing receipt.
    sql = replace_once(
        sql, "review_next boolean;", "review_next boolean; verified_next boolean;"
    )
    sql = replace_once(
        sql,
        "WHERE predecessor=p_previous AND reviewed)",
        "WHERE predecessor=p_previous AND verified12)",
    )
    sql = replace_once(
        sql,
        "IF review_next IS DISTINCT FROM (SELECT",
        """SELECT EXISTS (SELECT FROM gmi.evaluation_drafts
        WHERE predecessor=p_previous AND reviewed AND NOT verified12)
        INTO verified_next;
    IF verified_next IS DISTINCT FROM (SELECT
        convert_from(k.packet,'UTF8')::jsonb#>'{continuation,recovery}' IS NOT NULL
        FROM gmi.evaluation_packets k JOIN gmi.evaluation_tickets t USING(study)
        WHERE t.ticket=p_task) OR (verified_next AND NOT review_next)
        OR review_next IS DISTINCT FROM (SELECT""",
    )
    sql = replace_once(
        sql,
        "SELECT CASE WHEN review_next THEN (",
        f"SELECT CASE WHEN verified_next THEN ({HISTORY}) WHEN review_next THEN (",
    )
    sql = replace_once(
        sql,
        "rebound,reviewed,third_op,history,",
        "rebound,reviewed,verified12,third_op,history,",
    )
    sql = replace_once(
        sql,
        "inherit_vote,review_next,(SELECT operation",
        "inherit_vote,review_next,verified_next,(SELECT operation",
    )
    return replace_once(
        sql,
        f"""r.samples[1],CASE WHEN review_next THEN 12 ELSE 4 END,
        CASE WHEN review_next THEN {charges()[11]} ELSE {charges()[3]} END::bigint""",
        f"""r.samples[1],CASE WHEN verified_next THEN 13
            WHEN review_next THEN 12 ELSE 4 END,
        CASE WHEN verified_next THEN {charges()[12]}
            WHEN review_next THEN {charges()[11]} ELSE {charges()[3]} END::bigint""",
    )


def _credit(sql: str) -> str:
    sql = replace_once(
        sql,
        "SELECT CASE WHEN proof.reviewed THEN (",
        f"SELECT CASE WHEN proof.verified12 THEN ({HISTORY}) "
        "WHEN proof.reviewed THEN (",
    )
    anchor = "IF packet#>'{continuation,draft}' IS NOT NULL THEN"
    sql = replace_once(
        sql,
        anchor,
        """IF packet#>'{continuation,recovery}' IS NOT NULL AND (
            packet#>'{continuation,draft}' IS NULL
            OR packet#>'{continuation,review}' IS NULL
            OR NOT EXISTS (SELECT FROM gmi.evaluation_drafts
                WHERE ticket=first_ticket AND verified12)
            OR EXISTS (SELECT FROM gmi.evaluation_positions
                WHERE ticket=first_ticket AND (slot<=12 OR position<=12)))
        THEN RAISE EXCEPTION 'Unbound recovered review'; END IF;
    """
        + anchor,
    )
    return replace_once(
        sql,
        "THEN RETURN CASE WHEN lane_no=1 THEN 11 ELSE 0 END; END IF;",
        """THEN RETURN CASE WHEN lane_no<>1 THEN 0
                WHEN packet#>'{continuation,recovery}' IS NOT NULL THEN 12
                ELSE 11 END; END IF;""",
    )


def _reference(sql: str) -> str:
    return replace_once(sql, "NOT IN (2,3,11)", "NOT IN (2,3,11,12)")


def _enter(sql: str) -> str:
    sql = replace_once(
        sql,
        "position_no:=CASE WHEN packet#>'{continuation,review}' IS NOT NULL THEN 12",
        """IF packet#>'{continuation,recovery}' IS NOT NULL AND (
                packet#>'{continuation,draft}' IS NULL
                OR packet#>'{continuation,review}' IS NULL
                OR jsonb_typeof(packet#>'{continuation,recovery}')<>'object')
            THEN RAISE EXCEPTION 'Missing review predecessor'; END IF;
            position_no:=CASE
              WHEN packet#>'{continuation,recovery}' IS NOT NULL THEN 13
              WHEN packet#>'{continuation,review}' IS NOT NULL THEN 12""",
    )
    return replace_once(
        sql,
        f"WHEN 12 THEN {charges()[11]} ELSE",
        f"WHEN 12 THEN {charges()[11]} WHEN 13 THEN {charges()[12]} ELSE",
    )


def _within(sql: str) -> str:
    # Residual totals exclude both settlements. Phase 11-16 still bears
    # both costs, once each. The normalized product creates no posting.
    return replace_once(
        sql,
        "AND former.rebound AND NOT former.reviewed",
        """AND former.rebound AND NOT former.verified12
               AND (NOT former.reviewed OR dest.verified12)""",
    )


def _parent(sql: str) -> str:
    # Bind the inventory to its immediate predecessor. The unchanged
    # study_reviewed reader still takes positions 4-11 from SC144.
    return replace_once(
        sql,
        "AND original.rebound=dest.reviewed AND NOT original.reviewed",
        """AND original.rebound=dest.reviewed
    AND original.reviewed=dest.verified12 AND NOT original.verified12""",
    )


def _checkpoint(sql: str) -> str:
    sql = replace_once(
        _parent(sql),
        "AND former.rebound AND NOT former.reviewed",
        "AND former.rebound AND former.reviewed=dest.verified12 "
        "AND NOT former.verified12",
    )
    return replace_once(
        sql,
        "AND e.position=7 AND e.seq=16 OFFSET 0",
        """AND e.position=7
                  AND e.seq=CASE WHEN dest.verified12 THEN 4 ELSE 16 END OFFSET 0""",
    )


def _reserve(sql: str) -> str:
    # Keep SC145 on its original protocol. Only the separately approved
    # generation uses key-order normalization in either language review lane.
    sql = replace_once(
        sql,
        "IF w.lane=1 AND (pos<12 OR step<12 OR NOT EXISTS (",
        """IF w.lane=1 AND (pos<12 OR step<12
            OR ((pos=12 OR step=12) AND EXISTS (SELECT FROM gmi.evaluation_drafts
                WHERE ticket=task AND verified12))
            OR NOT EXISTS (""",
    )
    return replace_once(
        sql,
        f"'{review_transfer_upgrade.PROTOCOL}'",
        f"""CASE WHEN EXISTS (
                          SELECT FROM gmi.evaluation_drafts d
                          JOIN gmi.evaluation_tickets first ON first.ticket=d.ticket
                          WHERE first.study=w.study AND first.lane=1 AND d.verified12)
                      THEN '{PROTOCOL}'
                      ELSE '{review_transfer_upgrade.PROTOCOL}' END""",
    )


def install(c: Connection) -> None:
    """Upgrade only the verified, idle SC145 predecessor in one transaction."""
    sql = c.exec_driver_sql
    options = dict(no_parameters=True)
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    review_transfer_catalog.admit_catalog(c)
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
                key_order_product.STORAGE,
                *internal,
                *inventory_transfer_upgrade._planning(evaluation_prefix.CREDIT),
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                key_order_product.ROUTES,
                *inventory_transfer_upgrade._planning(evaluation_draft.RETAIN),
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
