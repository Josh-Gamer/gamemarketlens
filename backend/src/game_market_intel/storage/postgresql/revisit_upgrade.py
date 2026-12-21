"""SC143. A single independently authorized review after three withdrawals."""

from sqlalchemy import Connection

from game_market_intel.storage.postgresql import (
    evaluation_draft,
    evaluation_prefix,
    intake_upgrade,
    recheck_upgrade,
    resume_catalog,
    resume_upgrade,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v143-review-revisit"

_STORAGE = """
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN revisited boolean NOT NULL DEFAULT false
        CHECK (NOT revisited OR resumed),
    DROP CONSTRAINT evaluation_drafts_predecessor_recheck_resumed_key,
    DROP CONSTRAINT evaluation_drafts_third_op_recheck_resumed_key,
    ADD UNIQUE(predecessor,recheck,resumed,revisited),
    ADD UNIQUE(third_op,recheck,resumed,revisited)
"""


def _history() -> str:
    # Revalidate the full earlier chain, including the third destination's
    # original history digest. Never match the new row on a later readback.
    closed = replace_once(
        recheck_upgrade._CLOSED,
        "AND NOT abandoned.recheck",
        "AND abandoned.resumed AND NOT abandoned.revisited",
    )
    latest = f"""
JOIN LATERAL (
    SELECT middle.seal,middle.withdrawn,revoked.request_id,revoked.actor,
        stopped.ticket,stopped.binding,abandoned.history,abandoned.consent,
        abandoned.actor AS reviewer,abandoned.basis,abandoned.rights,abandoned.carry,
        one.head AS root_head,two.head AS draft_head,prior_roster.opens,
        prior_roster.approval,prior_roster.samples,past AS packet
    FROM (VALUES(true)) AS base(enabled)
    {closed}
    WHERE base.enabled {recheck_upgrade._CHECKS}
) latest ON later.withdrawn<=latest.opens
    AND latest.ticket NOT IN (stopped.ticket,later.ticket)
    AND latest.seal NOT IN (middle.seal,later.seal)
    AND latest.approval NOT IN (prior_roster.approval,later.approval)
    AND NOT (latest.samples && prior_roster.samples OR latest.samples && later.samples)
    AND latest.packet#>'{{continuation,allocation}}' NOT IN
        (past#>'{{continuation,allocation}}',later.packet#>'{{continuation,allocation}}')
"""
    anchor = "WHERE u.ticket=p_previous AND x.original=p_origin"
    checked = replace_once(resume_upgrade.HISTORY, anchor, latest + anchor)
    return (
        replace_once(
            checked,
            "'resumed-draft-v1',later.seal",
            """'revisited-draft-v1',jsonb_build_array(latest.seal,latest.withdrawn,
    latest.request_id,latest.actor,latest.ticket,latest.binding,latest.history,
    latest.consent,latest.reviewer,latest.basis,latest.rights,latest.carry,
    latest.root_head,latest.draft_head),later.seal""",
        )
        + " AND latest.history="
        + resume_upgrade._former(resume_upgrade.HISTORY, "latest.seal", "latest")
    )


HISTORY = _history()


def _marker(sql: str) -> str:
    return replace_once(sql, resume_catalog.CONTRACT, CONTRACT)


def _gateway(sql: str) -> str:
    sql = replace_once(
        sql, "resumed_slot boolean;", "resumed_slot boolean; revisit boolean;"
    )
    sql = replace_once(
        sql,
        """IF (resumed_slot AND NOT again) OR EXISTS (SELECT FROM gmi.evaluation_drafts
        WHERE predecessor=p_previous AND resumed)""",
        """SELECT EXISTS (SELECT FROM gmi.evaluation_drafts
        WHERE predecessor=p_previous AND resumed AND NOT revisited) INTO revisit;
    IF (resumed_slot AND NOT again) OR (revisit AND NOT resumed_slot)
        OR EXISTS (SELECT FROM gmi.evaluation_drafts
        WHERE predecessor=p_previous AND revisited)""",
    )
    sql = replace_once(
        sql,
        "SELECT CASE WHEN resumed_slot THEN (",
        f"SELECT CASE WHEN revisit THEN ({HISTORY}) WHEN resumed_slot THEN (",
    )
    sql = replace_once(
        sql,
        "(ticket,predecessor,recheck,resumed,third_op,history,",
        "(ticket,predecessor,recheck,resumed,revisited,third_op,history,",
    )
    return replace_once(
        sql,
        "VALUES(p_task,p_previous,again,resumed_slot,(SELECT operation",
        "VALUES(p_task,p_previous,again,resumed_slot,revisit,(SELECT operation",
    )


def _credit(sql: str) -> str:
    return replace_once(
        sql,
        "SELECT CASE WHEN proof.resumed THEN (",
        f"SELECT CASE WHEN proof.revisited THEN ({HISTORY}) WHEN proof.resumed THEN (",
    )


def install(c: Connection) -> None:
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    resume_catalog.admit_catalog(c)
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
                # Avoid compiling all four history branches on each new wire.
                f"ALTER FUNCTION gmi.{evaluation_prefix.CREDIT} SET jit TO off",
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
