"""SC189. Install an empty replacement ledger without touching the original grants."""

from datetime import datetime

from sqlalchemy import Connection

from game_market_intel.storage.postgresql import intake_upgrade as idle
from game_market_intel.storage.postgresql import (
    position_zero,
    position_zero_upgrade,
    standing_expired_upgrade,
    standing_intake,
    standing_replacement,
)
from game_market_intel.storage.postgresql import review_preparation_upgrade as dormant
from game_market_intel.storage.postgresql import standing_expired_catalog as prior
from game_market_intel.storage.postgresql import standing_followon_upgrade as standing
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.standing_expired_upgrade import (
    CONTINUITY as CONTINUITY,
)
from game_market_intel.storage.postgresql.standing_expired_upgrade import (
    History as History,
)

REVISION = "r6rp0220"
CONTRACT = "gml-security-v189-standing-replacement"
_OPTIONS = {"no_parameters": True}
_ENVIRONMENT = "review_zero_environment(jsonb,text)"
_REDUCE = (
    "review_zero_reduce(text,uuid,uuid,integer,text,text,"
    "timestamptz,text,text,jsonb,jsonb)"
)


def _marker(sql: str) -> str:
    return replace_once(sql, prior.CONTRACT, CONTRACT)


def _environment(sql: str) -> str:
    """Move only current version checks. Keep the installed decisions and target."""
    current = "gmi.security_contract_version() IS DISTINCT FROM "
    sql = replace_once(sql, current + f"'{prior.CONTRACT}'", current + f"'{CONTRACT}'")
    return _marker(replace_once(sql, prior.REVISION, REVISION))


def _empty(c: Connection) -> None:
    if c.exec_driver_sql("SELECT EXISTS(TABLE gmi.provider_replacements)").scalar_one():
        raise ValueError("A replacement was approved during installation.")


def verify_readback(
    c: Connection, witness: History, until: datetime, step: str
) -> None:
    """Read back the original ledger and prove the new table visible and empty."""
    standing_expired_upgrade.verify_readback(c, witness, until, step)
    visible = replace_once(
        position_zero_upgrade._READ, "'review_zero_steps'", "'provider_replacements'"
    )
    if c.exec_driver_sql(visible).scalar_one_or_none() is not True:
        raise ValueError("Unconfirmed replacement visibility.")
    _empty(c)
    standing._live(c, until)


def require_installed(c: Connection, witness: History, until: datetime) -> None:
    standing_expired_upgrade.require_installed(c, witness, until)
    c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    _empty(c)
    c.exec_driver_sql("RESET ROLE")
    standing._live(c, until)


def install(
    c: Connection,
    *,
    witness: History | None = None,
    until: datetime | None = None,
) -> None:
    """One transaction. No new intake, projection ticket or debit."""
    standing._writer(c)
    if witness is not None or until is not None:
        if type(witness) is not History or until is None:
            raise ValueError("Incomplete replacement upgrade admission.")
        witness.validate()
        standing._live(c, until)
    sql = c.exec_driver_sql
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=_OPTIONS,
    )
    prior.admit_catalog(c)
    if witness is not None and until is not None:
        idle.lock_controls(c)
        dormant._history(c, witness.original(), until)
    else:
        standing._empty(c)
        if sql("SELECT EXISTS(TABLE gmi.provider_followons)").scalar_one() is not False:
            raise ValueError("Existing follow-on requires history.")
    if sql(dormant._EMPTY).scalar_one() is not True:
        raise ValueError("Review preparation must remain closed.")
    # Both paths hold the controls used by the projection. Fence inserts and
    # check the original permissions before replacing any function.
    sql(
        "SET LOCAL ROLE gmi_schema_owner; "
        "LOCK TABLE gmi.review_zero_steps, gmi.provider_successions, "
        "gmi.provider_scope_stops, gmi.provider_tasks IN SHARE MODE; "
        "SET LOCAL ROLE gmi_auth_function_owner",
        execution_options=_OPTIONS,
    )
    sql(position_zero.verify_empty(), execution_options=_OPTIONS)
    standing_expired_upgrade._preserve(c, witness)
    markers = (*PASSWORD_HELPERS, "security_contract_version()")
    updates = _definitions(
        c,
        {
            **dict.fromkeys(markers, _marker),
            standing_intake.ENABLE: standing_replacement.enable,
            standing_intake.START: standing_replacement.submit,
            _ENVIRONMENT: _environment,
            _REDUCE: _marker,
        },
    )
    if until is not None:
        standing._live(c, until)
    sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_schema_owner",
                standing_replacement.storage(),
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *updates,
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                position_zero.verify_empty(),
            )
        ),
        execution_options=_OPTIONS,
    )
    standing_expired_upgrade._preserve(c, witness)
    _empty(c)
    dormant._disabled(c)
    if until is not None:
        standing._live(c, until)
