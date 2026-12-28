"""Append only the approved successor under the migration fence."""

from datetime import datetime

from sqlalchemy import Connection, text

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.standing_history import Interval
from tools.database_diagnostics import Denied
from tools.database_intake_rule import _CHARGES, _params
from tools.database_standing_extension import _ORIGINAL, _ROW
from tools.standing_followon import FollowOn, FollowOnRecord

_FIRST = text(replace_once(_ORIGINAL.text, "cycle>1", "cycle>:last_cycle"))
_PRIOR = text("""
SELECT v.execution_permit,k.approval,s.deadline,v.ends
FROM gmi.provider_intervals v
JOIN gmi.provider_scopes s USING(execution_permit)
JOIN gmi.provider_scope_stops z USING(execution_permit)
JOIN gmi.provider_intakes k USING(execution_permit)
JOIN gmi.provider_intervals i ON i.execution_permit=:original
WHERE v.decision=:decision AND v.cycle=2 AND v.followon IS NULL
  AND v.study=i.study AND v.gap=i.gap AND v.accepted=i.accepted AND v.sealed=i.ends
  AND v.actor=i.actor AND v.actor=s.actor AND k.supplement=:proof
  AND s.owner_id=:owner AND s.origin=:origin AND s.application=:app
  AND s.starts>=i.ends AND s.starts>=:renewed AND s.deadline<=v.ends
  AND z.recorded<=clock_timestamp()
  AND NOT EXISTS(SELECT FROM gmi.provider_tasks t
      WHERE t.execution_permit=v.execution_permit AND t.deadline>clock_timestamp()
        AND NOT EXISTS(SELECT FROM gmi.provider_tasks u WHERE u.supersedes=t.parent)
        AND NOT EXISTS(SELECT FROM gmi.provider_deliveries d WHERE d.parent=t.parent))
""")
_DEBITS = text("""
SELECT o.ordinal,o.observation,o.lane,o.expires,d.request IS NOT NULL,
       CASE WHEN d.request IS NULL THEN 0 ELSE o.http END,
       CASE WHEN d.request IS NULL THEN 0 ELSE o.bytes_reserved END,
       r.request IS NOT NULL, EXISTS(SELECT FROM gmi.provider_turn_facts f
         WHERE f.request=d.request AND f.stage='closed')
FROM gmi.provider_observations o
LEFT JOIN gmi.provider_draws d USING(execution_permit,ordinal,observation)
LEFT JOIN gmi.provider_turn_reviews r USING(execution_permit,request)
WHERE o.execution_permit=:last
  AND NOT EXISTS(SELECT FROM gmi.provider_observations x WHERE x.replaces=o.observation)
ORDER BY o.ordinal
""")
_COLUMNS = (
    "original,predecessor,previous_until,decision,evidence,approved,"
    "until_at,ceiling,first_cycle,previous_approval"
)
_TABLE = "gmi.provider_followons"
_ACTOR = "gmi_auth_function_owner"
_READ = text(f"SELECT singleton,{_COLUMNS},recorded FROM {_TABLE}")
_APPEND = text(f"""
INSERT INTO {_TABLE} ({_COLUMNS})
SELECT :original,:predecessor,:previous_until,:decision,:evidence,:approved,
       :until_at,:ceiling,:first_cycle,:previous_approval
WHERE clock_timestamp()<least(:until_at,:ceiling)
""")


def _now(c: Connection) -> datetime:
    value = c.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
    if type(value) is not datetime or value.utcoffset() is None:
        raise Denied
    return value


def _predecessor(c: Connection, plan: FollowOn) -> None:
    ext = plan.extension
    a = ext.amendment
    args = dict(
        _params(a),
        origin=ext.origin,
        trial=ext.trial,
        accepted=ext.accepted,
        sealed=ext.sealed,
        draws=len(a.previous.history),
        evidence=ext.evidence,
        renewed=plan.renewal.recorded,
        last_cycle=plan.previous.cycle,
    )
    persisted = c.execute(_ROW, args).one_or_none()
    if persisted is None or tuple(persisted) != (
        plan.renewal.original,
        ext.evidence,
        ext.approved,
        ext.until_at,
        plan.renewal.recorded,
    ):
        raise Denied
    if c.execute(_FIRST, args).scalar_one_or_none() != a.original:
        raise Denied
    if list(c.execute(_CHARGES, args).tuples()) != [
        (r.ordinal, r.observation, r.lane, r.http, r.bytes) for r in a.previous.history
    ]:
        raise Denied
    prior = plan.previous
    if prior.cycle == 2:
        row = c.execute(_PRIOR, args).one_or_none()
        if row is None or tuple(row)[1:] != (
            prior.approval,
            prior.deadline,
            prior.ends,
        ):
            raise Denied
        if list(c.execute(_DEBITS, {"last": row[0]}).tuples()) != [
            (
                r.ordinal,
                r.observation,
                r.lane,
                r.expires,
                r.claimed,
                r.http,
                r.bytes,
                r.registered,
                r.closed_stage,
            )
            for r in prior.history
            if r.cycle == 2
        ]:
            raise Denied


