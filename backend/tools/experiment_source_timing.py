"""Time the source proposal independently from its formal review.

The poller only locates a candidate. It cannot sign or extend its connection.
A different, freshly authorized transaction must see the same immutable
proposal before handing it to the normal review and final lease checks.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from math import ceil, isfinite
from threading import Event, Lock

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    TRANSFER_ACQUISITION_SECONDS,
)
from game_market_intel.storage.postgresql.acquisition_upgrade import (
    ACQUISITION_LEASE_SECONDS,
)
from tools.experiment_observation import READER_START_LIMIT


def check_pin(pin: str) -> None:
    if len(pin) != 64 or pin == "0" * 64 or not set(pin) <= set("0123456789abcdef"):
        raise PermissionError("Missing source observation binding.")


@dataclass(frozen=True, slots=True)
class SourceTiming:
    trigger_before: datetime
    poll_until: datetime
    poll_seconds: float
    review_seconds: float
    readback_seconds: float
    seal_seconds: float
    refresh_seconds: float

    def require(
        self,
        observed: datetime,
        *,
        first: datetime,
        lease: datetime,
        deadline: datetime,
        refreshed: bool,
    ) -> None:
        """A candidate must still fit even when it arrives much later than forecast."""
        for stamp in (first, observed, lease, deadline):
            require_utc(stamp)
        review = self.review_seconds + (0 if refreshed else self.refresh_seconds)
        signed = observed + timedelta(seconds=review)
        sealed = signed + timedelta(seconds=self.readback_seconds + self.seal_seconds)
        if (
            first > observed
            or signed >= lease
            or sealed
            >= min(deadline, first + timedelta(seconds=TRANSFER_ACQUISITION_SECONDS))
        ):
            raise TimeoutError("Insufficient time to confirm the source proposal.")


@dataclass(frozen=True, slots=True, repr=False)
class SourceInvitation:
    """One local readiness acknowledgement. Never permission to dispatch."""

    scope: str
    backend: int
    timing: SourceTiming
    finished: Event
    check: Callable[[], None]
    _used: Lock = field(default_factory=Lock, init=False)
    _claimed: Event = field(default_factory=Event, init=False)

    @property
    def claimed(self) -> bool:
        return self._claimed.is_set()

    def claim(self, scope: str) -> SourceTiming:
        if (
            self.finished.is_set()
            or scope != self.scope
            or not self._used.acquire(False)
        ):
            raise PermissionError("Different, expired or consumed observer.")
        self.check()
        if self.finished.is_set():
            raise PermissionError("Source observer ended.")
        self._claimed.set()
        return self.timing


@dataclass(frozen=True, slots=True)
class SourceObserver:
    """Measured setup starts before opening the dedicated poll connection."""

    started: float
    rtt: float
    scope: str
    signal: Callable[[SourceInvitation], None]
    # The 4119 trigger took 14.564s to first send, then 26.297s to
    # proposal. Round up separately with headroom. Slower paths can
    # supply larger measured budgets but never shrink the regression.
    dispatch: float = 16
    collection: float = 30

    def schedule(
        self,
        *,
        tick: float,
        now: datetime,
        deadline: datetime,
        authorized_until: datetime,
    ) -> SourceTiming:
        check_pin(self.scope)
        for stamp in (now, deadline, authorized_until):
            require_utc(stamp)
        setup = tick - self.started
        values = self.rtt, setup, self.dispatch, self.collection
        if (
            not all(type(n) in (float, int) and isfinite(n) for n in values)
            or not 0 < self.rtt <= 1
            or not 0 <= setup < READER_START_LIMIT
            or not 0 <= self.dispatch <= 100
            or not 0 <= self.collection <= TRANSFER_ACQUISITION_SECONDS
        ):
            raise TimeoutError("Invalid source timing measurements.")
        delay = max(0.321, self.rtt)
        poll = 1 + 16 * delay
        review = max(35.0, 105 * delay + 4)
        readback = 15 * delay + 2
        # Reserve full cold setup for the next connection, even if warmed.
        refresh = max(22.0, setup) + 2
        seal = max(22.0, setup) + 17
        work = max(16.0, self.dispatch) + max(30.0, self.collection) + poll
        # The old connection must be able to close, not to sign. Deduct the
        # complete missed-probe allowance before inviting a product action.
        poll_until = min(
            authorized_until - timedelta(seconds=7),
            now + timedelta(seconds=READER_START_LIMIT - setup),
            deadline - timedelta(seconds=refresh + review + readback + seal),
        )
        launch = poll_until - timedelta(microseconds=ceil(work * 1_000_000))
        if (
            launch <= now + timedelta(seconds=4)
            or work + refresh + review + 2 >= ACQUISITION_LEASE_SECONDS
            or max(30.0, self.collection) + poll + refresh + review + readback + seal
            >= TRANSFER_ACQUISITION_SECONDS
            or review + 7 >= 60
        ):
            raise TimeoutError("Insufficient time for source observation and review.")
        return SourceTiming(launch, poll_until, poll, review, readback, seal, refresh)
