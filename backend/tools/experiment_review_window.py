"""Preflight an independent observer *before* inviting a source collection.

There is no business trigger, authorization, retry or clock extension here.
The caller opens a dedicated audited read-only scope for each observer. Never
park an old snapshot. Each probe re-enters that scope on the same physical
connection and rechecks live eligibility before inspecting metadata.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import ceil, isfinite
from threading import Event
from time import monotonic, sleep

from psycopg.pq import TransactionStatus
from sqlalchemy import Connection

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.joint_contract import ACQUISITION_SECONDS
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    TRANSFER_ACQUISITION_SECONDS,
)
from game_market_intel.storage.postgresql.acquisition_upgrade import (
    ACQUISITION_LEASE_SECONDS,
)


def lease_seconds(*, draft: bool) -> int:
    return 60 if draft else ACQUISITION_LEASE_SECONDS


def runway(
    rtt: float,
    setup: float,
    remaining: float,
    draft: bool,
    *,
    acquisition_seconds: int = ACQUISITION_SECONDS,
) -> tuple[float, float, float, float, float]:
    """A2 transfer pre-dispatch estimates in seconds, never an authority.

    Assume a missed poll, both independent reads, operator verification,
    commit, fresh readback and a handoff before the application seals.
    The previous proposal took 10.232s of its lease and 16.771s of the
    source window. Guard both budgets and recheck actual deadlines later.
    """
    if (
        not all(isfinite(value) for value in (rtt, setup, remaining))
        or not 0 < rtt <= 1
        or not 0 <= setup < 100
        or not 0 < remaining <= 100
        or acquisition_seconds
        not in (ACQUISITION_SECONDS, TRANSFER_ACQUISITION_SECONDS)
    ):
        raise TimeoutError("Unverified observation budget.")
    delay = max(0.321, rtt)
    poll = 1 + 15 * delay
    sign = max(35.0, 105 * delay + 4)
    lease_margin = lease_seconds(draft=draft) - 10.232 - poll - sign
    readback = 15 * delay + 2
    seal_margin = (
        acquisition_seconds - 20 - poll - sign - readback - max(22, setup) - 17
    )
    if draft:
        if remaining < 29 or setup > 34 or poll >= 8:
            raise TimeoutError("Insufficient time for draft observation.")
    elif (
        remaining < 36
        or lease_margin <= 2
        or seal_margin <= 2
        or setup + 20 + poll + sign + readback >= 100
    ):
        raise TimeoutError("Insufficient time for independent confirmation.")
    return poll, sign, lease_margin, readback, seal_margin


@dataclass(frozen=True, repr=False)
class DraftTiming:
    """An idle reader's timing sample, never a lease or approval."""

    scope: str
    backend: int
    until: datetime
    stop: float
    rtt: float
    finished: Event


@dataclass(frozen=True, repr=False)
class DraftObserver:
    """Supply a shared task/head pin, local setup origin and measured round trip."""

    scope: str
    started: float
    rtt: Callable[[], float]
    signal: Callable[[DraftTiming], None]


def draft_launch_before(
    readers: tuple[DraftTiming, ...],
    *,
    scope: str,
    current: Callable[[], None],
    now: Callable[[], datetime],
    worker_seconds: float,
    handoff_seconds: float,
) -> datetime:
    """Intersect both live observations before announcing the trigger cutoff.

    Budget through the stored answer, then allow for a missed probe. Round
    the measured 25.122620s up to 26s. Allow at least the tested 3s handoff
    and keep the existing 4s launch margin. Supply larger measured budgets
    when needed. This estimate never authorizes reading or dispatch.
    """
    if (
        len(readers) != 2
        or len(scope) != 64
        or scope == "0" * 64
        or not set(scope) <= set("0123456789abcdef")
        or readers[0].backend == readers[1].backend
        or not isfinite(worker_seconds)
        or not isfinite(handoff_seconds)
        or min(worker_seconds, handoff_seconds) < 0
    ):
        raise PermissionError("Unverified draft timing inputs.")
    for reader in readers:
        require_utc(reader.until)
        if (
            reader.scope != scope
            or type(reader.backend) is not int
            or reader.backend <= 0
            or not isfinite(reader.stop)
            or not 0 < reader.rtt <= 1
            or 1 + 15 * reader.rtt >= 8
        ):
            raise PermissionError("Different draft observer.")
    current()
    at = now()
    require_utc(at)
    current()
    if any(reader.finished.is_set() for reader in readers):
        raise PermissionError("Draft observation already ended.")
    tick = monotonic()
    seconds = min(
        min(reader.stop - tick, (reader.until - at).total_seconds())
        for reader in readers
    )
    # If the answer arrives immediately after a sample, that sample's
    # return trip precedes the one-second sleep and the next 15 trips.
    delay = max(0.321, *(reader.rtt for reader in readers))
    work = max(26.0, worker_seconds) + 1 + 16 * delay
    if work + 16 >= lease_seconds(draft=True) or handoff_seconds >= 42:
        raise TimeoutError("Insufficient time for both draft observers.")
    # Compare at timestamp precision. A fractional microsecond cannot buy
    # a launch at the exact four-second boundary.
    reserve = ceil((work + max(3.0, handoff_seconds)) * 1_000_000)
    left = int(seconds * 1_000_000) - reserve
    if not 4_000_000 < left <= 42_000_000:
        raise TimeoutError("Insufficient time for both draft observers.")
    return at + timedelta(microseconds=left)


