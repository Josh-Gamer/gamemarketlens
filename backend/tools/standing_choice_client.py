"""One receiver parent and two selections. Never replay a signal or selection.

The supervisor independently approves the project origin and installation.
Its local authorization check pins the live caller, decision, original tasks,
receipt chain and earliest cutoff. Only ChoiceHold may reuse a verified result.
"""

from __future__ import annotations

import re
import ssl
from collections.abc import Callable, Iterator
from concurrent.futures import Future
from contextlib import contextmanager, suppress
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from hashlib import sha256
from http.client import HTTPSConnection, RemoteDisconnected
from os import getpid
from threading import Lock, Timer
from time import monotonic, sleep
from typing import Never
from uuid import UUID

import certifi
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from game_market_intel.api import bff_choice_presence as presence
from game_market_intel.api import bff_choice_ready as ready
from game_market_intel.api import bff_choice_wire as wire
from game_market_intel.api.bff_session_runtime import canonical_origin
from game_market_intel.api.bff_standing_handoff import SelectionEvent
from game_market_intel.api.bff_standing_observer import Installation
from game_market_intel.daily_product_usage import require_utc
from game_market_intel.storage.postgresql.standing_history import Unsettled

from .standing_choice import WitnessedChoice

# A receiver worker may change. Its custody parent and key cannot be replaced.
_PROCESS_SLOT = Lock()
_MAX = 2048
SIGNED_SECONDS = presence.SIGNED_SECONDS
CHOICE_SECONDS = 12
PRESENCE_SECONDS = 16
READY_SECONDS = 16
# Preserve the original local scheduling cushion after the protocol minimum.
_SIGNAL_SCHEDULING_MARGIN_SECONDS = 0.5


@dataclass(frozen=True, slots=True, repr=False)
class Configuration:
    binding: Installation
    origin: str
    until: datetime
    # Existing signed exchange and parent handover limits stay independent
    # of an explicitly approved longer whole-request budget.
    timeout_seconds: float
    request_timeout_seconds: float | None = None
    presence_timeout_seconds: float | None = None
    recover_presence: bool = False
    ready_timeout_seconds: float | None = None

    @property
    def ready_seconds(self) -> float:
        """Only an explicit READY grant can enlarge this separate transport."""
        total = self.ready_timeout_seconds
        return self.request_seconds if total is None else total

    @property
    def presence_seconds(self) -> float:
        """An explicit grant may change only the whole heartbeat budget."""
        total = self.presence_timeout_seconds
        return self.request_seconds if total is None else total

    @property
    def request_seconds(self) -> float:
        total = self.request_timeout_seconds
        return self.timeout_seconds if total is None else total

    def __reduce__(self) -> Never:
        raise TypeError("Local handoff only.")


type Remaining = Callable[[], float]
type Timing = Callable[
    [int, str, int | None, str, int | None, tuple[int, ...], int | None], None
]
type Transport = Callable[[str, bytes, Remaining], bytes]
type Authorization = Callable[[Configuration, int, str, UUID], datetime]


@dataclass(frozen=True, slots=True)
class ChoiceFailure:
    """Parent-only first failure. A returned write does not prove receipt."""

    operation: str
    stage: str
    reason: str
    write: str
    status: int | None
    remaining_ms: int | None
    sequence: int | None = None
    elapsed_us: int | None = None
    remaining_us: int | None = None
    boundary: str | None = None
    proposed: int | None = None
    milestones: tuple[int, ...] = ()
    identity_us: int | None = None
    lookup: ChoiceFailure | None = None


