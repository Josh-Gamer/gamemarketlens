"""SC176. Tighten three password checks without changing the session or meter."""

from datetime import datetime
from functools import partial

from sqlalchemy import Connection

from game_market_intel.storage.postgresql import intake_upgrade as idle
from game_market_intel.storage.postgresql import (
    password_observation_alignment as checks,
)
from game_market_intel.storage.postgresql import review_preparation_catalog as prior
from game_market_intel.storage.postgresql import review_preparation_upgrade as dormant
from game_market_intel.storage.postgresql import standing_followon_upgrade as standing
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

CONTRACT = "gml-security-v176-observation-validity"
_OPTIONS = {"no_parameters": True}


def _marker(sql: str) -> str:
    return replace_once(sql, prior.CONTRACT, CONTRACT)


def install(
    c: Connection,
    *,
    witness: History | None = None,
    until: datetime | None = None,
) -> None:
    """Inherit the SC175 quiescence, closed preparation and ledger checks."""
    standing._writer(c)
    if witness is not None or until is not None:
        if type(witness) is not History or until is None:
            raise ValueError("Incomplete observation upgrade admission.")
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
    markers = _definitions(
        c,
        dict.fromkeys((*PASSWORD_HELPERS, "security_contract_version()"), _marker),
    )
    if sql(dormant._EMPTY).scalar_one() is not True:
        raise ValueError("Review preparation must remain closed.")
    sql("SET LOCAL ROLE gmi_password_function_owner")
    updates = _definitions(
        c, {sig: partial(checks.aligned, sig) for sig in checks.SIGNATURES}
    )
    if until is not None:
        standing._live(c, until)
    sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_schema_owner",
                "GRANT CREATE ON SCHEMA gmi TO gmi_password_function_owner",
                "SET LOCAL ROLE gmi_password_function_owner",
                *updates,
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_password_function_owner",
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                *markers,
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_password_function_owner",
            )
        ),
        execution_options=_OPTIONS,
    )
    if sql("SELECT has_schema_privilege(current_user,'gmi','CREATE')").scalar_one():
        raise ValueError("Unexpected password schema authority.")
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    dormant._disabled(c)
    if until is not None:
        standing._live(c, until)
