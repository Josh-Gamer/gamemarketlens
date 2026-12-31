"""A dedicated read-only wire for checking an existing review, never its text."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from time import monotonic, monotonic_ns
from typing import Any

from psycopg.pq import TransactionStatus
from sqlalchemy import Connection, text
from sqlalchemy.sql.elements import TextClause

from tools.experiment_observation import (
    Basis,
    Intervals,
    Probe,
    Startup,
    Stopped,
    _floor_ns,
    _ns_sample,
    _seconds_sample,
    valid_driver_tag,
)
from tools.experiment_refresh import IdleRotation, Meter, Read, Reading

# Tuple versions detect an intervening revoke/restore. No external identity,
# row contents or task body leaves the database. A new generation or unexpected
# write, even one restoring an old value, requires separate investigation.
_CONTINUITY = """
SELECT pg_backend_pid(),clock_timestamp(),pg_is_in_recovery(),
 current_setting('transaction_read_only'),current_setting('transaction_isolation'),
 current_setting('statement_timeout')::interval,
 current_setting('transaction_timeout')::interval,
 encode(sha256(convert_to(jsonb_build_array(
    t.xmin::text,p.xmin::text,r.xmin::text,l.xmin::text,w.xmin::text,
    (SELECT array_agg(xmin::text ORDER BY seq)
     FROM gmi.evaluation_entries WHERE ticket=:task),
    (SELECT array_agg(xmin::text ORDER BY slot)
     FROM gmi.evaluation_projections WHERE ticket=:task),
    (SELECT array_agg(xmin::text ORDER BY lane)
     FROM gmi.evaluation_decisions WHERE study=:study),
    (SELECT array_agg(xmin::text ORDER BY provider)
     FROM gmi.research_trial_sources WHERE trial_id=:trial
       AND provider IN ('igdb','steam','itad')),
    (SELECT xmin::text FROM gmi.private_research_members
     WHERE owner_user_id=:owner AND trial_id=:trial),
    (SELECT xmin::text FROM gmi.research_trials WHERE trial_id=:trial),
    (SELECT xmin::text FROM gmi.users WHERE user_id=:owner),
    (SELECT xmin::text FROM gmi.research_cost_owners WHERE owner_user_id=:owner),
    (SELECT xmin::text FROM gmi.uniform_research_control WHERE singleton=1),
    (SELECT jsonb_build_array(d.xmin::text,e.xmin::text)
     FROM gmi.designated_test_accounts d
     JOIN gmi.external_identities e ON e.user_id=d.owner_user_id
       AND e.external_identity_id=d.external_identity_id
     WHERE d.owner_user_id=:owner AND d.enabled),
    (SELECT array_agg(xmin::text ORDER BY position)
     FROM gmi.evaluation_positions WHERE ticket=:task),
    (SELECT array_agg(s.xmin::text ORDER BY s.operation,s.reason)
     FROM gmi.evaluation_postings s JOIN gmi.evaluation_positions v USING(operation)
     WHERE v.ticket=:task)
 )::text,'UTF8')),'hex')
FROM gmi.evaluation_tickets t JOIN gmi.evaluation_plans p USING(study)
 JOIN gmi.evaluation_rosters r USING(study)
 JOIN gmi.evaluation_leases l USING(ticket)
 JOIN gmi.evaluation_source_windows w USING(study)
WHERE t.ticket=:task AND t.study=:study AND w.sample=:sample
 AND p.owner_id=:owner AND p.trial_id=:trial AND p.withdrawn IS NULL
 AND t.stopped IS NULL AND r.stopped IS NULL AND clock_timestamp()<t.deadline
 AND NOT EXISTS (SELECT FROM gmi.evaluation_attestations WHERE ticket=:task)
 AND NOT EXISTS (SELECT FROM gmi.evaluation_decisions
                 WHERE study=:study AND lane=-2)
