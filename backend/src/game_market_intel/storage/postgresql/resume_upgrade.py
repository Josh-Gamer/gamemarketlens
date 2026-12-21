"""SC142. Bind both withdrawn reviews before one further independent decision."""

from sqlalchemy import Connection

from game_market_intel.storage.postgresql import (
    evaluation_draft,
    evaluation_prefix,
    intake_upgrade,
    recheck_catalog,
    recheck_upgrade,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v142-review-resume"

_STORAGE = """
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN resumed boolean NOT NULL DEFAULT false CHECK (NOT resumed OR recheck),
    DROP CONSTRAINT evaluation_drafts_predecessor_recheck_key,
    DROP CONSTRAINT evaluation_drafts_third_op_recheck_key,
    ADD UNIQUE(predecessor,recheck,resumed),
    ADD UNIQUE(third_op,recheck,resumed)
"""


def _former(source: str, seal: str, ticket: str) -> str:
    """Recompute the old digest with its original destination, never the new one."""
    expression, sep, _ = (
        source.strip()
        .removeprefix("SELECT ")
        .partition("\nFROM gmi.evaluation_transfers u")
    )
    if not sep:
        raise ValueError("Unrecognized retention history.")
    return replace_once(
        expression,
        "b.seal,n.ticket,n.binding",
        f"{seal},{ticket}.ticket,{ticket}.binding",
    )


def _history() -> str:
    # The first withdrawn review uses the exact original SC141 joins. Scope
    # the second set of checks locally, against the same locked paid origin.
    # Reuse the same check for both collection and strategy markers in each.
    second = replace_once(
        recheck_upgrade._CLOSED,
        "AND NOT abandoned.recheck",
        "AND abandoned.recheck AND NOT abandoned.resumed",
    )
    later = f"""
JOIN LATERAL (
    SELECT middle.seal,middle.withdrawn,revoked.request_id,revoked.actor,
        stopped.ticket,stopped.binding,abandoned.history,abandoned.consent,
        abandoned.actor AS reviewer,abandoned.basis,abandoned.rights,abandoned.carry,
        one.head AS root_head,two.head AS draft_head,prior_roster.opens,
        prior_roster.approval,prior_roster.samples,past AS packet
    FROM (VALUES(true)) AS base(enabled)
    {second}
    WHERE base.enabled {recheck_upgrade._CHECKS}
) later ON middle.withdrawn<=later.opens AND stopped.ticket<>later.ticket
    AND middle.seal<>later.seal AND prior_roster.approval<>later.approval
    AND NOT (prior_roster.samples && later.samples)
    AND past#>'{{continuation,allocation}}'<>later.packet#>'{{continuation,allocation}}'
"""
    anchor = "WHERE u.ticket=p_previous AND x.original=p_origin"
    source = replace_once(recheck_upgrade.HISTORY, anchor, later + anchor)
    return (
        replace_once(
            source,
            "'rechecked-draft-v1',middle.seal",
            """'resumed-draft-v1',later.seal,later.withdrawn,later.request_id,
    later.actor,later.ticket,later.binding,later.history,later.consent,later.reviewer,
    later.basis,later.rights,later.carry,later.root_head,later.draft_head,middle.seal""",
        )
        + " AND abandoned.history="
        + _former(evaluation_draft.HISTORY, "middle.seal", "stopped")
        + " AND later.history="
        + _former(recheck_upgrade.HISTORY, "later.seal", "later")
    )


HISTORY = _history()


def _marker(sql: str) -> str:
    return replace_once(sql, recheck_catalog.CONTRACT, CONTRACT)


def _gateway(sql: str) -> str:
    sql = replace_once(sql, "again boolean;", "again boolean; resumed_slot boolean;")
    sql = replace_once(
        sql,
        "AND NOT recheck) INTO again;",
        """AND NOT recheck) INTO again;
    SELECT EXISTS (SELECT FROM gmi.evaluation_drafts
        WHERE predecessor=p_previous AND recheck AND NOT resumed) INTO resumed_slot;
    IF (resumed_slot AND NOT again) OR EXISTS (SELECT FROM gmi.evaluation_drafts
        WHERE predecessor=p_previous AND resumed)
    THEN RAISE EXCEPTION 'No additional retention decision'; END IF;""",
    )
    sql = replace_once(
        sql,
        "SELECT CASE WHEN again THEN (",
        f"SELECT CASE WHEN resumed_slot THEN ({HISTORY}) WHEN again THEN (",
    )
    sql = replace_once(
        sql,
        "(ticket,predecessor,recheck,third_op,history,",
        "(ticket,predecessor,recheck,resumed,third_op,history,",
    )
    return replace_once(
        sql,
        "VALUES(p_task,p_previous,again,(SELECT operation",
        "VALUES(p_task,p_previous,again,resumed_slot,(SELECT operation",
    )


def _credit(sql: str) -> str:
    return replace_once(
        sql,
        "SELECT CASE WHEN proof.recheck THEN (",
        f"SELECT CASE WHEN proof.resumed THEN ({HISTORY}) WHEN proof.recheck THEN (",
    )


def install(c: Connection) -> None:
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    recheck_catalog.admit_catalog(c)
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
