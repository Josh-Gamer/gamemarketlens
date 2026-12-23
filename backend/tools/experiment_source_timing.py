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
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    LOOKUP_TURN_SECONDS,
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
    # The retry has a separate, prewarmed metadata reader and an actual
    # lease renewal just before the last turn. Never assume either for SC149.
    lookup_retry: bool = False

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
            type(self.lookup_retry) is not bool
            or not all(type(n) in (float, int) and isfinite(n) for n in values)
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
        # SC150 allows the extra lookup time, local checks and handoff.
        # Opening the second reader overlaps collection, never final review.
        duration = max(30.0, self.collection)
        reader_end = min(
            authorized_until - timedelta(seconds=7),
            now + timedelta(seconds=READER_START_LIMIT - setup),
        )
        if self.lookup_retry:
            duration = max(duration, LOOKUP_TURN_SECONDS + 14.0)
            # The initial connection must survive cold preparation of its
            # replacement and a complete poll. The relay gets its own clock.
            if reader_end <= now + timedelta(seconds=refresh + poll + 7):
                raise TimeoutError("Insufficient time for source reader handoff.")
            reader_end = now + timedelta(seconds=READER_START_LIMIT)
        work = max(16.0, self.dispatch) + duration + poll
        # Acquisition.reserve_turn renews before each group. Allow five
        # seconds to confirm and register after the last supplier turn.
        lease = LOOKUP_TURN_SECONDS + 5 + poll if self.lookup_retry else work
        poll_until = min(
            reader_end, deadline - timedelta(seconds=refresh + review + readback + seal)
        )
        launch = poll_until - timedelta(microseconds=ceil(work * 1_000_000))
        if (
            launch <= now + timedelta(seconds=4)
            or lease + refresh + review + 2 >= ACQUISITION_LEASE_SECONDS
            or duration + poll + refresh + review + readback + seal
            >= TRANSFER_ACQUISITION_SECONDS
            or review + 7 >= 60
        ):
            raise TimeoutError("Insufficient time for source observation and review.")
        return SourceTiming(launch, poll_until, poll, review, readback, seal, refresh)
