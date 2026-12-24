"""SC156. One additional link after an expired, unsigned retained comparison."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    dispatch_history,
    dispatch_recovery_catalog,
    evaluation_prefix,
    intake_upgrade,
    registered_history,
    sealed_pair_gateway,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v156-registered-recovery"

_STORAGE = """
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN registered_retry boolean NOT NULL DEFAULT false
        CHECK (NOT registered_retry OR dispatch_retry),
    DROP CONSTRAINT evaluation_drafts_dispatch_predecessor_key,
    DROP CONSTRAINT evaluation_drafts_dispatch_third_key,
    ADD CONSTRAINT evaluation_drafts_registered_predecessor_key
        UNIQUE(predecessor,recheck,resumed,revisited,rebound,reviewed,
            verified12,rechecked19,sealed_pair,lookup_retry,observer_retry,
            comparison_retry,citation_retry,dispatch_retry,registered_retry),
    ADD CONSTRAINT evaluation_drafts_registered_third_key
        UNIQUE(third_op,recheck,resumed,revisited,rebound,reviewed,
            verified12,rechecked19,sealed_pair,lookup_retry,observer_retry,
            comparison_retry,citation_retry,dispatch_retry,registered_retry)
"""


def _marker(sql: str) -> str:
    return replace_once(sql, dispatch_recovery_catalog.CONTRACT, CONTRACT)


def _credit(sql: str) -> str:
    has = "((packet#>'{continuation,lookup_retry}' ? 'registered_retry') IS TRUE)"
    anchor = "WHERE proof.ticket=first_ticket AND proof.sealed_pair"
    return replace_once(
        replace_once(sql, dispatch_history.HISTORY, registered_history.HISTORY),
        anchor,
        f"{anchor} AND proof.registered_retry={has}",
    )


def _link(sql: str) -> str:
    prior = "((wire#>'{continuation,lookup_retry}' ? 'dispatch_retry') IS TRUE)"
    current = "((wire#>'{continuation,lookup_retry}' ? 'registered_retry') IS TRUE)"
    match = f"AND (d.dispatch_retry OR NOT {prior})"
    sql = replace_once(
        replace_once(sql, dispatch_history.HISTORY, registered_history.HISTORY),
        match + ")",
        match + f"\n              AND (d.registered_retry OR NOT {current}))",
    )
    fields = "comparison_retry,citation_retry,dispatch_retry"
    sql = replace_once(sql, fields + ")", fields + ",registered_retry)")
    return replace_once(sql, f",{prior});", f",{prior},{current});")


def install(c: Connection) -> None:
    """No new permits, postings, executable privileges or source routes."""
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    dispatch_recovery_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c, closed_lookup=True)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            sealed_pair_gateway.SEALED: _link,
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
