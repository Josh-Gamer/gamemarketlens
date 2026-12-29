"""SC175. Install only empty, disabled review preparation structures."""

import re
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Connection

from game_market_intel.storage.postgresql import intake_upgrade as idle
from game_market_intel.storage.postgresql import panel_retirement_upgrade as retired
from game_market_intel.storage.postgresql import review_preparation as ddl
from game_market_intel.storage.postgresql import standing_followon_catalog as prior
from game_market_intel.storage.postgresql import standing_followon_upgrade as standing
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.provider_upgrade import ACTIVE
from game_market_intel.storage.postgresql.search_upgrade import PENDING
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v175-review-preparation"
_OPTIONS = {"no_parameters": True}

# Independently pin the standing chain in addition to both original journals.
# Changing or reissuing an interval is not part of this installation.
FOLLOWON = """
SELECT encode(sha256(convert_to(jsonb_build_array(to_jsonb(f),to_jsonb(b),
       (SELECT jsonb_agg(to_jsonb(i) ORDER BY cycle)
        FROM gmi.provider_intervals i WHERE i.decision=f.decision))::text,
       'UTF8')),'hex')
FROM gmi.provider_followons f
JOIN gmi.provider_renewals b
  ON b.original=f.original AND b.evidence=f.predecessor
 AND b.until_at=f.previous_until
WHERE f.singleton AND f.until_at=b.until_at+interval '336 hours'
  AND f.recorded<=clock_timestamp()
  AND f.xmin IS DISTINCT FROM pg_current_xact_id_if_assigned()::xid
  AND b.xmin IS DISTINCT FROM pg_current_xact_id_if_assigned()::xid
  AND NOT EXISTS (SELECT FROM gmi.provider_decision_stops
                  WHERE decision=f.decision)
"""

_EMPTY = """
SELECT NOT EXISTS(TABLE gmi.review_preparation)
   AND NOT EXISTS(TABLE gmi.review_receipts)
   AND NOT has_schema_privilege(current_user,'gmi','CREATE')
   AND NOT has_any_column_privilege(current_user,'gmi.review_preparation','INSERT')
   AND NOT has_any_column_privilege(current_user,'gmi.review_preparation','UPDATE')
   AND NOT has_table_privilege(current_user,'gmi.review_preparation','DELETE')
   AND NOT has_table_privilege(current_user,'gmi.review_preparation','TRUNCATE')
"""


@dataclass(frozen=True, slots=True, repr=False)
class History:
    sources: str
    journal: str
    followon: str

    def validate(self) -> None:
        pins = (self.sources, self.journal, self.followon)
        if (
            any(
                type(v) is not str
                or not re.fullmatch("[a-f0-9]{64}", v)
                or v == "0" * 64
                for v in pins
            )
            or len(set(pins)) != 3
        ):
            raise ValueError("Invalid review preparation history.")


# Rebuild the tip without invoking a writer-only function. A new read-only
# snapshot cannot contain any of the installer's uncommitted journal rows.
_OWNER_RISK = replace_once(
    standing._RISK,
    "gmi.evaluation_tip(t.ticket)",
    """coalesce((SELECT head FROM gmi.evaluation_entries e
                  WHERE e.ticket=t.ticket ORDER BY e.seq DESC LIMIT 1),t.binding)""",
)
_OWNER_RISK = replace_once(
    _OWNER_RISK,
    "i.xmin<>pg_current_xact_id()::xid AND a.xmin<>pg_current_xact_id()::xid",
    "pg_current_xact_id_if_assigned() IS NULL",
)

_READ_TABLES = """
review_preparation review_receipts provider_renewals provider_followons
provider_intervals provider_decision_stops evaluation_source_calls
evaluation_source_results evaluation_source_windows evaluation_plans
evaluation_panel_assessments evaluation_panel_isolations evaluation_entries
evaluation_tickets evaluation_positions evaluation_postings evaluation_contacts
evaluation_holds evaluation_results research_cost_control research_cost_owners
daily_product_days
""".split()
_AUDIT = """
SELECT current_user=session_user AND NOT pg_is_in_recovery()
    AND current_setting('transaction_isolation')='repeatable read'
    AND current_setting('transaction_read_only')='on'
    AND current_setting('row_security')='on'
    AND pg_current_xact_id_if_assigned() IS NULL
    AND count(*)=%s AND bool_and(relkind='r'
        AND has_table_privilege(current_user,oid,'SELECT')
        AND NOT row_security_active(oid))
FROM pg_catalog.pg_class
WHERE relnamespace='gmi'::regnamespace AND relname=ANY(%s::name[])
"""


