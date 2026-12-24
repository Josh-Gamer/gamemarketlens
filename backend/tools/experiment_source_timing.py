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

SOURCE_REVIEW_BUDGET_SECONDS = 90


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


class SourceTimingError(TimeoutError):
    """Safe reason codes and relative seconds only. No identifiers or raw inputs."""

    def __init__(
        self,
        *reasons: str,
        timings: dict[str, float] | None = None,
        margins: dict[str, float] | None = None,
    ) -> None:
        self.reasons = reasons
        self.timings = timings or {}
        self.margins = margins or {}
        super().__init__("Source timing refused: " + ", ".join(reasons))


@dataclass(frozen=True, slots=True)
class SourceTiming:
    """A forecast. Its diagnostic values never authorize an operation."""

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
    timings: dict[str, float] = field(default_factory=dict, compare=False, repr=False)
    margins: dict[str, float] = field(default_factory=dict, compare=False, repr=False)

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
        age = (sealed - first).total_seconds()
        margins = {
            "lease": (lease - signed).total_seconds(),
            "window": (deadline - sealed).total_seconds(),
            "acquisition": TRANSFER_ACQUISITION_SECONDS - age,
        }
        reasons = [key for key, margin in margins.items() if margin <= 0]
        if first > observed:
            reasons.append("future_dispatch")
        if reasons:
            raise SourceTimingError(
                *reasons,
                timings={
                    "dispatch_age": (observed - first).total_seconds(),
                    "preparation": (ready - observed).total_seconds(),
                    "review": self.review_seconds,
                    "readback": self.readback_seconds,
                    "seal": self.seal_seconds,
                },
                margins=margins,
            )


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
    # Opt in only after the probe binds the cited root or remaining four pages.
    # Cold connection setup excludes the initial, one-time history inspection.
    cold: float | None = None
    cited_only: bool = False
    receipt_seconds: float | None = None
    # Inclusive elapsed times. Supply a higher observed cost for either read.
    first_seconds: float = 0
    second_seconds: float = 0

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
        if (
            type(self.lookup_retry) is not bool
            or type(self.lookup_lease) is not bool
            or type(self.strategy) is not bool
            or type(self.reviews_only) is not bool
            or type(self.cited_only) is not bool
            or (self.reviews_only and not self.strategy)
            or (self.lookup_lease and not self.lookup_retry)
            or (self.strategy and not self.lookup_lease)
        ):
            raise SourceTimingError("policy")
        if not all(
            type(v) in (float, int) and isfinite(v) for v in (tick, self.started)
        ):
            raise SourceTimingError("clock")
        setup = tick - self.started
        measured = self.cold is not None
        acquisition = TRANSFER_ACQUISITION_SECONDS
        snapshot = REFERENCE_TTL.total_seconds()
        limit = self.worker_seconds
        for key, value, ceiling in (
            ("dispatch", self.dispatch, 100),
            ("collection", self.collection, acquisition),
            ("first", self.first_seconds, acquisition),
            ("second", self.second_seconds, acquisition),
        ):
            if type(value) not in (float, int) or not 0 <= value <= ceiling:
                raise SourceTimingError(key)
        if type(self.rtt) not in (float, int) or not 0 < self.rtt <= 1:
            raise SourceTimingError("rtt")
        if not 0 <= setup < READER_START_LIMIT:
            raise SourceTimingError("setup")
        delay = max(0.321, self.rtt)
        poll = 1 + 16 * delay
        review = max(35.0, 105 * delay + 4)
        readback = 15 * delay + 2
        refresh = max(22.0, setup) + 2
        seal = max(22.0, setup) + 17
        timings: dict[str, float] = {}
        margins: dict[str, float] = {}
        if self.cold is not None:
            receipt = self.receipt_seconds
            if (
                not self.lookup_lease
                or self.cited_only is self.strategy
                or self.reviews_only is not self.strategy
                or (limit, acquisition, snapshot, READER_START_LIMIT)
                != (180, 180, 90, 82)
            ):
                raise SourceTimingError("bound_policy")
            if type(self.cold) not in (float, int) or not 0 < self.cold <= setup:
                raise SourceTimingError("cold")
            if (
                receipt is None
                or type(receipt) not in (float, int)
                or not 0 < receipt <= acquisition
            ):
                raise SourceTimingError("receipt")
            # With the history lookup removed, the two 4736 read intervals
            # correspond to 32 and 40 round trips at 309 ms, rounded up.
            # Final lease and Operator connections warm concurrently. Charge
            # their checks after both reads, not another pair of cold starts.
            refresh = max(22.0, self.cold + 1) + 2
            first = max(self.first_seconds, 32 * delay + receipt)
            second = max(self.second_seconds, 40 * delay + receipt)
            finish = 15 * delay + 2
            review = max(review, first + second + finish)
            readback += receipt
            timings.update(
                cold=self.cold,
                receipt=receipt,
                first=first,
                second=second,
                final=finish,
            )
            margins.update(
                first_transaction=60 - first - 7,
                second_transaction=60 - second - 7,
                readback_transaction=60 - readback - 7,
            )
        elif (
            self.cited_only
            or self.receipt_seconds is not None
            or self.first_seconds
            or self.second_seconds
        ):
            raise SourceTimingError("missing_cold")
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
            handoff = 15 * delay + 2
        elif self.lookup_retry and not self.cited_only:
            # A newly acquired root includes both Steam stages and the quote.
            # A bound prior collection has neither a quote nor a renewal.
            duration = max(duration, final_turn + 14.0)

        remaining = (deadline - now).total_seconds()
        grant = (authorized_until - now).total_seconds()
        reader_end = min(grant - 7, READER_START_LIMIT - setup)
        tail = review + readback + seal
        if measured and self.strategy:
            # Advance the relay if the initial history check consumed its lead.
            # Warm the formal reader during collection. It ages from actual
            # connection start, never from discovery of the proposal.
            relay_delay = max(0.0, min(21.0, reader_end - refresh - 10))
            fresh_delay = min(
                57.0,
                acquisition - refresh - handoff - tail - 4,
                READER_START_LIMIT + relay_delay - refresh - 4,
            )
            margins["cold_preparation"] = fresh_delay - 32
        if self.lookup_retry:
            overlap = max(relay_delay, poll) + refresh + 7
            margins["overlap"] = reader_end - overlap
            reader_end = READER_START_LIMIT + relay_delay - (0.5 if measured else 0)
        work = max(16.0, self.dispatch) + duration + poll
        # No renewal credit on an inherited path. Always keep the original
        # acquisition clock, even if the first dispatch was immediate.
        lease = final_turn + 5 + poll if self.lookup_retry and not measured else work
        after = handoff if self.strategy else refresh
        wait = min(reader_end, remaining - after - tail)
        if fresh_delay is not None:
            warm_at = now + timedelta(seconds=fresh_delay)
            wait = min(
                wait, fresh_delay + min(READER_START_LIMIT, 99.5 - handoff - review - 7)
            )
            timings["fresh_start"] = fresh_delay
            margins.update(
                warm=acquisition - (fresh_delay + refresh + handoff + tail),
                ready=wait - (fresh_delay + refresh),
            )
            if measured:
                margins["wall"] = remaining - (fresh_delay + refresh + handoff + tail)
        if measured:
            margins["warm_connection"] = 99.5 - (refresh + handoff + review + 7)
        poll_until = now + timedelta(seconds=wait)
        launch = poll_until - timedelta(microseconds=ceil(work * 1_000_000))
        timings.update(
            setup=setup,
            rtt=self.rtt,
            grant=grant,
            start_limit=READER_START_LIMIT,
            transaction=60,
            review_budget=SOURCE_REVIEW_BUDGET_SECONDS,
            snapshot=snapshot,
            connection=99.5,
            window=remaining,
            worker=limit,
            acquisition=acquisition,
            dispatch=max(16.0, self.dispatch),
            collection=duration,
            poll=poll,
            relay=relay_delay,
            refresh=refresh,
            handoff=handoff,
            review=review,
            readback=readback,
            seal=seal,
            wait=wait,
        )
        margins.update(
            launch=(launch - now).total_seconds() - 4,
            lease=limit - (lease + refresh + handoff + review + 2),
            acquisition=acquisition - (duration + poll + after + tail),
            # Both reads and the final check share this budget. Each actual
            # transaction, snapshot and physical connection keeps its own cap.
            review=SOURCE_REVIEW_BUDGET_SECONDS - (review + 7),
            snapshot=snapshot - (review + 7),
        )
        reasons = [
            name
            for name, margin in margins.items()
            if margin < 0 or (margin == 0 and name != "cold_preparation")
        ]
        if reasons:
            raise SourceTimingError(*reasons, timings=timings, margins=margins)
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
            timings,
            margins,
        )
