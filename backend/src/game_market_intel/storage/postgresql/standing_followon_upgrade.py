"""SC174. Extend an unused remainder without changing any outstanding risk.

The migration owns one outer transaction. Historical upgrades require both
independently reviewed bindings and the controller's narrow append function.
No control is enabled and no task or payment is created by this module.
"""

import re
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

from sqlalchemy import Connection, text

from game_market_intel.research_reports.quality_pair.experiment_panel_risk import UNIT
from game_market_intel.storage.postgresql import intake_upgrade as idle
from game_market_intel.storage.postgresql import panel_retirement_catalog as prior
from game_market_intel.storage.postgresql import panel_retirement_upgrade as retired
from game_market_intel.storage.postgresql import standing_followon
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.continuation_upgrade import _definitions
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.panel_retirement_evidence import HISTORY
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.provider_upgrade import ACTIVE
from game_market_intel.storage.postgresql.search_upgrade import PENDING
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v174-standing-followon"
_OPTIONS = {"no_parameters": True}

# Compute the pins separately under UTC and ISO dates in the owner snapshot.
# The first query includes both unresolved sources in their original order.
SOURCES = retired.SOURCES
JOURNAL = replace_once(
    HISTORY, "i.singleton BETWEEN 1 AND 5", "i.singleton BETWEEN 1 AND 6"
)


@dataclass(frozen=True, slots=True, repr=False)
class History:
    sources: str
    journal: str
    original: str
    predecessor: str
    decision: str
    evidence: str

    def validate(self) -> None:
        pins = tuple(asdict(self).values())
        if any(
            type(p) is not str or not re.fullmatch("[a-f0-9]{64}", p) or p == "0" * 64
            for p in pins
        ) or len(set(pins)) != len(pins):
            raise ValueError("Missing or overlapping historical bindings.")


# SC173 preserved each reserve and isolated the execution exactly once.
# Recheck all six links and their original days without loading any ballot.
_RISK = f"""
SELECT count(*)=6 AND count(DISTINCT i.operation)=6
    AND count(DISTINCT i.account_day)=3 AND count(DISTINCT i.owner_id)=1
    AND max(i.account_day) FILTER (WHERE i.singleton<=2)
       <min(i.account_day) FILTER (WHERE i.singleton>2)
    AND max(i.account_day) FILTER (WHERE i.singleton<=5)
       <min(i.account_day) FILTER (WHERE i.singleton=6)
FROM gmi.evaluation_panel_isolations i
JOIN gmi.evaluation_panel_assessments a USING(singleton,operation,owner_id,account_day)
JOIN gmi.evaluation_holds h ON h.operation=i.operation AND h.account_day=i.account_day
JOIN gmi.evaluation_contacts c ON c.operation=i.operation AND c.contact=i.contact
JOIN gmi.evaluation_postings d ON d.operation=i.operation
    AND d.account_day=i.account_day
JOIN gmi.evaluation_positions v ON v.operation=i.operation AND v.ticket=i.ticket
JOIN gmi.evaluation_tickets t ON t.ticket=i.ticket AND t.study=i.study
JOIN gmi.evaluation_plans p ON p.study=i.study AND p.owner_id=i.owner_id
WHERE c.ordinal=0 AND c.head=i.head AND c.checked=i.checked
    AND c.status IS NULL AND c.received IS NULL AND c.fingerprint IS NULL
    AND h.dispatched IS NOT NULL AND h.response_id IS NULL
    AND NOT EXISTS(SELECT FROM gmi.evaluation_contacts x
                   WHERE x.operation=i.operation AND x.contact<>c.contact)
    AND d.reason='reserve' AND d.held_change={UNIT} AND d.spent_change=0
    AND d.balances=i.before_balances AND t.stopped=i.withdrawn
    AND p.withdrawn=i.withdrawn AND p.seal=i.seal
    AND gmi.evaluation_tip(t.ticket)=i.head
    AND a.units={UNIT} AND a.assessed_at BETWEEN i.isolated_at AND clock_timestamp()
    AND i.xmin<>pg_current_xact_id()::xid AND a.xmin<>pg_current_xact_id()::xid
    AND NOT EXISTS(SELECT FROM gmi.evaluation_results x WHERE x.operation=i.operation)
    AND NOT EXISTS(SELECT FROM gmi.evaluation_postings x
                   WHERE x.operation=i.operation AND x.reason<>'reserve')
"""

