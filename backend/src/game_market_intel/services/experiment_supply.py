"""One approved supplier turn per bounded collector.

The collector, not a browser, supplies the bound request projection. It
must check its own exact URL, headers and request body before issue. No
HTTP client, retry, credential or stored source response lives here.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import datetime
from time import monotonic
from uuid import UUID, uuid4

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    LOOKUP_TURN_SECONDS,
    contacts,
    turn,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import (
    CALLS,
    Call,
    group,
)
from game_market_intel.services.durable_source_scheduler import DurableSourceScheduler
from game_market_intel.services.experiment_bridge import Worker
from game_market_intel.services.experiment_timing import (
    Timing,
    margin,
    outcome,
    quote_remaining,
)
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.source_scheduling import (
    SOURCE_TURN,
    SourceTurnResult,
    SourceWaitRejected,
    SourceWork,
    TurnAction,
    current_source_turn,
)
from game_market_intel.sources.itad_prices import (
    LOOKUP_GROUP_SECONDS,
    LOOKUP_NETWORK_SECONDS,
    QUOTE_NETWORK_SECONDS,
)


def _stamp(value: object) -> datetime:
    if not isinstance(value, datetime):
        raise ValueError("Missing source confirmation.")
    require_utc(value)
    return value


@dataclass(frozen=True, repr=False)
class Permit:
    identity: UUID
    call: Call
    issued: datetime


@dataclass(repr=False)
class Supply:
    worker: Worker
    head: str
    proof: str
    first: int
    executor: ResearchReportSyncExecutor
    deadline: float
    before_permit: Callable[[Worker], None] | None = None
    timing: Timing = field(init=False)
    _work: SourceWork = field(init=False)
    _calls: tuple[Call, ...] = field(init=False)
    _scheduler: DurableSourceScheduler = field(init=False)
    _attempted: set[int] = field(default_factory=set, init=False)
    _outstanding: dict[UUID, Permit] = field(default_factory=dict, init=False)
    _ok: set[int] = field(default_factory=set, init=False)
    _used: bool = field(default=False, init=False)
    _price_stage: int | None = field(default=None, init=False)
    _quote_end: float | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        if (
            type(self.first) is not int
            or self.first < 1
            or not self.worker.ticket.lane
            or len(self.proof) != 64
            or set(self.proof) - set("0123456789abcdef")
            or (self.first == 1 and self.proof != self.worker.ticket.binding)
        ):
            raise ValueError("Wrong source binding.")
        packet = self.worker.bridge.registration
        lane = self.worker.ticket.lane
        if packet.continuation is None:
            if self.first > len(CALLS):
                raise ValueError("Unknown original source.")
            start, last, seconds = group(CALLS[self.first - 1])
            if start != self.first:
                raise ValueError("Not a source group.")
            self._calls = CALLS[start - 1 : last]
        else:
            if not 1 <= lane <= len(packet.continuation.paths):
                raise ValueError("Unbound native lane.")
            start = self.first
            last, seconds = turn(
                packet.effective_path(lane),
                start,
                lookup_retry=packet.continuation.lookup_retry is not None,
            )
            self._calls = contacts(tuple(range(start, last + 1)))
        call = self._calls[0]
        self._scheduler = DurableSourceScheduler(self._command, self.executor)
        self.timing = Timing(self.first)
        self._work = SourceWork(
            self.worker.bridge.approval.scope.owner,
            uuid4(),
            call.provider,
            "experiment",
            self.deadline,
            seconds,
            self.worker.ticket.ticket,
            f"study-{start}",
        )
        self._work.validate()

    def _command(self, work: SourceWork, action: TurnAction) -> SourceTurnResult:
        if work != self._work:
            raise ValueError("Wrong turn.")
        ms = max(0, int((work.deadline - monotonic()) * 1000))
        args = self._args(action in ("cancel", "finish"))
        end = action in ("cancel", "finish")
        with self.timing.measure("release") if end else nullcontext():
            raw = self.worker.bridge.apply(
                "turn", *args, work.request, self.first, self.proof, action, ms
            )
        if (
            type(raw) is not dict
            or set(raw) - {"outcome", "remaining_ms"}
            or type(raw.get("outcome")) is not str
            or (
                raw.get("remaining_ms") is not None
                and type(raw["remaining_ms"]) is not int
            )
        ):
            raise ValueError("Invalid source grant.")
        return SourceTurnResult(raw["outcome"], raw.get("remaining_ms"))

    def _args(self, cleanup: bool) -> tuple[object, ...]:
        if cleanup:
            w = self.worker
            return (*w.target, w.agent, w.lease.fence, w.lease.permit, self.head)
        return self.worker.args(self.head)

    def require_dispatch(self) -> None:
        work = self._work
        self._scheduler.require_dispatch(
            work.owner, work.provider, requests=(work.request,)
        )
        if current_source_turn(work.owner) != work.request:
            raise ValueError("Inactive source turn.")

    def position(self, stage: str) -> tuple[int, Call]:
        """Use the exact physical turn for timing, byte limits and registration."""
        matches = [
            (i, c) for i, c in enumerate(self._calls, self.first) if c.stage == stage
        ]
        if len(matches) != 1:
            raise ValueError("Wrong source step.")
        return matches[0]

    @property
    def _managed_quote(self) -> bool:
        return self.first == 47 and self._work.service_seconds == LOOKUP_TURN_SECONDS

    def prepare_price(self, seconds: float, deadline: float) -> None:
        """Bind one group deadline. Recheck authority in issue, before each permit."""
        self.require_dispatch()
        index = len(self._ok)
        expected = LOOKUP_NETWORK_SECONDS if not index else QUOTE_NETWORK_SECONDS
        if (
            not self._managed_quote
            or index >= len(self._calls)
            or self._attempted != self._ok
            or self._price_stage is not None
            or (self._quote_end is not None and self._quote_end != deadline)
            or not deadline <= self.timing.clock() + LOOKUP_GROUP_SECONDS
            or seconds != expected
        ):
            raise PermissionError("Invalid quote preparation.")
        self._quote_end = deadline
        self._price_stage = self.first + index
        self.timing.slot = self._price_stage

    def price_budget(self, slot: int, *, issued: bool) -> float | None:
        """This check runs both on the reserve thread and on the dispatch loop."""
        if not self._managed_quote:
            return None
        turn = SOURCE_TURN.get()
        if (
            turn is None
            or not turn.active
            or turn.work != self._work
            or self._price_stage != slot
            or self._quote_end is None
        ):
            raise PermissionError("Different price slot.")
        seconds = (
            LOOKUP_NETWORK_SECONDS if slot == self.first else QUOTE_NETWORK_SECONDS
        )
        later = len(self._calls) - (slot - self.first) - 1
        # Leave every remaining wire cap intact, plus minimum local permit
        # and receipt time. The original scheduler clock is monotonic too.
        required = seconds + (0.5 if issued else 1.25)
        packet = self.worker.bridge.registration
        signed = packet.continuation
        if signed is None or signed.lookup_retry is None:
            raise PermissionError("Missing lookup authority.")
        now = self.worker.bridge.clock()
        self.timing.quote_budget(
            authority=(min(signed.until, packet.order.closes) - now).total_seconds(),
            required=required + later * (QUOTE_NETWORK_SECONDS + 1.25),
            group=self._quote_end,
            turn=turn.deadline,
            parent=self.deadline,
            lease=(self.worker.lease.until - now).total_seconds(),
            ticket=(self.worker.ticket.deadline - now).total_seconds(),
        )
        if issued:
            self._price_stage = None
        return seconds

    async def issue(self, stage: str, maximum: int) -> Permit:
        """Missing or uncertain registration never grants permission to send."""
        self.require_dispatch()
        last = self.first + len(self._calls) - 1
        slot, call = self.position(stage)
        cleanup = call.stage == "revoke"
        if (
            type(maximum) is not int
            or call.maximum != maximum
            or slot in self._attempted
            or (cleanup and self.first not in self._attempted)
            or (
                not cleanup
                and (
                    last in self._attempted
                    or self._attempted != self._ok
                    or slot != self.first + len(self._ok)
                )
            )
        ):
            raise ValueError("Unconfirmed or repeated source step.")
        self._attempted.add(slot)
        identity = uuid4()
        review = self.before_permit
        if review is not None and not cleanup:
            with self.timing.measure("source_recheck"):
                await self.executor.run(lambda: review(self.worker))
            self.require_dispatch()
            turn = SOURCE_TURN.get()
            # A review during a multi-request turn can itself exhaust the
            # scheduler grant. Reserve time for the permit and its readback.
            if self._managed_quote:
                self.price_budget(slot, issued=False)
            elif turn is None or turn.deadline - asyncio.get_running_loop().time() <= 2:
                raise PermissionError("Insufficient reviewed source turn.")

        def reserve() -> datetime:
            if self._managed_quote:
                self.price_budget(slot, issued=False)
            return _stamp(
                self.worker.bridge.apply(
                    "supply",
                    *self._args(cleanup),
                    self._work.request,
                    slot,
                    self.proof,
                    identity,
                )
            )

        self.timing.slot = slot
        with self.timing.measure("permit"):
            stamped = await self.executor.run(reserve)
        self.require_dispatch()
        permit = Permit(identity, call, stamped)
        self._outstanding[identity] = permit
        return permit

    async def observe(
        self, permit: Permit, status: int, received: int, complete: bool
    ) -> datetime:
        """Only HTTP evidence can close a permit. Keep missing observations open."""
        if (
            self._outstanding.get(permit.identity) != permit
            or type(status) is not int
            or not 100 <= status <= 599
            or type(received) is not int
            or not 0 <= received <= permit.call.maximum
            or type(complete) is not bool
        ):
            raise ValueError("Invalid source observation.")
        del self._outstanding[permit.identity]

        def record() -> datetime:
            return _stamp(
                self.worker.bridge.apply(
                    "source_result",
                    *self.worker.target,
                    permit.identity,
                    status,
                    received,
                    complete,
                )
            )

        with self.timing.measure("record"):
            at = await self.executor.run(record)
        if at < permit.issued:
            raise ValueError("Out-of-order observation.")
        if complete and status == 200:
            self._ok.add(self.first + self._calls.index(permit.call))
        return at

    async def run[T](self, collect: Callable[[], Awaitable[T]]) -> T:
        if self._used:
            raise ValueError("No source turn replay.")
        self._used = True
        work = self._work
        timer = self.timing
        with timer.turn():
            waiting = timer.clock()
            try:
                now = self.worker.bridge.clock()
                seconds = (self.worker.lease.until - now).total_seconds()
                if self._managed_quote:
                    packet = self.worker.bridge.registration
                    link = packet.continuation
                    if link is None or link.lookup_retry is None:
                        raise PermissionError("Missing lookup authority.")
                    required = work.service_seconds
                    remaining = quote_remaining(work.deadline, timer.clock(), required)
                    ticket = (self.worker.ticket.deadline - now).total_seconds()
                    until = min(link.until, packet.order.closes)
                    authority = (until - now).total_seconds()
                    if min(remaining, seconds, ticket, authority) <= required:
                        if remaining <= required:
                            margin("source_parent", remaining, insufficient=True)
                        if seconds <= required:
                            margin("source_lease", seconds, insufficient=True)
                        if ticket <= required:
                            margin("source_ticket", ticket, insufficient=True)
                        if authority <= required:
                            margin("source_authority", authority, insufficient=True)
                        margin("source_budget", required, insufficient=True)
                        raise SourceWaitRejected("source_budget_insufficient")
                if not monotonic() < work.deadline <= monotonic() + min(120, seconds):
                    raise ValueError("Turn exceeds lease.")
                async with self._scheduler.turn(work):
                    timer.append("schedule", waiting, "ok")
                    timer.started = timer.clock()
                    result = await collect()
                    expected = set(range(self.first, self.first + len(self._calls)))
                    if self._ok != expected or self._outstanding:
                        raise ValueError("Incomplete source collection.")
                    return result
            except BaseException as exc:
                if timer.started is None:
                    timer.append("schedule", waiting, outcome(exc))
                raise
