"""Observe one resolver call. No names, addresses or resolver text in the receipt."""

from __future__ import annotations

import asyncio
import ipaddress
import os
import socket
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from hashlib import blake2b
from time import monotonic_ns

from tools.database_diagnostics import Denied


@dataclass(frozen=True, slots=True)
class Resolution:
    gap_ns: int | None
    queue_ns: int | None
    resolver_ns: int | None
    resume_ns: int | None
    validation_ns: int | None
    candidates: int | None
    families: tuple[int, ...]
    changed_set: bool | None
    reordered: bool | None
    changed_first: bool | None
    validated: bool
    interrupted: bool = False


def _stamp() -> int | None:
    try:
        return monotonic_ns()
    except Exception:
        return None


def _span(start: int | None, end: int | None) -> int | None:
    if start is None or end is None or end < start:
        return None
    return end - start


@dataclass(slots=True)
class _Attempt:
    start: int | None
    entered: int | None = None
    left: int | None = None
    resumed: int | None = None
    interrupted: bool = False

    def invoke(self, host: str) -> Iterator[str]:
        self.entered = _stamp()
        try:
            rows = socket.getaddrinfo(host, 5432, type=socket.SOCK_STREAM)
        finally:
            self.left = _stamp()
        return (str(row[4][0]) for row in rows)


_active: ContextVar[ResolutionChannel | None] = ContextVar("lookup", default=None)


class ResolutionChannel:
    """Single attested target per session. Compare only adjacent valid answers."""

    def __init__(self, *, series: ResolutionChannel | None = None) -> None:
        # A one-use audit keeps only its own receipt. Its serial controller
        # owns comparisons across permits and the complete ordered series.
        self._series = series
        self.latest: Resolution | None = None
        self._last: tuple[int, bytes, int | None, tuple[bytes, ...]] | None = None
        self._key: bytes | None = None
        self._events: list[Resolution | None] = []

    @property
    def events(self) -> tuple[Resolution | None, ...]:
        return tuple(self._events)

    @classmethod
    def current(cls) -> ResolutionChannel:
        """Reuse the caller's serial context, including two-argument lookups."""
        channel = _active.get()
        if channel is None:
            channel = cls()
            _active.set(channel)
        return channel

    @contextmanager
    def observe(self) -> Iterator[None]:
        """Bind serial controller calls without editing signed scripts."""
        token = _active.set(self)
        try:
            yield
        finally:
            _active.reset(token)

    def _record(
        self,
        host: str,
        call: _Attempt,
        end: int | None,
        addresses: list[str] | None,
        valid: bool,
    ) -> None:
        if self._key is None:
            self._key = os.urandom(16)
        key = self._key

        def token(value: str) -> bytes:
            return blake2b(value.encode(), key=key, digest_size=16).digest()

        target = os.getpid(), token(host)
        prior = self._last
        same = prior is not None and prior[:2] == target
        gap = _span(prior[2], call.start) if prior and same else None
        # Overlapping calls have no serial predecessor.
        previous = prior[3] if prior and gap is not None else ()
        current = tuple(map(token, addresses)) if addresses and valid else ()
        changed = order = first = None
        if previous and current:
            changed = set(previous) != set(current)
            if not changed and sorted(previous) == sorted(current):
                order = previous != current
            first = previous[0] != current[0]
        # An interrupted executor job may still run. Never use late stamps
        # to upgrade a cancelled call or update its successor's receipt.
        entered = None if call.interrupted else call.entered
        left = None if call.interrupted else call.left
        self.latest = Resolution(
            gap,
            _span(call.start, entered),
            _span(entered, left),
            _span(left, call.resumed),
            _span(call.resumed, end) if addresses is not None else None,
            len(addresses) if addresses is not None else None,
            tuple(sorted({6 if ":" in a else 4 for a in addresses or ()})),
            changed,
            order,
            first,
            valid,
            call.interrupted,
        )
        self._last = None if call.interrupted else (*target, end, current)

    async def resolve(self, host: str) -> str:
        self.latest = None
        loop = asyncio.get_running_loop()
        valid = False
        addresses = None
        deadline = loop.time() + 15
        call = _Attempt(None)
        try:
            async with asyncio.timeout_at(deadline):
                call.start = _stamp()
                try:
                    rows = await loop.run_in_executor(None, call.invoke, host)
                except asyncio.CancelledError:
                    call.interrupted = True
                    raise
                finally:
                    call.resumed = _stamp()
                addresses = list(rows)
                if not addresses or not all(
                    ipaddress.ip_address(a).is_global for a in addresses
                ):
                    raise Denied
                if loop.time() >= deadline:
                    raise TimeoutError
                valid = True
                # One address so libpq cannot multiply connect_timeout.
                return addresses[0]
        finally:
            series = self._series or self
            try:
                series._record(host, call, _stamp(), addresses, valid)
            except Exception:
                series.latest = None
                series._last = None
            try:
                self.latest = series.latest
                series._events.append(self.latest)
                if series is not self:
                    self._events.append(self.latest)
            except Exception:
                series._last = series.latest = self.latest = None
