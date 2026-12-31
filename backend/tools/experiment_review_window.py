"""Preflight an independent observer *before* inviting a source collection.

There is no business trigger, authorization, retry or clock extension here.
The caller opens a dedicated audited read-only scope for each observer. Never
park an old snapshot. Each probe re-enters that scope on the same physical
connection and rechecks live eligibility before inspecting metadata.
"""

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from math import ceil, isfinite
from threading import Event
from time import monotonic, sleep
from typing import TYPE_CHECKING

from psycopg.pq import TransactionStatus
from sqlalchemy import Connection

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.joint_contract import ACQUISITION_SECONDS
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    TRANSFER_ACQUISITION_SECONDS,
)
from game_market_intel.services.experiment_reference_gate import REFERENCE_TTL
from tools.experiment_observation import READER_START_LIMIT, valid_driver_tag
from tools.experiment_source_timing import (
    PENDING_MARGIN,
    SourceInvitation,
    SourceObserver,
    check_pin,
)
from tools.experiment_source_timing import SOURCE_REVIEW_MARGIN as SOURCE_REVIEW_MARGIN
from tools.experiment_source_timing import lease_seconds as lease_seconds

if TYPE_CHECKING:
    from tools.experiment_source_probe import SourceProbe


def source_snapshot(
    observed: datetime,
    until: datetime,
    checked: datetime,
    deadline: datetime,
    *,
    previous: tuple[datetime, datetime] | None = None,
) -> datetime:
    """Gate each independent read after matching its task, authority and ledger."""
    for stamp in (observed, until, checked, deadline):
        require_utc(stamp)
    if not observed <= checked < until <= observed + REFERENCE_TTL:
        raise TimeoutError("Invalid independent source snapshot.")
    if previous is not None:
        start, end = previous
        require_utc(start)
        require_utc(end)
        if (
            not start < observed <= checked < end <= start + REFERENCE_TTL
            or start.date() != observed.date()
        ):
            raise TimeoutError("No continuous source snapshot.")
    limit = min(deadline, until)
    if checked + SOURCE_REVIEW_MARGIN >= limit:
        raise TimeoutError("Insufficient source review time.")
    return limit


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
    # This helper covers drafts and legacy collections. New source probes
    # budget renewal and relay setup in SourceObserver.schedule.
    lease_margin = lease_seconds(draft=draft, lookup_lease=False) - 10.232 - poll - sign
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
            or not valid_driver_tag(reader.backend)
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
    limit = lease_seconds(draft=True, lookup_lease=False)
    if work + 16 >= limit or handoff_seconds >= 42:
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
    lease_scope: str | None = field(default=None, repr=False)

    def require(
        self,
        *,
        draft: bool,
        deadline: datetime,
        lookup_lease: bool,
        acquisition_seconds: int = ACQUISITION_SECONDS,
        lease_check: "SourceProbe | None" = None,
    ) -> None:
        for stamp in (self.observed, self.lease, deadline):
            require_utc(stamp)
        if self.first is not None:
            require_utc(self.first)
        limit = lease_seconds(
            draft=draft, lookup_lease=lookup_lease, lease_check=lease_check
        )
        if (
            lease_check is not None
            and lease_check.adaptive_lease is True
            and (
                self.lease_scope != lease_check.scope
                or self.lease > lease_check.ticket.deadline
                or self.first is None
                or self.first < lease_check.baseline
            )
        ):
            raise PermissionError("Different adaptive lease observation.")
        margin = timedelta(seconds=16) if draft else SOURCE_REVIEW_MARGIN
        if (
            (self.first is None) != draft
            or acquisition_seconds
            not in (ACQUISITION_SECONDS, TRANSFER_ACQUISITION_SECONDS)
            or (lookup_lease and acquisition_seconds != TRANSFER_ACQUISITION_SECONDS)
            or self.lease > self.observed + timedelta(seconds=limit)
            or self.observed + margin >= min(self.lease, deadline)
        ):
            raise TimeoutError("Insufficient verified lease or review time.")
        if self.first is not None:
            # Leave time for independent readback and application consumption
            # after the endorsement. The database checks the real cutoff again.
            end = self.first + timedelta(seconds=acquisition_seconds)
            if self.first > self.observed or self.observed + PENDING_MARGIN >= end:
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
    if isinstance(ready, SourceObserver):
        raise PermissionError("Use the source verification handoff.")
    return _poll(
        reader,
        draft=draft,
        deadline=deadline,
        authorized_until=authorized_until,
        current=current,
        resume=resume,
        eligible=eligible,
        now=now,
        observe=observe,
        ready=ready,
        acquisition_seconds=acquisition_seconds,
    )


