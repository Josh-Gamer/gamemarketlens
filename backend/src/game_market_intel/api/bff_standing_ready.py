"""One private wait per receiver. No business request, renewal or polling."""

from __future__ import annotations

import asyncio
import re
from collections.abc import AsyncIterator, Awaitable, Callable
from concurrent.futures import Future
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from threading import Lock
from time import monotonic
from typing import TYPE_CHECKING
from uuid import UUID

from starlette.responses import Response, StreamingResponse

from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.services.experiment_turn import Unconfirmed

from .bff_http_common import SECURITY_HEADERS
from .bff_standing_requests import _identity

if TYPE_CHECKING:
    from .bff_standing_handoff import ChoiceRelay

READY_MODE = "pair-ms-v1"
_MS = timedelta(milliseconds=1)
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


@dataclass(slots=True, repr=False)
class _Wait:
    step: int
    key: UUID
    login: bytes
    intent: bytes
    start: datetime
    end: datetime
    tick: float
    signal: Future[bool] = field(default_factory=Future)
    delivered: bool = False

    def left(self, now: datetime) -> float:
        if now < self.start:
            raise Unconfirmed()
        return min((self.end - now).total_seconds(), self.tick - monotonic())

    def narrow(self, now: datetime, until: datetime) -> None:
        self.end = min(self.end, until)
        self.tick = min(self.tick, monotonic() + (self.end - now).total_seconds())
        if self.left(now) <= 0:
            raise Unconfirmed()


class Rendezvous:
    """Per installation. One immutable intent until consumed or closed."""

    def __init__(self, now: Callable[[], datetime]) -> None:
        self._now = now
        self._lock = Lock()
        self._next = 1
        self._wait: _Wait | None = None

    def close(self) -> None:
        with self._lock:
            self._next = 0
            item, self._wait = self._wait, None
            if item is not None and not item.signal.done():
                item.signal.set_result(False)

    def arm(
        self,
        step: int,
        key: UUID,
        context: SafeAuthenticatedSessionContext,
        body: bytes,
        until: datetime,
    ) -> _Wait:
        match = re.fullmatch(
            rb'{"action":"standing_ready","step":([14]),"intent":"([a-f0-9]{64})"}',
            body,
        )
        if not match or int(match[1]) != step or match[2] == b"0" * 64:
            raise Unconfirmed()
        with self._lock:
            if self._next != step or self._wait is not None:
                raise Unconfirmed()
            end = min(until, context.idle_expires_at, context.absolute_expires_at)
            tick, now = monotonic(), self._now()
            if end <= now:
                raise Unconfirmed()
            self._wait = _Wait(
                step,
                key,
                _identity(context),
                match[2],
                now,
                end,
                tick + (end - now).total_seconds(),
            )
            return self._wait

    def _pending(self, step: int) -> _Wait:
        item = self._wait
        if item is None or item.step != step or item.signal.done():
            raise Unconfirmed()
        return item

    def reserve(self, step: int, until: datetime) -> None:
        with self._lock:
            item = self._pending(step)
            if self._next != step:
                raise Unconfirmed()
            self._next = 0
            item.narrow(self._now(), until)

    def publish(self, step: int) -> None:
        with self._lock:
            item = self._pending(step)
            if self._next or item.left(self._now()) <= 0:
                raise Unconfirmed()
            item.signal.set_result(True)

    def release(self, item: _Wait, until: datetime) -> tuple[int, int]:
        with self._lock:
            if (
                item is not self._wait
                or item.delivered
                or not item.signal.done()
                or item.signal.result() is not True
            ):
                raise Unconfirmed()
            now = self._now()
            # Project the original release bound, never the elapsed time
            # before arming. Consumption still checks both original clocks.
            utc_ms = (min(until, item.end) - _EPOCH) // _MS
            end = _EPOCH + utc_ms * _MS
            item.narrow(now, end)
            remaining_ms = min(
                (end - now) // _MS, int((item.tick - monotonic()) * 1000)
            )
            if remaining_ms <= 0:
                raise Unconfirmed()
            item.delivered = True
            return utc_ms, remaining_ms

    def consume(
        self,
        step: int,
        key: UUID,
        context: SafeAuthenticatedSessionContext,
        body: bytes,
    ) -> None:
        with self._lock:
            item = self._wait
            if (
                item is None
                or not item.delivered
                or (item.step, item.key) != (step, key)
                or item.login != _identity(context)
                or item.intent != sha256(body).hexdigest().encode("ascii")
                or item.left(self._now()) <= 0
            ):
                raise Unconfirmed()
            self._wait = None
            self._next = 4 if step == 1 else 0

    async def response(
        self,
        relay: ChoiceRelay,
        item: _Wait,
        verify: Callable[[], Awaitable[SafeAuthenticatedSessionContext | Response]],
    ) -> AsyncIterator[bytes]:
        # Only whitespace until authenticated release. An interrupted or stale
        # stream never contains a complete JSON grant. No DB lease while asleep.
        complete = False
        try:
            notify = asyncio.wrap_future(item.signal)
            while not notify.done():
                left = item.left(self._now())
                if left <= 0:
                    return
                yield b" "
                await asyncio.wait((notify,), timeout=min(left, 10.0))
            if notify.result() is not True or item.left(self._now()) <= 0:
                return
            async with asyncio.timeout(item.left(self._now())):
                context = await verify()
                if isinstance(context, Response) or _identity(context) != item.login:
                    return
                limit = await asyncio.to_thread(relay.ready_until, item.step)
                utc_ms, remaining_ms = self.release(
                    item, min(limit, context.idle_expires_at)
                )
            yield (
                f'{{"step":{item.step},"request":"{item.key}",'
                f'"until":[{utc_ms},{remaining_ms}]}}'
            ).encode("ascii")
            complete = True
        finally:
            if not complete:
                self.close()


def wait_for_receiver(
    relay: ChoiceRelay,
    step: int,
    key: UUID,
    context: SafeAuthenticatedSessionContext,
    body: bytes,
    verify: Callable[[], Awaitable[SafeAuthenticatedSessionContext | Response]],
) -> StreamingResponse:
    if not relay.requires_ready(context.user_id, context.session_id):
        raise Unconfirmed()
    end = relay.ready_until(step, preparing=True)
    gate = relay.notices
    item = gate.arm(step, key, context, body, end)
    return StreamingResponse(
        gate.response(relay, item, verify),
        media_type="application/json",
        headers={**SECURITY_HEADERS, "X-GML-Standing-Ready": READY_MODE},
    )