_RESTORED_BOOKS = replace_once(
    standing._BOOKS,
    "AND NOT enabled AND active_count=0",
    "AND enabled AND active_count=0",
)
# Check the definer's permissions even when the independent Owner has
# a different read profile. No role switch is made in the observation.
_DEFINER = "'gmi_auth_function_owner'"
_READ_SEALED = standing._SEALED.replace("current_user", _DEFINER)
_READ_EMPTY = _EMPTY.replace("current_user", _DEFINER)


def verify_readback(
    c: Connection, witness: History, until: datetime, step: str
) -> None:
    """Verify a new Owner snapshot without inheriting the installer's role."""
    if (
        type(witness) is not History
        or step not in ("conservation", "readiness", "final")
        or not c.in_transaction()
        or c.in_nested_transaction()
    ):
        raise ValueError("Invalid review readback.")
    witness.validate()
    standing._live(c, until)
    sql = c.exec_driver_sql
    if sql(_AUDIT, (len(_READ_TABLES), _READ_TABLES)).scalar_one() is not True:
        raise ValueError("Incomplete review visibility.")
    sql("SET LOCAL timezone='UTC'")
    sql("SET LOCAL DateStyle='ISO, MDY'")
    sql("SET LOCAL jit=off")
    if (
        sql(standing.SOURCES).scalar_one_or_none() != witness.sources
        or sql(standing.JOURNAL).scalar_one_or_none() != witness.journal
        or sql(FOLLOWON).scalar_one_or_none() != witness.followon
        or sql(_OWNER_RISK).scalar_one() is not True
        or sql(_READ_SEALED).scalar_one() is not True
        or sql(_READ_EMPTY).scalar_one() is not True
    ):
        raise ValueError("Unverified review readback.")
    books = _RESTORED_BOOKS if step == "final" else standing._BOOKS
    sql(books, execution_options=_OPTIONS)
    standing._live(c, until)


def _marker(sql: str) -> str:
    return replace_once(sql, prior.CONTRACT, CONTRACT)


def _history(c: Connection, witness: History, until: datetime) -> None:
    standing._live(c, until)
    witness.validate()
    sql = c.exec_driver_sql
    sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_auth_function_owner",
                "SET LOCAL timezone='UTC'",
                "SET LOCAL DateStyle='ISO, MDY'",
                "SET LOCAL jit=off",
                "SET LOCAL join_collapse_limit=4",
                "SET LOCAL from_collapse_limit=4",
                QUIESCENT,
                BOUND_WORK,
                PRODUCTS_QUIESCENT,
                QUEUE_QUIESCENT,
            )
        ),
        execution_options=_OPTIONS,
    )
    checks = (retired._STUDY, ACTIVE, PENDING, idle._ORPHAN, idle._UNSETTLED)
    statement = "SELECT " + ", ".join(f"({guard})" for guard in checks)
    row = sql(statement, execution_options=_OPTIONS).one()
    if len(row) != len(checks) or any(v is not False for v in row):
        raise ValueError("Unsettled work.")
    retired._capacity(c, 6)
    if (
        sql(standing.SOURCES).scalar_one_or_none() != witness.sources
        or sql(standing.JOURNAL).scalar_one_or_none() != witness.journal
        or sql(standing._RISK).scalar_one() is not True
        or sql(standing._SEALED).scalar_one() is not True
        or sql(FOLLOWON).scalar_one_or_none() != witness.followon
    ):
        raise ValueError("Review preparation history differs.")
    sql(standing._BOOKS, execution_options=_OPTIONS)
    standing._live(c, until)


def _disabled(c: Connection) -> None:
    if c.exec_driver_sql(_EMPTY).scalar_one() is not True:
        raise ValueError("Review preparation must remain empty and disabled.")
    c.exec_driver_sql("RESET ROLE")


def require_installed(c: Connection, witness: History, until: datetime) -> None:
    """Check before commit. Independent readback still needs a fresh session."""
    standing._writer(c)
    _history(c, witness, until)
    _disabled(c)
    standing._live(c, until)


def install(
    c: Connection,
    *,
    witness: History | None = None,
    until: datetime | None = None,
) -> None:
    """One outer transaction. No history append or enrollment capability."""
    standing._writer(c)
    if witness is not None or until is not None:
        if type(witness) is not History or until is None:
            raise ValueError("Incomplete historical admission.")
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
        _history(c, witness, until)
    else:
        standing._empty(c)
        if sql("SELECT EXISTS(TABLE gmi.provider_followons)").scalar_one() is not False:
            raise ValueError("Existing continuation requires history.")
    markers = _definitions(
        c,
        dict.fromkeys((*PASSWORD_HELPERS, "security_contract_version()"), _marker),
    )
    if until is not None:
        standing._live(c, until)
    sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_schema_owner",
                ddl.storage(),
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                ddl.functions(),
                *markers,
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
            )
        ),
        execution_options=_OPTIONS,
    )
    _disabled(c)
    if until is not None:
        standing._live(c, until)
