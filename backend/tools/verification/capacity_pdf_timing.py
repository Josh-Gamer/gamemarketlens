"""Offline PDF clocks matching the parent's actual deadline interval."""

from __future__ import annotations

import subprocess
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any
from unittest.mock import patch

from game_market_intel.publication import engine


class PdfTiming:
    """Observe existing calls; never alter limits, results or process cleanup."""

    def __init__(
        self, clock: Callable[[], float] = time.monotonic, *, timeout: float = 12.0
    ) -> None:
        self.timeout = timeout
        self.clock = clock
        self.started = clock()
        self.created: float | None = None
        self.wait_started: float | None = None
        self.wait_ended: float | None = None
        self.last_check: float | None = None
        self.killed = False
        self.process: Any = None
        self.subprocess = subprocess
        self.finished: float | None = None

    def monotonic(self) -> float:
        value = self.clock()
        if self.created is not None:
            if self.wait_started is None:
                # First engine clock call after Popen is deadline = now + timeout.
                self.wait_started = value
            else:
                self.last_check = value
        return value

    def popen(self, *args: Any, **kwargs: Any) -> Any:
        self.process = self.subprocess.Popen(*args, **kwargs)
        self.created = self.clock()
        return _Process(self.process, self)

    def kill_tree(self, *args: Any, **kwargs: Any) -> Any:
        self.killed = True
        return self.subprocess.run(*args, **kwargs)

    def result(self, timeout: float, *, failed: bool) -> dict[str, Any]:
        end = self.wait_ended
        crossed = (
            self.wait_started is not None
            and self.last_check is not None
            and self.last_check >= self.wait_started + timeout
        )
        if end is None and crossed:
            end = self.last_check
        return dict(
            scope="after Popen deadline clock through pipe completion or expiry check",
            setup_seconds=(
                self.wait_started - self.started
                if self.wait_started is not None
                else None
            ),
            guarded_wait_seconds=(
                end - self.wait_started
                if end is not None and self.wait_started is not None
                else None
            ),
            post_wait_seconds=(
                self.finished - end
                if self.finished is not None and end is not None
                else None
            ),
            deadline_exceeded=bool(crossed and failed and self.wait_ended is None),
            timed_out_observation_is_censored=bool(crossed and failed),
            child_returncode=(
                self.process.returncode if self.process is not None else None
            ),
        )

    @contextmanager
    def installed(self) -> Iterator[None]:
        with (
            patch.object(engine, "time", _Facade(time, monotonic=self.monotonic)),
            patch.object(
                engine,
                "subprocess",
                _Facade(self.subprocess, Popen=self.popen, run=self.kill_tree),
            ),
        ):
            try:
                yield
            finally:
                self.finished = self.clock()


class _Facade:
    def __init__(self, original: Any, **overrides: Any) -> None:
        self.original = original
        self.overrides = overrides

    def __getattr__(self, name: str) -> Any:
        return self.overrides.get(name, getattr(self.original, name))


class _Process:
    def __init__(self, original: Any, timing: PdfTiming) -> None:
        self.original, self.timing = original, timing

    def __getattr__(self, name: str) -> Any:
        return getattr(self.original, name)

    def communicate(self, *args: Any, **kwargs: Any) -> Any:
        result = self.original.communicate(*args, **kwargs)
        expired = (
            self.timing.wait_started is not None
            and self.timing.last_check is not None
            and self.timing.last_check >= self.timing.wait_started + self.timing.timeout
        )
        if not self.timing.killed and not expired and self.timing.wait_ended is None:
            self.timing.wait_ended = self.timing.clock()
        return result

    def kill(self) -> None:
        self.timing.killed = True
        self.original.kill()