# Other ordinary spending may have occurred since SC173. Check backing and
# agreement without requiring unrelated spent balances to stay frozen.
_BOOKS = """
DO $books$
DECLARE
    previous_owner text:=current_setting('app.current_user_id',true);
    u uuid;
BEGIN
    SELECT owner_id INTO STRICT u FROM gmi.evaluation_panel_assessments
        WHERE singleton=6;
    PERFORM set_config('app.current_user_id',u::text,true);
    IF NOT EXISTS (SELECT FROM gmi.research_cost_control WHERE singleton=1
                   AND NOT enabled AND active_count=0 AND held_units=0
                   AND assessed_units=(SELECT sum(assessed_units)
                                       FROM gmi.research_cost_owners))
        OR NOT EXISTS(SELECT FROM gmi.research_cost_owners WHERE owner_user_id=u
                   AND active_count=0 AND held_units=0
                   AND assessed_units>=(SELECT sum(units)
                                       FROM gmi.evaluation_panel_assessments))
        OR EXISTS(SELECT FROM gmi.research_cost_owners
                  WHERE active_count<>0 OR held_units<>0)
        OR (SELECT count(*) FROM (
                SELECT account_day,sum(units) backing
                FROM gmi.evaluation_panel_assessments GROUP BY account_day
            ) a JOIN gmi.daily_product_days d
              ON d.owner_user_id=u AND d.day=a.account_day
            WHERE (d.usage->>'held_units')::bigint=0
              AND (d.usage->>'assessed_units')::bigint>=a.backing)<>3
    THEN RAISE EXCEPTION 'Unverified risk backing' USING ERRCODE='B7401'; END IF;
    PERFORM set_config('app.current_user_id',coalesce(previous_owner,''),true);
END $books$;
"""

_ORIGINAL = text("""
SELECT EXISTS(
    SELECT FROM gmi.provider_renewals b
    JOIN gmi.provider_intervals i ON i.execution_permit=b.original
    JOIN gmi.provider_intake_rules r ON r.original=b.original
    WHERE b.original=:original AND b.evidence=:predecessor AND i.decision=:decision
        AND i.cycle=1 AND r.first_cycle=2 AND r.profiles=2
        AND b.xmin<>pg_current_xact_id()::xid AND i.xmin<>pg_current_xact_id()::xid
        AND b.approved>=i.sealed AND b.approved<i.ends AND b.recorded>=b.approved
        AND b.until_at>i.ends AND b.until_at<=i.accepted+interval '336 hours'
        AND b.until_at<=i.ends+interval '168 hours'
        AND NOT EXISTS(SELECT FROM gmi.provider_decision_stops
                       WHERE decision=i.decision)
        AND (SELECT count(*)=max(cycle) AND count(*) IN (1,2)
             FROM gmi.provider_intervals WHERE decision=i.decision))
""")

_SEALED = """
SELECT count(*)=2 AND bool_and(r.relrowsecurity AND r.relforcerowsecurity
    AND has_table_privilege(current_user,r.oid,'SELECT')
    AND NOT has_table_privilege(current_user,r.oid,'DELETE')
    AND NOT has_table_privilege(current_user,r.oid,'TRUNCATE')
    AND NOT has_any_column_privilege(current_user,r.oid,'INSERT')
    AND NOT has_any_column_privilege(current_user,r.oid,'UPDATE'))
    AND NOT has_schema_privilege(current_user,'gmi','CREATE')
FROM pg_catalog.pg_class r
WHERE r.oid IN ('gmi.provider_renewals'::regclass,'gmi.provider_followons'::regclass)
"""

_INSTALLED = text("""
SELECT f.singleton AND f.original=:original AND f.decision=:decision
    AND f.predecessor=:predecessor AND f.evidence=:evidence
    AND f.xmin=pg_current_xact_id()::xid
    AND f.previous_until=b.until_at AND b.recorded<=f.approved
    AND f.approved<f.previous_until AND f.until_at=b.until_at+interval '336 hours'
    AND f.approved<=f.recorded AND f.recorded<=clock_timestamp()
    AND clock_timestamp()<least(f.until_at,f.ceiling)
    AND f.first_cycle=1+(SELECT count(*) FROM gmi.provider_intervals
                         WHERE decision=f.decision)
    AND f.previous_approval IS NOT DISTINCT FROM (
        SELECT k.approval FROM gmi.provider_intervals v
        JOIN gmi.provider_intakes k USING(execution_permit)
        JOIN gmi.provider_scopes s USING(execution_permit)
        WHERE v.decision=f.decision AND v.cycle=2 AND v.followon IS NULL
          AND v.ends=b.until_at AND s.deadline<=v.ends)
FROM gmi.provider_followons f
JOIN gmi.provider_renewals b ON b.original=f.original AND b.evidence=f.predecessor
""")


def _marker(sql: str) -> str:
    return replace_once(sql, prior.CONTRACT, CONTRACT)


def _live(c: Connection, until: datetime) -> None:
    if (
        type(until) is not datetime
        or until.tzinfo is not UTC
        or datetime.now(UTC) >= until
        or c.scalar(text("SELECT clock_timestamp()<:end"), {"end": until}) is not True
    ):
        raise ValueError("Missing or expired migration authority.")


