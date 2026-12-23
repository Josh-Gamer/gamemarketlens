"""SC152. One new association after a withdrawn, unsigned collection.

A separate, explicit citation can prove historical contents for new use.
The SC150 lookup exception and SC151 lease rules still govern the successor.
"""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    evaluation_actions,
    evaluation_native_routes,
    evaluation_prefix,
    evaluation_sealed_sources,
    evaluation_source_review,
    intake_upgrade,
    observer_history,
    observer_reference_sql,
    sealed_pair_gateway,
    sealed_pair_history,
    source_lease_catalog,
)
from game_market_intel.storage.postgresql import lookup_retry_upgrade as lookup
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v152-observer-retry"

_STORAGE = """
ALTER TABLE gmi.evaluation_drafts
    ADD COLUMN observer_retry boolean NOT NULL DEFAULT false
        CHECK (NOT observer_retry OR lookup_retry),
    DROP CONSTRAINT evaluation_drafts_lookup_predecessor_key,
    DROP CONSTRAINT evaluation_drafts_lookup_third_key,
    ADD CONSTRAINT evaluation_drafts_observer_predecessor_key
        UNIQUE(predecessor,recheck,resumed,revisited,rebound,
               reviewed,verified12,rechecked19,sealed_pair,lookup_retry,observer_retry),
    ADD CONSTRAINT evaluation_drafts_observer_third_key
        UNIQUE(third_op,recheck,resumed,revisited,rebound,
               reviewed,verified12,rechecked19,sealed_pair,lookup_retry,observer_retry)
"""

_SAMPLE = "fresh#>>'{continuation,lookup_retry,observer,sample}'"
_HISTORY = replace_once(
    replace_once(lookup._HISTORY, lookup._ELIGIBLE, observer_history.eligible()),
    lookup._inventory("w.sample", lookup._RETRY),
    observer_history.inventory("w.sample", lookup._RETRY, _SAMPLE),
)
# The independent reader may run against earlier tables during rehearsal.
_READER = _HISTORY
for _field in ("cited.lookup_retry", "used.lookup_retry", "used.observer_retry"):
    _alias, _name = _field.split(".")
    _READER = replace_once(
        _READER, _field, f"coalesce((to_jsonb({_alias})->>'{_name}')::boolean,false)"
    )
HISTORY_QUERY = replace_once(
    sealed_pair_history.HISTORY_QUERY, sealed_pair_history.HISTORY, _READER
)


def _marker(sql: str) -> str:
    return replace_once(sql, source_lease_catalog.CONTRACT, CONTRACT)


def _credit(sql: str) -> str:
    """Revalidate the same packet, decision and stopped reference on every use."""
    return replace_once(
        replace_once(sql, lookup._HISTORY, _HISTORY),
        "WHERE proof.ticket=first_ticket AND proof.sealed_pair",
        """WHERE proof.ticket=first_ticket AND proof.sealed_pair
            AND proof.lookup_retry=(packet->'continuation' ? 'lookup_retry')
            AND proof.observer_retry=
                ((packet#>'{continuation,lookup_retry}' ? 'observer') IS TRUE)""",
    )


def _link(sql: str) -> str:
    retry = "(wire->'continuation' ? 'lookup_retry')"
    observer = "((wire#>'{continuation,lookup_retry}' ? 'observer') IS TRUE)"
    match = f"AND (d.lookup_retry OR NOT {retry})"
    sql = replace_once(
        replace_once(sql, lookup._HISTORY, _HISTORY),
        match + ")",
        match + f"\n              AND (d.observer_retry OR NOT {observer}))",
    )
    fields = "reviewed,verified12,rechecked19,sealed_pair,lookup_retry"
    sql = replace_once(sql, fields + ")", fields + ",observer_retry)")
    return replace_once(sql, f",{retry});", f",{retry},{observer});")


def _frames(sql: str) -> str:
    """Bind the full prior inventory even for the initial metadata-only read."""
    old = "old_roster.samples[2]"
    retry = """(SELECT convert_from(k.packet,'UTF8')::jsonb
            #>>'{continuation,lookup_retry,sample}'
            FROM gmi.evaluation_packets k WHERE k.study=p_study)"""
    observer = replace_once(
        retry, "lookup_retry,sample", "lookup_retry,observer,sample"
    )
    return replace_once(
        sql,
        lookup._inventory(old, retry),
        observer_history.inventory(old, retry, observer),
    )


def install(c: Connection) -> None:
    """Require the exact SC151 image, quiescence and intact historical holds."""
    sql = c.exec_driver_sql
    options = {"no_parameters": True}
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=options,
    )
    source_lease_catalog.admit_catalog(c)
    intake_upgrade.require_idle(c, closed_lookup=True)
    gateway = _definitions(
        c,
        {
            **dict.fromkeys(PASSWORD_HELPERS, _marker),
            "security_contract_version()": _marker,
            sealed_pair_gateway.SEALED: _link,
            sealed_pair_gateway.FRAMES: _frames,
            evaluation_source_review.PROPOSE: observer_reference_sql.matching,
            evaluation_source_review.ENDORSE: observer_reference_sql.matching,
            evaluation_sealed_sources.SEALED: observer_reference_sql.reader,
        },
    )
    sql("SET LOCAL ROLE gmi_schema_owner", execution_options=options)
    internal = _definitions(
        c,
        {
            evaluation_prefix.CREDIT: _credit,
            evaluation_native_routes.PATH: observer_reference_sql.path,
            evaluation_actions.CHECKPOINT: observer_reference_sql.checkpoint,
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
