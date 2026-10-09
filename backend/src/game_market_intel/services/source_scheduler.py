"""Bounded provider turns shared by identity, preparation and report collection.

This coordinates local execution only. Durable source permits remain responsible
for authorization, quotas, dispatch identity and uncertain remote outcomes.
"""

from __future__ import annotations

import asyncio
import math
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from contextvars import ContextVar, Token
from dataclasses import dataclass
from types import TracebackType
from typing import Literal, get_args
from uuid import UUID

from game_market_intel.services.source_budgets import SOURCE_WAIT_SECONDS

type SourceProvider = Literal["igdb", "wikidata", "steam", "opencritic", "itad"]
type SourcePurpose = Literal["search", "prepare", "report"]
type SourceWaitReason = Literal[
    "source_queue_full",
    "source_queue_duplicate",
    "source_owner_queue_full",
    "source_wait_expired",
    "source_budget_insufficient",
    "source_nested_acquisition",
    "source_turn_inactive",
]

PROVIDERS = get_args(SourceProvider.__value__)
PURPOSES = get_args(SourcePurpose.__value__)
MAX_ACTIVE = 2
MAX_WAITING = 12
MAX_OWNER_TURNS = 6
MAX_SERVICE_SECONDS = 44.0
WAIT_SECONDS: dict[SourcePurpose, float] = {
    purpose: SOURCE_WAIT_SECONDS for purpose in PURPOSES
}


class SourceWaitRejected(Exception):
    """A local pre-dispatch rejection, never proof about an earlier remote call."""

    def __init__(self, reason: SourceWaitReason) -> None:
        self.reason = reason
        super().__init__(reason)

    @property
    def outcome_reason(
        self,
    ) -> Literal["source_queue_busy", "source_wait_expired"] | None:
        """Project only ordinary pre-dispatch congestion, never a broken fence."""
        if self.reason in {"source_wait_expired", "source_budget_insufficient"}:
            return "source_wait_expired"
        if self.reason in {
            "source_queue_full",
            "source_owner_queue_full",
            "source_queue_duplicate",
        }:
            return "source_queue_busy"
        return None


@dataclass(frozen=True)
class SourceWork:
    owner: UUID
    request: UUID
    provider: SourceProvider
    purpose: SourcePurpose
    deadline: float
    service_seconds: float
    operation: UUID | None = None
    step: str = "primary"

    def validate(self) -> None:
        if (
            type(self.owner) is not UUID
            or type(self.request) is not UUID
            or self.owner.int == 0
            or self.request.int == 0
            or self.provider not in PROVIDERS
            or self.purpose not in PURPOSES
            or type(self.deadline) not in (int, float)
            or not math.isfinite(self.deadline)
            or self.deadline <= 0
            or type(self.service_seconds) not in (int, float)
            or not math.isfinite(self.service_seconds)
            or not 0 < self.service_seconds <= MAX_SERVICE_SECONDS
        ):
            raise ValueError("Invalid source scheduling scope.")


@dataclass(eq=False)
class _Turn:
    work: SourceWork
    task: asyncio.Task[object]
    ready: asyncio.Future[None]
    wait_until: float
    granted_at: float | None = None


@dataclass(frozen=True)
class SourceScheduleState:
    active: int
    waiting: int
    providers: tuple[SourceProvider, ...]


