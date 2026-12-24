"""SC154. One bounded successor to the withdrawn citation attempt."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    citation_handoff,
    citation_history,
    comparison_resume_catalog,
    evaluation_actions,
    evaluation_journal,
    evaluation_prefix,
    evaluation_sealed_sources,
    evaluation_source_review,
    intake_upgrade,
    sealed_pair_gateway,
)
from game_market_intel.storage.postgresql import comparison_resume_upgrade as prior
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v154-citation-recovery"

_STORAGE = """
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN citation_retry boolean NOT NULL DEFAULT false
        CHECK (NOT citation_retry OR comparison_retry),
    DROP CONSTRAINT evaluation_drafts_comparison_predecessor_key,
    DROP CONSTRAINT evaluation_drafts_comparison_third_key,
    ADD CONSTRAINT evaluation_drafts_citation_predecessor_key
        UNIQUE(predecessor,recheck,resumed,revisited,rebound,reviewed,
            verified12,rechecked19,sealed_pair,lookup_retry,observer_retry,
            comparison_retry,citation_retry),
    ADD CONSTRAINT evaluation_drafts_citation_third_key
        UNIQUE(third_op,recheck,resumed,revisited,rebound,reviewed,
            verified12,rechecked19,sealed_pair,lookup_retry,observer_retry,
            comparison_retry,citation_retry)
"""


def _marker(sql: str) -> str:
    return replace_once(sql, prior.CONTRACT, CONTRACT)


def _credit(sql: str) -> str:
    has = "((packet#>'{continuation,lookup_retry}' ? 'citation_retry') IS TRUE)"
    anchor = "WHERE proof.ticket=first_ticket AND proof.sealed_pair"
    return replace_once(
        replace_once(sql, prior._HISTORY, citation_history.HISTORY),
        anchor,
        f"{anchor} AND proof.citation_retry={has}",
    )


def _link(sql: str) -> str:
    comparison = "((wire#>'{continuation,lookup_retry}' ? 'comparison') IS TRUE)"
    recovery = "((wire#>'{continuation,lookup_retry}' ? 'citation_retry') IS TRUE)"
    match = f"AND (d.comparison_retry OR NOT {comparison})"
    sql = replace_once(
        replace_once(sql, prior._HISTORY, citation_history.HISTORY),
        match + ")",
        match + f"\n              AND (d.citation_retry OR NOT {recovery}))",
    )
    fields = "lookup_retry,observer_retry,comparison_retry"
    sql = replace_once(sql, fields + ")", fields + ",citation_retry)")
    return replace_once(sql, f",{comparison});", f",{comparison},{recovery});")


def install(c: Connection) -> None:
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    comparison_resume_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c, closed_lookup=True)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            sealed_pair_gateway.SEALED: _link,
            evaluation_source_review.PROPOSE: citation_handoff.propose,
            evaluation_source_review.READ: citation_handoff.active,
            evaluation_source_review.ENDORSE: citation_handoff.endorse,
            evaluation_sealed_sources.SEALED: citation_handoff.material_reader,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(
        c,
        {
            evaluation_actions.CHECKPOINT: citation_handoff.signed,
            evaluation_journal.CLAIM: citation_handoff.claim,
            evaluation_prefix.CREDIT: _credit,
        },
    )
    sql(
        ";\n".join(
            (
                _STORAGE,
                citation_handoff.STORAGE,
                *internal,
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *gateway,
                citation_handoff.RECONCILE,
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "RESET ROLE",
            )
        ),
        execution_options=options,
    )
