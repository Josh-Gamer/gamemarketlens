"""One borrowed runtime and shutdown drain for an explicitly owned BFF."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager


class BffHttpResources[T]:
    def __init__(self) -> None:
        self.runtime: T | None = None
        self.active = 0
        self.drained = asyncio.Event()
        self.drained.set()

    @asynccontextmanager
    async def borrow(self) -> AsyncIterator[T]:
        runtime = self.runtime
        if runtime is None:
            raise RuntimeError("BFF runtime is unavailable.")
        self.active += 1
        self.drained.clear()
        try:
            yield runtime
        finally:
            self.active -= 1
            if self.active == 0:
                self.drained.set()

    async def quiesce(self) -> None:
        self.runtime = None
        task = asyncio.create_task(self.drained.wait())
        cancelled = False
        while True:
            try:
                await asyncio.shield(task)
                break
            except asyncio.CancelledError:
                if task.cancelled():
                    raise
                cancelled = True
        if cancelled:
            raise asyncio.CancelledError()