@dataclass(frozen=True, repr=False)
class PollReader:
    """A separate Owner session for metadata only. The caller owns cleanup."""

    connection: Connection
    started: float
    authorized_until: datetime
    resume: Callable[[], None]


def _poll(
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
    ready: Callable[[datetime], None] | DraftObserver | SourceObserver,
    acquisition_seconds: int,
    relay: Callable[[], PollReader] | None = None,
    lease_check: "SourceProbe | None" = None,
) -> Pending:
    require_utc(deadline)
    require_utc(authorized_until)
    wire = reader.connection.driver_connection
    reserve = timedelta(seconds=16) if draft else SOURCE_REVIEW_MARGIN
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
        source = isinstance(ready, SourceObserver)
        if isinstance(ready, SourceObserver):
            if (
                draft
                or acquisition_seconds != TRANSFER_ACQUISITION_SECONDS
                or ready.lookup_retry != (relay is not None)
            ):
                raise PermissionError("Unexpected observation scope.")
            tick = monotonic()
            # Deduct clock round trip and rollback before offering a trigger.
            timing = ready.schedule(
                tick=tick,
                now=start + timedelta(seconds=tick - mark),
                deadline=deadline,
                authorized_until=authorized_until,
            )
            wait = timing.poll_until - start
        else:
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
            if not draft or wire is None or not valid_driver_tag(wire.info.backend_pid):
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
        elif isinstance(ready, SourceObserver):
            if wire is None:
                raise PermissionError("No source reader.")
            backend = wire.info.backend_pid
            latest = mark + (timing.trigger_before - start).total_seconds()

            def check() -> None:
                same(False)
                if monotonic() >= latest:
                    raise TimeoutError("Expired source trigger.")

            lag_time = timedelta(seconds=sampled - mark)
            signalled_at = monotonic()
            if latest - signalled_at - lag_time.total_seconds() <= 4:
                raise TimeoutError("Insufficient time to acknowledge readiness.")
            conservative = replace(
                timing,
                trigger_before=timing.trigger_before - lag_time,
                poll_until=timing.poll_until - lag_time,
                warm_at=(
                    timing.warm_at + timedelta(seconds=signalled_at - tick)
                    if timing.warm_at is not None
                    else None
                ),
            )
            invitation = SourceInvitation(
                ready.scope, backend, conservative, finished, check, signalled_at
            )
            ready.signal(invitation)
            if not invitation.claimed:
                raise PermissionError("Unconfirmed source observer.")
        else:
            ready(until)
        # Leave a full probe and cleanup interval before the first cutoff.
        rotation = cutoff = stop
        if relay is not None and isinstance(ready, SourceObserver):
            cutoff = min(
                stop,
                ready.started + READER_START_LIMIT,
                mark + (authorized_until - start).total_seconds() - 7,
            )
            rotation = cutoff - timing.poll_seconds - 7
        while monotonic() < stop:
            same(False)
            if monotonic() >= stop:
                break
            if relay is not None and monotonic() >= rotation:
                if wire is None:
                    raise PermissionError("Missing initial reader.")
                original = wire.info.backend_pid
                if monotonic() >= cutoff:
                    raise TimeoutError("Source reader already expired.")
                other = relay()
                relay = None
                reader = other.connection
                resume = other.resume
                wire = reader.connection.driver_connection
                same(True)
                require_utc(other.authorized_until)
                if (
                    wire is None
                    or wire.info.backend_pid == original
                    or not tick <= other.started <= monotonic() < cutoff
                    or stop > other.started + READER_START_LIMIT
                    or other.authorized_until < start + wait + timedelta(seconds=7)
                ):
                    raise PermissionError("Invalid source observer handoff.")
                eligible()
                same(True)
                reset_snapshot()
                if monotonic() >= cutoff:
                    raise TimeoutError("Late source observer handoff.")
                cutoff = stop
                continue
            resume()
            same(True)
            if source and monotonic() >= cutoff:
                raise TimeoutError("Source reader expired at resume.")
            eligible()
            if source:
                same(True)
                if monotonic() >= cutoff:
                    raise TimeoutError("Source eligibility check was late.")
            result = observe()
            same(True)
            if source and monotonic() >= cutoff:
                raise TimeoutError("Late observation.")
            if result is not None:
                if not start <= result.observed < start + wait or monotonic() >= stop:
                    raise TimeoutError("Late observation.")
                # Include the return trip and any checks after the DB sample.
                end = start + timedelta(seconds=monotonic() - mark)
                recent = Pending(
                    max(end, result.observed),
                    result.lease,
                    result.first,
                    result.lease_scope,
                )
                for point in (result, recent):
                    point.require(
                        draft=draft,
                        deadline=(
                            deadline if source else min(deadline, authorized_until)
                        ),
                        acquisition_seconds=acquisition_seconds,
                        lookup_lease=isinstance(ready, SourceObserver)
                        and ready.lookup_lease,
                        lease_check=lease_check,
                    )
                if source:
                    # No data transaction, signature or authority is passed to
                    # the formal review. Return a pointer after verified rollback.
                    reset_snapshot()
                    same(False)
                    if monotonic() >= cutoff:
                        raise TimeoutError("Source observation expired at handoff.")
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
        # Observers cannot publish after the polling scope closes.
        finished.set()


