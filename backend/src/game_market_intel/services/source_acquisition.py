"""Process-owned source acquisition, separate from model execution capacity."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from game_market_intel.research_reports.joint_contract import JointStop


class SourceAcquisitionLease:
    def __init__(self, lock: asyncio.Lock) -> None:
        self._lock = lock
        self._closed = False

    def close(self) -> None:
        if not self._closed:
            self._closed = True
            self._lock.release()


class SourceAcquisitionGate:
    """One live acquisition across a private trial; SQL still rejects uncertainty."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()

    async def acquire(self, *, wait_seconds: int = 60) -> SourceAcquisitionLease:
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
