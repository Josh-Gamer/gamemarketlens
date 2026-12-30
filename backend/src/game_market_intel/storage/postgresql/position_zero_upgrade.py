"""SC183. Install the empty one-use projection with existing restricted roles."""

from datetime import datetime

from sqlalchemy import Connection

from game_market_intel.storage.postgresql import intake_upgrade as idle
from game_market_intel.storage.postgresql import position_zero as ddl
from game_market_intel.storage.postgresql import review_preparation_upgrade as dormant
from game_market_intel.storage.postgresql import standing_followon_upgrade as standing
from game_market_intel.storage.postgresql import standing_return_catalog as prior
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.review_preparation_upgrade import (
    History as History,
)

CONTRACT = "gml-security-v183-position-zero"
_OPTIONS = {"no_parameters": True}

# No Grant, role switch or hidden-row inference for the independent Owner.
# Validate this profile before maintenance. Stop on unavailable visibility.
_READ = """
SELECT current_user=session_user
   AND NOT pg_is_in_recovery()
   AND current_setting('transaction_isolation')='repeatable read'
   AND current_setting('transaction_read_only')='on'
   AND current_setting('row_security')='on'
   AND pg_current_xact_id_if_assigned() IS NULL
   AND c.relkind='r' AND c.relrowsecurity AND c.relforcerowsecurity
   AND c.relowner='gmi_schema_owner'::regrole
   AND has_table_privilege(current_user,c.oid,'SELECT')
   AND NOT row_security_active(c.oid)
FROM pg_catalog.pg_class c
WHERE c.relnamespace='gmi'::regnamespace AND c.relname='review_zero_steps'
"""


def _marker(sql: str) -> str:
    return replace_once(sql, prior.CONTRACT, CONTRACT)


def verify_readback(
    c: Connection, witness: History, until: datetime, step: str
) -> None:
    """Observe conservation, readiness and final on separate Owner tickets."""
    dormant.verify_readback(c, witness, until, step)
    sql = c.exec_driver_sql
    if sql(_READ).scalar_one_or_none() is not True:
        raise ValueError("Unconfirmed position-zero visibility.")
    if sql("SELECT EXISTS(TABLE gmi.review_zero_steps)").scalar_one() is not False:
        raise ValueError("Position-zero activity during installation.")
    standing._live(c, until)


def _empty_as_definer(c: Connection) -> None:
    c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    c.exec_driver_sql(ddl.verify_empty(), execution_options=_OPTIONS)
    dormant._disabled(c)


def require_installed(c: Connection, witness: History, until: datetime) -> None:
    """Post-stamp validation in the same, still-uncommitted write transaction."""
    dormant.require_installed(c, witness, until)
    _empty_as_definer(c)
    standing._live(c, until)


def install(
    c: Connection,
    *,
    witness: History | None = None,
    until: datetime | None = None,
    binding: ddl.Installation | None = None,
) -> None:
    """One outer transaction. Preserve the ninth interval and all ledger rows."""
    standing._writer(c)
    if witness is not None or until is not None or binding is not None:
        if (
            type(witness) is not History
            or until is None
            or type(binding) is not ddl.Installation
        ):
            raise ValueError("Incomplete position-zero installation binding.")
        ddl.reviewed(binding)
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
            raise ValueError("Historical predecessor requires independent authority.")
    if sql(dormant._EMPTY).scalar_one() is not True:
        raise ValueError("Review preparation must remain closed.")
    markers = _definitions(
        c,
        dict.fromkeys((*PASSWORD_HELPERS, "security_contract_version()"), _marker),
    )
    statement = ddl.installation(markers, binding)
    if until is not None:
        standing._live(c, until)
    sql(statement, execution_options=_OPTIONS)
    # $verify$ checked the grants and the new table. The SQL ends in ROLE NONE.
    sql("SET LOCAL ROLE gmi_auth_function_owner")
    dormant._disabled(c)
    if until is not None:
        standing._live(c, until)