@dataclass(slots=True, repr=False)
class _Attempt:
    operation: str
    stage: str
    record: Callable[[ChoiceFailure], None]
    write: str = "not_started"
    status: int | None = None
    stop: float | None = None
    left: float | None = None
    sequence: int | None = None
    started: float | None = None
    decision: float | None = None
    boundary: str | None = None
    proposed: int | None = None
    receipt_lost: bool = False

    # Cumulative microseconds from entry. Never change a business decision
    # if the diagnostic clock becomes unavailable.
    origin: float | None = None
    milestones: tuple[int, ...] = ()
    signing_us: int | None = None

    def mark_sign(self) -> None:
        if self.origin is not None:
            with suppress(Exception):
                self.signing_us = round((monotonic() - self.origin) * 1_000_000)

    def mark(self) -> None:
        if self.origin is not None:
            try:
                self.milestones += (round((monotonic() - self.origin) * 1_000_000),)
            except Exception:
                # Keep a contiguous prefix. Later marks must not shift stages.
                self.origin = None

    def failed(self, error: BaseException) -> None:
        # Never copy an exception, traceback or request into the receipt.
        with suppress(Exception):
            reasons = (
                (TimeoutError, "timeout"),
                (ssl.SSLError, "tls"),
                (OSError, "io"),
                (Unsettled, "unsettled"),
                (ValueError, "value"),
                (TypeError, "type"),
                (RuntimeError, "runtime"),
            )
            reason = next((s for cls, s in reasons if isinstance(error, cls)), "other")
            ms = elapsed = slack = None
            if self.stop is None and self.started is not None:
                elapsed = round((monotonic() - self.started) * 1_000_000)
            if self.stop is not None:
                at = self.decision if self.decision is not None else monotonic()
                left = self.stop - at
                if self.left is not None:
                    left = min(left, self.left)
                ms = max(0, int(left * 1000))
                if self.started is not None:
                    elapsed = round((at - self.started) * 1_000_000)
                    slack = round(left * 1_000_000)
            self.record(
                ChoiceFailure(
                    self.operation,
                    self.stage,
                    reason,
                    self.write,
                    self.status,
                    ms,
                    self.sequence,
                    elapsed,
                    slack,
                    self.boundary,
                    self.proposed if self.sequence is None else None,
                    self.milestones,
                    round(self.decision * 1_000_000)
                    if self.decision is not None
                    and self.boundary is not None
                    and self.boundary.startswith("identity_")
                    else None,
                )
            )

    @contextmanager
    def before_cleanup(self) -> Iterator[None]:
        try:
            yield
        except BaseException as exc:
            self.failed(exc)
            raise


@dataclass(frozen=True, slots=True)
class _Budget:
    remaining: Remaining
    attempt: _Attempt

    def __call__(self) -> float:
        return self.remaining()


@dataclass(frozen=True, slots=True)
class _SignalBudget(_Budget):
    next_write: float
    written: Callable[[], None]
    socket_budget: Remaining
    recover: bool

    def before_write(self) -> None:
        # A slow connection followed by a fast one can compress actual writes.
        wait = self.next_write - monotonic()
        if wait > 0:
            if wait >= self.socket_budget():
                raise Unsettled()
            sleep(wait)
        if monotonic() < self.next_write:
            raise Unsettled()


def _host(origin: str) -> str:
    if (
        not canonical_origin(origin)
        or not origin.startswith("https://")
        or ":" in origin.removeprefix("https://")
    ):
        raise Unsettled()
    return origin.removeprefix("https://")


