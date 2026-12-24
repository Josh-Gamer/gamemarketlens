"""Append the reviewed time-only record inside the catalog-checked migration.

The caller owns the exact pre/post catalog checks and transaction. This step
cannot connect, commit, issue a scope or renew a business ticket. Independent
readback uses a separate read-only audit connection and the original review.
"""

from __future__ import annotations

from sqlalchemy import Connection, text

from game_market_intel.storage.postgresql.standing_history import Interval
from tools.database_diagnostics import Denied
from tools.database_intake_rule import _CHARGES, _params
from tools.standing_extension import Extension, Renewal

_ORIGINAL = text("""
SELECT i.execution_permit
FROM gmi.provider_intervals i
JOIN gmi.provider_scopes s USING(execution_permit)
JOIN gmi.provider_scope_stops z USING(execution_permit)
JOIN gmi.provider_intake_rules r ON r.original=i.execution_permit
JOIN gmi.evaluation_source_calls e ON e.permit=s.origin
JOIN gmi.evaluation_source_windows w USING(sample)
WHERE i.execution_permit=:original AND i.cycle=1 AND i.decision=:decision
  AND s.origin=:origin AND w.trial_id=:trial AND w.owner_id=s.owner_id
  AND s.request=:registration AND s.owner_id=:owner AND s.application=:app
  AND i.study=:study AND i.gap=:gap AND i.ends=:ends AND s.deadline=:deadline
  AND i.actor=s.actor AND i.accepted=:accepted AND i.sealed=:sealed
  AND r.proof=:proof AND r.first_cycle=2 AND r.profiles=2
  AND z.recorded<=clock_timestamp()
  AND NOT EXISTS(SELECT FROM gmi.provider_intervals
                 WHERE decision=i.decision AND cycle>1)
  AND NOT EXISTS(SELECT FROM gmi.provider_decision_stops
                 WHERE decision=i.decision)
  AND (SELECT count(*) FROM gmi.provider_draws
       WHERE execution_permit=i.execution_permit)=:draws
""")
_COLUMNS = "(original,evidence,approved,until_at)"
_TABLE = "gmi.provider_renewals"
_OWNER = "gmi_auth_function_owner"
_ROW = text("""
SELECT a.original,a.evidence,a.approved,a.until_at,a.recorded
FROM gmi.provider_renewals a
JOIN gmi.provider_scopes s ON s.execution_permit=a.original
JOIN gmi.evaluation_source_calls e ON e.permit=s.origin
JOIN gmi.evaluation_source_windows w USING(sample)
WHERE (a.original=:original OR a.evidence=:evidence)
  AND s.owner_id=:owner AND s.origin=:origin AND w.owner_id=:owner AND w.trial_id=:trial
""")


def _row(c: Connection, plan: Extension, reviewed: str) -> Renewal:
    values = c.execute(
        _ROW,
        dict(
            original=plan.amendment.original,
            evidence=reviewed,
            owner=plan.amendment.owner,
            origin=plan.origin,
            trial=plan.trial,
        ),
    ).one_or_none()
    if values is None:
        raise Denied
    record = Renewal(*values)
    plan.readback(record, c.exec_driver_sql("SELECT clock_timestamp()").scalar_one())
    if record.evidence != reviewed:
        raise Denied
    return record


def read_renewal(c: Connection, plan: Extension, *, reviewed: str) -> Renewal:
    """Compare the committed record against a separately supplied evidence pin."""
    if (
        type(plan) is not Extension
        or not c.in_transaction()
        or c.exec_driver_sql("SHOW transaction_read_only").scalar_one() != "on"
    ):
        raise Denied
    plan.check(reviewed, c.exec_driver_sql("SELECT clock_timestamp()").scalar_one())
    return _row(c, plan, reviewed)


def _validate(
    c: Connection, plan: Extension, reviewed: str, previous: Interval
) -> None:
    now, locked = c.exec_driver_sql(
        "SELECT clock_timestamp(), current_user=session_user "
        "AND current_setting('transaction_isolation')='read committed' "
        "AND pg_try_advisory_xact_lock(18413,15)"
    ).one()
    if not locked:
        raise Denied
    plan.before_install(reviewed, previous, now)
    c.exec_driver_sql(f"SET LOCAL ROLE {_OWNER}")
    params = _params(plan.amendment)
    params.update(
        accepted=plan.accepted,
        sealed=plan.sealed,
        draws=len(previous.history),
        origin=plan.origin,
        trial=plan.trial,
    )
    if c.scalar(_ORIGINAL, params) != plan.amendment.original:
        raise Denied
    if list(c.execute(_CHARGES, params).tuples()) != [
        (r.ordinal, r.observation, r.lane, r.http, r.bytes) for r in previous.history
    ]:
        raise Denied


def install(
    c: Connection,
    plan: Extension,
    *,
    reviewed: str,
    previous: Interval,
) -> None:
    """Attach once, under the original fence. No permanent write grant."""
    if not c.in_transaction() or type(plan) is not Extension:
        raise Denied
    with c.begin_nested():
        _validate(c, plan, reviewed, previous)
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        c.exec_driver_sql(f"GRANT INSERT {_COLUMNS} ON {_TABLE} TO {_OWNER}")
        c.exec_driver_sql(f"SET LOCAL ROLE {_OWNER}")
        result = c.execute(
            text(
                f"INSERT INTO {_TABLE} {_COLUMNS} "
                "SELECT :original,:evidence,:approved,:until_at "
                "WHERE clock_timestamp()<:until_at"
            ),
            dict(
                original=plan.amendment.original,
                evidence=reviewed,
                approved=plan.approved,
                until_at=plan.until_at,
            ),
        )
        if result.rowcount != 1:
            raise Denied
        _row(c, plan, reviewed)
        c.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
        c.exec_driver_sql(f"REVOKE INSERT {_COLUMNS} ON {_TABLE} FROM {_OWNER}")
        # The migration login need not have USAGE on gmi after RESET ROLE.
        remaining = c.exec_driver_sql(
            f"SELECT has_any_column_privilege('{_OWNER}', '{_TABLE}', 'INSERT')"
        ).scalar_one()
        if remaining is not False:
            raise Denied
        c.exec_driver_sql("RESET ROLE")
