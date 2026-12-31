"""SC188. Preserve the grant and task ledger while replacing two intake guards."""

import re
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Connection

from game_market_intel.storage.postgresql import intake_upgrade as idle
from game_market_intel.storage.postgresql import (
    position_zero,
    position_zero_upgrade,
    standing_expired,
    standing_intake,
)
from game_market_intel.storage.postgresql import review_preparation_upgrade as dormant
from game_market_intel.storage.postgresql import standing_followon_upgrade as standing
from game_market_intel.storage.postgresql import standing_successions_catalog as prior
from game_market_intel.storage.postgresql.administration_upgrade import PASSWORD_HELPERS
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

REVISION = "r6ex0219"
CONTRACT = "gml-security-v188-standing-expired"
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


# The signed preflight pins the same ordered, non-body ledger on both sides
# of installation. The older history still covers intervals and both journals.
_TABLES = (
    "provider_successions",
    "provider_scope_stops",
    "provider_tasks",
)
_VISIBLE = replace_once(
    dormant._AUDIT,
    "bool_and(relkind='r'",
    "bool_and(relkind='r' AND relrowsecurity AND relforcerowsecurity "
    "AND relowner='gmi_schema_owner'::regrole",
)
CONTINUITY = """
SELECT encode(sha256(convert_to(jsonb_build_array(
    (SELECT jsonb_agg(to_jsonb(g) ORDER BY g.decision,g.cycle)
     FROM gmi.provider_successions g),
    (SELECT jsonb_agg(to_jsonb(z) ORDER BY z.execution_permit)
     FROM gmi.provider_scope_stops z),
    (SELECT jsonb_agg(to_jsonb(t) ORDER BY t.execution_permit,t.ordinal,t.parent)
     FROM gmi.provider_tasks t)
)::text,'UTF8')),'hex')
"""


@dataclass(frozen=True, slots=True, repr=False)
class History(dormant.History):
    continuity: str

    def original(self) -> dormant.History:
        return dormant.History(self.sources, self.journal, self.followon)

    def validate(self) -> None:
        self.original().validate()
        if (
            type(self.continuity) is not str
            or not re.fullmatch("[a-f0-9]{64}", self.continuity)
            or self.continuity in (self.sources, self.journal, self.followon, "0" * 64)
        ):
            raise ValueError("Invalid stopped task history.")


def _preserve(c: Connection, witness: History | None) -> None:
    if witness is None:
        query = "SELECT EXISTS(TABLE gmi.provider_successions)"
        if c.exec_driver_sql(query).scalar_one() is not False:
            raise ValueError("Existing successor requires history.")
        return
    if type(witness) is not History:
        raise ValueError("Missing stopped task history.")
    witness.validate()
    if c.exec_driver_sql(CONTINUITY).scalar_one_or_none() != witness.continuity:
        raise ValueError("Stopped task history changed.")


def verify_readback(
    c: Connection, witness: History, until: datetime, step: str
) -> None:
    if type(witness) is not History:
        raise ValueError("Missing stopped task history.")
    position_zero_upgrade.verify_readback(c, witness.original(), until, step)
    visible = c.exec_driver_sql(_VISIBLE, (len(_TABLES), list(_TABLES)))
    if visible.scalar_one() is not True:
        raise ValueError("Incomplete standing history visibility.")
    _preserve(c, witness)
    standing._live(c, until)


def require_installed(c: Connection, witness: History, until: datetime) -> None:
    if type(witness) is not History:
        raise ValueError("Missing stopped task history.")
    position_zero_upgrade.require_installed(c, witness.original(), until)
    c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    _preserve(c, witness)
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
            raise ValueError("Incomplete expired task upgrade admission.")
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
    _preserve(c, witness)
    markers = (*PASSWORD_HELPERS, "security_contract_version()")
    updates = _definitions(
        c,
        {
            **dict.fromkeys(markers, _marker),
            standing_intake.ENABLE: standing_expired.enable,
            standing_intake.START: standing_expired.submit,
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
    _preserve(c, witness)
    dormant._disabled(c)
    if until is not None:
        standing._live(c, until)
