"""SC153. Reference a stopped comparison prefix under one new decision.

Keep the root citation, failed lookup, original charges and credentials in
their own ledgers. The only new route is one four-page comparison review.
"""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    comparison_budget_sql,
    comparison_delivery,
    comparison_history,
    comparison_reference_sql,
    continuation_upgrade,
    evaluation_admission,
    evaluation_budget,
    evaluation_journal,
    evaluation_lane,
    evaluation_native_routes,
    evaluation_prefix,
    evaluation_sealed_sources,
    evaluation_source_review,
    evaluation_supply,
    intake_upgrade,
    observer_history,
    observer_retry_catalog,
    sealed_pair_gateway,
    sealed_pair_history,
)
from game_market_intel.storage.postgresql import lookup_retry_upgrade as lookup
from game_market_intel.storage.postgresql import observer_retry_upgrade as prior
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v153-comparison-resume"

_STORAGE = """
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN comparison_retry boolean NOT NULL DEFAULT false
        CHECK (NOT comparison_retry OR observer_retry),
    DROP CONSTRAINT evaluation_drafts_observer_predecessor_key,
    DROP CONSTRAINT evaluation_drafts_observer_third_key,
    ADD CONSTRAINT evaluation_drafts_comparison_predecessor_key
        UNIQUE(predecessor,recheck,resumed,revisited,rebound,reviewed,
               verified12,rechecked19,sealed_pair,lookup_retry,observer_retry,comparison_retry),
    ADD CONSTRAINT evaluation_drafts_comparison_third_key
        UNIQUE(third_op,recheck,resumed,revisited,rebound,reviewed,
               verified12,rechecked19,sealed_pair,lookup_retry,observer_retry,comparison_retry)
"""

_SAMPLE = "fresh#>>'{continuation,lookup_retry,comparison,sample}'"
_HISTORY = replace_once(
    replace_once(lookup._HISTORY, lookup._ELIGIBLE, comparison_history.eligible()),
    lookup._inventory("w.sample", lookup._RETRY),
    comparison_history.inventory("w.sample", lookup._RETRY, prior._SAMPLE, _SAMPLE),
)
_READER = _HISTORY
for _field in (
    "cited.lookup_retry",
    "used.lookup_retry",
    "used.observer_retry",
    "used.comparison_retry",
):
    _alias, _name = _field.split(".")
    _READER = replace_once(
        _READER, _field, f"coalesce((to_jsonb({_alias})->>'{_name}')::boolean,false)"
    )
HISTORY_QUERY = replace_once(
    sealed_pair_history.HISTORY_QUERY, sealed_pair_history.HISTORY, _READER
)


def _marker(sql: str) -> str:
    return replace_once(sql, observer_retry_catalog.CONTRACT, CONTRACT)


def _credit(sql: str) -> str:
    has = "((packet#>'{continuation,lookup_retry}' ? 'comparison') IS TRUE)"
    anchor = "WHERE proof.ticket=first_ticket AND proof.sealed_pair"
    sql = replace_once(sql, prior._HISTORY, _HISTORY)
    sql = replace_once(sql, anchor, f"{anchor} AND proof.comparison_retry={has}")
    return replace_once(
        sql,
        "RETURN CASE WHEN lane_no=1 THEN 23 ELSE 0 END;",
        "RETURN CASE WHEN lane_no=1 THEN 23 "
        f"WHEN lane_no=2 AND {has} THEN 2 ELSE 0 END;",
    )


def _link(sql: str) -> str:
    observer = "((wire#>'{continuation,lookup_retry}' ? 'observer') IS TRUE)"
    comparison = "((wire#>'{continuation,lookup_retry}' ? 'comparison') IS TRUE)"
    match = f"AND (d.observer_retry OR NOT {observer})"
    sql = replace_once(
        replace_once(sql, prior._HISTORY, _HISTORY),
        match + ")",
        match + f"\n              AND (d.comparison_retry OR NOT {comparison}))",
    )
    fields = "verified12,rechecked19,sealed_pair,lookup_retry,observer_retry"
    sql = replace_once(sql, fields + ")", fields + ",comparison_retry)")
    return replace_once(sql, f",{observer});", f",{observer},{comparison});")


def _frames(sql: str) -> str:
    old = "old_roster.samples[2]"
    retry = """(SELECT convert_from(k.packet,'UTF8')::jsonb
            #>>'{continuation,lookup_retry,sample}'
            FROM gmi.evaluation_packets k WHERE k.study=p_study)"""
    observer = replace_once(
        retry, "lookup_retry,sample", "lookup_retry,observer,sample"
    )
    comparison = replace_once(
        retry, "lookup_retry,sample", "lookup_retry,comparison,sample"
    )
    return replace_once(
        sql,
        observer_history.inventory(old, retry, observer),
        comparison_history.inventory(old, retry, observer, comparison),
    )


def install(c: Connection) -> None:
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    observer_retry_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c, closed_lookup=True)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            sealed_pair_gateway.SEALED: lambda s: comparison_budget_sql.link(_link(s)),
            sealed_pair_gateway.FRAMES: _frames,
            evaluation_source_review.PROPOSE: comparison_reference_sql.matching,
            evaluation_source_review.ENDORSE: comparison_reference_sql.endorse,
            evaluation_sealed_sources.SEALED: comparison_reference_sql.reader,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(
        c,
        {
            evaluation_prefix.CREDIT: _credit,
            evaluation_native_routes.PATH: comparison_reference_sql.path,
            evaluation_journal.CLAIM: comparison_reference_sql.claim,
            evaluation_supply.ISSUE: comparison_reference_sql.issue,
            evaluation_budget.WITHIN: comparison_budget_sql.phase,
            evaluation_admission.CONTROL: comparison_budget_sql.control,
            evaluation_lane.ENTER: comparison_budget_sql.enter,
            continuation_upgrade._MONEY: comparison_budget_sql.money,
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
    comparison_delivery.install(c)
