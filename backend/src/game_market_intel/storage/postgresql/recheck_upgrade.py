"""SC141. One recheck after an unendorsed, withdrawn SC140 review.

Keep the paid origin and its first citation immutable. A new operator decision
must supply a different history including the exact failed review. Neither
ticket can have used the fourth position. No new role, grant or read path.
"""

from sqlalchemy import Connection

from game_market_intel.storage.postgresql import (
    draft_catalog,
    evaluation_draft,
    evaluation_prefix,
    intake_upgrade,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v141-draft-recheck"

# The initial and replacement slots are each unique even under concurrent
# admission. The existing advisory and predecessor locks cover the decision.
_STORAGE = """
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN recheck boolean NOT NULL DEFAULT false,
    DROP CONSTRAINT evaluation_drafts_predecessor_key,
    DROP CONSTRAINT evaluation_drafts_third_op_key,
    ADD UNIQUE(predecessor,recheck),
    ADD UNIQUE(third_op,recheck)
"""

# v1 history independently revalidates all three paid positions, the original
# source endorsement and the new ticket. Bind the intermediate attempt as well.
# This query is also used by the independent read-only verifier.
_CLOSED = """
JOIN gmi.evaluation_drafts abandoned ON abandoned.predecessor=u.ticket
    AND abandoned.third_op=v.operation AND NOT abandoned.recheck
JOIN gmi.evaluation_tickets stopped ON stopped.ticket=abandoned.ticket
JOIN gmi.evaluation_plans middle ON middle.study=stopped.study
JOIN gmi.evaluation_packets archive ON archive.study=middle.study
JOIN gmi.evaluation_rosters prior_roster ON prior_roster.study=middle.study
JOIN gmi.evaluation_decisions revoked ON revoked.study=middle.study AND revoked.lane=-2
JOIN gmi.model_queue retired ON retired.operation_id=stopped.ticket
    AND retired.kind='experiment'
JOIN gmi.evaluation_entries one ON one.ticket=stopped.ticket AND one.seq=1
JOIN gmi.evaluation_entries two ON two.ticket=stopped.ticket AND two.seq=2
CROSS JOIN LATERAL (SELECT convert_from(archive.packet,'UTF8')::jsonb AS past) readback
"""

_CHECKS = (
    """
    AND middle.owner_id=p_owner AND middle.trial_id=a.trial_id
    AND middle.seal=encode(sha256(archive.packet),'hex')
    AND middle.seal NOT IN (a.seal,b.seal)
    AND middle.withdrawn BETWEEN a.withdrawn AND s.opens
    AND stopped.lane=1 AND stopped.stopped=middle.withdrawn
    AND prior_roster.stopped=middle.withdrawn AND revoked.decided=middle.withdrawn
    AND prior_roster.owner_id=p_owner AND prior_roster.trial_id=a.trial_id
    AND prior_roster.approval NOT IN (r.approval,s.approval)
    AND NOT (prior_roster.samples && s.samples)
    AND middle.day_receipt IS DISTINCT FROM b.day_receipt
    AND past#>'{continuation,draft}'=saved
    AND past#>'{continuation,paths}'=curr#>'{continuation,paths}'
    AND past#>'{continuation,allocation}'<>curr#>'{continuation,allocation}'
    AND past#>>'{continuation,ticket}'=stopped.ticket::text
    AND past->'budget'=prior_roster.budget
    AND prior_roster.budget-ARRAY['daily','study','scope','samples','approval']
        =s.budget-ARRAY['daily','study','scope','samples','approval']
    AND prior_roster.budget#>'{daily,nano}' IS NOT DISTINCT FROM """
    """s.budget#>'{daily,nano}'
    AND retired.owner_user_id=p_owner AND retired.state='cancelled'
    AND retired.finished_at=middle.withdrawn
    AND abandoned.approved<=one.recorded AND one.recorded<=two.recorded
    AND two.recorded<=middle.withdrawn
    AND one.kind='collection' AND one.position=0 AND one.prior=stopped.binding
    AND two.kind='strategy' AND two.position=2 AND two.prior=one.head
    AND one.evidence=encode(sha256(convert_to(replace(
        jsonb_build_array('retained-root-v1',middle.seal,stopped.binding,
            saved->>'root',saved->>'head')::text,', ',','),'UTF8')),'hex')
    AND two.evidence=encode(sha256(convert_to(replace(
        jsonb_build_array('retained-strategy-v1',one.evidence,
            saved->>'strategy_proof')::text,', ',','),'UTF8')),'hex')
    AND one.content=convert_to(one.evidence,'UTF8')
    AND two.content=convert_to(two.evidence,'UTF8')
    AND one.checksum=encode(sha256(one.content),'hex')
    AND two.checksum=encode(sha256(two.content),'hex')
    AND NOT EXISTS (SELECT FROM gmi.evaluation_entries
        WHERE ticket=stopped.ticket AND seq>2)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_tickets
        WHERE study=middle.study AND ticket<>stopped.ticket)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_positions WHERE ticket=stopped.ticket)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_attestations WHERE ticket=stopped.ticket)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_proposals """
    """WHERE ticket=stopped.ticket)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_projections WHERE ticket=stopped.ticket)
    AND NOT EXISTS (SELECT FROM gmi.evaluation_leases
        WHERE ticket=stopped.ticket AND until_at>clock_timestamp())
    AND NOT EXISTS (SELECT FROM gmi.evaluation_source_windows other
        WHERE other.study=middle.study AND
          ((other.sample<>prior_roster.samples[1] AND other.activated_at IS NOT NULL)
           OR EXISTS (SELECT FROM gmi.evaluation_source_calls """
    """WHERE sample=other.sample)))
"""
)


def _history() -> str:
    anchor = "WHERE u.ticket=p_previous AND x.original=p_origin"
    digest = "'retained-draft-v1',a.owner_id"
    return (
        replace_once(
            replace_once(evaluation_draft.HISTORY, anchor, _CLOSED + anchor),
            digest,
            """'rechecked-draft-v1',middle.seal,middle.withdrawn,revoked.request_id,
    revoked.actor,stopped.ticket,stopped.binding,abandoned.history,abandoned.consent,
    abandoned.actor,abandoned.basis,abandoned.rights,abandoned.carry,one.head,two.head,
    a.owner_id""",
        )
        + _CHECKS
    )


HISTORY = _history()


def _marker(sql: str) -> str:
    return replace_once(sql, draft_catalog.CONTRACT, CONTRACT)


def _gateway(sql: str) -> str:
    sql = replace_once(
        sql,
        "trial uuid; stamp timestamptz;",
        "trial uuid; stamp timestamptz; again boolean;",
    )
    anchor = "IF p_previous IS NULL OR p_history IS NULL"
    sql = replace_once(
        sql,
        anchor,
        """SELECT EXISTS (SELECT FROM gmi.evaluation_drafts
        WHERE predecessor=p_previous AND NOT recheck) INTO again;
    """
        + anchor,
    )
    sql = replace_once(
        sql,
        evaluation_draft.HISTORY,
        f"SELECT CASE WHEN again THEN ({HISTORY}) "
        f"ELSE ({evaluation_draft.HISTORY}) END",
    )
    sql = replace_once(
        sql,
        "(ticket,predecessor,third_op,history,",
        "(ticket,predecessor,recheck,third_op,history,",
    )
    return replace_once(
        sql,
        "VALUES(p_task,p_previous,(SELECT operation",
        "VALUES(p_task,p_previous,again,(SELECT operation",
    )


def _credit(sql: str) -> str:
    return replace_once(
        sql,
        evaluation_draft.HISTORY,
        f"SELECT CASE WHEN proof.recheck THEN ({HISTORY}) "
        f"ELSE ({evaluation_draft.HISTORY}) END",
    )


def install(c: Connection) -> None:
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    draft_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            evaluation_draft.RETAIN: _gateway,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(c, {evaluation_prefix.CREDIT: _credit})
    sql(
        ";\n".join(
            (
                _STORAGE,
                *internal,
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