def post_once(
    origin: str, body: bytes | Callable[[], bytes], remaining: Remaining
) -> bytes:
    """Direct HTTPS. Sign after the connection and final live authorization."""
    trace = (
        remaining.attempt
        if isinstance(remaining, _Budget)
        else _Attempt("direct", "setup", lambda _: None)
    )
    trace.stage, trace.write = "setup", "not_started"
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_verify_locations(cafile=certifi.where())
    # For a heartbeat, socket reads need the live identity and both clocks.
    # Check the full ledger before signing, before writing and on return.
    budget = (
        remaining.socket_budget if isinstance(remaining, _SignalBudget) else remaining
    )
    link = HTTPSConnection(_host(origin), timeout=budget(), context=ctx)
    link.set_debuglevel(0)
    try:
        trace.stage = "connect"
        link.connect()
        if link.sock is None:
            raise Unsettled()
        trace.mark()  # Connected.
        # DNS and TLS can outlast the original task. Recheck before writing.
        sock = link.sock
        trace.stage = "before_write"
        if isinstance(remaining, _SignalBudget):
            remaining.before_write()
        left = remaining()
        if callable(body):
            if not isinstance(remaining, _Budget):
                raise Unsettled()
            trace.stage = "sign"
            trace.mark_sign()
            body = body()
            left = budget()
        sock.settimeout(left)
        trace.mark()  # Write spacing, authority and actual frame confirmed.
        trace.stage, trace.write = "request", "attempted"
        link.request(
            "POST",
            wire.PATH,
            body=body,
            headers={
                "Content-Type": wire.MIME,
                "Accept": wire.MIME,
                "Accept-Encoding": "identity",
                "Cache-Control": "no-store",
                "Connection": "close",
            },
        )
        trace.mark()  # Request written.
        trace.stage, trace.write = "response", "returned"
        if isinstance(remaining, _SignalBudget):
            remaining.written()
        left = budget()
        response_stop = None
        if isinstance(remaining, _SignalBudget) and remaining.recover:
            # Only partition the wait if another setup of the observed cost
            # can fit. A slow dial must not starve an ordinary valid reply.
            now = monotonic()
            if trace.started is not None and now - trace.started < left / 2:
                left /= 2
                response_stop = now + left
        sock.settimeout(left)
        try:
            response = link.getresponse()
        except (ConnectionResetError, TimeoutError):
            trace.receipt_lost = True
            raise
        with response as reply, trace.before_cleanup():
            trace.mark()  # Received response headers.
            trace.stage = "headers"
            if type(reply.status) is int and 100 <= reply.status <= 599:
                trace.status = reply.status
            length = reply.getheader("Content-Length")
            if reply.status != 200:
                raise Unsettled()
            trace.stage = "encoding"
            if reply.getheader("Content-Encoding", "identity") != "identity":
                raise Unsettled()
            trace.stage = "headers"
            if (
                reply.getheader("Content-Type") != wire.MIME
                or reply.getheader("Location") is not None
                or reply.getheader("Set-Cookie") is not None
                or reply.getheader("Transfer-Encoding") is not None
                or reply.getheader("Age", "0") != "0"
                or length is None
                or re.fullmatch("[1-9][0-9]{0,3}", length) is None
                or int(length) > _MAX
            ):
                raise Unsettled()
            trace.stage = "body"
            left = budget()
            if isinstance(remaining, _SignalBudget) and remaining.recover:
                if length != "32":
                    raise Unsettled()
                if response_stop is not None:
                    left = min(left, response_stop - monotonic())
                    if left <= 0:
                        trace.receipt_lost = True
                        raise TimeoutError()
            sock.settimeout(left)
            try:
                data = reply.read(int(length))
            except (ConnectionResetError, TimeoutError):
                trace.receipt_lost = True
                raise
            if not data and isinstance(remaining, _SignalBudget) and remaining.recover:
                trace.receipt_lost = True
                raise RemoteDisconnected("")
            if len(data) != int(length):
                raise Unsettled()
            trace.stage = "response_close"
    except BaseException as exc:
        trace.failed(exc)
        with suppress(Exception):
            link.close()
        raise
    trace.stage = "close"
    link.close()
    return data


# Injected byte transports receive a complete frame at their call boundary.
_DIRECT_POST = post_once