@dataclass(frozen=True)
class Pending:
    """Real snapshot timestamps, independent of controller estimates."""

    observed: datetime
    lease: datetime
    first: datetime | None

    def require(
        self,
        *,
        draft: bool,
        deadline: datetime,
        acquisition_seconds: int = ACQUISITION_SECONDS,
    ) -> None:
        for stamp in (self.observed, self.lease, deadline):
            require_utc(stamp)
        if (
            (self.first is None) != draft
            or acquisition_seconds
            not in (ACQUISITION_SECONDS, TRANSFER_ACQUISITION_SECONDS)
            or self.lease
            > self.observed + timedelta(seconds=lease_seconds(draft=draft))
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
            ) >= self.first + timedelta(seconds=acquisition_seconds):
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
    ready: Callable[[datetime], None] | DraftObserver,
    acquisition_seconds: int = ACQUISITION_SECONDS,
) -> Pending:
    """Signal once after setup. Leave the successful snapshot with its owner."""
    require_utc(deadline)
    require_utc(authorized_until)
    wire = reader.connection.driver_connection
    reserve = timedelta(seconds=16 if draft else 35)
    finished = Event()
    rollback_started = False

    def reset_snapshot() -> None:
        nonlocal rollback_started
        rollback_started = True
        reader.rollback()
        rollback_started = False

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
        sampled = monotonic()
        require_utc(start)
        reset_snapshot()
        same(False)
        wait = min(
            timedelta(seconds=42 if draft else 48),
            min(deadline, authorized_until) - start - reserve,
        )
        stop = mark + wait.total_seconds()
        if stop - monotonic() <= 25:
            raise TimeoutError("Observer did not finish setup in time.")
        # The server may have sampled UTC at the very end of now(). Never
        # advertise that initial round trip as extra time on the local clock.
        until = start + timedelta(seconds=stop - sampled)
        if isinstance(ready, DraftObserver):
            if not draft or wire is None:
                raise PermissionError("Draft timing requires a draft reader.")
            lag = ready.rtt()
            same(False)
            tick = monotonic()
            runway(
                lag,
                tick - ready.started,
                stop - tick,
                True,
                acquisition_seconds=acquisition_seconds,
            )
            ready.signal(
                DraftTiming(
                    ready.scope, wire.info.backend_pid, until, stop, lag, finished
                )
            )
        else:
            ready(until)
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
                    point.require(
                        draft=draft,
                        deadline=min(deadline, authorized_until),
                        acquisition_seconds=acquisition_seconds,
                    )
                return recent
            reset_snapshot()
            same(False)
            sleep(min(1.0, max(0.0, stop - monotonic())))
        raise TimeoutError("No eligible checkpoint in this review.")
    except BaseException as failure:
        finished.set()
        uncertain = rollback_started
        if not uncertain:
            try:
                if not reader.closed and reader.in_transaction():
                    reader.rollback()
            except Exception:
                uncertain = True
        if uncertain:
            # Preserve the first failure. Never publish a driver message or
            # return a connection of unknown state to the pool.
            failure.add_note("Observer rollback unconfirmed.")
            try:
                reader.invalidate()
            except Exception:
                failure.add_note("Observer connection invalidation not confirmed.")
        raise
    finally:
        finished.set()
