"""One receiver parent, two reads. No login, persistent key or retry path.

The supervisor independently approves the project origin and installation.
Its local authorization check pins the live caller, decision, original tasks,
receipt chain and earliest cutoff. Only ChoiceHold may reuse a verified result.
"""

from __future__ import annotations

import re
import ssl
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from http.client import HTTPSConnection
from os import getpid
from threading import Lock, Timer
from time import monotonic, sleep
from typing import Never
from uuid import UUID

import certifi
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from game_market_intel.api import bff_choice_presence as presence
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


@dataclass(frozen=True, slots=True, repr=False)
class Configuration:
    binding: Installation
    origin: str
    until: datetime
    timeout_seconds: float

    def __reduce__(self) -> Never:
        raise TypeError("Local handoff only.")


type Remaining = Callable[[], float]
type Transport = Callable[[str, bytes, Remaining], bytes]
type Authorization = Callable[[Configuration, int, str, UUID], datetime]


@dataclass(frozen=True, slots=True)
class _SignalBudget:
    remaining: Remaining
    next_write: float
    written: Callable[[], None]

    def __call__(self) -> float:
        return self.remaining()

    def before_write(self) -> None:
        # A slow connection followed by a fast one can compress actual writes.
        wait = self.next_write - monotonic()
        if wait > 0:
            if wait >= self.remaining():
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


def post_once(origin: str, body: bytes, remaining: Remaining) -> bytes:
    """Direct HTTPS only. No URL resolution from responses or ambient clients."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_verify_locations(cafile=certifi.where())
    link = HTTPSConnection(_host(origin), timeout=remaining(), context=ctx)
    link.set_debuglevel(0)
    try:
        link.connect()
        if link.sock is None:
            raise Unsettled()
        # DNS and TLS can outlast the original task. Recheck before writing.
        sock = link.sock
        if isinstance(remaining, _SignalBudget):
            remaining.before_write()
        sock.settimeout(remaining())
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
        if isinstance(remaining, _SignalBudget):
            remaining.written()
        sock.settimeout(remaining())
        with link.getresponse() as reply:
            length = reply.getheader("Content-Length")
            if (
                reply.status != 200
                or reply.getheader("Content-Type") != wire.MIME
                or reply.getheader("Location") is not None
                or reply.getheader("Set-Cookie") is not None
                or reply.getheader("Transfer-Encoding") is not None
                or reply.getheader("Content-Encoding", "identity") != "identity"
                or reply.getheader("Age", "0") != "0"
                or length is None
                or re.fullmatch("[1-9][0-9]{0,3}", length) is None
                or int(length) > _MAX
            ):
                raise Unsettled()
            sock.settimeout(remaining())
            data = reply.read(int(length))
            if len(data) != int(length):
                raise Unsettled()
            return data
    finally:
        link.close()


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
    ) -> None:
        self._pid = getpid()
        self._lock = Lock()
        self._key: Ed25519PrivateKey | None = None
        self._prior: tuple[bytes, bytes] | None = None
        self._timer: Timer | None = None
        self._busy = False
        self._completed = False
        self._sequence = 0
        self._signalling = False
        self._sent: datetime | None = None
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
            if (
                window.purpose != "product"
                or not window.starts < config.until <= window.ends
                or type(config.timeout_seconds) not in (float, int)
                or not 0 < config.timeout_seconds <= 8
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

    def _parent(self) -> None:
        if self._pid != getpid():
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

    def _current(self) -> datetime:
        self._parent()
        cfg = self._config
        if (
            self.closed
            or self._stopped.done()
            or self._approved(cfg) is not True
            or wire.commitment(cfg.binding) != self._pin
        ):
            raise Unsettled()
        at = self._now()
        require_utc(at)
        with self._lock:
            if (
                self._key is None
                or not self._last <= at < cfg.until
                or monotonic() >= self._end
            ):
                raise Unsettled()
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
            return wait + 0.5

    def heartbeat(self, check: Callable[[], bool]) -> tuple[int, datetime, datetime]:
        """One authorized live signal. There is no retry or recovery on failure."""
        self._parent()
        cfg = self._config
        try:
            if check() is not True:
                raise Unsettled()
            stamp = self._current()
            end = min(cfg.until, stamp + presence.LIFE)
            stop = min(
                self._end,
                monotonic() + min(cfg.timeout_seconds, (end - stamp).total_seconds()),
            )
            with self._lock:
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
                receipt = wire.boot_receipt(
                    cfg.origin,
                    self._key.public_key().public_bytes_raw().hex(),
                    self._pin,
                    cfg.binding.boot,
                )
                message = presence.frame(receipt, self._sequence, stamp, end)
                self._sent = stamp
                frame = self._key.sign(message) + message

            def remaining() -> float:
                if check() is not True:
                    raise Unsettled()
                now = self._current()
                left = min(stop - monotonic(), (end - now).total_seconds())
                if left <= 0:
                    raise Unsettled()
                return left

            remaining()
            with self._lock:
                self._earliest = monotonic() + presence.PERIOD.total_seconds()

            def written() -> None:
                self._next_write = monotonic() + presence.PERIOD.total_seconds()

            budget = _SignalBudget(remaining, self._next_write, written)
            answer = self._transport(cfg.origin, frame, budget)
            remaining()
            if answer != presence.acknowledgement(message):
                raise Unsettled()
            with self._lock:
                if self._key is None or self._stopped.done() or monotonic() >= stop:
                    raise Unsettled()
                self._signalling = False
            return self._sequence, stamp, end
        except Exception:
            self.close()
        except BaseException:
            self.close()
            raise
        raise Unsettled()

    def receive(self, challenge: str, parent: UUID) -> WitnessedChoice:
        """Callback for ChoiceHold. Even a missing reply consumes this attempt."""
        self._parent()
        with self._lock:
            if self._busy or self._completed or self._key is None:
                self._erase()
                raise Unsettled()
            self._busy = True
            prior = self._prior
        try:
            return self._receive(challenge, parent, prior)
        except Exception:
            self.close()
        except BaseException:
            self.close()
            raise
        # Keep the transport exception and any nested data out of the caller.
        raise Unsettled()

    def _receive(
        self, challenge: str, parent: UUID, prior: tuple[bytes, bytes] | None
    ) -> WitnessedChoice:
        cfg = self._config
        number = 2 if prior is None else 4
        end = min(monotonic() + cfg.timeout_seconds, self._end)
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

        self._current()
        cutoff = allowed()
        issued = self._current()
        cutoff = min(cutoff, issued + timedelta(seconds=cfg.timeout_seconds))
        end = min(end, monotonic() + (cutoff - issued).total_seconds())

        def remaining() -> float:
            if self.closed or self._stopped.done() or allowed() < cutoff:
                raise Unsettled()
            at = self._current()
            left = min(end - monotonic(), (cutoff - at).total_seconds())
            if left <= 0:
                raise Unsettled()
            return left

        remaining()
        message = wire.request_bytes(
            cfg.binding, cfg.origin, number, challenge, parent, issued, cutoff=cutoff
        )
        remaining()
        with self._lock:
            if self._key is None or len(message) > _MAX - 64:
                raise Unsettled()
            body = self._key.sign(message) + message
        remaining()
        data = self._transport(cfg.origin, body, remaining)
        remaining()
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
            return result