def _history(c: Connection, witness: History, until: datetime) -> None:
    _live(c, until)
    c.exec_driver_sql(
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
    row = c.exec_driver_sql(statement, execution_options=_OPTIONS).one()
    if len(row) != len(checks) or any(v is not False for v in row):
        raise ValueError("Unsettled work.")
    if c.exec_driver_sql(SOURCES).scalar_one_or_none() != witness.sources:
        raise ValueError("Outstanding source evidence differs.")
    retired._capacity(c, 6)
    if (
        c.exec_driver_sql(JOURNAL).scalar_one_or_none() != witness.journal
        or c.exec_driver_sql(_RISK).scalar_one() is not True
    ):
        raise ValueError("Standing risk history differs.")
    c.exec_driver_sql(_BOOKS, execution_options=_OPTIONS)
    if c.execute(_ORIGINAL, asdict(witness)).scalar_one() is not True:
        raise ValueError("Missing, exhausted or revoked predecessor.")
    _live(c, until)


def _empty(c: Connection) -> None:
    idle.require_idle(c, closed_lookup=True)
    if (
        c.exec_driver_sql("""
        SELECT EXISTS(TABLE gmi.evaluation_panel_r2)
            OR EXISTS(TABLE gmi.evaluation_panel_preview)
            OR EXISTS(TABLE gmi.evaluation_plans)
            OR EXISTS(TABLE gmi.evaluation_source_calls)
            OR EXISTS(TABLE gmi.evaluation_holds)
            OR EXISTS(TABLE gmi.provider_intervals)
            OR EXISTS(TABLE gmi.provider_intake_rules)
            OR EXISTS(TABLE gmi.provider_renewals)
    """).scalar_one()
        is not False
    ):
        raise ValueError("Historical upgrade requires independent authority.")
    retired._capacity(c, 0)


def _writer(c: Connection) -> None:
    if not c.in_transaction() or c.in_nested_transaction():
        raise ValueError("One top-level transaction required.")
    if (
        c.exec_driver_sql("""
        SELECT current_user=session_user AND NOT pg_is_in_recovery()
            AND current_setting('transaction_read_only')='off'
            AND current_setting('transaction_isolation')='read committed'
    """).scalar_one()
        is not True
    ):
        raise ValueError("Unexpected writer.")


def require_installed(c: Connection, witness: History, until: datetime) -> None:
    """Precommit validation only. The controller also needs a fresh readback."""
    _writer(c)
    witness.validate()
    _history(c, witness, until)
    if (
        c.exec_driver_sql(_SEALED).scalar_one() is not True
        or c.execute(_INSTALLED, asdict(witness)).scalar_one_or_none() is not True
    ):
        raise ValueError("Unverified grant or remaining write access.")
    c.exec_driver_sql("RESET ROLE")
    _live(c, until)


def install(
    c: Connection,
    *,
    witness: History | None = None,
    until: datetime | None = None,
    append: Callable[[Connection], None] | None = None,
) -> None:
    """The caller must roll back on any error, including catalog rejection."""
    _writer(c)
    outer = c.get_transaction()
    if witness is not None or until is not None or append is not None:
        if type(witness) is not History or until is None or not callable(append):
            raise ValueError("Incomplete historical migration.")
        witness.validate()
        _live(c, until)
    sql = c.exec_driver_sql
    sql(
        "SET LOCAL lock_timeout='3s'; SET LOCAL statement_timeout='10s'",
        execution_options=_OPTIONS,
    )
    prior.admit_catalog(c)
    if witness is None:
        _empty(c)
    elif until is not None:
        idle.lock_controls(c)
        _history(c, witness, until)
    markers = _definitions(
        c,
        dict.fromkeys((*PASSWORD_HELPERS, "security_contract_version()"), _marker),
    )
    if until is not None:
        _live(c, until)
    sql(
        ";\n".join(
            (
                "SET LOCAL ROLE gmi_schema_owner",
                standing_followon.storage(),
                "GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
                standing_followon.enable(),
                *markers,
                "SET LOCAL ROLE gmi_schema_owner",
                "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner",
                "SET LOCAL ROLE gmi_auth_function_owner",
            )
        ),
        execution_options=_OPTIONS,
    )
    if (
        sql(_SEALED).scalar_one() is not True
        or sql("SELECT EXISTS(TABLE gmi.provider_followons)").scalar_one() is not False
    ):
        raise ValueError("Unexpected access or preexisting continuation.")
    sql("RESET ROLE")
    if witness is not None and until is not None and append is not None:
        _live(c, until)
        append(c)
        if c.get_transaction() is not outer:
            raise ValueError("Changed installation transaction.")
        require_installed(c, witness, until)
