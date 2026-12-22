"""SC144. Relate a withdrawn, signed first lane to one clean successor.

History stays immutable. The old fourth reservation must be fully released
without any contact. Rebind the decision metadata, never a new manual vote.
"""

from sqlalchemy import Connection

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.storage.postgresql import (
    evaluation_actions,
    evaluation_attestation,
    evaluation_draft,
    evaluation_prefix,
    intake_upgrade,
    recheck_upgrade,
    resume_upgrade,
    revisit_catalog,
    revisit_upgrade,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v144-inventory-transfer"

_STORAGE = """
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN rebound boolean NOT NULL DEFAULT false
        CHECK (NOT rebound OR revisited),
    DROP CONSTRAINT evaluation_drafts_predecessor_recheck_resumed_revisited_key,
    DROP CONSTRAINT evaluation_drafts_third_op_recheck_resumed_revisited_key,
    ADD UNIQUE(predecessor,recheck,resumed,revisited,rebound),
    ADD UNIQUE(third_op,recheck,resumed,revisited,rebound)
"""

_SIGNED = """
JOIN gmi.evaluation_attestations att ON att.ticket=stopped.ticket
JOIN gmi.evaluation_entries fixed ON fixed.ticket=stopped.ticket AND fixed.seq=3
JOIN gmi.evaluation_entries pending ON pending.ticket=stopped.ticket AND pending.seq=4
JOIN gmi.evaluation_positions pos4 ON pos4.ticket=stopped.ticket AND pos4.slot=4
JOIN gmi.evaluation_holds held4 ON held4.operation=pos4.operation
JOIN gmi.evaluation_results final4 ON final4.operation=pos4.operation
JOIN gmi.evaluation_postings debit4 ON debit4.operation=pos4.operation
    AND debit4.reason='reserve'
JOIN gmi.evaluation_postings free4 ON free4.operation=pos4.operation
    AND free4.reason='release'
"""

_UNSENT = f"""
    AND att.prior=two.head AND att.approved BETWEEN two.recorded AND fixed.recorded
    AND att.pin=encode(sha256(att.document),'hex')
    AND fixed.kind='inventory' AND fixed.position=3 AND fixed.prior=two.head
    AND fixed.evidence=att.proof AND fixed.checksum=att.checksum
    AND fixed.checksum=encode(sha256(fixed.content),'hex')
    AND pending.kind='request' AND pending.position=4 AND pending.prior=fixed.head
    AND pending.recorded BETWEEN fixed.recorded AND middle.withdrawn
    AND pending.checksum=encode(sha256(pending.content),'hex')
    AND pending.checksum=pos4.request AND pending.evidence=pos4.pin
    AND pos4.position=4 AND pos4.sample=prior_roster.samples[1]
    AND held4.reserved_session=retired.session_id
    AND held4.issued BETWEEN pending.recorded AND middle.withdrawn
    AND held4.dispatched IS NULL AND held4.response_id IS NULL
    AND final4.state='released' AND final4.evidence=pos4.pin
    AND final4.recorded BETWEEN middle.withdrawn AND s.opens
    AND final4.consumed=0 AND final4.bill IS NULL
    AND debit4.account_day=held4.account_day AND free4.account_day=held4.account_day
    AND debit4.spent_change=0 AND free4.spent_change=0
    AND debit4.held_change={charges()[3]} AND free4.held_change=-debit4.held_change
    AND (SELECT count(*) FROM gmi.evaluation_positions
        WHERE ticket=stopped.ticket)=1
    AND (SELECT count(*) FROM gmi.evaluation_postings
        WHERE operation=pos4.operation)=2
    AND NOT EXISTS (SELECT FROM gmi.evaluation_contacts
        WHERE operation=pos4.operation)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_risk_checks
        WHERE operation=pos4.operation AND reason IN ('dispatch','confirm'))
"""


def _history() -> str:
    closed = replace_once(
        recheck_upgrade._CLOSED,
        "AND NOT abandoned.recheck",
        "AND abandoned.revisited AND NOT abandoned.rebound",
    )
    checks = replace_once(recheck_upgrade._CHECKS, "AND seq>2", "AND seq>4")
    checks = replace_once(
        checks,
        "    AND NOT EXISTS (SELECT FROM gmi.evaluation_positions WHERE "
        "ticket=stopped.ticket)\n    AND NOT EXISTS (SELECT FROM "
        "gmi.evaluation_attestations WHERE ticket=stopped.ticket)",
        _UNSENT,
    )
    signed = f"""
JOIN LATERAL (
    SELECT middle.seal,stopped.ticket,stopped.binding,abandoned.history,
        jsonb_build_array(middle.withdrawn,revoked.request_id,revoked.actor,
            abandoned.consent,abandoned.actor,abandoned.basis,abandoned.rights,
            abandoned.carry,one.head,two.head,att.pin,att.request,att.actor,
            att.approved,
            fixed.head,pending.head,pos4.operation,pos4.pin,pos4.request,
            held4.account_day,held4.issued,final4.recorded,debit4.prior,debit4.balances,
            free4.prior,free4.balances) AS settled,
        prior_roster.opens,prior_roster.approval,prior_roster.samples,past AS packet
    FROM (VALUES(true)) AS base(enabled)
    {closed}
    {_SIGNED}
    WHERE base.enabled {checks}
) signed ON latest.withdrawn<=signed.opens
    AND signed.ticket NOT IN (stopped.ticket,later.ticket,latest.ticket)
    AND signed.seal NOT IN (middle.seal,later.seal,latest.seal)
    AND signed.approval NOT IN (prior_roster.approval,later.approval,latest.approval)
    AND NOT (signed.samples && prior_roster.samples OR signed.samples && later.samples
        OR signed.samples && latest.samples)
    AND signed.packet#>'{{continuation,allocation}}' NOT IN
        (past#>'{{continuation,allocation}}',
         later.packet#>'{{continuation,allocation}}',
         latest.packet#>'{{continuation,allocation}}')
"""
    anchor = "WHERE u.ticket=p_previous AND x.original=p_origin"
    checked = replace_once(revisit_upgrade.HISTORY, anchor, signed + anchor)
    return (
        replace_once(
            checked,
            "'revisited-draft-v1',jsonb_build_array(latest.seal",
            """'signed-draft-v1',jsonb_build_array(signed.seal,signed.ticket,
    signed.binding,signed.history,signed.settled),jsonb_build_array(latest.seal""",
        )
        + " AND signed.history="
        + resume_upgrade._former(revisit_upgrade.HISTORY, "signed.seal", "signed")
    )


HISTORY = _history()


def _marker(sql: str) -> str:
    return replace_once(sql, revisit_catalog.CONTRACT, CONTRACT)


def _gateway(sql: str) -> str:
    sql = replace_once(
        sql, "revisit boolean;", "revisit boolean; inherit_vote boolean;"
    )
    sql = replace_once(
        sql,
        """IF (resumed_slot AND NOT again) OR (revisit AND NOT resumed_slot)
        OR EXISTS (SELECT FROM gmi.evaluation_drafts
        WHERE predecessor=p_previous AND revisited)""",
        """SELECT EXISTS (SELECT FROM gmi.evaluation_drafts
        WHERE predecessor=p_previous AND revisited AND NOT rebound) INTO inherit_vote;
    IF (resumed_slot AND NOT again) OR (revisit AND NOT resumed_slot)
        OR (inherit_vote AND NOT revisit) OR EXISTS (SELECT FROM gmi.evaluation_drafts
        WHERE predecessor=p_previous AND rebound)""",
    )
    sql = replace_once(
        sql,
        "SELECT CASE WHEN revisit THEN (",
        f"SELECT CASE WHEN inherit_vote THEN ({HISTORY}) WHEN revisit THEN (",
    )
    sql = replace_once(
        sql,
        "(ticket,predecessor,recheck,resumed,revisited,third_op,history,",
        "(ticket,predecessor,recheck,resumed,revisited,rebound,third_op,history,",
    )
    return replace_once(
        sql,
        "VALUES(p_task,p_previous,again,resumed_slot,revisit,(SELECT operation",
        "VALUES(p_task,p_previous,again,resumed_slot,revisit,inherit_vote,"
        "(SELECT operation",
    )


def _credit(sql: str) -> str:
    return replace_once(
        sql,
        "SELECT CASE WHEN proof.revisited THEN (",
        f"SELECT CASE WHEN proof.rebound THEN ({HISTORY}) WHEN proof.revisited THEN (",
    )


# The signed copy is a provenance reference. Recheck the same ordered coverage
# and links. New, individually verified grants apply solely to the new purpose.
_MATCH = """
FROM gmi.evaluation_drafts dest
JOIN gmi.evaluation_drafts original ON original.predecessor=dest.predecessor
    AND original.third_op=dest.third_op AND original.revisited AND NOT original.rebound
"""


def _endorse(sql: str) -> str:
    anchor = "INSERT INTO gmi.evaluation_attestations("
    return replace_once(
        sql,
        anchor,
        """
    IF EXISTS (SELECT FROM gmi.evaluation_drafts WHERE ticket=p_task AND rebound)
    THEN
        IF NOT EXISTS (
            SELECT"""
        + _MATCH
        + """
            JOIN gmi.evaluation_attestations parent ON parent.ticket=original.ticket
            CROSS JOIN LATERAL (
                SELECT convert_from(parent.document,'UTF8')::jsonb AS older
            ) records
            WHERE dest.ticket=p_task AND dest.rebound
              AND parent.pin=v->>'inherited_from'
              AND p_request<>parent.request AND parent.approved<born
              AND older#>'{review,links}'=v#>'{review,links}'
              AND older#>'{review,policy}'=v#>'{review,policy}'
              AND (older->'schedule')-ARRAY['decision','items']
                 =(v->'schedule')-ARRAY['decision','items']
              AND v#>>'{schedule,decision}'<>older#>>'{schedule,decision}'
              AND jsonb_array_length(older#>'{schedule,items}')>0
              AND NOT EXISTS (
                SELECT FROM jsonb_array_elements(older#>'{schedule,items}')
                        WITH ORDINALITY before_item(obj,num)
                FULL JOIN jsonb_array_elements(v#>'{schedule,items}')
                        WITH ORDINALITY after_item(obj,num) USING(num)
                WHERE before_item.obj IS NULL OR after_item.obj IS NULL
                  OR (before_item.obj-ARRAY['permission','until']) IS DISTINCT FROM
                     (after_item.obj-ARRAY['permission','until'])
                  OR (after_item.obj->>'permission'<>before_item.obj->>'permission'
                      AND (after_item.obj->>'until')::timestamptz>dest.expires)
                     IS DISTINCT FROM true
              )
        ) THEN RAISE EXCEPTION 'Unconfirmed transfer'; END IF;
    ELSIF v ? 'inherited_from' THEN RAISE EXCEPTION 'Unexpected transfer';
    END IF;
    """
        + anchor,
    )


def _checkpoint(sql: str) -> str:
    anchor = "final_head:=gmi.evaluation_put(task,expected,tag,cnt,proof,payload);"
    return replace_once(
        sql,
        anchor,
        """
    IF tag='inventory' AND EXISTS (SELECT FROM gmi.evaluation_drafts
        WHERE ticket=task AND rebound) AND NOT EXISTS (
        SELECT"""
        + _MATCH
        + """
        JOIN gmi.evaluation_entries parent ON parent.ticket=original.ticket
            AND parent.seq=3 AND parent.kind='inventory'
        CROSS JOIN LATERAL (
            SELECT convert_from(parent.content,'UTF8')::jsonb AS older,
                convert_from(payload,'UTF8')::jsonb AS newer
        ) records
        WHERE dest.ticket=task AND dest.rebound
          AND older-'prior'=newer-'prior'
          AND (older->'prior')-ARRAY['batch','at','deadline','evidence']=
              (newer->'prior')-ARRAY['batch','at','deadline','evidence']
          AND jsonb_array_length(older#>'{prior,evidence}')>0
          AND NOT EXISTS (
              SELECT FROM jsonb_array_elements(older#>'{prior,evidence}')
                      WITH ORDINALITY before_item(obj,num)
              FULL JOIN jsonb_array_elements(newer#>'{prior,evidence}')
                      WITH ORDINALITY after_item(obj,num) USING(num)
              WHERE before_item.obj IS NULL OR after_item.obj IS NULL
                OR (before_item.obj-ARRAY['license_sha256','valid_until'])
                    IS DISTINCT FROM
                   (after_item.obj-ARRAY['license_sha256','valid_until'])
          )
    ) THEN RAISE EXCEPTION 'Revised scoring inventory'; END IF;
    """
        + anchor,
    )


def _reserve(sql: str) -> str:
    # The operation UUID is the only admissible wire difference. Compare in
    # database without exporting the old payload to the operator or auditor.
    anchor = "INSERT INTO gmi.evaluation_positions VALUES(op,task,pos,subject,step,"
    return replace_once(
        sql,
        anchor,
        """
    IF pos=4 AND EXISTS (SELECT FROM gmi.evaluation_drafts
        WHERE ticket=task AND rebound) AND NOT EXISTS (
        SELECT"""
        + _MATCH
        + """
        JOIN gmi.evaluation_entries parent ON parent.ticket=original.ticket
            AND parent.seq=4 AND parent.kind='request'
        JOIN gmi.evaluation_positions old_op ON old_op.ticket=original.ticket
            AND old_op.position=4 AND old_op.request=parent.checksum
        CROSS JOIN LATERAL (
            SELECT convert_from(parent.content,'UTF8')::jsonb AS older,
                convert_from(payload,'UTF8')::jsonb AS newer
        ) records
        WHERE dest.ticket=task AND dest.rebound AND step=4
          AND old_op.operation<>op AND request_hash IS NOT NULL
          AND older#>>'{envelope,metadata,gml_operation_id}'=old_op.operation::text
          AND newer#>>'{envelope,metadata,gml_operation_id}'=op::text
          AND newer=jsonb_set(older,'{envelope,metadata,gml_operation_id}',
                to_jsonb(op::text),false)
    ) THEN RAISE EXCEPTION 'Changed unsent request'; END IF;
    """
        + anchor,
    )


def _planning(signature: str) -> tuple[str, ...]:
    return tuple(
        f"ALTER FUNCTION gmi.{signature} SET {setting}"
        for setting in (
            "jit TO off",
            "join_collapse_limit TO 4",
            "from_collapse_limit TO 4",
        )
    )


def install(c: Connection) -> None:
    sql = c.exec_driver_sql
    options = dict(no_parameters=True)
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    revisit_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            evaluation_draft.RETAIN: _gateway,
            evaluation_attestation.ENDORSE: _endorse,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(
        c,
        {
            evaluation_prefix.CREDIT: _credit,
            evaluation_actions.CHECKPOINT: _checkpoint,
            evaluation_actions.RESERVE: _reserve,
        },
    )
    sql(
        ";\n".join(
            (
                _STORAGE,
                *internal,
                # Bound planning of the repeated history joins on cold sessions.
                # Scope all settings to these proofs, never to the connection.
                *_planning(evaluation_prefix.CREDIT),
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                *_planning(evaluation_draft.RETAIN),
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
