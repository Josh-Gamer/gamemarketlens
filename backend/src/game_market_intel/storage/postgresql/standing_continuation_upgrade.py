"""SC178. Preserve the standing ledger and install only a guarded fifth route."""

from datetime import datetime

from sqlalchemy import Connection

from game_market_intel.storage.postgresql import intake_upgrade as idle
from game_market_intel.storage.postgresql import review_preparation_upgrade as dormant
from game_market_intel.storage.postgresql import standing_continuation as continuation
from game_market_intel.storage.postgresql import standing_final_catalog as prior
from game_market_intel.storage.postgresql import standing_followon_upgrade as standing
from game_market_intel.storage.postgresql import standing_intake
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.review_preparation_upgrade import (
    History as History,
)
from game_market_intel.storage.postgresql.review_preparation_upgrade import (
    require_installed as require_installed,
)
from game_market_intel.storage.postgresql.review_preparation_upgrade import (
    verify_readback as verify_readback,
)

CONTRACT = "gml-security-v178-standing-continuation"
_OPTIONS = {"no_parameters": True}


def _marker(sql: str) -> str:
    return replace_once(sql, prior.CONTRACT, CONTRACT)


def install(
    c: Connection,
    *,
    witness: History | None = None,
    until: datetime | None = None,
) -> None:
    """One transaction. Never register a new interval or change a debit here."""
    standing._writer(c)
    if witness is not None or until is not None:
        if type(witness) is not History or until is None:
            raise ValueError("Incomplete standing continuation upgrade admission.")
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
            raise ValueError("Existing continuation requires history.")
    if sql(dormant._EMPTY).scalar_one() is not True:
        raise ValueError("Review preparation must remain closed.")
    markers = (*PASSWORD_HELPERS, "security_contract_version()")
    updates = _definitions(
        c,
        {
            **dict.fromkeys(markers, _marker),
            standing_intake.ENABLE: continuation.enable,
            standing_intake.START: continuation.submit,
        },
    )
    if until is not None:
        standing._live(c, until)
    sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_schema_owner",
                continuation.storage(),
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *updates,
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
            )
        ),
        execution_options=_OPTIONS,
    )
    dormant._disabled(c)
    if until is not None:
        standing._live(c, until)
