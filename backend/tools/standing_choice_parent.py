"""Explicit assembly inside the sole standing custody parent. No launcher.

The host preapproves the installation, account, project origin and deadlines.
It supplies local live authority, the original login, independent deployment
and ledger readbacks, and the existing withdrawal signal. No discovery,
configuration change, enrollment, observation or scheduling occurs here.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import Future
from contextlib import suppress
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from os import getpid
from threading import Event, Lock, Thread
from time import monotonic
from typing import Never
from uuid import UUID

from game_market_intel.api import bff_choice_wire as wire
from game_market_intel.api.bff_choice_presence import Presence, Reading, Refused
from game_market_intel.api.bff_standing_audit import AuditReceipt
from game_market_intel.daily_product_usage import require_utc
from game_market_intel.storage.postgresql.standing_history import Interval, Unsettled

from . import standing_choice_client as local
from .standing_choice import WitnessedChoice
from .standing_control import Intent
from .standing_handoff import ChoiceHold
from .standing_inventory import _pin
from .standing_schedule import Cycle
from .standing_tasks import Eligibility, ProfileChoices, Task


@dataclass(frozen=True, slots=True, repr=False)
class Readback:
    """Current independent host observations, never synthesized by the parent."""

    receipt: str
    reviewed: str
    login: str
    ledger: Interval

    def __reduce__(self) -> Never:
        raise TypeError("Local evidence only.")


def _sample() -> float | None:
    with suppress(Exception):
        return monotonic()
    return None


def _delta(end: float | None, start: float | None) -> int | None:
    if end is None or start is None:
        return None
    return round((end - start) * 1_000_000)


class ChoiceParent:
    """A single public binding survives changes of worker, never parent loss."""

    def __init__(
        self,
        config: local.Configuration,
        *,
        approved: Callable[[local.Configuration], bool],
        stopped: Future[None],
        now: Callable[[], datetime],
        authorize: local.Authorization,
        live: Callable[[UUID], bool],
        readback: Callable[[UUID], Readback | None],
        timing: local.Timing | None = None,
    ) -> None:
        if not all(callable(f) for f in (live, readback, authorize)):
            raise Unsettled()
        self._pid = getpid()
        self._config = config
        self._approved = approved
        self._stopped = stopped
        self._now = now
        self._live = live
        self._readback = readback
        self._switch = Lock()
        self._binding = Lock()
        self._closed = Event()
        self._presence_slot = Lock()
        self._confirmations: dict[int, tuple[object, ...]] = {}
        self._holder: UUID | None = None
        self._identity: tuple[str, str] | None = None
        self._hold: ChoiceHold | None = None

        def task(
            cfg: local.Configuration, n: int, challenge: str, parent: UUID
        ) -> datetime:
            holder = self._holder
            if holder is None or not self._permitted(holder):
                raise Unsettled()
            end = authorize(cfg, n, challenge, parent)
            if not self._permitted(holder):
                raise Unsettled()
            return end

        # Presence is inert until the first acknowledgement. Check its inputs
        # before creating a client that owns a private key and a process slot.
        try:
            self._presence = Presence(
                config.binding.window.starts, config.until, now, self.close
            )
        except Exception:
            raise Unsettled() from None
        self._client = local.ChoiceClient(
            config,
            approved=approved,
            stopped=stopped,
            now=now,
            authorize=task,
            transport=local.post_once,
            timing=timing,
        )
        try:
            stopped.add_done_callback(lambda _: self.close())
            self._plan = wire.commitment(config.binding)
            self._expected = wire.boot_receipt(
                config.origin,
                self._client.public_bytes_raw().hex(),
                self._plan,
                config.binding.boot,
            )
            return
        except Exception:
            self.close()
        raise Unsettled()

    def __reduce__(self) -> Never:
        raise TypeError("Transient parent only.")

    def _parent(self) -> None:
        if getpid() != self._pid:
            raise Unsettled()

    @property
    def failure(self) -> local.ChoiceFailure | None:
        """One sanitized first cause, available even after parent cleanup."""
        self._parent()
        return self._client.failure

    @property
    def closed(self) -> bool:
        self._parent()
        # After the second selection only the bounded supervision channel
        # remains. The host closes it immediately after independent readback.
        return self._client.closed and (self._hold is None or self._hold.closed)

    def close(self) -> None:
        """The host also calls this at final verification or shutdown."""
        self._parent()
        self._closed.set()
        self._presence.close()
        self._client.close()
        if self._hold is not None:
            self._hold.close()

    def public_binding(self) -> tuple[str, str]:
        """Only the public key and installation commitment, before first bind."""
        self._parent()
        if self._closed.is_set() or self._hold is not None:
            raise Unsettled()
        return self._client.public_bytes_raw().hex(), self._plan

    def check(self, *, supervisor_alive: bool) -> bool:
        """Observe either complete worker binding, never a partial transfer."""
        self._parent()
        if supervisor_alive is not True:
            self.close()
            return False
        with self._switch:
            return self._check_supervisor()

    def _check_supervisor(self) -> bool:
        try:
            if not self._closed.is_set() and not self._stopped.done():
                holder = self._holder
                if holder is None:
                    # Before deployment, the client owns approval and expiry.
                    self._client.public_bytes_raw()
                    return not self._stopped.done() and not self._closed.is_set()
                if self._permitted(holder):
                    return True
        except Exception:
            pass
        self.close()
        return False

    def _permitted(self, holder: UUID) -> bool:
        return (
            self._current(holder)
            and not self._client.closed
            and self._presence.active()
        )

    def _current(self, holder: UUID) -> bool:
        if (
            getpid() != self._pid
            or self._closed.is_set()
            or self._stopped.done()
            or self._holder != holder
            or self._hold is None
            or self._hold.closed
            or self._live(holder) is not True
            or self._approved(self._config) is not True
        ):
            return False
        now = self._now()
        require_utc(now)
        return (
            self._config.binding.window.starts <= now < self._config.until
            and self._holder == holder
            and not self._closed.is_set()
            and not self._stopped.done()
        )

    def _check(
        self, cycle: Cycle, holder: UUID, view: Interval | None = None
    ) -> Readback:
        if not self._current(holder):
            raise Unsettled()
        observed = self._readback(holder)
        if (
            type(observed) is not Readback
            or type(observed.receipt) is not str
            or observed.receipt != self._expected
            or not _pin(observed.login)
            or not _pin(observed.reviewed)
            or observed.reviewed != cycle.reviewed
            or type(observed.ledger) is not Interval
            or observed.ledger.withdrawn
            or observed.ledger.stopped
            or view is not None
            and view != observed.ledger
            or self._identity is not None
            and self._identity != (observed.reviewed, observed.login)
            or wire.commitment(cycle.watch.binding) != self._plan
            or not self._current(holder)
        ):
            raise Unsettled()
        return observed

    def _acquire_switch(self, previous: UUID | None) -> None:
        # Only one successor may wait for an in-flight ledger check. No
        # network operation or change of holder occurs while waiting.
        if not self._binding.acquire(blocking=False):
            raise Unsettled()
        try:
            if self._switch.acquire(blocking=False):
                return
            if previous is None or self._holder != previous or self._closed.is_set():
                raise Unsettled()
            trace = local._Attempt("bind", "handover_wait", self._client._record)
            with trace.before_cleanup():
                now = self._now()
                require_utc(now)
                start = monotonic()
                stop = min(
                    self._client._end,
                    start + self._config.timeout_seconds,
                    start + (self._config.until - now).total_seconds(),
                )
                trace.started, trace.stop = start, stop
                acquired = stop > start and self._switch.acquire(timeout=stop - start)
                trace.decision = monotonic()
                if not acquired or trace.decision >= stop:
                    if acquired:
                        self._switch.release()
                    raise TimeoutError()
        except TimeoutError:
            self._closed.set()
            self._binding.release()
            self.close()
            raise Unsettled() from None
        except BaseException:
            self._binding.release()
            raise

    def bind(
        self,
        cycle: Cycle,
        *,
        holder: UUID,
        audit: Callable[[Task], AuditReceipt | None],
        eligibility: Eligibility,
        previous: UUID | None = None,
        retired: Callable[[UUID], bool] | None = None,
    ) -> Cycle:
        """Bind once per worker. A successor must prove its predecessor retired."""
        self._parent()
        self._acquire_switch(previous)
        try:
            # A late competing claim must not invalidate the actual successor.
            if self._holder != previous or self._closed.is_set():
                raise Unsettled()
            if previous is not None and not self._presence.active():
                self.close()
                raise Unsettled()
            trace = local._Attempt("bind", "scope", self._client._record)
            try:
                cfg = self._config
                if (
                    type(cycle) is not Cycle
                    or type(holder) is not UUID
                    or not holder.int
                    or cycle.admission.binding != cfg.binding
                    or cycle.watch.binding != cfg.binding
                    or isinstance(cycle.allowed, ProfileChoices)
                    or not callable(cycle.allowed)
                    or self._stopped.done()
                    or self._approved(cfg) is not True
                    or self._live(holder) is not True
                ):
                    raise Unsettled()
                trace.stage = "custody"
                if self._hold is None:
                    if retired is not None or self._client.closed:
                        raise Unsettled()
                    self._hold = ChoiceHold(
                        cfg.binding,
                        holder=holder,
                        until=cfg.until,
                        stopped=self._stopped,
                        now=self._now,
                        live=self._live,
                        receive=self._client.receive,
                    )
                else:
                    if type(previous) is not UUID or retired is None:
                        raise Unsettled()
                    self._hold.transfer(previous, holder, retired=retired)
                self._holder = holder
                trace.stage = "readback"
                observed = self._check(cycle, holder)
                trace.stage = "activity"
                cycle.admission.activity(
                    cycle.previous,
                    cycle.opening,
                    observed.ledger,
                    observed.reviewed,
                    self._now(),
                )
                self._identity = observed.reviewed, observed.login
                trace.stage = "profiles"
                guarded = self._guard(cycle, holder, observed.login)
                bound = guarded.bind_profiles(
                    audit=audit,
                    client=self._selection(holder, self._hold, observed.login),
                    eligibility=eligibility,
                )
                if previous is None:
                    trace.stage, trace.write = "presence", "unknown"
                    self._start_presence(cycle)
                trace.stage = "permit"
                if not self._permitted(holder):
                    raise Unsettled()
                return bound
            except Exception as exc:
                trace.failed(exc)
                self.close()
            raise Unsettled()
        finally:
            self._switch.release()
            self._binding.release()

    def _confirm(
        self,
        signal: tuple[int, datetime, datetime],
        authorized: Callable[[], bool],
        trace: local._Attempt,
    ) -> None:
        # HTTP has returned. Its last socket deadline cannot describe the
        # following authority read or a newly armed presence timer.
        trace.stop = trace.left = None
        trace.stage = "accept"
        seq, issued, until = signal
        reading = Reading()
        prior: datetime | None = None
        previous: float | None = None
        if seq > 1:
            with suppress(Exception):
                prior = self._presence._until
                previous = self._presence._stop
        started = _sample()
        accepted: float | None = None
        phase, rule = "accept", "other"
        try:
            self._presence.accept(*signal, reading=reading)
            accepted = _sample()
            trace.stage = phase = "recheck"
            rule = "raised"
            if not authorized() or self._closed.is_set():
                rule = "inactive"
                raise Unsettled()
            phase, rule = "confirmed", "ok"
        except Refused as exc:
            if (
                phase == "accept"
                and type(exc.rule) is str
                and exc.rule
                in (
                    "timer_expired",
                    "closed",
                    "sequence",
                    "window",
                    "age",
                    "prior_lease",
                    "interval",
                )
            ):
                rule = exc.rule
            raise
        finally:
            with suppress(Exception):
                finished = _sample()
                complete = phase != "accept"
                point = accepted if complete else finished
                signed = issued + timedelta(seconds=local.SIGNED_SECONDS)
                utc = min(signed, until, prior if prior is not None else until)
                utc_us = None
                if (
                    reading.number == seq
                    and reading.age_us is not None
                    and (seq == 1 or prior is not None)
                ):
                    utc_us = (utc - issued) // timedelta(
                        microseconds=1
                    ) - reading.age_us
                edge = "none"
                stop = None
                if complete:
                    lease = self._presence._stop
                    end = self._client._end
                    edge = "process" if end <= lease else "lease"
                    stop = min(end, lease)
                if 1 <= seq <= 1080:
                    self._confirmations.setdefault(
                        seq,
                        (
                            phase,
                            rule,
                            _delta(point, started),
                            utc_us,
                            _delta(previous, point),
                            _delta(finished, accepted),
                            edge,
                            _delta(stop, finished),
                        ),
                    )

    def _start_presence(self, cycle: Cycle) -> None:
        """One supervisor per approved boot. The host supplies current local checks."""
        self._parent()
        if not self._presence_slot.acquire(blocking=False):
            raise Unsettled()

        def current() -> bool:
            holder = self._holder
            if holder is None or self._identity is None:
                return False
            self._check(cycle, holder)
            return True

        def renewed() -> bool:
            # Snapshot one complete worker binding per check. The signature
            # belongs to the original parent, never to a replaceable worker.
            with self._switch:
                return self._presence.active() and current()

        def send(authorized: Callable[[], bool]) -> None:
            trace = local._Attempt("presence", "authorize", self._client._record)
            with trace.before_cleanup():
                if self._closed.is_set() or self._stopped.done():
                    raise Unsettled()
                signal = self._client.heartbeat(authorized, _trace=trace)
                self._confirm(signal, authorized, trace)

        def watch() -> None:
            try:
                while not self._closed.wait(self._client.next_signal_delay()):
                    # Do not hold the transfer lock during network I/O.
                    send(renewed)
            except Exception as exc:
                # send records its own first cause. Scheduling can fail earlier.
                local._Attempt("presence", "schedule", self._client._record).failed(exc)
                self.close()

        try:
            if cycle.watch.binding != self._config.binding:
                raise Unsettled()
            # First bind owns the switch until the first verified response.
            send(current)
            Thread(target=watch, daemon=True).start()
            return
        except Exception:
            self.close()
        raise Unsettled()

    def _reject(self, holder: UUID) -> None:
        # A superseded worker can be returning from a blocked authority check.
        if self._switch.acquire(blocking=False):
            try:
                if self._holder == holder:
                    self.close()
            finally:
                self._switch.release()

    def _guard(self, cycle: Cycle, holder: UUID, login: str) -> Cycle:
        def permitted(intent: Intent, view: Interval) -> bool:
            if getpid() != self._pid or self._holder != holder:
                return False
            try:
                if (
                    intent.login == login
                    and self._permitted(holder)
                    and cycle.allowed(intent, view) is True
                ):
                    self._check(cycle, holder, view)
                    if self._permitted(holder):
                        return True
            except Exception:
                pass
            self._reject(holder)
            return False

        return replace(cycle, allowed=permitted)

    def _selection(
        self, holder: UUID, hold: ChoiceHold, login: str
    ) -> Callable[[Task, Task], WitnessedChoice | None]:
        read = hold.client(holder)

        def select(name: Task, profile: Task) -> WitnessedChoice | None:
            if getpid() != self._pid or self._holder != holder:
                return None
            try:
                if name.login == profile.login == login and self._permitted(holder):
                    value = read(name, profile)
                    if value is not None and self._permitted(holder):
                        return value
            except Exception:
                pass
            self._reject(holder)
            return None

        return select