class ChoiceClient:
    """Generate exactly once after explicit approval in the supervised parent."""

    def __init__(
        self,
        config: Configuration,
        *,
        approved: Callable[[Configuration], bool],
        stopped: Future[None],
        now: Callable[[], datetime],
        authorize: Authorization,
        transport: Transport | None = None,
        timing: Timing | None = None,
    ) -> None:
        self._pid = getpid()
        self._timing = timing
        self._lock = Lock()
        self._clock_lock = Lock()
        self._failure_lock = Lock()
        self._first: ChoiceFailure | None = None
        self._key: Ed25519PrivateKey | None = None
        self._prior: tuple[bytes, bytes] | None = None
        self._timer: Timer | None = None
        self._busy = False
        self._completed = False
        self._sequence = 0
        self._signalling = False
        self._sent: datetime | None = None
        self._confirmed_lease: tuple[datetime, float] | None = None
        self._next_ready = 1
        self._earliest = 0.0
        self._next_write = 0.0
        self._config = config
        self._approved = approved
        self._stopped = stopped
        self._now = now
        self._authorize = authorize
        try:
            if type(config) is not Configuration or not callable(transport):
                raise Unsettled()
            self._transport: Transport = transport
            self._pin = wire.commitment(config.binding)
            _host(config.origin)
            require_utc(config.until)
            window = config.binding.window
            signed = config.timeout_seconds
            if (
                window.purpose != "product"
                or not window.starts < config.until <= window.ends
                or type(signed) not in (float, int)
                or not 0 < signed <= SIGNED_SECONDS
                or type(config.request_seconds) not in (float, int)
                or not signed <= config.request_seconds <= CHOICE_SECONDS
                or type(config.presence_seconds) not in (float, int)
                or not signed <= config.presence_seconds <= PRESENCE_SECONDS
                or type(config.ready_seconds) not in (float, int)
                or not signed <= config.ready_seconds <= READY_SECONDS
                or (
                    config.ready_timeout_seconds is not None
                    and config.binding.cycle not in ready.READY_CYCLES
                )
                or type(config.recover_presence) is not bool
                or (
                    config.recover_presence
                    and config.presence_seconds != PRESENCE_SECONDS
                )
                or not callable(authorize)
                or approved(config) is not True
                or stopped.done()
            ):
                raise Unsettled()
            start = monotonic()
            self._last = now()
            require_utc(self._last)
            seconds = (config.until - self._last).total_seconds()
            self._end = start + seconds
            if seconds <= 0 or not _PROCESS_SLOT.acquire(blocking=False):
                raise Unsettled()
            self._key = Ed25519PrivateKey.generate()
            self._timer = Timer(self._end - monotonic(), self.close)
            self._timer.daemon = True
            self._timer.start()
            stopped.add_done_callback(lambda _: self.close())
            self._current()
            return
        except Exception:
            self.close()
        raise Unsettled()

    def __reduce__(self) -> Never:
        raise TypeError("Local handoff only.")

    @property
    def failure(self) -> ChoiceFailure | None:
        self._parent()
        with self._failure_lock:
            return self._first

    def _record(self, failure: ChoiceFailure) -> None:
        with self._failure_lock:
            if self._first is None:
                self._first = failure

    def _report(self, trace: _Attempt) -> None:
        # A numeric timeline of this request only. No message or identifiers.
        if self._timing is not None:
            with suppress(Exception):
                self._timing(
                    self._config.binding.cycle,
                    trace.operation,
                    trace.sequence or trace.proposed,
                    trace.stage,
                    trace.status,
                    trace.milestones,
                    trace.signing_us,
                )

    def _parent(self) -> None:
        if getpid() != self._pid:
            # An inherited lock may be held in the original process.
            self._key = self._prior = None
            raise Unsettled()

    def _erase(self) -> None:
        self._key = self._prior = None
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def close(self) -> None:
        self._parent()
        with self._lock:
            self._erase()

    @property
    def closed(self) -> bool:
        self._parent()
        with self._lock:
            return self._key is None

    def _current(self, trace: _Attempt | None = None) -> datetime:
        def deny(boundary: str) -> Never:
            if trace is not None:
                trace.boundary = boundary
                with suppress(Exception):
                    trace.decision = monotonic()
            raise Unsettled()

        self._parent()
        cfg = self._config
        # A stop also closes the key. Report the observed signal without
        # inferring why an earlier close happened.
        if self.closed:
            deny("identity_stopped" if self._stopped.done() else "identity_closed")
        if self._stopped.done():
            deny("identity_stopped")
        if self._approved(cfg) is not True:
            deny("identity_approval")
        if wire.commitment(cfg.binding) != self._pin:
            deny("identity_binding")
        # Concurrent notices and heartbeats publish samples in clock order.
        # Stop callbacks can still erase the key while the clock is sampled.
        with self._clock_lock:
            at = self._now()
            require_utc(at)
            with self._lock:
                if self._key is None:
                    deny("identity_erased")
                if at < self._last:
                    deny("identity_rollback")
                if at >= cfg.until:
                    deny("identity_expired")
                if monotonic() >= self._end:
                    deny("identity_elapsed")
                self._last = at
            return at

    def public_bytes_raw(self) -> bytes:
        try:
            self._current()
            with self._lock:
                if self._key is not None:
                    return self._key.public_key().public_bytes_raw()
        except Exception:
            self.close()
        raise Unsettled()

    def next_signal_delay(self) -> float:
        """Measure both minima from dispatch, never from the previous reply."""
        now = self._current()
        with self._lock:
            if self._key is None or self._sent is None or self._signalling:
                raise Unsettled()
            wait = max(
                0.0,
                self._earliest - monotonic(),
                (self._sent + presence.PERIOD - now).total_seconds(),
            )
            return wait + _SIGNAL_SCHEDULING_MARGIN_SECONDS

    def heartbeat(
        self,
        check: Callable[[], bool],
        *,
        _trace: _Attempt | None = None,
    ) -> tuple[int, datetime, datetime]:
        """One authorized live signal. Never repeat the write."""
        self._parent()
        trace = _trace or _Attempt("presence", "authorize", self._record)
        lost: list[ChoiceFailure] = []
        lookup: list[ChoiceFailure] = []
        query = None
        record = trace.record
        cfg = self._config
        try:
            trace.origin = trace.started = monotonic()
            request_stop = min(self._end, trace.started + cfg.presence_seconds)
            trace.stop = request_stop
            with self._lock:
                trace.proposed = self._sequence + 1
                previous = self._sent
            if check() is not True:
                raise Unsettled()
            stamp = self._current()
            end = min(cfg.until, stamp + presence.LIFE)
            # Map UTC at the check, never restart the entry clock. The first
            # authorization may have waited for the previous worker to exit.
            checked = monotonic()
            stop = min(request_stop, checked + (end - stamp).total_seconds())
            cutoff = end if previous is None else min(end, previous + presence.LIFE)
            prior = checked + (cutoff - stamp).total_seconds()
            # A tie retains the request or overall deadline at every check.
            expiry = "prior_lease" if prior < stop else "deadline"
            stop = min(stop, prior)
            trace.stage, trace.stop = "sign", stop
            trace.mark()  # Pre-sign authorization, including any transfer wait.
            with self._lock:
                if self._sent != previous or stamp >= cutoff:
                    trace.boundary = "prior_lease"
                    raise Unsettled()
                if (
                    self._key is None
                    or self._signalling
                    or not cfg.binding.window.starts <= stamp < end
                    or self._sent is not None
                    and (
                        stamp - self._sent < presence.PERIOD
                        or stamp >= self._sent + presence.LIFE
                        or monotonic() < self._earliest
                    )
                ):
                    raise Unsettled()
                self._signalling = True
                self._sequence += 1
                trace.sequence = self._sequence
                receipt = wire.boot_receipt(
                    cfg.origin,
                    self._key.public_key().public_bytes_raw().hex(),
                    self._pin,
                    cfg.binding.boot,
                )
                sequence = self._sequence

            message = b""
            lease_stop = 0.0

            def socket_budget() -> float:
                trace.boundary = "identity"
                now = self._current(trace)
                at = monotonic()
                left = min(stop - at, (cutoff - now).total_seconds())
                trace.left = left
                if left <= 0:
                    trace.decision = at
                    trace.boundary = expiry
                    raise TimeoutError()
                trace.boundary = None
                return left

            def remaining() -> float:
                trace.boundary = "authority"
                if check() is not True:
                    trace.decision = monotonic()
                    raise Unsettled()
                return socket_budget()

            trace.stage = "before_transport"
            socket_budget()

            def written() -> None:
                self._next_write = monotonic() + presence.PERIOD.total_seconds()

            budget = _SignalBudget(
                remaining,
                trace,
                self._next_write,
                written,
                socket_budget,
                cfg.recover_presence,
            )

            def issue() -> bytes:
                # Keep the original timeout and prior lease through acceptance.
                # The new lease and its ACK both use the actual wire timestamp.
                nonlocal stamp, end, message, stop, cutoff, expiry, lease_stop
                socket_budget()
                with self._lock:
                    if (
                        self._key is None
                        or self._stopped.done()
                        or self._sent != previous
                        or self._sequence != sequence
                        or message
                    ):
                        raise Unsettled()
                    stamp = self._last
                    signed = monotonic()
                    if stamp >= cutoff or signed >= stop:
                        trace.boundary = expiry
                        raise TimeoutError()
                    # Tighten the ACK budget without extending the prior lease
                    # or shortening the lifetime encoded in the new signal.
                    if signed + cfg.timeout_seconds <= stop:
                        expiry = "deadline"
                        stop = trace.stop = signed + cfg.timeout_seconds
                    cutoff = min(cutoff, stamp + timedelta(seconds=cfg.timeout_seconds))
                    end = min(cfg.until, stamp + presence.LIFE)
                    lease_stop = signed + (end - stamp).total_seconds()
                    message = presence.frame(receipt, sequence, stamp, end)
                    frame = self._key.sign(message) + message
                    self._sent = stamp
                    self._earliest = monotonic() + presence.PERIOD.total_seconds()
                    return frame

            trace.mark()  # Sequence reserved, transport starting.
            trace.stage, trace.write = "transport", "unknown"
            recovered = False
            if self._transport is _DIRECT_POST and budget.recover:
                # Defer the transport error only while checking this one ACK.
                # If recovery fails the original failure remains authoritative.
                trace.record = lost.append
                try:
                    try:
                        answer = _DIRECT_POST(cfg.origin, issue, budget)
                    except (ConnectionResetError, TimeoutError):
                        if (
                            not trace.receipt_lost
                            or trace.stage not in ("response", "body")
                            or trace.write != "returned"
                            or trace.boundary is not None
                            or not message
                        ):
                            raise
                        attempt = _Attempt(
                            "receipt",
                            "before_lookup",
                            lookup.append,
                            sequence=sequence,
                            started=monotonic(),
                            stop=stop,
                        )
                        query = attempt
                        remaining()
                        attempt.stage = "setup"
                        question = presence.lookup(message)

                        def lookup_remaining(*, full: bool = False) -> float:
                            try:
                                return remaining() if full else socket_budget()
                            finally:
                                # Preserve a tighter UTC limit before transport
                                # cleanup records a monotonic-only observation.
                                attempt.left = trace.left
                                attempt.decision = trace.decision
                                attempt.boundary = trace.boundary

                        def sign_lookup() -> bytes:
                            lookup_remaining(full=True)
                            with self._lock:
                                if (
                                    self._key is None
                                    or self._stopped.done()
                                    or self._sequence != sequence
                                    or self._sent != stamp
                                ):
                                    raise Unsettled()
                                return self._key.sign(question) + question

                        answer = _DIRECT_POST(
                            cfg.origin, sign_lookup, _Budget(lookup_remaining, query)
                        )
                        query.stage = "acknowledgement"
                        if answer != presence.acknowledgement(message):
                            raise Unsettled()
                        recovered = True
                        trace.status = query.status
                finally:
                    trace.record = record
            elif self._transport is _DIRECT_POST:
                answer = _DIRECT_POST(cfg.origin, issue, budget)
            else:
                answer = self._transport(cfg.origin, issue(), budget)
            trace.mark()  # Transport returned.
            trace.stage = "after_transport"
            remaining()
            trace.mark()  # Fresh readback after transport.
            trace.stage = "acknowledgement"
            if answer != presence.acknowledgement(message):
                raise Unsettled()
            trace.stage = "accept"
            verified = self._now()
            require_utc(verified)
            with self._lock:
                if self._key is None or self._stopped.done() or verified < stamp:
                    raise Unsettled()
                at = monotonic()
                if at >= stop or verified >= cutoff:
                    trace.decision = at
                    trace.left = min(stop - at, (cutoff - verified).total_seconds())
                    trace.boundary = expiry
                    raise TimeoutError()
                # A concurrent ready notice cannot borrow an unconfirmed renewal.
                self._signalling = False
                self._confirmed_lease = end, lease_stop
            trace.stage = "accepted_recovered" if recovered else "accepted"
            return self._sequence, stamp, end
        except BaseException as exc:
            if lost:
                first = lost[0]
                if query is not None:
                    if not lookup:
                        if recovered:
                            query.stage = trace.stage
                        query.left, query.decision = trace.left, trace.decision
                        query.failed(exc)
                    if lookup:
                        detail = replace(lookup[0], boundary=trace.boundary)
                        first = replace(first, lookup=detail)
                record(first)
            trace.failed(exc)
            self.close()
            if not isinstance(exc, Exception):
                raise
        finally:
            self._report(trace)
        raise Unsettled()

    def notify_ready(
        self, receipt: str, step: int, until: datetime, live: Callable[[], bool]
    ) -> tuple[float, datetime]:
        """Return the original monotonic and UTC limits only after a verified ACK."""
        self._parent()
        trace = _Attempt("ready", "authorize", self._record)
        cfg = self._config
        try:
            trace.started = trace.origin = monotonic()
            end = trace.stop = min(self._end, trace.started + cfg.ready_seconds)
            require_utc(until)
            if (
                type(step) is not int
                or step not in (1, 4)
                or type(receipt) is not str
                or cfg.binding.cycle not in ready.READY_CYCLES
            ):
                raise Unsettled()
            trace.sequence = step
            with self._lock:
                # Do not hold a lock during authorization or network I/O.
                if (
                    self._key is None
                    or self._confirmed_lease is None
                    or self._busy
                    or self._completed
                    or self._next_ready != step
                    or (self._prior is None) != (step == 1)
                    or receipt
                    != wire.boot_receipt(
                        cfg.origin,
                        self._key.public_key().public_bytes_raw().hex(),
                        self._pin,
                        cfg.binding.boot,
                    )
                ):
                    raise Unsettled()
                self._next_ready = 0
                lease, limit = self._confirmed_lease
            cutoff = min(until, cfg.until, lease)
            end = trace.stop = min(end, limit)
            message = b""

            def remaining() -> float:
                nonlocal end
                trace.boundary = "identity"
                now = self._current(trace)
                at = monotonic()
                # A stalled UTC clock must not reissue the remaining interval.
                end = trace.stop = min(end, at + (cutoff - now).total_seconds())
                left = end - at
                trace.left = left
                if left <= 0:
                    trace.decision = at
                    trace.boundary = "deadline"
                    raise TimeoutError()
                trace.boundary = None
                return left

            def authorize() -> None:
                trace.boundary = "authority"
                if live() is not True:
                    trace.decision = monotonic()
                    raise Unsettled()
                remaining()

            def issue() -> bytes:
                nonlocal cutoff, end, message
                authorize()
                with self._lock:
                    issued = self._last
                    signed = monotonic()
                    if (
                        self._key is None
                        or self._stopped.done()
                        or self._busy
                        or self._completed
                        or (self._prior is None) != (step == 1)
                        or message
                        or not cfg.binding.window.starts <= issued < cutoff
                        or signed >= end
                    ):
                        raise Unsettled()
                    end = trace.stop = min(end, signed + cfg.timeout_seconds)
                    cutoff = min(
                        cutoff,
                        issued + timedelta(seconds=cfg.timeout_seconds),
                        issued + timedelta(microseconds=int((end - signed) * 1e6)),
                    )
                    message = ready.message(receipt, step, issued, cutoff)
                    return self._key.sign(message) + message

            authorize()
            trace.mark()
            budget = _Budget(remaining, trace)
            trace.stage, trace.write = "transport", "unknown"
            if self._transport is _DIRECT_POST:
                answer = _DIRECT_POST(cfg.origin, issue, budget)
            else:
                frame = issue()
                remaining()
                answer = self._transport(cfg.origin, frame, budget)
            trace.mark()
            trace.stage = "acknowledgement"
            if (
                not message
                or type(answer) is not bytes
                or answer != ready.acknowledgement(message)
            ):
                raise Unsettled()
            trace.stage = "after_transport"
            authorize()
            trace.mark()
            with self._lock:
                if (
                    self._key is None
                    or self._stopped.done()
                    or self._last >= cutoff
                    or monotonic() >= end
                ):
                    raise Unsettled()
                if step == 1:
                    self._next_ready = 4
                trace.stage = "accepted"
            return end, cutoff
        except BaseException as exc:
            trace.failed(exc)
            self.close()
            if not isinstance(exc, Exception):
                raise
        finally:
            self._report(trace)
        raise Unsettled()

    def receive(self, challenge: str, parent: UUID) -> WitnessedChoice:
        """ChoiceHold callback. A missing reply still consumes this attempt."""
        self._parent()
        with self._lock:
            if self._busy or self._completed or self._key is None:
                self._erase()
                raise Unsettled()
            self._busy = True
            prior = self._prior
        trace = _Attempt("choice", "authorize", self._record)
        try:
            return self._receive(challenge, parent, prior, trace)
        except Exception as exc:
            trace.failed(exc)
            self.close()
        except BaseException as exc:
            trace.failed(exc)
            self.close()
            raise
        finally:
            self._report(trace)
        # Keep the transport exception and any nested data out of the caller.
        raise Unsettled()

    def _receive(
        self,
        challenge: str,
        parent: UUID,
        prior: tuple[bytes, bytes] | None,
        trace: _Attempt,
    ) -> WitnessedChoice:
        cfg = self._config
        number = 2 if prior is None else 4
        trace.started = trace.origin = monotonic()
        end = min(trace.started + cfg.request_seconds, self._end)
        trace.stop = end
        if (
            type(challenge) is not str
            or re.fullmatch("0[0-9a-f]{63}", challenge) is None
            or challenge == "0" * 64
            or type(parent) is not UUID
            or not parent.int
        ):
            raise Unsettled()
        pair = sha256(challenge.encode("ascii")).digest(), sha256(parent.bytes).digest()
        if prior and (pair[0] == prior[0] or pair[1] == prior[1]):
            raise Unsettled()

        def allowed() -> datetime:
            limit = self._authorize(cfg, number, challenge, parent)
            require_utc(limit)
            return min(limit, cfg.until)

        initial = self._current()
        authorized = min(allowed(), initial + timedelta(seconds=cfg.request_seconds))
        cutoff = authorized
        end = min(end, monotonic() + (cutoff - self._current()).total_seconds())
        trace.stop = end
        trace.stage = "before_transport"
        trace.sequence = number
        trace.mark()

        def remaining() -> float:
            trace.boundary = "authority"
            if self.closed or self._stopped.done() or allowed() < authorized:
                raise Unsettled()
            at = self._current()
            left = min(end - monotonic(), (cutoff - at).total_seconds())
            trace.left = left
            if left <= 0:
                trace.boundary = "deadline"
                raise Unsettled()
            trace.boundary = None
            return left

        issued = initial
        message = b""

        def issue() -> bytes:
            nonlocal issued, message, end, cutoff
            issued = self._current()
            signed = monotonic()
            if message or issued >= cutoff or signed >= end:
                raise Unsettled()
            end = trace.stop = min(end, signed + cfg.timeout_seconds)
            if cfg.request_seconds > cfg.timeout_seconds:
                # Also bound the wire's UTC expiry by the remaining request
                # clock. Revalidation above still checks the original grant.
                left_us = int((end - signed) * 1_000_000)
                cutoff = min(
                    cutoff,
                    issued + timedelta(seconds=cfg.timeout_seconds),
                    issued + timedelta(microseconds=left_us),
                )
                if cutoff <= issued:
                    raise Unsettled()
            message = wire.request_bytes(
                cfg.binding,
                cfg.origin,
                number,
                challenge,
                parent,
                issued,
                cutoff=cutoff,
            )
            with self._lock:
                if (
                    self._key is None
                    or self._stopped.done()
                    or len(message) > _MAX - 64
                ):
                    raise Unsettled()
                return self._key.sign(message) + message

        remaining()
        budget = _Budget(remaining, trace)
        trace.mark()
        trace.stage, trace.write = "transport", "unknown"
        if self._transport is _DIRECT_POST:
            data = _DIRECT_POST(cfg.origin, issue, budget)
        else:
            body = issue()
            remaining()
            data = self._transport(cfg.origin, body, budget)
        trace.mark()
        trace.stage = "after_transport"
        remaining()
        trace.mark()
        trace.stage = "verify_reply"
        if type(data) is not bytes or not 0 < len(data) <= _MAX:
            raise Unsettled()
        event = wire.decode_reply(data, message)
        if (
            type(event) is not SelectionEvent
            or event.challenge != challenge
            or event.parent != parent
            or not cfg.binding.window.starts <= event.witnessed < issued
        ):
            raise Unsettled()
        require_utc(event.witnessed)
        result = WitnessedChoice(
            challenge,
            parent,
            event.pairs,
            event.game,
            event.candidate,
            event.witnessed,
            event.qualification,
        )
        result.check_shape()
        remaining()
        with self._lock:
            if self._key is None or self._stopped.done() or monotonic() >= end:
                raise Unsettled()
            if number == 4:
                self._completed = True
                self._prior = None
                # Only presence may continue until the last verification.
                if self._sequence == 0:
                    self._erase()
            else:
                self._prior = pair
            self._busy = False
            trace.stage = "accepted"
            return result
