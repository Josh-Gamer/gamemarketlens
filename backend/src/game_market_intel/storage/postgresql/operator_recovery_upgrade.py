"""SC158. Add one successor slot after an interrupted Operator handoff."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    evaluation_prefix,
    intake_upgrade,
    operator_history,
    registered_history,
    sealed_pair_gateway,
    standing_extension_catalog,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v158-operator-recovery"

_FLAGS = (
    "recheck,resumed,revisited,rebound,reviewed,verified12,rechecked19,sealed_pair,"
    "lookup_retry,observer_retry,comparison_retry,citation_retry,dispatch_retry,"
    "registered_retry,operator_retry"
)
_STORAGE = f"""
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN operator_retry boolean NOT NULL DEFAULT false
        CHECK (NOT operator_retry OR registered_retry),
    DROP CONSTRAINT evaluation_drafts_registered_predecessor_key,
    DROP CONSTRAINT evaluation_drafts_registered_third_key,
    ADD CONSTRAINT evaluation_drafts_operator_predecessor_key
        UNIQUE(predecessor,{_FLAGS}),
    ADD CONSTRAINT evaluation_drafts_operator_third_key
        UNIQUE(third_op,{_FLAGS})
"""


def _marker(sql: str) -> str:
    return replace_once(sql, standing_extension_catalog.CONTRACT, CONTRACT)


def _credit(sql: str) -> str:
    has = "((packet#>'{continuation,lookup_retry}' ? 'operator_retry') IS TRUE)"
    anchor = "WHERE proof.ticket=first_ticket AND proof.sealed_pair"
    return replace_once(
        replace_once(sql, registered_history.HISTORY, operator_history.HISTORY),
        anchor,
        f"{anchor} AND proof.operator_retry={has}",
    )


def _link(sql: str) -> str:
    prior = "((wire#>'{continuation,lookup_retry}' ? 'registered_retry') IS TRUE)"
    current = "((wire#>'{continuation,lookup_retry}' ? 'operator_retry') IS TRUE)"
    match = f"AND (d.registered_retry OR NOT {prior})"
    sql = replace_once(
        replace_once(sql, registered_history.HISTORY, operator_history.HISTORY),
        match + ")",
        match + f"\n              AND (d.operator_retry OR NOT {current}))",
    )
    fields = "citation_retry,dispatch_retry,registered_retry"
    sql = replace_once(sql, fields + ")", fields + ",operator_retry)")
    return replace_once(sql, f",{prior});", f",{prior},{current});")


def install(c: Connection) -> None:
    """Keep the renewal, original links, permissions and all postings intact."""
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    standing_extension_catalog.admit_catalog(c)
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
