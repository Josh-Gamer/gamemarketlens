"""SC159. One successor after a signed but unsealed comparison."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    evaluation_actions,
    evaluation_journal,
    evaluation_prefix,
    evaluation_source_review,
    intake_upgrade,
    operator_history,
    operator_recovery_catalog,
    operator_recovery_upgrade,
    seal_handoff_sql,
    seal_history,
    seal_lease,
    sealed_pair_gateway,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v159-seal-recovery"

_FLAGS = operator_recovery_upgrade._FLAGS + ",seal_retry"
_STORAGE = f"""
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN seal_retry boolean NOT NULL DEFAULT false
        CHECK (NOT seal_retry OR operator_retry),
    DROP CONSTRAINT evaluation_drafts_operator_predecessor_key,
    DROP CONSTRAINT evaluation_drafts_operator_third_key,
    ADD CONSTRAINT evaluation_drafts_seal_predecessor_key
        UNIQUE(predecessor,{_FLAGS}),
    ADD CONSTRAINT evaluation_drafts_seal_third_key
        UNIQUE(third_op,{_FLAGS})
"""


def _marker(sql: str) -> str:
    return replace_once(sql, operator_recovery_catalog.CONTRACT, CONTRACT)


def _credit(sql: str) -> str:
    has = "((packet#>'{continuation,lookup_retry}' ? 'seal_retry') IS TRUE)"
    anchor = "WHERE proof.ticket=first_ticket AND proof.sealed_pair"
    return replace_once(
        replace_once(sql, operator_history.HISTORY, seal_history.HISTORY),
        anchor,
        f"{anchor} AND proof.seal_retry={has}",
    )


def _link(sql: str) -> str:
    prior = "((wire#>'{continuation,lookup_retry}' ? 'operator_retry') IS TRUE)"
    current = "((wire#>'{continuation,lookup_retry}' ? 'seal_retry') IS TRUE)"
    match = f"AND (d.operator_retry OR NOT {prior})"
    sql = replace_once(
        replace_once(sql, operator_history.HISTORY, seal_history.HISTORY),
        match + ")",
        match + f"\n              AND (d.seal_retry OR NOT {current}))",
    )
    fields = "dispatch_retry,registered_retry,operator_retry"
    sql = replace_once(sql, fields + ")", fields + ",seal_retry)")
    return replace_once(sql, f",{prior});", f",{prior},{current});")


def install(c: Connection) -> None:
    """Replace only existing definitions in the caller's upgrade transaction."""
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    operator_recovery_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c, closed_lookup=True)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            sealed_pair_gateway.SEALED: _link,
            evaluation_source_review.ENDORSE: seal_handoff_sql.endorse,
            evaluation_source_review.READ: seal_handoff_sql.reader,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(
        c,
        {
            evaluation_prefix.CREDIT: _credit,
            evaluation_journal.CLAIM: seal_lease.claim,
            evaluation_actions.CHECKPOINT: seal_handoff_sql.checkpoint,
        },
    )
    sql(
        ";\n".join(
            (
                _STORAGE,
                seal_handoff_sql.STORAGE,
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
