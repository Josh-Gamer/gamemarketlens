"""Async source turns whose capacity and fairness are owned by PostgreSQL.

Waiting holds no local execution slot, connection or worker thread. The supplied
executor owns each short SQL call through cancellation before cleanup starts.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from contextvars import ContextVar, Token
from dataclasses import dataclass
from time import monotonic
from types import TracebackType
from typing import Literal
from uuid import UUID

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.services.source_scheduler import (
    WAIT_SECONDS,
    SourceProvider,
    SourceWaitRejected,
    SourceWork,
)

type TurnAction = Literal["enter", "claim", "finish", "cancel"]
POLL_SECONDS = 1.0


@dataclass(frozen=True)
class SourceTurnResult:
    outcome: str
    remaining_ms: int | None = None


@dataclass
class _Dispatch:
    work: SourceWork
    task: asyncio.Task[object]
    deadline: float
    active: bool = True


_CURRENT: ContextVar[_Dispatch | None] = ContextVar("durable_source_turn", default=None)


def current_source_turn(owner: UUID) -> UUID | None:
    """An inherited worker context ceases to authorize after its scope closes."""
    value = _CURRENT.get()
    if value is None:
        return None
    if not value.active or value.work.owner != owner or monotonic() >= value.deadline:
        raise SourceWaitRejected("source_turn_inactive")
    return value.work.request


class DurableSourceScheduler:
    def __init__(
        self,
        command: Callable[[SourceWork, TurnAction], SourceTurnResult],
        executor: ResearchReportSyncExecutor,
    ) -> None:
        self._command, self._executor = command, executor
        self._loop: asyncio.AbstractEventLoop | None = None

    def _event_loop(self) -> asyncio.AbstractEventLoop:
        loop = asyncio.get_running_loop()
        if self._loop is None:
            self._loop = loop
        elif self._loop is not loop:
            raise RuntimeError("Source scheduler belongs to another event loop.")
        return loop

    async def _send(self, work: SourceWork, action: TurnAction) -> SourceTurnResult:
        return await self._executor.run(lambda: self._command(work, action))

    async def _release(
        self, work: SourceWork, action: TurnAction, *, preserve_error: bool
    ) -> None:
        try:
            result = await self._send(work, action)
            if result.outcome not in {"closed", "missing"}:
                raise JointStop("internal_contract")
        except Exception:
            # A failed release is never a refund or proof of remote completion.
            # Durable lease expiry bounds capacity; preserve any original error.
            if not preserve_error:
                raise
            logging.getLogger(__name__).warning("Source turn release unconfirmed.")

    async def _claim(self, work: SourceWork) -> _Dispatch:
        work.validate()
        if type(work.operation) is not UUID or work.operation.int == 0:
            raise ValueError("Durable source work requires its parent operation.")
        loop = self._event_loop()
        task = asyncio.current_task()
        if task is None:
            raise RuntimeError("Source scheduling requires a task.")
        if _CURRENT.get() is not None:
            raise SourceWaitRejected("source_nested_acquisition")
        started = loop.time()
        wait_until = min(
            started + WAIT_SECONDS[work.purpose], work.deadline - work.service_seconds
        )
        if started >= wait_until:
            raise SourceWaitRejected("source_budget_insufficient")
        entered = False
        duplicate = False
        try:
            action: TurnAction = "enter"
            for _ in range(int(WAIT_SECONDS[work.purpose] / POLL_SECONDS) + 1):
                # Give pending cancellation a chance before committing new work.
                await asyncio.sleep(0)
                sent = loop.time()
                if sent >= wait_until:
                    raise SourceWaitRejected("source_wait_expired")
                entered = True
                result = await self._send(work, action)
                action = "claim"
                if result.outcome == "running":
                    remaining = result.remaining_ms
                    if (
                        type(remaining) is not int
                        or not 0 < remaining <= work.service_seconds * 1000
                    ):
                        raise JointStop("internal_contract")
                    # Subtract the entire SQL round trip conservatively; never
                    # extend a database lease by starting a fresh local timer.
                    deadline = min(work.deadline, sent + remaining / 1000)
                    if loop.time() >= min(wait_until, deadline):
                        raise SourceWaitRejected("source_wait_expired")
                    return _Dispatch(work, task, deadline)
                if result.outcome == "authentication_required":
                    raise SessionAuthorizationRequired()
                failures = {
                    "source_queue_full": SourceWaitRejected("source_queue_full"),
                    "source_queue_duplicate": SourceWaitRejected(
                        "source_queue_duplicate"
                    ),
                    "source_owner_queue_full": SourceWaitRejected(
                        "source_owner_queue_full"
                    ),
                    "source_wait_expired": SourceWaitRejected("source_wait_expired"),
                    "source_budget_insufficient": SourceWaitRejected(
                        "source_budget_insufficient"
                    ),
                }
                if result.outcome in failures:
                    duplicate = result.outcome == "source_queue_duplicate"
                    raise failures[result.outcome]
                if result.outcome != "waiting" or result.remaining_ms is not None:
                    raise JointStop("internal_contract")
                remaining_wait = wait_until - loop.time()
                if remaining_wait <= 0:
                    raise SourceWaitRejected("source_wait_expired")
                await asyncio.sleep(min(POLL_SECONDS, remaining_wait))
            raise SourceWaitRejected("source_wait_expired")
        except BaseException:
            if entered and not duplicate:
                await self._release(work, "cancel", preserve_error=True)
            raise

    def require_dispatch(
        self,
        owner: UUID,
        provider: SourceProvider,
        *,
        requests: tuple[UUID, ...] | None = None,
    ) -> None:
        self._event_loop()
        turn = _CURRENT.get()
        if (
            current_source_turn(owner) is None
            or turn is None
            or turn.task.done()
            or turn.work.provider != provider
            or (requests is not None and turn.work.request not in requests)
        ):
            raise SourceWaitRejected("source_turn_inactive")

    def turn(self, work: SourceWork) -> AbstractAsyncContextManager[None]:
        return _DurableTurn(self, work)

    async def run[T](
        self, work: SourceWork, operation: Callable[[], Awaitable[T]]
    ) -> T:
        async with self.turn(work):
            return await operation()


class _DurableTurn(AbstractAsyncContextManager[None]):
    """Explicit exit preserves frozen upstream exception instances."""

    def __init__(self, scheduler: DurableSourceScheduler, work: SourceWork) -> None:
        self.scheduler, self.work = scheduler, work
        self.entered = False
        self.dispatch: _Dispatch | None = None
        self.timer: asyncio.Timeout | None = None
        self.token: Token[_Dispatch | None] | None = None

    async def __aenter__(self) -> None:
        if self.entered:
            raise RuntimeError("Source turn cannot be reentered.")
        self.entered = True
        dispatch = await self.scheduler._claim(self.work)
        try:
            timer = asyncio.timeout_at(dispatch.deadline)
            await timer.__aenter__()
            self.timer = timer
            self.token = _CURRENT.set(dispatch)
            self.dispatch = dispatch
        except BaseException:
            dispatch.active = False
            await self.scheduler._release(self.work, "cancel", preserve_error=True)
            raise

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        dispatch, timer, token = self.dispatch, self.timer, self.token
        if dispatch is None or timer is None or token is None:
            raise RuntimeError("Source turn is not active.")
        if asyncio.current_task() is not dispatch.task:
            raise RuntimeError("Only the owning task can close a source turn.")
        succeeded = False
        try:
            await timer.__aexit__(exc_type, exc, traceback)
            if exc_type is None:
                if self.scheduler._event_loop().time() >= dispatch.deadline:
                    raise TimeoutError
                succeeded = True
        finally:
            dispatch.active = False
            _CURRENT.reset(token)
            self.dispatch = self.timer = self.token = None
            await self.scheduler._release(
                self.work,
                "finish" if succeeded else "cancel",
                preserve_error=not succeeded,
            )
