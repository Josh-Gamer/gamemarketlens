"""Process-owned source acquisition, separate from model execution capacity."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from typing import Protocol
from uuid import UUID

from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.services.source_scheduler import (
    SourceProvider,
    SourceWork,
)


class SourceScheduling(Protocol):
    def turn(self, work: SourceWork) -> AbstractAsyncContextManager[None]: ...
    def require_dispatch(
        self,
        owner: UUID,
        provider: SourceProvider,
        *,
        requests: tuple[UUID, ...] | None = None,
    ) -> None: ...


class SourceAcquisitionLease:
    def __init__(self, lock: asyncio.Lock) -> None:
        self._lock = lock
        self._closed = False

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            self._lock.release()


class SourceAcquisitionGate:
    """Retain legacy exclusion until versioned source scheduling is admitted."""

    def __init__(self, *, scheduler: SourceScheduling | None = None) -> None:
        self._lock = asyncio.Lock()
        self._scheduler = scheduler

    @property
    def scheduled(self) -> bool:
        return self._scheduler is not None

    def provider(self, work: SourceWork) -> AbstractAsyncContextManager[None]:
        scheduler = self._scheduler
        if scheduler is None:
            raise RuntimeError("Provider scheduling is not admitted.")
        return scheduler.turn(work)

    def require_dispatch(
        self,
        owner: UUID,
        provider: SourceProvider,
        *,
        requests: tuple[UUID, ...] | None = None,
    ) -> None:
        if self._scheduler is not None:
            self._scheduler.require_dispatch(owner, provider, requests=requests)

    async def acquire(self, *, wait_seconds: int = 60) -> SourceAcquisitionLease:
        if self.scheduled:
            raise RuntimeError("Scheduled sources require a provider-scoped turn.")
        if wait_seconds not in (10, 60):
            raise ValueError("Unsupported source waiting bound.")
        try:
            await asyncio.wait_for(self._lock.acquire(), wait_seconds)
        except TimeoutError:
            raise JointStop("deadline") from None
        return SourceAcquisitionLease(self._lock)

    async def identity[T](self, operation: Callable[[], Awaitable[T]]) -> T:
        lease = await self.acquire(wait_seconds=10)
        try:
            return await operation()
        finally:
            lease.close()
