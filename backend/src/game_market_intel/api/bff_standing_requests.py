"""Bounded HTTP rendezvous for one installed standing relay.

The durable record is provider_tasks. Only the owning service can still have
an outstanding presentation. Losing this process never authorizes replay.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextvars import Context
from dataclasses import dataclass, field
from datetime import UTC, datetime
from hashlib import sha256
from uuid import UUID

from starlette.responses import JSONResponse, Response

from game_market_intel.authentication.current_session import (
    SafeAuthenticatedSessionContext,
)
from game_market_intel.services.experiment_turn import Unconfirmed

from .bff_http_common import SECURITY_HEADERS
from .bff_standing_delivery import Reply
from .bff_standing_handoff import ChoiceRelay
from .bff_standing_progress import Progress, observing

# Only a transport wait. It does not reserve time or renew a business deadline.
_READ_WAIT = 8.0


def _identity(context: SafeAuthenticatedSessionContext) -> bytes:
    if context.user_role != "user" or context.credential_digest is None:
        raise Unconfirmed()
    return sha256(
        context.user_id.bytes
        + context.session_id.bytes
        + context.credential_digest
        + context.absolute_expires_at.isoformat().encode("ascii")
        + context.policy_version.encode("ascii")
    ).digest()


@dataclass(slots=True, repr=False)
class Request:
    key: UUID
    progress: Progress
    identity: bytes
    until: datetime
    finished: asyncio.Event = field(default_factory=asyncio.Event)
    available: asyncio.Event = field(default_factory=asyncio.Event)
    readers: asyncio.Queue[asyncio.Future[Response]] = field(
        default_factory=lambda: asyncio.Queue(maxsize=1)
    )
    reading: bool = False
    recovery_used: bool = False
    _handover: asyncio.Event | None = None
    _waiting: asyncio.Event | None = None
    failure: Response | None = None

    def _wake_reader(self) -> None:
        if self._waiting is not None:
            self._waiting.set()

    def mark_available(self) -> None:
        self.available.set()
        self._wake_reader()

    async def _take_read(self, recover: bool, end: float) -> None:
        """Only a lost status read may wait behind its draining predecessor."""
        if not self.live() or self._handover is not None:
            raise Unconfirmed()
        if recover:
            if self.recovery_used:
                raise Unconfirmed()
            self.recovery_used = True
        if self.reading:
            if not recover:
                raise Unconfirmed()
            released = self._handover = asyncio.Event()
            # The original read must still authorize and release its slot.
            # Interrupt only its idle result wait, never a presentation.
            self._wake_reader()
            try:
                async with asyncio.timeout_at(end):
                    await released.wait()
            except TimeoutError:
                raise Unconfirmed() from None
            finally:
                self._handover = None
        if self.reading or asyncio.get_running_loop().time() >= end or not self.live():
            raise Unconfirmed()
        self.reading = True

    def live(self) -> bool:
        _, deadline = self.progress.snapshot()
        return (
            (not self.finished.is_set() or self.failure is not None)
            and datetime.now(UTC) < min(self.until, deadline or self.until)
            and self.progress.relay.waiting_allowed()
        )

    def pending(self, *, initial: bool) -> Response:
        state, _ = self.progress.snapshot()
        if self.failure is not None and state == "preparing":
            return self.failure
        if not self.live() or (initial and state == "preparing"):
            raise Unconfirmed()
        return JSONResponse(
            {"request": str(self.key), "state": "registered" if initial else state},
            status_code=202,
            headers=dict(SECURITY_HEADERS),
        )

    async def acknowledge(self) -> Response:
        await self.progress.committed.wait()
        return self.pending(initial=True)

    async def present(self, response: Response, reply: Reply | None) -> None:
        """Only the owning task can recheck the original provider proof."""
        from .bff_http_common import await_worker

        relay, ordinal = self.progress.relay, self.progress.ordinal
        if response.status_code != 200:
            raise Unconfirmed()
        if reply is None:
            if response.headers.get("X-GML-Standing-Partial") != "wikidata-v1":
                raise Unconfirmed()
        elif reply.challenge is None:
            raise Unconfirmed()
        response.headers["X-GML-Standing-Result"] = str(self.key)
        self.mark_available()
        while self.live():
            if reply is not None and (
                not reply.in_time() or not relay.readable(ordinal)
            ):
                break
            try:
                reader = await asyncio.wait_for(self.readers.get(), timeout=0.25)
            except TimeoutError:
                continue
            if reader.done():
                continue
            try:
                if reply is None:
                    if not await await_worker(self.progress.independent):
                        raise Unconfirmed()
                elif (
                    await await_worker(reply.header) != reply.challenge
                    or not reply.in_time()
                    or not relay.readable(ordinal)
                ):
                    raise Unconfirmed()
                if not self.live():
                    raise Unconfirmed()
                if not reader.done():
                    reader.set_result(response)
            finally:
                if not reader.done():
                    reader.set_exception(Unconfirmed())

    async def read(
        self,
        authorize: Callable[[], Awaitable[SafeAuthenticatedSessionContext | Response]],
        *,
        recover: bool = False,
    ) -> Response:
        loop = asyncio.get_running_loop()
        _, deadline = self.progress.snapshot()
        cutoff = min(self.until, deadline or self.until)
        left = (cutoff - datetime.now(UTC)).total_seconds()
        end = loop.time() + min(_READ_WAIT, left)
        await self._take_read(recover, end)
        try:
            if not self.available.is_set():
                self._waiting = asyncio.Event()
                try:
                    async with asyncio.timeout_at(end):
                        await self._waiting.wait()
                except TimeoutError:
                    pass
                finally:
                    self._waiting = None
            # A later result belongs to the next reader if we woke early.
            ready = self.available.is_set()
            completed = await authorize()
            if isinstance(completed, Response):
                self.progress.relay.discard_pending(self.progress.ordinal)
                return completed
            if (
                completed.user_role != "user"
                or _identity(completed) != self.identity
                or datetime.now(UTC) >= completed.idle_expires_at
                or not self.live()
            ):
                self.progress.relay.discard_pending(self.progress.ordinal)
                raise Unconfirmed()
            if self.failure is not None:
                return self.failure
            if not ready or loop.time() >= end:
                return self.pending(initial=False)
            reader: asyncio.Future[Response] = loop.create_future()
            self.readers.put_nowait(reader)
            try:
                async with asyncio.timeout_at(end):
                    response = await reader
            except TimeoutError:
                return self.pending(initial=False)
            if (
                not self.live()
                or datetime.now(UTC) >= completed.idle_expires_at
                or (
                    "X-GML-Standing-Partial" not in response.headers
                    and not self.progress.relay.readable(self.progress.ordinal)
                )
            ):
                raise Unconfirmed()
            return response
        finally:
            # A cancelled future may still occupy the single presentation slot.
            # Only this reader can have enqueued it, and no other reader can
            # enter until the handover is signalled.
            if not self.readers.empty():
                self.readers.get_nowait().cancel()
            self.reading = False
            if self._handover is not None:
                self._handover.set()


class Requests:
    """Single event-loop owner. Do not queue another intent behind a live one."""

    def __init__(self) -> None:
        self._relay: ChoiceRelay | None = None
        self._used: set[UUID] = set()
        self._slots: set[int] = set()
        self._item: Request | None = None
        self._running: set[asyncio.Task[None]] = set()

    async def _run(
        self, item: Request, execute: Callable[[Request], Awaitable[None]]
    ) -> None:
        try:
            with observing(item.progress):
                await execute(item)
        except Exception as error:
            from .request_diagnostics import diagnostic_research_failure

            diagnostic_research_failure(error)
        finally:
            item.progress.release()
            item.finished.set()
            item.progress.committed.set()
            item.mark_available()
            if self._item is item:
                _, deadline = item.progress.snapshot()
                if item.failure is None or deadline is None:
                    self._item = None
                else:
                    # Retain only the original safe error through its bounded
                    # readback window. Release all per-task business state.
                    left = (
                        min(deadline, item.until) - datetime.now(UTC)
                    ).total_seconds()
                    asyncio.get_running_loop().call_later(
                        max(0.0, left), self._expire, item, context=Context()
                    )

    def _expire(self, item: Request) -> None:
        if self._item is item:
            self._item = None
        item.failure = None

    def start(
        self,
        relay: ChoiceRelay,
        context: SafeAuthenticatedSessionContext,
        ordinal: int,
        key: UUID,
        execute: Callable[[Request], Awaitable[None]],
    ) -> Request:
        if (
            self._relay is not None
            and self._relay is not relay
            or type(key) is not UUID
            or key.version != 4
            or key in self._used
            or type(ordinal) is not int
            or ordinal not in (1, 2, 3, 4)
            or ordinal in self._slots
            or not relay.supports_readback(context.user_id, context.session_id)
        ):
            raise Unconfirmed()
        old = self._item
        if old is not None and (
            ordinal != old.progress.ordinal + 1
            or not old.available.is_set()
            or relay.readable(old.progress.ordinal)
        ):
            raise Unconfirmed()
        item = Request(
            key,
            Progress(relay, context.session_id, ordinal),
            _identity(context),
            min(context.absolute_expires_at, context.idle_expires_at),
        )
        if not item.live():
            raise Unconfirmed()
        self._relay = relay
        self._slots.add(ordinal)
        self._used.add(key)
        self._item = item
        task = asyncio.create_task(self._run(item, execute))
        self._running.add(task)
        task.add_done_callback(self._running.discard)
        return item

    def lookup(
        self,
        relay: ChoiceRelay,
        context: SafeAuthenticatedSessionContext,
        key: UUID,
        *,
        name: bool,
    ) -> Request:
        item = self._item
        if (
            item is None
            or item.key != key
            or relay is not self._relay
            or item.identity != _identity(context)
            or name != (item.progress.ordinal in (1, 3))
            or not relay.supports_readback(context.user_id, context.session_id)
            or not item.live()
        ):
            raise Unconfirmed()
        return item