class SourceScheduler:
    """Rotate owners while granting total/provider capacity together.

    Within each owner, grant the oldest provider-eligible turn. Completing an
    active turn moves that owner behind the other waiting owners. Prefer an
    eligible owner with no active turn before granting one owner both slots.
    Task type confers no priority; new arrivals join behind existing owners.
    State transitions have no await and are owned by one event loop. There is no
    database connection, thread lock, polling task or provider call while waiting.
    """

    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._inside = ContextVar[_Turn | None]("source_scheduler_inside", default=None)
        self._waiting: list[_Turn] = []
        self._active: list[_Turn] = []
        self._owners: list[UUID] = []

    def require_dispatch(
        self,
        owner: UUID,
        provider: SourceProvider,
        *,
        requests: tuple[UUID, ...] | None = None,
    ) -> None:
        """Check immediately before dispatch, including after a durable permit await.

        Bounded transport/cleanup child tasks inherit the turn, but it ceases to
        authorize work when its owning scope closes or its deadline passes.
        This local fence does not replace the durable cross-worker fence.
        """
        turn = self._inside.get()
        if (
            turn is None
            or turn not in self._active
            or turn.work.owner != owner
            or turn.work.provider != provider
            or (requests is not None and turn.work.request not in requests)
            or turn.granted_at is None
            or turn.task.done()
            or self._event_loop().time()
            >= min(turn.work.deadline, turn.granted_at + turn.work.service_seconds)
        ):
            raise SourceWaitRejected("source_turn_inactive")

    def _event_loop(self) -> asyncio.AbstractEventLoop:
        loop = asyncio.get_running_loop()
        if self._loop is None:
            self._loop = loop
        elif self._loop is not loop:
            raise RuntimeError("Source scheduler belongs to another event loop.")
        return loop

    @property
    def state(self) -> SourceScheduleState:
        """Aggregate counters only; no owner, request body or provider response."""
        return SourceScheduleState(
            len(self._active),
            len(self._waiting),
            tuple(turn.work.provider for turn in self._active),
        )

    def _pump(self) -> None:
        now = self._event_loop().time()
        for turn in tuple(self._waiting):
            if turn.ready.cancelled() or turn.task.cancelling():
                self._waiting.remove(turn)
                if not turn.ready.done():
                    turn.ready.cancel()
                continue
            if now >= turn.wait_until:
                self._waiting.remove(turn)
                turn.ready.set_exception(SourceWaitRejected("source_wait_expired"))
        occupied = {turn.work.owner for turn in (*self._waiting, *self._active)}
        self._owners[:] = [owner for owner in self._owners if owner in occupied]
        while len(self._active) < MAX_ACTIVE:
            active_owners = {turn.work.owner for turn in self._active}
            providers = {turn.work.provider for turn in self._active}
            order = [owner for owner in self._owners if owner not in active_owners] + [
                owner for owner in self._owners if owner in active_owners
            ]
            candidate = next(
                (
                    turn
                    for owner in order
                    for turn in self._waiting
                    if turn.work.owner == owner and turn.work.provider not in providers
                ),
                None,
            )
            if candidate is None:
                break
            self._waiting.remove(candidate)
            self._active.append(candidate)
            candidate.granted_at = now
            candidate.ready.set_result(None)

    def _remove(self, turn: _Turn) -> None:
        if turn in self._waiting:
            self._waiting.remove(turn)
        if turn in self._active:
            self._active.remove(turn)
            owner = turn.work.owner
            self._owners.remove(owner)
            self._owners.append(owner)
        if not turn.ready.done():
            turn.ready.cancel()
        elif not turn.ready.cancelled():
            # Consume an expiration raced by caller cancellation.
            turn.ready.exception()
        self._pump()

    async def run[T](
        self, work: SourceWork, operation: Callable[[], Awaitable[T]]
    ) -> T:
        """Invoke once after a turn, retaining the caller's overall deadline."""
        async with self.turn(work):
            return await operation()

    def turn(self, work: SourceWork) -> AbstractAsyncContextManager[None]:
        """Hold the entire necessary lifecycle, including bounded cleanup."""
        return _SourceTurn(self, work)

    async def _claim(self, work: SourceWork) -> _Turn:
        work.validate()
        loop = self._event_loop()
        task = asyncio.current_task()
        if task is None:
            raise RuntimeError("Source scheduling requires an asyncio task.")
        occupied = (*self._active, *self._waiting)
        if self._inside.get() or any(turn.task is task for turn in occupied):
            raise SourceWaitRejected("source_nested_acquisition")
        if any(
            turn.work.owner == work.owner and turn.work.request == work.request
            for turn in occupied
        ):
            raise SourceWaitRejected("source_queue_duplicate")
        if sum(turn.work.owner == work.owner for turn in occupied) >= MAX_OWNER_TURNS:
            raise SourceWaitRejected("source_owner_queue_full")
        if len(self._waiting) >= MAX_WAITING:
            raise SourceWaitRejected("source_queue_full")
        now = loop.time()
        if work.deadline - now < work.service_seconds:
            raise SourceWaitRejected("source_budget_insufficient")
        turn = _Turn(
            work,
            task,
            loop.create_future(),
            min(now + WAIT_SECONDS[work.purpose], work.deadline - work.service_seconds),
        )
        self._waiting.append(turn)
        if work.owner not in self._owners:
            self._owners.append(work.owner)
        self._pump()
        try:
            try:
                async with asyncio.timeout_at(turn.wait_until):
                    await asyncio.shield(turn.ready)
            except TimeoutError:
                raise SourceWaitRejected("source_wait_expired") from None
            # Claim and resumption can straddle cancellation or the latest start.
            if loop.time() > work.deadline - work.service_seconds:
                raise SourceWaitRejected("source_budget_insufficient")
            return turn
        except BaseException:
            self._remove(turn)
            raise


class _SourceTurn(AbstractAsyncContextManager[None]):
    """Task-owned scope that never rewrites an upstream exception's traceback.

    Generator context managers assign to __traceback__ on exit, which masks the
    existing frozen identity exceptions. Explicit enter/exit preserves their
    original type, instance and security meaning.
    """

    def __init__(self, scheduler: SourceScheduler, work: SourceWork) -> None:
        self.scheduler, self.work = scheduler, work
        self.turn: _Turn | None = None
        self.timer: asyncio.Timeout | None = None
        self.token: Token[_Turn | None] | None = None
        self.deadline = 0.0
        self.entered = False

    async def __aenter__(self) -> None:
        if self.entered:
            raise RuntimeError("Source turn cannot be reentered.")
        self.entered = True
        turn = await self.scheduler._claim(self.work)
        try:
            assert turn.granted_at is not None
            self.deadline = min(
                self.work.deadline, turn.granted_at + self.work.service_seconds
            )
            timer = asyncio.timeout_at(self.deadline)
            await timer.__aenter__()
            self.timer = timer
            self.token = self.scheduler._inside.set(turn)
            self.turn = turn
        except BaseException:
            self.scheduler._remove(turn)
            raise

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        turn, timer, token = self.turn, self.timer, self.token
        if turn is None or timer is None or token is None:
            raise RuntimeError("Source turn is not active.")
        if asyncio.current_task() is not turn.task:
            raise RuntimeError("Only the owning task can close a source turn.")
        try:
            await timer.__aexit__(exc_type, exc, traceback)
            if (
                exc_type is None
                and self.scheduler._event_loop().time() >= self.deadline
            ):
                # Cleanup finishing late cannot turn an expired call into success.
                raise TimeoutError
        finally:
            self.scheduler._inside.reset(token)
            self.scheduler._remove(turn)
            self.turn = self.timer = self.token = None