@dataclass(frozen=True, repr=False)
class SourcePoint:
    # Digest of the immutable scope, phase, ticket, head, generation, worker
    # and proposal (including inventory). Never include a local observation time.
    scope: str
    binding: str
    point: Pending
    lookup_lease: bool = False
    strategy: bool = False

    def __post_init__(self) -> None:
        check_pin(self.scope)
        check_pin(self.binding)
        if self.point.first is None:
            raise PermissionError("Missing source observation time.")

    def matches(self, observer: SourceObserver) -> bool:
        return (
            self.scope == observer.scope
            and self.lookup_lease is observer.lookup_lease
            and self.strategy is observer.strategy
        )


type FreshReader = tuple[Connection, datetime] | tuple[Connection, datetime, float]


@contextmanager
def source_review(
    reader: Connection,
    *,
    observer: SourceObserver,
    deadline: datetime,
    authorized_until: datetime,
    current: Callable[[], None],
    resume: Callable[[], None],
    eligible: Callable[[Connection], None],
    clock: Callable[[Connection], datetime],
    observe: Callable[[Connection], SourcePoint | None],
    fresh: Callable[[], AbstractContextManager[FreshReader]],
    relay: Callable[[], PollReader] | None = None,
    lease_check: "SourceProbe | None" = None,
) -> Iterator[Connection]:
    """Locate an unsigned proposal, then re-read it under a new Owner scope.

    The caller supplies the pre-trigger baseline and independently audited
    connections. Only the second, newly verified transaction may be used
    by the existing dual-read, final-lease and single-write procedure.
    """
    # Check both ends before _poll can signal readiness. In particular an
    # omitted observer flag must not send a new probe down the old path.
    from tools.experiment_source_probe import SourceProbe

    owner = getattr(observe, "__self__", None)
    if (
        observer.lookup_lease
        or lease_check is not None
        or isinstance(owner, SourceProbe)
        and owner.lookup_lease
    ):
        if lease_check is None or lease_check.catalog is None:
            raise PermissionError("Source review missing lease preflight.")
        if observe != lease_check.observe:
            raise PermissionError("Source review probe differs from preflight.")
        lease_check.preflight(observer, catalog=lease_check.catalog)
    found: SourcePoint | None = None
    invitation: SourceInvitation | None = None
    wire = reader.connection.driver_connection

    if wire is None or wire.closed or wire.broken:
        raise PermissionError("Missing source reader.")
    original_tag = wire.info.backend_pid
    if not valid_driver_tag(original_tag):
        raise PermissionError("Invalid source reader.")

    def signal(item: SourceInvitation) -> None:
        nonlocal invitation
        if not valid_driver_tag(item.backend) or item.backend != original_tag:
            raise PermissionError("Source reader changed.")
        invitation = item
        observer.signal(item)

    active = reader
    seen = {original_tag}

    def switch() -> PollReader:
        nonlocal active
        if relay is None:
            raise PermissionError("No independent poll relay.")
        next_poll = relay()
        active = next_poll.connection
        driver = active.connection.driver_connection
        if driver is None:
            raise PermissionError("Missing poll reader.")
        tag = driver.info.backend_pid
        if not valid_driver_tag(tag) or tag in seen:
            raise PermissionError("Repeated or invalid poll reader.")
        seen.add(tag)
        return next_poll

    def probe() -> Pending | None:
        nonlocal found
        found = observe(active)
        if found is not None and not found.matches(observer):
            raise PermissionError("Different source scope.")
        return None if found is None else found.point

    noticed = _poll(
        reader,
        draft=False,
        deadline=deadline,
        authorized_until=authorized_until,
        current=current,
        resume=resume,
        eligible=lambda: eligible(active),
        now=lambda: clock(active),
        observe=probe,
        relay=switch if relay is not None else None,
        ready=replace(observer, signal=signal),
        acquisition_seconds=TRANSFER_ACQUISITION_SECONDS,
        lease_check=lease_check,
    )
    if invitation is None or found is None or noticed.first is None:
        raise PermissionError("Incomplete source observation.")
    timing = invitation.timing
    timing.require(
        noticed.observed,
        first=noticed.first,
        lease=noticed.lease,
        deadline=deadline,
        refreshed=False,
    )
    current()
    with fresh() as verifier:
        if (len(verifier) == 3) != observer.strategy:
            raise PermissionError("Unexpected source verification mode.")
        next_reader, until = verifier[:2]
        require_utc(until)
        began = verifier[2] if len(verifier) == 3 else None
        if observer.strategy and (
            began is None
            or type(began) not in (float, int)
            or not invitation.signalled_at <= began <= monotonic()
            or monotonic() >= began + READER_START_LIMIT
        ):
            raise PermissionError("Expired or unrelated source reader.")
        other = next_reader.connection.driver_connection
        if (
            other is None
            or wire is other
            or not valid_driver_tag(other.info.backend_pid)
            or other.info.backend_pid in seen
            or next_reader is active
            or next_reader is reader
        ):
            raise PermissionError("A separate verification reader is required.")

        def validate() -> None:
            current()
            if other is None:
                raise PermissionError("Missing verification connection.")
            if (
                next_reader.closed
                or next_reader.invalidated
                or not next_reader.in_transaction()
                or next_reader.in_nested_transaction()
                or other.closed
                or other.broken
                or other.autocommit
                or other.info.transaction_status is not TransactionStatus.INTRANS
                or next_reader.connection.driver_connection is not other
            ):
                raise PermissionError("Independent verification unavailable.")

        def checked_time() -> datetime:
            mark = monotonic()
            sample = clock(next_reader)
            require_utc(sample)
            validate()
            at = sample + timedelta(seconds=monotonic() - mark)
            reserve = plan.reader_seconds
            if at + timedelta(seconds=reserve) >= until or (
                began is not None and monotonic() + reserve >= began + 100
            ):
                raise TimeoutError("Insufficient fresh reader time.")
            plan.require(
                at,
                first=first,
                lease=noticed.lease,
                deadline=deadline,
                refreshed=True,
            )
            return sample

        plan = timing
        first = noticed.first
        validate()
        eligible(next_reader)
        validate()
        before = checked_time()
        again = observe(next_reader)
        if (
            again is None
            or not again.matches(observer)
            or again.binding != found.binding
            or again.point.first != noticed.first
            or again.point.lease != noticed.lease
            or again.point.observed < max(found.point.observed, before)
        ):
            raise PermissionError("Different source proposal or lease.")
        again.point.require(
            draft=False,
            deadline=min(deadline, until),
            acquisition_seconds=TRANSFER_ACQUISITION_SECONDS,
            lookup_lease=observer.lookup_lease,
            lease_check=lease_check,
        )
        if checked_time() < again.point.observed:
            raise TimeoutError("Unconfirmed verification time.")
        yield next_reader
