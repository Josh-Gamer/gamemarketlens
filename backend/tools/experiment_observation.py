"""Freshness and bounded recovery for one independent, memory-only review.

There is no authority to open material, renew a worker, sign or send here.
Only the independent metadata reader publishes evidence after rollback.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from math import ceil, isfinite
from threading import Lock
from time import monotonic, monotonic_ns, sleep
from typing import Never

_SECOND = 1_000_000_000
_MAX_REVIEW = 900 * _SECOND


def valid_driver_tag(value: object) -> bool:
    """Driver tags can be negative even when pg_backend_pid() is positive."""
    return type(value) is int and -(1 << 31) <= value < (1 << 31) and value != 0


def _floor_ns(seconds: float) -> int:
    """Round a legacy deadline inward without rounding a float product up."""
    numerator, denominator = seconds.as_integer_ratio()
    return numerator * _SECOND // denominator


def _seconds_sample(value: float) -> tuple[float, int]:
    if type(value) not in (int, float) or not isfinite(value):
        raise Stopped("Invalid observation clock.")
    return value, _floor_ns(value)


def _ns_sample(value: int) -> tuple[float, int]:
    if type(value) is not int:
        raise Stopped("Invalid observation clock.")
    return value / _SECOND, value


# Latest transaction start within a single 100-second observer connection.
READER_START_LIMIT = 82


@dataclass(frozen=True, slots=True)
class Intervals:
    # Seven round trips per complete read. Two sequential reads at 962 ms
    # plus 250 ms take 13.718 s. Keep the tighter confirmation fence separate.
    refresh: float = 0.25
    rotate: float = 26
    freshness: float = 15
    ceiling: float = 30
    recover: float = 40
    connect: float = 15
    handoff: float = 26
    statement: float = 10
    transaction: float = 70
    reserve: float = 90

    def __post_init__(self) -> None:
        for value, bound in (
            (self.refresh, 1),
            (self.rotate, 40),
            (self.freshness, 15),
            (self.ceiling, 30),
            (self.recover, 40),
            (self.reserve, 900),
            (self.connect, 30),
            (self.handoff, 40),
            (self.statement, 10),
            (self.transaction, 70),
        ):
            if type(value) not in (int, float) or not 0 < value <= bound:
                raise ValueError("Invalid observation interval.")
        if (
            self.reserve < 90
            or self.refresh >= self.freshness
            or self.rotate < 25
            or self.ceiling < self.freshness
            or self.connect >= self.handoff
            or self.statement >= self.transaction
            or self.rotate + self.handoff + self.ceiling > READER_START_LIMIT
        ):
            raise ValueError("Insufficient review margin.")

    def measured(self, samples: list[float]) -> float:
        if min(samples) < 0.35 * self.freshness:
            return self.freshness
        target = ceil(2 * max(samples) + self.refresh + 4)
        return min(self.ceiling, max(self.freshness, target))


@dataclass(frozen=True, slots=True, repr=False)
class Basis:
    """Independent commitments. Lease includes original fence, worker and tip.

    Rights must bind the revocation history, not just the current enabled bit.
    Ledger includes original settlements, pending work and the single-read mark.
    """

    task: str
    lease: str
    material: str
    rights: str
    ledger: str

    def __post_init__(self) -> None:
        for key in (self.task, self.lease, self.material, self.rights, self.ledger):
            if (
                type(key) is not str
                or len(key) != 64
                or not set(key) <= set("0123456789abcdef")
                or key == "0" * 64
            ):
                raise ValueError("Incomplete observation binding.")


class Stopped(PermissionError):
    """Irreversible for this in-memory review."""


class Paused(Exception):
    """Only the UI may handle this by hiding the existing material."""


@dataclass(frozen=True, slots=True)
class Probe:
    reader: int
    started: float
    generation: int
    reconcile: bool


@dataclass(frozen=True, slots=True, repr=False)
class Startup:
    """Timing only. The independently verified initial read must follow both."""

    basis: Basis
    first: float
    second: float
    finished: float
    _ticks: tuple[int, int, int] | None = None

    @classmethod
    def from_ns(cls, basis: Basis, first: int, second: int, finished: int) -> Startup:
        return cls(
            basis,
            first / _SECOND,
            second / _SECOND,
            finished / _SECOND,
            (first, second, finished),
        )

    def select(self, expected: Basis, start: float, policy: Intervals) -> float:
        return self.select_ns(expected, _seconds_sample(start)[1], policy)

    def select_ns(self, expected: Basis, start_ns: int, policy: Intervals) -> float:
        times = (self.first, self.second, self.finished)
        if self.basis != expected or not all(isfinite(t) for t in times):
            raise Stopped("Invalid startup observation.")
        if self._ticks is None:
            first, second, finished = map(_floor_ns, times)
        else:
            first, second, finished = self._ticks
            if any(type(n) is not int for n in self._ticks) or times != tuple(
                n / _SECOND for n in self._ticks
            ):
                raise Stopped("Invalid startup timing.")
        limit = _floor_ns(policy.freshness)
        if (
            type(start_ns) is not int
            or not first < second < finished <= start_ns
            or start_ns - finished >= limit
        ):
            raise Stopped("Invalid startup observation.")
        spans = (second - first, finished - second)
        if max(spans) >= limit:
            raise Stopped("Late startup observation.")
        return policy.measured([span / _SECOND for span in spans])


@dataclass(frozen=True, slots=True)
class Statistics:
    pauses: int
    resumes: int
    stale: int
    longest_gap_ms: int
    slowest_read_ms: int
    expired: int
    disconnected: int
    unavailable: int


class ReviewWatch:
    """Keep a hard deadline through loss, rotation and a same-process handoff.

    Both the UI and an independent watchdog call check. The watchdog must
    terminate a process that cannot acknowledge hiding the window. A recovery
    requires a new, unshared, full metadata check begun after masking. It
    cannot reuse any response that was already in flight.
    """

    def __init__(
        self,
        expected: Basis,
        *,
        start: float,
        deadline: float,
        eligible: Callable[[], None],
        clock: Callable[[], float] = monotonic,
        policy: Intervals = Intervals(),
        startup: Startup | None = None,
    ):
        # A sum crossing a binary exponent can subtract back to >900 seconds.
        # Accept the legacy sum, but cap its actual duration in integer time.
        if (
            type(start) not in (int, float)
            or type(deadline) not in (int, float)
            or not isfinite(start)
            or not isfinite(deadline)
            or deadline > start + 900
        ):
            raise ValueError("Invalid review scope.")
        start_ns = _floor_ns(start)
        self._initialize(
            expected,
            start,
            start_ns,
            min(_floor_ns(deadline), start_ns + _MAX_REVIEW),
            lambda: _seconds_sample(clock()),
            eligible,
            policy,
            startup,
        )

    @classmethod
    def from_ns(
        cls,
        expected: Basis,
        *,
        start_ns: int,
        deadline_ns: int,
        eligible: Callable[[], None],
        clock_ns: Callable[[], int] = monotonic_ns,
        policy: Intervals = Intervals(),
        startup: Startup | None = None,
    ) -> ReviewWatch:
        """Use the original pre-read instant, including the formal read's cost."""
        if type(start_ns) is not int or type(deadline_ns) is not int or start_ns < 0:
            raise ValueError("Invalid review scope.")
        watch = cls.__new__(cls)
        watch._initialize(
            expected,
            start_ns / _SECOND,
            start_ns,
            deadline_ns,
            lambda: _ns_sample(clock_ns()),
            eligible,
            policy,
            startup,
        )
        return watch

    def _initialize(
        self,
        expected: Basis,
        start: float,
        start_ns: int,
        deadline_ns: int,
        clock: Callable[[], tuple[float, int]],
        eligible: Callable[[], None],
        policy: Intervals,
        startup: Startup | None,
    ) -> None:
        if type(expected) is not Basis or type(policy) is not Intervals:
            raise ValueError("Invalid review scope.")
        self._reserve_ns = -_floor_ns(-policy.reserve)
        if not self._reserve_ns < deadline_ns - start_ns <= _MAX_REVIEW:
            raise ValueError("Invalid review scope.")
        self._lock = Lock()
        self._clock = clock
        self._eligible = eligible
        self.policy = policy
        self._expected = expected
        self._last = start
        self._last_ns = start_ns
        self._stop_ns = deadline_ns - self._reserve_ns
        # All internal instants use original nanosecond ticks. Keep seconds
        # only for the public probe, adaptive interval policy and statistics.
        self._point_ns = start_ns
        self._valid = policy.freshness
        self._reads: list[float] = []
        self._gaps: list[float] = []
        self._calibrated = self._valid
        self._next_drop_ns = start_ns
        self._causes = {"expiry": 0, "wire": 0, "handoff": 0}
        self._paused: int | None = None
        self._hidden = False
        self._generation = 0
        self._finished = False
        self._readers: set[int] = set()
        self._retired: set[int] = set()
        self._ready: set[int] = set()
        self._published: dict[int, int] = {}
        self._masked_at: int | None = None
        self._notice: int | None = None
        self._pending: dict[int, tuple[Probe, int]] = {}
        self._stale = self._resumes = 0
        self._gap = self._duration = 0.0
        if startup is not None:
            if type(startup) is not Startup:
                raise Stopped("Invalid startup evidence.")
            self._valid = startup.select_ns(expected, start_ns, policy)
            self._last, self._last_ns = self._clock()
            if not 0 <= self._last_ns - start_ns < _floor_ns(policy.freshness):
                raise Stopped("Initial observation arrived late.")
        self.check()

    def _deny(self) -> Never:
        self._finished = True
        raise Stopped("Observation no longer approved.")

    def _pause(self, since: int, cause: str) -> None:
        if self._paused is None:
            self._causes[cause] += 1
            # Save only the calibration from previously accepted readings.
            # Reconciliation must itself pass at the normal, shorter limit.
            self._calibrated = self._valid
            self._gaps.clear()
            self._paused = since
            self._generation += 1
            self._hidden = False
            self._notice = self._last_ns
            self._masked_at = None
            self._reads.clear()
            self._valid = self.policy.freshness
            self._ready.clear()
            self._published.clear()

    def _time(self) -> int:
        try:
            now, tick = self._clock()
        except Stopped:
            self._deny()
        if (
            self._finished
            or now < self._last
            or not self._last_ns <= tick < self._stop_ns
        ):
            self._deny()
        self._last, self._last_ns = now, tick
        expiry = self._point_ns + _floor_ns(self._valid)
        if tick >= expiry:
            self._pause(expiry, "expiry")
        if self._paused is not None and tick - self._paused >= _floor_ns(
            self.policy.recover
        ):
            self._deny()
        return tick

    def _verify(self) -> None:
        # Never hold the state lock across local authorization or disk I/O.
        try:
            self._eligible()
        except BaseException:
            self.stop()
            raise Stopped("Review rights are no longer confirmed.") from None

    def shorten(self, deadline: float) -> None:
        if type(deadline) not in (int, float) or not isfinite(deadline):
            with self._lock:
                self._deny()
        self.shorten_ns(_floor_ns(deadline))

    def shorten_ns(self, deadline_ns: int) -> None:
        with self._lock:
            if type(deadline_ns) is not int:
                self._deny()
            self._stop_ns = min(self._stop_ns, deadline_ns - self._reserve_ns)
            self._time()

    @property
    def reserve_ns(self) -> int:
        return self._reserve_ns

    def remaining_ns(
        self, *, require_active: bool = False, until_ns: int | None = None
    ) -> int:
        """Sample both limits once. A final UI sample must require activity."""
        self._verify()
        with self._lock:
            tick = self._time()
            if require_active and self._paused is not None:
                raise Paused
            stop = self._stop_ns
            if until_ns is not None:
                if type(until_ns) is not int:
                    self._deny()
                stop = min(stop, until_ns - self._reserve_ns)
            return stop - tick

    def check(self) -> None:
        self.remaining_ns(require_active=True)

    def _check_mask(self) -> int:
        # Caller holds the state lock. A late acknowledgement between two
        # watchdog ticks must not revive a missed hiding deadline.
        now = self._time()
        if (
            self._paused is not None
            and not self._hidden
            and (self._notice is None or now - self._notice >= _SECOND // 2)
        ):
            self._deny()
        return now

    def masked(self) -> None:
        with self._lock:
            now = self._check_mask()
            if self._paused is not None and not self._hidden:
                self._masked_at = now
                self._hidden = True

    def supervise(self) -> None:
        """Run outside the Tk event loop. No access to the screen or content."""
        try:
            self.check()
        except Paused:
            with self._lock:
                self._check_mask()

    def wait_hidden(self) -> None:
        """Only between screens, with no visible content or pending confirmation."""
        while True:
            try:
                self.check()
                return
            except Paused:
                self.masked()
                sleep(0.05)

    def opening(self) -> int:
        """Take the epoch before opening a new connection, never after."""
        self._verify()
        with self._lock:
            self._time()
            if self._paused is not None and not self._hidden:
                raise Paused
            return self._generation

    def open(self, reader: int, epoch: int) -> None:
        """One ordinal per new, independently authenticated read-only wire."""
        self._verify()
        with self._lock:
            self._time()
            if type(reader) is not int or reader < 0 or reader in self._readers:
                self._deny()
            self._readers.add(reader)
            if epoch == self._generation and (self._paused is None or self._hidden):
                self._ready.add(reader)

    def begin(self, reader: int) -> Probe:
        self._verify()
        with self._lock:
            now = self._time()
            if (
                reader not in self._readers
                or reader in self._retired
                or reader in self._pending
            ):
                self._deny()
            if reader not in self._ready:
                raise Paused
            token = Probe(
                reader, self._last, self._generation, self._paused is not None
            )
            self._pending[reader] = (token, now)
            return token

    def _adapt(self, now: int, elapsed: int) -> None:
        # Use accepted probes only. Gap includes scheduling, connection overlap
        # and the time to validate and roll back the next complete observation.
        self._reads = [*self._reads[-4:], elapsed / _SECOND]
        self._gaps = [*self._gaps[-4:], (now - self._point_ns) / _SECOND]
        base = self.policy.freshness
        if len(self._reads) >= 3 and min(self._reads[-3:]) >= 0.35 * base:
            self._valid = max(self._valid, self.policy.measured(self._reads[-3:]))
        elif (
            self._valid > base
            and len(self._reads) == 5
            and max(self._reads) < 0.35 * base
            and now >= self._next_drop_ns
        ):
            # Leave room for recent jitter. Never grow from a lone outlier.
            peak = max(self._gaps)
            cushion = ceil(peak + 2 + min(4, peak - min(self._gaps)))
            target = max(base, self._valid - 3, cushion)
            if target < self._valid:
                self._valid = target
                self._next_drop_ns = now + 5 * _SECOND

    def lifetime(self) -> float:
        with self._lock:
            return self._valid

    def publish(self, token: Probe, result: Basis) -> bool:
        """Publish only a verified, rolled-back read. Never refresh at return."""
        self._verify()
        with self._lock:
            now = self._time()
            pending = self._pending.pop(token.reader, None)
            if (
                type(result) is not Basis
                or result != self._expected
                or pending is None
                or pending[0] is not token
            ):
                self._deny()
            # Never reconstruct the original instant from Probe.started.
            started = pending[1]
            elapsed = now - started
            self._duration = max(self._duration, elapsed / _SECOND)
            self._gap = max(self._gap, (now - self._point_ns) / _SECOND)
            valid_ns = _floor_ns(self._valid)
            if (
                token.generation != self._generation
                or elapsed >= valid_ns
                or started < self._point_ns
            ):
                self._stale += 1
                return False
            # A later calibration must never revive an expired witness.
            self._published = {
                key: point
                for key, point in self._published.items()
                if key not in self._retired and now - point < valid_ns
            }
            if self._paused is not None:
                if (
                    not self._hidden
                    or not token.reconcile
                    or self._masked_at is None
                    or started < self._masked_at
                ):
                    return False
                self._ready = {token.reader}
                self._paused = None
                self._resumes += 1
                self._generation += 1
                # No elapsed gap or late response contributes to the limit.
                # Hold the last proven margin on the NEW reading for 30 s.
                self._valid = self._calibrated
                self._next_drop_ns = now + 30 * _SECOND
            elif started > self._point_ns:
                self._adapt(now, elapsed)
            self._point_ns = started
            self._published[token.reader] = started
            return True

    def disconnect(self, reader: int) -> None:
        """A confirmed transient read failure. Discard that wire permanently."""
        with self._lock:
            now = self._time()
            if reader not in self._readers or reader in self._retired:
                self._deny()
            self._retired.add(reader)
            self._pending.pop(reader, None)
            if reader in self._ready:
                self._pause(now, "wire")

    def lost(self, epoch: int) -> None:
        """A wire could not be opened. A prior epoch cannot invalidate a new one."""
        with self._lock:
            now = self._time()
            if epoch == self._generation:
                self._pause(now, "handoff")

    def retire(self, reader: int, *, unstarted: Probe | None = None) -> None:
        """An idle rotation can discard only its own unpublished reservation."""
        if unstarted is not None:
            self._verify()
        with self._lock:
            now = self._time()
            pending = self._pending.get(reader)
            if (
                reader not in self._readers
                or reader in self._retired
                or (pending[0] if pending else None) is not unstarted
            ):
                self._deny()
            self._pending.pop(reader, None)
            self._retired.add(reader)
            if unstarted is not None and not self._other_witnesses(reader):
                self._pause(now, "handoff")

    def _other_witnesses(self, reader: int) -> int:
        _, now = self._clock()
        valid_ns = _floor_ns(self._valid)
        return sum(
            key != reader
            and key in self._ready
            and key not in self._retired
            and 0 <= now - observed < valid_ns
            for key, observed in self._published.items()
        )

    def status(self, reader: int) -> tuple[int, str]:
        with self._lock:
            if self._finished:
                state = "stopped"
            elif self._paused is None:
                state = "observing"
            else:
                state = "masked" if self._hidden else "mask_required"
            return self._other_witnesses(reader), state

    def restart_needed(self) -> bool:
        """A gap must be reconciled on a new connection after UI suspension."""
        with self._lock:
            self._time()
            return self._paused is not None and self._hidden

    def note(self) -> tuple[int, int, int, int]:
        """Last snapshot tick, elapsed age and remaining gaps, in ms."""
        with self._lock:
            _, tick = self._clock()
            age_ns = tick - self._point_ns
            return (
                round(self._point_ns / 1_000_000),
                round(age_ns / 1_000_000),
                (_floor_ns(self._valid) - age_ns) // 1_000_000,
                (self._stop_ns + self._reserve_ns - tick) // 1_000_000,
            )

    def stop(self) -> None:
        with self._lock:
            self._finished = True

    def statistics(self) -> Statistics:
        with self._lock:
            return Statistics(
                self._generation - self._resumes,
                self._resumes,
                self._stale,
                round(self._gap * 1000),
                round(self._duration * 1000),
                self._causes["expiry"],
                self._causes["wire"],
                self._causes["handoff"],
            )
