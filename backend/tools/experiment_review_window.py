"""Preflight an independent observer *before* inviting a source collection.

There is no business trigger, authorization, retry or clock extension here.
The caller opens a dedicated audited read-only scope for each observer. Never
park an old snapshot. Each probe re-enters that scope on the same physical
connection and rechecks live eligibility before inspecting metadata.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from time import monotonic, sleep

from psycopg.pq import TransactionStatus
from sqlalchemy import Connection

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.joint_contract import ACQUISITION_SECONDS


@dataclass(frozen=True)
class Pending:
    """Times independently observed in one snapshot, not client expectations."""

    observed: datetime
    lease: datetime
    first: datetime | None

    def require(self, *, draft: bool, deadline: datetime) -> None:
        for stamp in (self.observed, self.lease, deadline):
            require_utc(stamp)
        if (
            (self.first is None) != draft
            or self.lease > self.observed + timedelta(seconds=60)
            or self.observed + timedelta(seconds=16 if draft else 35)
            >= min(self.lease, deadline)
        ):
            raise TimeoutError("Insufficient verified lease or review time.")
        if self.first is not None:
            require_utc(self.first)
            # Leave time for independent readback and application consumption
            # after the endorsement. The database checks the real cutoff again.
            if self.first > self.observed or self.observed + timedelta(
                seconds=75
            ) >= self.first + timedelta(seconds=ACQUISITION_SECONDS):
                raise TimeoutError("Insufficient acquisition time.")


def wait_ready(
    reader: Connection,
    *,
    draft: bool,
    deadline: datetime,
    authorized_until: datetime,
    current: Callable[[], None],
    resume: Callable[[], None],
    eligible: Callable[[], None],
    now: Callable[[], datetime],
    observe: Callable[[], Pending | None],
    ready: Callable[[datetime], None],
) -> Pending:
    """Signal once after setup. Leave the successful snapshot with its owner."""
    require_utc(deadline)
    require_utc(authorized_until)
    wire = reader.connection.driver_connection
    reserve = timedelta(seconds=16 if draft else 35)

    def same(active: bool) -> None:
        current()
        if (
            reader.closed
            or reader.invalidated
            or reader.in_nested_transaction()
            or reader.in_transaction() != active
            or wire is None
            or wire.closed
            or wire.broken
            or wire.autocommit
            or wire.info.transaction_status
            is not (TransactionStatus.INTRANS if active else TransactionStatus.IDLE)
            or reader.connection.driver_connection is not wire
        ):
            raise PermissionError("Observer session changed.")

    try:
        same(True)
        eligible()
        mark = monotonic()
        start = now()
        require_utc(start)
        reader.rollback()
        same(False)
        wait = min(
            timedelta(seconds=42 if draft else 48),
            min(deadline, authorized_until) - start - reserve,
        )
        stop = mark + wait.total_seconds()
        if stop - monotonic() <= 25:
            raise TimeoutError("Observer did not finish setup in time.")
        ready(start + wait)
        while monotonic() < stop:
            same(False)
            resume()
            same(True)
            eligible()
            result = observe()
            same(True)
            if result is not None:
                if not start <= result.observed < start + wait or monotonic() >= stop:
                    raise TimeoutError("Late observation.")
                # Include the return trip and any checks after the DB sample.
                end = start + timedelta(seconds=monotonic() - mark)
                recent = Pending(max(end, result.observed), result.lease, result.first)
                for point in (result, recent):
                    point.require(draft=draft, deadline=min(deadline, authorized_until))
                return recent
            reader.rollback()
            same(False)
            sleep(min(1.0, max(0.0, stop - monotonic())))
        raise TimeoutError("No eligible checkpoint in this review.")
    except BaseException:
        if not reader.closed and reader.in_transaction():
            reader.rollback()
        raise
