"""Independent read-only monitoring. No path to capture, signature or dispatch."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from threading import Event, Lock, Thread
from time import monotonic
from typing import Literal

from tools.database_diagnostics import Outcome, Stage, diagnose
from tools.experiment_observation import (
    READER_START_LIMIT,
    Basis,
    Paused,
    Probe,
    ReviewWatch,
    Stopped,
)

Phase = Literal[
    "connect", "authorize", "transaction", "query", "rollback", "publish", "close"
]


@dataclass(frozen=True, slots=True, repr=False)
class Reading:
    basis: Basis
    backend: int
    driver: int
    checked: bool
    rolled_back: bool


@dataclass(frozen=True, slots=True)
class Sample:
    """All times are milliseconds on the local monotonic axis."""

    ordinal: int
    epoch: int
    phase: Phase
    outcome: str
    state: str
    scheduled_late: int
    handoff: int
    timings: tuple[tuple[Phase, int], ...]
    freshness: tuple[int, int, int, int]
    attempts: int
    effective_ms: int
    rotation_remaining_ms: int
    transaction_state: str
    other_witnesses: int
    protection: str
    fault: str


class Meter:
    def __init__(self, clock: Callable[[], float], scheduled: float):
        self.clock = clock
        self.began = self.entered = clock()
        self.late = self.began - scheduled
        self.phase: Phase = "connect"
        self.parts: list[tuple[Phase, int]] = []
        self.transaction_state = "unverified"
        self.fault = "none"
        self.guarded = False

    def enter(self, phase: Phase) -> None:
        self.parts.append((self.phase, self.elapsed()))
        self.phase, self.entered = phase, self.clock()

    def elapsed(self) -> int:
        return round((self.clock() - self.entered) * 1000)

    def rotating_out(self) -> bool:
        age = self.clock() - self.began
        if not 0 <= age < 98:
            raise Stopped("Observer scope not confirmed.")
        return age >= READER_START_LIMIT


@dataclass(frozen=True, slots=True)
class IdleRotation:
    """Proved idle after the final eligibility check, before transaction start."""

    probe: Probe


Read = Callable[[Probe, Meter], Reading | IdleRotation]
Factory = Callable[[int, Meter], AbstractContextManager[Read]]


def failure(error: Exception, phase: Phase) -> tuple[Outcome, str, bool]:
    stage = Stage.CONNECT if phase == "connect" else Stage.READ
    outcome, code = diagnose(error, stage)
    possible = (
        outcome in (Outcome.TIMEOUT, Outcome.WAKE, Outcome.TLS_TIMEOUT)
        or outcome is Outcome.DISCONNECT
        and code in ("-", "08003", "08006")
        or outcome is Outcome.NETWORK
        and type(error) is ConnectionRefusedError
        or phase in ("transaction", "query")
        and outcome in (Outcome.STATEMENT, Outcome.LOCK)
    )
    return outcome, code, possible and phase not in ("publish", "close")


class Refresh:
    """Rotate early, reject stale wires, and reconcile only from a new reader.

    The caller supplies a dedicated, authenticated metadata-only connection per
    ordinal. It must verify the actual server backend inside the transaction,
    the original scope and history, and complete rollback before returning.
    """

    def __init__(
        self,
        watch: ReviewWatch,
        factory: Factory,
        report: Callable[[Sample], None],
        *,
        clock: Callable[[], float] = monotonic,
    ):
        self.watch, self.factory, self.report = watch, factory, report
        self.clock = clock
        self.halt = Event()
        self.failed = Event()
        self._lock = Lock()
        self._active: dict[int, tuple[int, int]] = {}
        self._attempts = 0
        self._next = self.clock()
        self._busy = False
        self._retry = 0.0
        self._backoff = 0.25

    def _validate(self, n: int, value: Reading) -> None:
        if (
            type(value) is not Reading
            or type(value.driver) is not int
            or type(value.backend) is not int
            or not value.driver
            or value.backend <= 0
            or value.checked is not True
            or value.rolled_back is not True
        ):
            raise Stopped
        with self._lock:
            pair = value.backend, value.driver
            for reader, (pid, driver) in self._active.items():
                if reader == n:
                    if pair != (pid, driver):
                        raise Stopped
                elif pid == value.backend or driver == value.driver:
                    raise Stopped
            self._active[n] = pair

    def _sample(
        self, n: int, epoch: int, meter: Meter, result: str, code: str = "-"
    ) -> None:
        others, state = self.watch.status(n)
        age = round((self.clock() - meter.began) * 1000)
        self.report(
            Sample(
                n,
                epoch,
                meter.phase,
                result,
                code,
                round(meter.late * 1000),
                age,
                (*meter.parts, (meter.phase, meter.elapsed())),
                self.watch.note(),
                self._attempts,
                round(self.watch.lifetime() * 1000),
                READER_START_LIMIT * 1000 - age,
                meter.transaction_state,
                others,
                state,
                meter.fault,
            )
        )

    def _stop(self) -> None:
        self.watch.stop()
        self.failed.set()
        self.halt.set()

    def serve(self, n: int, scheduled: float, *, recovery: bool) -> None:
        """A reader never reconnects in place. Every retry gets a new audit."""
        meter = Meter(self.clock, scheduled)
        epoch = -1
        registered = False
        first = True
        policy = self.watch.policy
        try:
            epoch = self.watch.opening()
            with self.factory(n, meter) as read:
                self.watch.open(n, epoch)
                registered = True
                while not self.halt.is_set():
                    if first and self.clock() - meter.began >= policy.handoff:
                        self.watch.lost(epoch)
                        self._sample(n, epoch, meter, "late_connection")
                        break
                    # An age crossing during sleep still needs the same live
                    # eligibility and wire checks as one during preparation.
                    if meter.rotating_out() and not meter.guarded:
                        self.watch.disconnect(n)
                        registered = False
                        self._sample(n, epoch, meter, "unverified_rotation")
                        break
                    probe = self.watch.begin(n)
                    meter.transaction_state = "unverified"
                    meter.enter("transaction")
                    try:
                        value = read(probe, meter)
                        if isinstance(value, IdleRotation):
                            if (
                                first
                                or value.probe is not probe
                                or meter.phase != "authorize"
                                or meter.transaction_state != "idle"
                                or not meter.rotating_out()
                            ):
                                raise Stopped("Invalid idle handoff.")
                            self.watch.retire(n, unstarted=probe)
                            registered = False
                            self._sample(n, epoch, meter, "idle_rotation")
                            break
                        self._validate(n, value)
                    except Exception as exc:
                        # Fail closed before __exit__ can block on cleanup.
                        # A concurrent wire cannot hide a known loss.
                        if failure(exc, meter.phase)[2]:
                            self.watch.disconnect(n)
                            registered = False
                        else:
                            self._stop()
                        raise
                    meter.enter("publish")
                    if first and self.clock() - meter.began >= policy.handoff:
                        self.watch.disconnect(n)
                        registered = False
                        self._sample(n, epoch, meter, "late_handoff")
                        break
                    accepted = self.watch.publish(probe, value.basis)
                    self._sample(n, epoch, meter, "valid" if accepted else "ignored")
                    if accepted:
                        first = False
                        with self._lock:
                            self._backoff = 0.25
                            if recovery:
                                recovery = self._busy = False
                                self._next = meter.began + policy.rotate
                    if not accepted and probe.reconcile:
                        break
                    meter.enter("close")
                    next_tick = self.clock() + policy.refresh
                    try:
                        if self.halt.wait(policy.refresh):
                            break
                    except InterruptedError:
                        # Only a scheduler interruption after a completed read.
                        # Pause before cleanup, reconcile on a new wire.
                        if not accepted or meter.transaction_state != "rolled_back":
                            raise
                        self.watch.disconnect(n)
                        registered = False
                        meter.fault = "wait_interrupted"
                        self._sample(n, epoch, meter, "monitor_interrupted")
                        break
                    meter.late = self.clock() - next_tick
                    meter.parts.clear()
                    meter.entered = self.clock()
                meter.enter("close")
        except Paused:
            self._sample(n, epoch, meter, "superseded")
        except Exception as exc:
            outcome, code, transient = failure(exc, meter.phase)
            if not transient:
                self._stop()
                meter.fault = (
                    "authority_or_integrity"
                    if isinstance(exc, (PermissionError, Stopped))
                    else "unclassified"
                )
            elif registered:
                self.watch.disconnect(n)
                registered = False
            elif epoch >= 0:
                self.watch.lost(epoch)
            if transient:
                meter.fault = "transient_read"
            self._sample(n, epoch, meter, outcome.value, code)
        finally:
            if registered and not self.failed.is_set():
                self.watch.retire(n)
            with self._lock:
                self._active.pop(n, None)
                if recovery:
                    self._busy = False
                    self._retry = self.clock() + self._backoff
                    self._backoff = min(self._backoff * 2, 2.0)

    def _worker(self, ordinal: int, scheduled: float, recovery: bool) -> None:
        try:
            self.serve(ordinal, scheduled, recovery=recovery)
        except BaseException:
            self._stop()

    def run(self) -> None:
        active: list[Thread] = []
        ordinal = 0
        try:
            while not self.halt.is_set():
                active = [t for t in active if t.is_alive()]
                recovery = self.watch.restart_needed()
                tick = self.clock()
                with self._lock:
                    due = self._retry if recovery else self._next
                    # At most three concurrent 100-second Owner scopes.
                    if tick >= due and len(active) < 3 and not self._busy:
                        if recovery:
                            self._attempts += 1
                            self._busy = True
                        else:
                            self._next = tick + self.watch.policy.rotate
                        reader = Thread(
                            target=self._worker,
                            args=(ordinal, due or tick, recovery),
                            daemon=True,
                        )
                        active.append(reader)
                        reader.start()
                        ordinal += 1
                self.halt.wait(0.05)
        except BaseException:
            self._stop()
        finally:
            for reader in active:
                reader.join()

    @contextmanager
    def running(self) -> Iterator[None]:
        runner = Thread(target=self.run, daemon=True)
        runner.start()
        try:
            yield
        finally:
            self.halt.set()
            runner.join()
        if self.failed.is_set():
            raise Stopped("Independent observer failed.")
        self.watch.check()