def _fetch(c: Connection, plan: FollowOn, reviewed: str) -> FollowOnRecord:
    row = c.execute(_READ).mappings().one_or_none()
    if row is None or row["evidence"] != reviewed:
        raise Denied
    result = FollowOnRecord(**dict(row))
    plan.readback(result, _now(c))
    return result


# The audit login reads a complete snapshot using its own privileges. Only
# the migration writer changes role. A filtered anti-join can hide a stop.
_FIRST_TABLES = (
    "provider_renewals",
    "provider_scopes",
    "provider_intervals",
    "provider_scope_stops",
    "provider_intake_rules",
    "provider_decision_stops",
    "provider_draws",
    "provider_observations",
    "provider_turn_reviews",
    "provider_turn_facts",
    "evaluation_source_calls",
    "evaluation_source_windows",
    "provider_followons",
)
_SECOND_TABLES = ("provider_intakes", "provider_tasks", "provider_deliveries")
_AUDIT = text("""
SELECT current_user=session_user
   AND current_setting('transaction_read_only')='on'
   AND current_setting('transaction_isolation') IN ('repeatable read','serializable')
   AND NOT pg_is_in_recovery()
   AND has_schema_privilege(current_user,'gmi','USAGE')
   AND count(*)=:expected
   AND bool_and(relkind='r' AND relrowsecurity AND relforcerowsecurity
       AND pg_get_userbyid(relowner)='gmi_schema_owner'
       AND has_table_privilege(current_user,oid,'SELECT')
       AND NOT row_security_active(oid))
FROM pg_catalog.pg_class
WHERE relnamespace='gmi'::regnamespace AND relname=ANY(CAST(:tables AS name[]))
""")


def readback(c: Connection, plan: FollowOn, *, reviewed: str) -> FollowOnRecord:
    """Fresh installation readback only. Active-cycle receipts remain separate."""
    if (
        type(plan) is not FollowOn
        or not c.in_transaction()
        or c.in_nested_transaction()
    ):
        raise Denied
    tables: tuple[str, ...] = _FIRST_TABLES
    if plan.previous.cycle == 2:
        tables += _SECOND_TABLES
    params = {"tables": list(tables), "expected": len(tables)}
    if c.execute(_AUDIT, params).scalar_one() is not True:
        raise Denied
    plan.check(reviewed, _now(c))
    _predecessor(c, plan)
    result = _fetch(c, plan, reviewed)
    plan.readback(result, _now(c))
    return result


def install(
    c: Connection, plan: FollowOn, *, reviewed: str, previous: Interval
) -> None:
    if (
        type(plan) is not FollowOn
        or not c.in_transaction()
        or c.in_nested_transaction()
    ):
        raise Denied
    if (
        c.exec_driver_sql("""SELECT current_user=session_user
        AND NOT pg_is_in_recovery()
        AND current_setting('transaction_read_only')='off'
        AND current_setting('transaction_isolation')='read committed'
        AND pg_try_advisory_xact_lock(18413,15)""").scalar_one()
        is not True
    ):
        raise Denied
    plan.before_install(reviewed, previous, _now(c))
    c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    _predecessor(c, plan)
    c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    if (
        c.exec_driver_sql(
            f"SELECT has_any_column_privilege('{_ACTOR}','{_TABLE}','INSERT')"
        ).scalar_one()
        is not False
    ):
        raise Denied
    c.exec_driver_sql(f"GRANT INSERT ({_COLUMNS}) ON {_TABLE} TO {_ACTOR}")
    c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    plan.before_install(reviewed, previous, _now(c))
    row = c.execute(
        _APPEND,
        dict(
            original=plan.renewal.original,
            predecessor=plan.renewal.evidence,
            previous_until=plan.renewal.until_at,
            decision=plan.amendment.decision,
            evidence=reviewed,
            approved=plan.approved,
            until_at=plan.until_at,
            ceiling=plan.ceiling,
            first_cycle=previous.cycle + 1,
            previous_approval=previous.approval,
        ),
    )
    if row.rowcount != 1:
        raise Denied
    result = _fetch(c, plan, reviewed)
    c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    c.exec_driver_sql(f"REVOKE INSERT ({_COLUMNS}) ON {_TABLE} FROM {_ACTOR}")
    if (
        c.exec_driver_sql(
            f"SELECT has_any_column_privilege('{_ACTOR}','{_TABLE}','INSERT')"
        ).scalar_one()
        is not False
    ):
        raise Denied
    c.exec_driver_sql("RESET ROLE")
    plan.readback(result, _now(c))
