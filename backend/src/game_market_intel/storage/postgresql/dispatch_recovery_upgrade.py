"""SC155. One independently verified pre-wire closeout and read-only carry."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    citation_history,
    citation_recovery_catalog,
    comparison_history,
    dispatch_closeout,
    dispatch_history,
    dispatch_reference_sql,
    evaluation_actions,
    evaluation_native_routes,
    evaluation_prefix,
    evaluation_sealed_sources,
    evaluation_source_review,
    intake_upgrade,
    sealed_pair_gateway,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v155-dispatch-recovery"

_STORAGE = """
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN dispatch_retry boolean NOT NULL DEFAULT false
        CHECK (NOT dispatch_retry OR citation_retry),
    DROP CONSTRAINT evaluation_drafts_citation_predecessor_key,
    DROP CONSTRAINT evaluation_drafts_citation_third_key,
    ADD CONSTRAINT evaluation_drafts_dispatch_predecessor_key
        UNIQUE(predecessor,recheck,resumed,revisited,rebound,reviewed,
            verified12,rechecked19,sealed_pair,lookup_retry,observer_retry,
            comparison_retry,citation_retry,dispatch_retry),
    ADD CONSTRAINT evaluation_drafts_dispatch_third_key
        UNIQUE(third_op,recheck,resumed,revisited,rebound,reviewed,
            verified12,rechecked19,sealed_pair,lookup_retry,observer_retry,
            comparison_retry,citation_retry,dispatch_retry)
"""


def _marker(sql: str) -> str:
    return replace_once(sql, citation_recovery_catalog.CONTRACT, CONTRACT)


def _credit(sql: str) -> str:
    has = "((packet#>'{continuation,lookup_retry}' ? 'dispatch_retry') IS TRUE)"
    anchor = "WHERE proof.ticket=first_ticket AND proof.sealed_pair"
    return replace_once(
        replace_once(sql, citation_history.HISTORY, dispatch_history.HISTORY),
        anchor,
        f"{anchor} AND proof.dispatch_retry={has}",
    )


def _link(sql: str) -> str:
    citation = "((wire#>'{continuation,lookup_retry}' ? 'citation_retry') IS TRUE)"
    recovery = "((wire#>'{continuation,lookup_retry}' ? 'dispatch_retry') IS TRUE)"
    match = f"AND (d.citation_retry OR NOT {citation})"
    sql = replace_once(
        replace_once(sql, citation_history.HISTORY, dispatch_history.HISTORY),
        match + ")",
        match + f"\n              AND (d.dispatch_retry OR NOT {recovery}))",
    )
    fields = "observer_retry,comparison_retry,citation_retry"
    sql = replace_once(sql, fields + ")", fields + ",dispatch_retry)")
    return replace_once(sql, f",{citation});", f",{citation},{recovery});")


def _frames(sql: str) -> str:
    retry = """(SELECT convert_from(k.packet,'UTF8')::jsonb
            #>>'{continuation,lookup_retry,sample}'
            FROM gmi.evaluation_packets k WHERE k.study=p_study)"""
    old = comparison_history.inventory(
        "old_roster.samples[2]",
        retry,
        replace_once(retry, "lookup_retry,sample", "lookup_retry,observer,sample"),
        replace_once(retry, "lookup_retry,sample", "lookup_retry,comparison,sample"),
    )
    seal = replace_once(retry, "lookup_retry,sample", "lookup_retry,dispatch_retry")
    return replace_once(sql, old, dispatch_history.inventory(old, seal))


def install(c: Connection, *, closeout_seal: str | None = None) -> None:
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    citation_recovery_catalog.admit_catalog(c)
    if closeout_seal is not None:
        intake_upgrade.lock_controls(c)
        dispatch_closeout.close_unconfirmed(c, closeout_seal)
    # Any other open operation or enabled control rolls the entire change
    # back, including every budget posting made above.
    intake_upgrade.require_idle(c, closed_lookup=True)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            sealed_pair_gateway.SEALED: _link,
            sealed_pair_gateway.FRAMES: _frames,
            evaluation_source_review.PROPOSE: dispatch_reference_sql.matching,
            evaluation_source_review.ENDORSE: dispatch_reference_sql.matching,
            evaluation_sealed_sources.SEALED: dispatch_reference_sql.reader,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(
        c,
        {
            evaluation_actions.CHECKPOINT: dispatch_reference_sql.checkpoint,
            evaluation_native_routes.PATH: dispatch_reference_sql.path,
            evaluation_prefix.CREDIT: _credit,
        },
    )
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
