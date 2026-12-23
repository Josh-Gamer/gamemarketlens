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
    LOOKUP_LEASE_SECONDS,
    LOOKUP_TURN_SECONDS,
    turn,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
    route,
)
from game_market_intel.services.experiment_reference_gate import REFERENCE_TTL
from game_market_intel.storage.postgresql.acquisition_upgrade import (
    ACQUISITION_LEASE_SECONDS,
)
from tools.experiment_observation import READER_START_LIMIT


def lease_seconds(*, draft: bool, lookup_lease: bool) -> int:
    """Only an explicitly bound SC151+ source may use the longer worker lease."""
    if type(draft) is not bool or type(lookup_lease) is not bool:
        raise PermissionError("Missing lease policy.")
    if draft:
        if lookup_lease:
            raise PermissionError("Unexpected draft lease.")
        return 60
    return LOOKUP_LEASE_SECONDS if lookup_lease else ACQUISITION_LEASE_SECONDS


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
    relay_delay: float = 0
    fresh_delay: float | None = None
    warm_at: datetime | None = None
    handoff_seconds: float = 0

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
        ready = observed
        if not refreshed:
            # Early proposals start a cold reader immediately. A later one
            # may overlap setup, never the new transaction and rights check.
            begin = min(observed, self.warm_at or observed)
            ready = max(observed, begin + timedelta(seconds=self.refresh_seconds))
            ready += timedelta(seconds=self.handoff_seconds)
        signed = ready + timedelta(seconds=self.review_seconds)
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
    signalled_at: float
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
    lookup_lease: bool = False
    strategy: bool = False
    reviews_only: bool = False

    @property
    def worker_seconds(self) -> int:
        return lease_seconds(draft=False, lookup_lease=self.lookup_lease)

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
            or type(self.lookup_lease) is not bool
            or type(self.strategy) is not bool
            or type(self.reviews_only) is not bool
            or (self.reviews_only and not self.strategy)
            or (self.lookup_lease and not self.lookup_retry)
            or (self.strategy and not self.lookup_lease)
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
        refresh = max(22.0, setup) + 2
        seal = max(22.0, setup) + 17
        duration = max(30.0, self.collection)
        relay_delay = handoff = 0.0
        fresh_delay: float | None = None
        warm_at: datetime | None = None
        final_turn = LOOKUP_TURN_SECONDS
        if self.strategy:
            # Lane two: history, then one store and its reviews. Their
            # turns are serial. Also allow five seconds for the proposal.
            path = route(completed=False, mapped=False, references=1)
            _, history = turn(path, HISTORY)
            _, store = turn(path, HISTORY + 1)
            _, final_turn = turn(path, HISTORY + 2)
            # Only SC153 can bind both historical permits. The independent
            # probe checks the packet and exact four-page path before launch.
            preceding = 0 if self.reviews_only else history + store
            duration = max(duration, preceding + final_turn + 5)
            # Stagger connection setup from readiness, not first dispatch.
            # Allow a full independent transaction after the connection warms.
            relay_delay, fresh_delay = 21.0, 57.0
            warm_at = now + timedelta(seconds=fresh_delay)
            handoff = 15 * delay + 2
        elif self.lookup_retry:
            # The measured target path includes both Steam stages and the
            # quote. Keep the earlier floor and any higher measured value.
            duration = max(duration, final_turn + 14.0)

        reader_end = min(
            authorized_until - timedelta(seconds=7),
            now + timedelta(seconds=READER_START_LIMIT - setup),
        )
        if self.lookup_retry:
            # Leave time for one poll and independent relay preparation.
            # The old connection cannot keep its authority beyond its cutoff.
            overlap = max(relay_delay, poll) + refresh + 7
            if reader_end <= now + timedelta(seconds=overlap):
                raise TimeoutError("Insufficient time for source reader handoff.")
            reader_end = now + timedelta(seconds=READER_START_LIMIT + relay_delay)
        work = max(16.0, self.dispatch) + duration + poll
        # A renewal before the last turn gives that turn its own lease.
        # Acquisition age still starts at the first send, possibly immediate.
        lease = final_turn + 5 + poll if self.lookup_retry else work
        limit = self.worker_seconds
        tail = review + readback + seal
        setup_after_poll = handoff if self.strategy else refresh
        poll_until = min(
            reader_end, deadline - timedelta(seconds=setup_after_poll + tail)
        )
        if warm_at is not None:
            # A parked reader ages even while the proposal is outstanding.
            # Retain the formal transaction, two reads and the signing margin
            # inside its 99.5s authority as well as its 82s start boundary.
            poll_until = min(
                poll_until,
                warm_at
                + timedelta(
                    seconds=min(READER_START_LIMIT, 99.5 - handoff - review - 7)
                ),
            )
        launch = poll_until - timedelta(microseconds=ceil(work * 1_000_000))
        if (
            launch <= now + timedelta(seconds=4)
            or lease + refresh + handoff + review + 2 >= limit
            or duration + poll + setup_after_poll + tail >= TRANSFER_ACQUISITION_SECONDS
            or fresh_delay is not None
            and (
                fresh_delay + refresh + handoff + tail >= TRANSFER_ACQUISITION_SECONDS
                or fresh_delay + refresh >= (poll_until - now).total_seconds()
            )
            # A longer snapshot does not relax the existing 60s review budget
            # on the independent transaction, or the separate connection guard.
            or review + 7 >= min(60, REFERENCE_TTL.total_seconds())
        ):
            raise TimeoutError("Insufficient time for source observation and review.")
        return SourceTiming(
            launch,
            poll_until,
            poll,
            review,
            readback,
            seal,
            refresh,
            relay_delay,
            fresh_delay,
            warm_at,
            handoff,
        )