"""

Check = Callable[[list[Any], datetime, str], Basis]


class IndependentRead:
    """Immutable wire identity plus a fresh role check on every transaction.

    The supplied query must prove current eligibility, account, lease, head,
    history, time, results and ledger for the sole authorized task. The
    verifier must bind the in-memory material, denominator and one-use mark.
    """

    def __init__(
        self,
        connection: Connection,
        authorize: Callable[[Connection], None],
        query: TextClause,
        pins: Mapping[str, object],
        verify: Check,
        *,
        policy: Intervals,
    ):
        self._connection = connection
        self._wire: Any = connection.connection.driver_connection
        self._authorize = authorize
        self._query = query
        self._args = dict(pins)
        self._verify = verify
        self._policy = policy
        self._pid: tuple[int, int] | None = None
        self._same(False)

    def _same(self, active: bool) -> None:
        c, wire = self._connection, self._wire
        if (
            c.closed
            or c.invalidated
            or c.in_transaction() is not active
            or c.in_nested_transaction()
            or wire is None
            or wire.autocommit is not False
            or wire.closed
            or wire.broken
            or wire.info.transaction_status
            is not (TransactionStatus.INTRANS if active else TransactionStatus.IDLE)
            or wire is not c.connection.driver_connection
        ):
            raise Stopped("Wire not independently confirmed.")

    def prime(self, current: Callable[[], None]) -> tuple[Startup, float, Reading]:
        startup, (start, _), reading = self._prime(
            current, lambda: _seconds_sample(monotonic())
        )
        return startup, start, reading

    def prime_ns(self, current: Callable[[], None]) -> tuple[Startup, int, Reading]:
        """Pass this pre-read tick directly to ReviewWatch.from_ns."""
        startup, (_, tick), reading = self._prime(
            current, lambda: _ns_sample(monotonic_ns())
        )
        return startup, tick, reading

    def _prime(
        self, current: Callable[[], None], sample: Callable[[], tuple[float, int]]
    ) -> tuple[Startup, tuple[float, int], Reading]:
        """Two metadata timings, then a distinct formal read on the same wire."""
        current()
        first, first_ns = sample()
        a = self(Probe(0, first, 0, False), Meter(monotonic, first))
        second, second_ns = sample()
        if not 0 < second_ns - first_ns < _floor_ns(self._policy.freshness):
            raise Stopped("Startup observation expired.")
        b = self(Probe(0, second, 0, False), Meter(monotonic, second))
        startup = Startup.from_ns(a.basis, first_ns, second_ns, sample()[1])
        current()
        start, tick = sample()
        startup.select_ns(b.basis, tick, self._policy)
        reading = self(Probe(0, start, 0, False), Meter(monotonic, start))
        current()
        elapsed = sample()[1] - tick
        if (
            reading != b
            or a != b
            or not 0 <= elapsed < _floor_ns(self._policy.freshness)
        ):
            raise Stopped("Unconfirmed initial observation.")
        return startup, (start, tick), reading

    def rotating(self, current: Callable[[], None]) -> Read:
        """Refresh only. Check rights and idle wire before the final age fence.

        The role callback starts the read-only transaction. Startup and final
        witnesses cannot substitute an idle rotation for a completed read.
        """

        def observe(probe: Probe, meter: Meter) -> Reading | IdleRotation:
            meter.enter("authorize")
            current()
            if self._wire.closed or self._wire.broken:
                raise ConnectionResetError("Observer disconnected.")
            self._same(False)
            meter.transaction_state = "idle"
            meter.guarded = True
            if meter.rotating_out():
                return IdleRotation(probe)
            meter.enter("transaction")
            return self._read(meter)

        return observe

    def __call__(self, probe: Probe, meter: Meter) -> Reading:
        self._same(False)
        return self._read(meter)

    def _read(self, meter: Meter) -> Reading:
        c = self._connection
        began = monotonic()
        meter.transaction_state = "start_unconfirmed"
        self._authorize(c)
        self._same(True)
        meter.transaction_state = "started"
        meter.enter("query")
        records = list(c.execute(self._query, self._args).all())
        values = c.execute(text(_CONTINUITY), self._args).one()
        pid, at, standby, mode, isolation, statement, total, commitment = values
        self._same(True)
        meter.enter("rollback")
        meter.transaction_state = "rollback_unconfirmed"
        c.rollback()
        self._same(False)
        meter.transaction_state = "rolled_back"
        driver = self._wire.info.backend_pid
        if (
            type(pid) is not int
            or pid <= 0
            or not valid_driver_tag(driver)
            or self._pid not in (None, (pid, driver))
            or standby is not False
            or mode != "on"
            or isolation != "repeatable read"
            or not 0 < statement.total_seconds() <= self._policy.statement
            or not 0 < total.total_seconds() <= self._policy.transaction
            or not 0 <= monotonic() - began < self._policy.transaction
            or not isinstance(at, datetime)
            or not at.tzinfo
            or not isinstance(commitment, str)
            or len(commitment) != 64
        ):
            raise Stopped("Read-only witness changed.")
        self._pid = pid, driver
        result = self._verify(records, at, commitment)
        return Reading(result, pid, driver, True, True)
