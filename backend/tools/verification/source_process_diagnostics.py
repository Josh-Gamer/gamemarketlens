"""Bounded offline process pauses, without frame values or private content."""

from __future__ import annotations

import asyncio
import gc
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from sys import _getframe
from time import monotonic, process_time
from types import FrameType


@asynccontextmanager
async def observe_process_pauses(evidence: dict[str, object]) -> AsyncIterator[None]:
    collections: list[dict[str, object]] = []
    delays: list[dict[str, object]] = []
    evidence.update(gc=collections, loop_delays=delays, stopped=False)
    started: tuple[float, float, int, list[str]] | None = None

    def collect(phase: str, info: dict[str, int]) -> None:
        nonlocal started
        if phase == "start":
            frame: FrameType | None = _getframe(1)
            locations: list[str] = []
            while frame is not None and len(locations) < 12:
                filename = frame.f_code.co_filename.replace("\\", "/").rsplit("/", 1)[
                    -1
                ]
                locations.append(f"{filename}:{frame.f_lineno}:{frame.f_code.co_name}")
                frame = frame.f_back
            started = (monotonic(), process_time(), info["generation"], locations)
        elif started is not None:
            begin, cpu, generation, locations = started
            duration = monotonic() - begin
            if duration >= 0.05 and len(collections) < 1000:
                collections.append(
                    {
                        "started": begin,
                        "wall_ms": round(duration * 1000, 3),
                        "process_cpu_ms": round((process_time() - cpu) * 1000, 3),
                        "generation": generation,
                        "callers": locations,
                    }
                )
            started = None

    async def watch() -> None:
        for _ in range(5000):
            before, cpu = monotonic(), process_time()
            await asyncio.sleep(0.05)
            elapsed = monotonic() - before
            if elapsed >= 0.15 and len(delays) < 1000:
                delays.append(
                    {
                        "started": before,
                        "wall_ms": round(elapsed * 1000, 3),
                        "process_cpu_ms": round((process_time() - cpu) * 1000, 3),
                    }
                )

    gc.callbacks.append(collect)
    task = asyncio.create_task(watch())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        gc.callbacks.remove(collect)
        evidence["stopped"] = task.done()
