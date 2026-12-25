"""SC160. One closed comparison with three paid controls and no frozen rubric."""

from sqlalchemy.engine import Connection

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.storage.postgresql import (
    comparison_budget_sql,
    evaluation_attestation,
    evaluation_journal,
    evaluation_lane,
    evaluation_prefix,
    evaluation_sealed_sources,
    intake_upgrade,
    seal_history,
    seal_recovery_catalog,
    seal_recovery_upgrade,
    sealed_pair_gateway,
    third_history,
    third_reference_sql,
)
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v160-third-recovery"

_FLAGS = seal_recovery_upgrade._FLAGS + ",third_retry"
_STORAGE = f"""
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN third_retry boolean NOT NULL DEFAULT false
        CHECK (NOT third_retry OR (seal_retry AND seal_ready_at IS NULL)),
    DROP CONSTRAINT evaluation_drafts_seal_predecessor_key,
    DROP CONSTRAINT evaluation_drafts_seal_third_key,
    ADD CONSTRAINT evaluation_drafts_paid_predecessor_key
        UNIQUE(predecessor,{_FLAGS}),
    ADD CONSTRAINT evaluation_drafts_paid_third_key
        UNIQUE(third_op,{_FLAGS})
"""


def _marker(sql: str) -> str:
    return replace_once(sql, seal_recovery_catalog.CONTRACT, CONTRACT)


def _third(packet: str) -> str:
    return f"(({packet}#>'{{continuation,lookup_retry}}' ? 'third') IS TRUE)"


def _credit(sql: str) -> str:
    anchor = "WHERE proof.ticket=first_ticket AND proof.sealed_pair"
    sql = replace_once(sql, seal_history.HISTORY, third_history.HISTORY)
    sql = replace_once(
        sql, anchor, f"{anchor} AND proof.third_retry={_third('packet')}"
    )
    old = f"WHEN lane_no=2 AND {comparison_budget_sql._resume('packet')} THEN 2"
    return replace_once(sql, old, f"WHEN lane_no=2 AND {_third('packet')} THEN 3 {old}")


def _link(sql: str) -> str:
    previous = "((wire#>'{continuation,lookup_retry}' ? 'seal_retry') IS TRUE)"
    current = _third("wire")
    match = f"AND (d.seal_retry OR NOT {previous})"
    sql = replace_once(sql, seal_history.HISTORY, third_history.HISTORY)
    sql = replace_once(
        sql,
        match + ")",
        match + f"\n              AND (d.third_retry OR NOT {current}))",
    )
    fields = "registered_retry,operator_retry,seal_retry"
    sql = replace_once(sql, fields + ")", fields + ",third_retry)")
    sql = replace_once(sql, f",{previous});", f",{previous},{current});")
    paid = comparison_budget_sql._resume("wire")
    for value, new in (
        ("3", "4"),
        (f"{charges()[2]}::bigint", f"{charges()[3]}::bigint"),
    ):
        sql = replace_once(
            sql,
            f"CASE WHEN {paid} THEN {value}",
            f"CASE WHEN {current} THEN {new} WHEN {paid} THEN {value}",
        )
    return sql


def _enter(sql: str) -> str:
    earlier = f"WHEN k=2 AND {comparison_budget_sql._resume('packet')} THEN 3"
    return replace_once(
        sql, earlier, f"WHEN k=2 AND {_third('packet')} THEN 4 {earlier}"
    )


def install(c: Connection) -> None:
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    seal_recovery_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c, closed_lookup=True)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            sealed_pair_gateway.SEALED: _link,
            evaluation_attestation.ENDORSE: third_reference_sql.endorse,
            evaluation_sealed_sources.SEALED: third_reference_sql.reader,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(
        c,
        {
            evaluation_prefix.CREDIT: _credit,
            evaluation_journal.CLAIM: third_reference_sql.claim,
            evaluation_lane.ENTER: _enter,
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
