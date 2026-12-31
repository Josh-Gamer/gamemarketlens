"""SC185. Advance the standing guard while preserving empty position zero."""

from datetime import datetime

from sqlalchemy import Connection

from game_market_intel.storage.postgresql import intake_upgrade as idle
from game_market_intel.storage.postgresql import (
    position_zero,
    standing_eleventh,
    standing_intake,
)
from game_market_intel.storage.postgresql import review_preparation_upgrade as dormant
from game_market_intel.storage.postgresql import standing_followon_upgrade as standing
from game_market_intel.storage.postgresql import standing_tenth_catalog as prior
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.position_zero_upgrade import (
    History as History,
)
from game_market_intel.storage.postgresql.position_zero_upgrade import (
    require_installed as require_installed,
)
from game_market_intel.storage.postgresql.position_zero_upgrade import (
    verify_readback as verify_readback,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

REVISION = "r6el0216"
CONTRACT = "gml-security-v185-standing-eleventh"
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
            raise ValueError("Incomplete standing eleventh upgrade admission.")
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
        dormant._history(c, witness, until)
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
        "LOCK TABLE gmi.review_zero_steps IN SHARE MODE; "
        "SET LOCAL ROLE gmi_auth_function_owner",
        execution_options=_OPTIONS,
    )
    sql(position_zero.verify_empty(), execution_options=_OPTIONS)
    markers = (*PASSWORD_HELPERS, "security_contract_version()")
    updates = _definitions(
        c,
        {
            **dict.fromkeys(markers, _marker),
            standing_intake.ENABLE: standing_eleventh.enable,
            standing_intake.START: standing_eleventh.submit,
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
                standing_eleventh.storage(),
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
    dormant._disabled(c)
    if until is not None:
        standing._live(c, until)
