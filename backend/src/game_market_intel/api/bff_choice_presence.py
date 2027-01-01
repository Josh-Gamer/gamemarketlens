"""Short, signed receiver presence. It grants no task or delivery authority."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from threading import Lock, Timer
from time import monotonic
from typing import TYPE_CHECKING

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.services.experiment_turn import Unconfirmed

if TYPE_CHECKING:
    from collections.abc import Callable

    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

PREFIX = b"gml-choice-active-v1."
LOOKUP = b"gml-choice-receipt-v1."
SIGNED_SECONDS = 8
PERIOD = timedelta(seconds=10)
# Cap from issue time, not receipt. Reserve five seconds for cleanup.
LIFE = timedelta(seconds=25)


def frame(receipt: str, number: int, at: datetime, end: datetime) -> bytes:
    require_utc(at)
    require_utc(end)
    if (
        not re.fullmatch("[0-9a-f]{64}", receipt)
        or type(number) is not int
        or not 1 <= number <= 1080
        or not at < end <= at + LIFE
    ):
        raise Unconfirmed()
    return PREFIX + json.dumps(
        [receipt, number, at.isoformat(), end.isoformat()], separators=(",", ":")
    ).encode("ascii")


def acknowledgement(message: bytes) -> bytes:
    return sha256(b"gml-choice-accepted-v1." + message).digest()


def lookup(message: bytes) -> bytes:
    """A separate signed question about the original frame. Never a renewal."""
    return LOOKUP + sha256(message).digest()


def read(
    data: bytes, key: Ed25519PublicKey, receipt: str
) -> tuple[int, datetime, datetime]:
    try:
        if type(data) is not bytes or not 64 < len(data) <= 512:
            raise Unconfirmed()
        message = data[64:]
        key.verify(data[:64], message)
        _, number, issued, deadline = json.loads(message[len(PREFIX) :])
        at = datetime.fromisoformat(issued)
        end = datetime.fromisoformat(deadline)
        if message == frame(receipt, number, at, end):
            return number, at, end
    except Exception:
        pass
    raise Unconfirmed()


class Refused(Unconfirmed):
    """Local category only. Never put signed message fields into an error."""

    def __init__(self, rule: str) -> None:
        super().__init__()
        self.rule = rule


@dataclass(slots=True)
class Reading:
    """One verified frame. UTC delta includes peer clock skew."""

    number: int | None = None
    age_us: int | None = None

    def observe(self, number: int, issued: datetime, now: datetime) -> None:
        self.number = number
        self.age_us = (now - issued) // timedelta(microseconds=1)


class Presence:
    """No expired or interrupted receiver can re-arm the same service."""

    def __init__(
        self,
        starts: datetime,
        ends: datetime,
        now: Callable[[], datetime],
        release: Callable[[], None],
    ) -> None:
        self._lock = Lock()
        self._starts = starts
        self._ends = ends
        self._now = now
        self._release = release
        self._number = 0
        self._until = starts
        self._last = starts
        self._issued = starts
        self._stop = 0.0
        self._timer: Timer | None = None
        self._expired = False
        self._sent = False
        self._confirm_until = starts
        self._confirm_stop = 0.0

    @property
    def expired(self) -> bool:
        with self._lock:
            return self._expired

    def _expire(self, number: int) -> None:
        with self._lock:
            if self._number != number:
                return
            self._expired = True
            self._number = -1
        self._release()

    def close(self) -> None:
        with self._lock:
            self._number = -1
            if self._timer is not None:
                self._timer.cancel()

    def _live(self, now: datetime) -> bool:
        return (
            self._number > 0
            and self._last <= now < self._until
            and monotonic() < self._stop
        )

    def active(self) -> bool:
        with self._lock:
            now = self._now()
            if not self._live(now):
                return False
            self._last = now
            return True

    def sent(self, number: int) -> None:
        """Publish the original receipt only after the response was sent."""
        with self._lock:
            if number == self._number:
                self._sent = True

    def original(
        self,
        data: bytes,
        key: Ed25519PublicKey,
        receipt: str,
        reading: Reading,
    ) -> tuple[datetime, datetime, bytes]:
        """Claim one read of the most recent ACK without changing either lease."""
        with self._lock:
            if not self._sent or self._number <= 0:
                raise Refused("sequence")
            message = frame(receipt, self._number, self._issued, self._until)
            expected = lookup(message)
            if data[64:] != expected:
                raise Refused("binding")
            try:
                key.verify(data[:64], expected)
            except Exception as exc:
                raise Refused("binding") from exc
            now = self._now()
            reading.observe(self._number, self._issued, now)
            if (
                not self._live(now)
                or now >= self._confirm_until
                or monotonic() >= self._confirm_stop
            ):
                raise Refused("window")
            self._sent = False
            return self._issued, self._confirm_until, acknowledgement(message)

    def receipt_remaining(self, reading: Reading) -> float:
        """Recheck the original limits after authority checks and header I/O."""
        with self._lock:
            now = self._now()
            left = min(
                (self._confirm_until - now).total_seconds(),
                self._confirm_stop - monotonic(),
            )
            if (
                self._sent
                or reading.number != self._number
                or not self._live(now)
                or left <= 0
            ):
                raise Refused("window")
            self._last = now
            return left

    def accept(
        self,
        number: int,
        issued: datetime,
        until: datetime,
        *,
        reading: Reading | None = None,
    ) -> None:
        with self._lock:
            now = self._now()
            if reading is not None:
                reading.observe(number, issued, now)
            if self._number < 0:
                raise Refused("timer_expired" if self._expired else "closed")
            if number != self._number + 1:
                raise Refused("sequence")
            if not self._starts <= issued <= now < until <= self._ends:
                raise Refused("window")
            confirm = issued + timedelta(seconds=SIGNED_SECONDS)
            if now >= confirm or until > issued + LIFE:
                raise Refused("age")
            if self._number:
                if not self._live(now):
                    raise Refused("prior_lease")
                if issued - self._issued < PERIOD:
                    raise Refused("interval")
            seconds = (until - now).total_seconds()
            at = monotonic()
            stop = at + seconds
            # The previous lease also bounds readback after a renewal.
            confirm = min(confirm, until)
            confirm_stop = at + (confirm - now).total_seconds()
            if self._number:
                confirm = min(confirm, self._until)
                confirm_stop = min(confirm_stop, self._stop)
            replacement = Timer(seconds, self._expire, args=(number,))
            replacement.daemon = True
            # Keep the old deadline armed until the new timer actually starts.
            replacement.start()
            previous, self._timer = self._timer, replacement
            if previous is not None:
                previous.cancel()
            if until < issued + LIFE:
                self._ends = until
            self._number = number
            self._sent = False
            self._confirm_until = confirm
            self._confirm_stop = confirm_stop
            self._issued = issued
            self._last = now
            self._until = until
            self._stop = stop
