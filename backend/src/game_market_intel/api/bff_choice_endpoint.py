"""Private single-use selection retrieval. No browser or general login."""

from __future__ import annotations

import asyncio
import logging
import re
from concurrent.futures import Future
from datetime import UTC, datetime
from threading import Lock
from typing import TYPE_CHECKING, Never

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from starlette.responses import Response

from game_market_intel.services.experiment_turn import Unconfirmed

from . import bff_choice_presence as presence
from . import bff_choice_wire as wire
from .bff_session_runtime import canonical_origin
from .bff_standing_handoff import ChoiceRelay, ServiceRound
from .bff_tenth_wait import TenthWait
from .web_cache import PRIVATE_CACHE_HEADERS

if TYPE_CHECKING:
    from collections.abc import Callable

    from starlette.types import ASGIApp, Message, Receive, Scope, Send


def _utc() -> datetime:
    return datetime.now(UTC)


class Receiver:
    """The service has the approved public identity, never its private key."""

    def __init__(
        self,
        origin: str,
        public: str,
        plan: str,
        *,
        now: Callable[[], datetime] = _utc,
        wait: TenthWait | None = None,
    ) -> None:
        if (
            not canonical_origin(origin)
            or not origin.startswith("https://")
            or ":" in origin.removeprefix("https://")
            or len({public, plan, "0" * 64}) != 3
            or not all(re.fullmatch("[a-f0-9]{64}", x) for x in (public, plan))
            or (wait is not None and (type(wait) is not TenthWait or wait.plan != plan))
        ):
            raise ValueError("Invalid choice installation.")
        self.origin = origin
        self._key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(public))
        self._plan = plan
        self.wait = wait
        self._now = now
        self._guard = Lock()
        self._stop: Future[None] = Future()
        self._relay: ChoiceRelay | None = None
        self._current: Callable[[], bool] | None = None
        self._window: tuple[datetime, datetime] | None = None
        self._next = 2
        self._receipt: str | None = None
        self._presence: presence.Presence | None = None

    def __reduce__(self) -> Never:
        raise TypeError("Transient binding.")

    def bind(self, service: ServiceRound, active: Callable[[], bool]) -> ChoiceRelay:
        with self._guard:
            if (
                self._stop.done()
                or self._relay is not None
                or service.wait != self.wait
                or active() is not True
            ):
                raise Unconfirmed()
            self._receipt = wire.boot_receipt(
                self.origin,
                self._key.public_bytes_raw().hex(),
                self._plan,
                service.boot,
            )
            self._window = service.window.starts, service.window.ends
            lease = presence.Presence(*self._window, self._now, self.close)
            self._presence = lease

            def current() -> bool:
                return active() is True and lease.active()

            self._relay = ChoiceRelay(
                service,
                stopped=self._stop,
                now=self._now,
                current=current,
                lease_live=lease.active,
            )
            self._current = active
            return self._relay

    def receipt(self) -> str:
        with self._guard:
            if self._receipt is None or self._relay is None or self._stop.done():
                raise Unconfirmed()
            return self._receipt

    def close(self) -> None:
        with self._guard:
            if not self._stop.done():
                self._stop.set_result(None)
                if self._presence is not None:
                    self._presence.close()

    def remaining(
        self,
        issued: datetime,
        cutoff: datetime,
        *,
        signal: bool = False,
        reading: presence.Reading | None = None,
    ) -> float:
        now = self._now()
        if reading is not None and reading.number is not None:
            reading.observe(reading.number, issued, now)
        if (
            self._stop.done()
            or self._current is None
            or self._current() is not True
            or self._presence is None
            or not self._presence.active()
            or self._window is None
            or not self._window[0] <= issued <= now < cutoff <= self._window[1]
            or self._relay is None
            or (not self._relay.presence_allowed() if signal else self._relay.closed)
        ):
            raise Unconfirmed()
        return (cutoff - now).total_seconds()

    async def respond(self, data: bytes, send: Send) -> None:
        reading = presence.Reading()
        kind = _kind(data)
        complete = False
        try:
            if kind == "ready":
                await self._notice(data, send, reading)
            elif kind == "receipt":
                await self._receipt_only(data, send, reading)
            elif kind == "presence":
                await self._heartbeat(data, send, reading)
            else:
                await self._selection(data, send, reading)
            complete = True
        finally:
            # The deployment's unique receiver binds these ordinals to one
            # round. Never log unverified fields, a plan or an absolute time.
            if reading.number is not None:
                try:
                    # Use the server's INFO sink without raising SDK verbosity.
                    logging.getLogger("uvicorn.error.gml_choice_clock").info(
                        "choice_clock kind=%s ordinal=%d age_us=%s sent=%s",
                        kind,
                        reading.number,
                        reading.age_us,
                        complete,
                    )
                except Exception:
                    pass

    async def _notice(self, data: bytes, send: Send, reading: presence.Reading) -> None:
        from . import bff_choice_ready as ready

        step, issued, end = ready.read(data, self._key, self.receipt())
        reading.number = step
        relay = self._relay
        if relay is None or self._next != (2 if step == 1 else 4):
            raise Unconfirmed()
        async with asyncio.timeout(self.remaining(issued, end, reading=reading)):
            bound = await asyncio.to_thread(relay.ready_until, step)
            relay.notices.reserve(step, min(end, bound))
            try:
                reply = Response(
                    ready.acknowledgement(data[64:]),
                    media_type=wire.MIME,
                    headers=PRIVATE_CACHE_HEADERS,
                )
                self.remaining(issued, end)
                await send(
                    {
                        "type": "http.response.start",
                        "status": 200,
                        "headers": reply.raw_headers,
                    }
                )
                self.remaining(issued, end)
                await send({"type": "http.response.body", "body": reply.body})
                self.remaining(issued, end)
                relay.notices.publish(step)
            except BaseException:
                relay.notices.close()
                raise

    async def _selection(
        self, data: bytes, send: Send, reading: presence.Reading
    ) -> None:
        # A readiness signal never advances this sequence.
        number, challenge, parent, issued, cutoff = wire.verify_request(
            data, self._key, self._plan, self.origin
        )
        reading.number = number
        with self._guard:
            relay = self._relay
            if number != self._next or relay is None:
                raise Unconfirmed()
            self._next += 2
        try:
            budget = self.remaining(issued, cutoff, reading=reading)
            async with asyncio.timeout(budget) as transfer:
                # The event loop still has to accept the commit notification.
                event = await asyncio.to_thread(
                    relay.take, challenge, parent, number=number, until=cutoff
                )
                if event.witnessed >= issued:
                    raise Unconfirmed()
                if event.transfer_end is not None and event.transfer_end < cutoff:
                    cutoff = event.transfer_end
                    bound = transfer.when()
                    if bound is None:
                        raise Unconfirmed()
                    current = asyncio.get_running_loop().time()
                    transfer.reschedule(
                        min(bound, current + self.remaining(issued, cutoff))
                    )
                body = wire.encode_reply(event, data[64:])
                self.remaining(issued, cutoff)
                response = Response(
                    body,
                    media_type=wire.MIME,
                    headers={
                        **PRIVATE_CACHE_HEADERS,
                        "X-Content-Type-Options": "nosniff",
                    },
                )
                await send(
                    {
                        "type": "http.response.start",
                        "status": 200,
                        "headers": response.raw_headers,
                    }
                )
                self.remaining(issued, cutoff)
                await send({"type": "http.response.body", "body": body})
        except BaseException:
            self.close()
            raise

    async def _heartbeat(
        self, data: bytes, send: Send, reading: presence.Reading
    ) -> None:
        lease, active = self._presence, self._current
        try:
            receipt = self.receipt()
        except Unconfirmed as exc:
            expired = lease is not None and lease.expired
            rule = "timer_expired" if expired else "receiver"
            raise presence.Refused(rule) from exc
        try:
            number, issued, end = presence.read(data, self._key, receipt)
        except Unconfirmed as exc:
            raise presence.Refused("binding") from exc
        reading.number = number
        if active is None or lease is None:
            raise presence.Refused("receiver")
        try:
            if active() is not True:
                self.close()
                raise presence.Refused("authority")
            if self._relay is None or not self._relay.presence_allowed():
                rule = "timer_expired" if lease.expired else "relay"
                self.close()
                raise presence.Refused(rule)
            lease.accept(number, issued, end, reading=reading)
        except Unconfirmed:
            # A stale authenticated message cannot extend or cancel a live lease.
            raise
        except BaseException:
            self.close()
            raise
        try:
            async with asyncio.timeout(self.remaining(issued, end, signal=True)):
                reply = Response(
                    presence.acknowledgement(data[64:]),
                    media_type=wire.MIME,
                    headers=PRIVATE_CACHE_HEADERS,
                )
                await send(
                    {
                        "type": "http.response.start",
                        "status": 200,
                        "headers": reply.raw_headers,
                    }
                )
                self.remaining(issued, end, signal=True)
                await send({"type": "http.response.body", "body": reply.body})
                lease.sent(number)
        except BaseException:
            self.close()
            raise

    async def _receipt_only(
        self, data: bytes, send: Send, reading: presence.Reading
    ) -> None:
        lease = self._presence
        if lease is None:
            raise presence.Refused("receiver")
        issued, until, body = lease.original(data, self._key, self.receipt(), reading)
        # No call to accept, selection, or any business operation.
        self.remaining(issued, until, signal=True)
        async with asyncio.timeout(lease.receipt_remaining(reading)):
            reply = Response(body, media_type=wire.MIME, headers=PRIVATE_CACHE_HEADERS)
            await send(
                {
                    "type": "http.response.start",
                    "status": 200,
                    "headers": reply.raw_headers,
                }
            )
            self.remaining(issued, until, signal=True)
            lease.receipt_remaining(reading)
            await send({"type": "http.response.body", "body": body})


def _kind(data: bytes) -> str:
    from . import bff_choice_ready as ready

    if data.startswith(ready.PREFIX, 64):
        return "ready"
    if data.startswith(presence.LOOKUP, 64):
        return "receipt"
    return "presence" if data.startswith(presence.PREFIX, 64) else "selection"


async def _read(scope: Scope, receive: Receive, origin: str) -> bytes:
    if (
        scope["scheme"] != "https"
        or scope["method"] != "POST"
        or scope.get("query_string", b"")
        or scope.get("root_path", "")
        or scope.get("raw_path") != wire.PATH.encode()
    ):
        raise Unconfirmed()
    headers: dict[bytes, list[bytes]] = {}
    for name, value in scope["headers"]:
        headers.setdefault(name.lower(), []).append(value)
    if (
        headers.get(b"host") != [origin.removeprefix("https://").encode()]
        or headers.get(b"content-type") != [wire.MIME.encode()]
        or headers.get(b"accept") != [wire.MIME.encode()]
        # A proxy can replace the client's identity preference. This endpoint
        # never negotiates compression. The signed body must still be unencoded.
        or headers.get(b"accept-encoding")
        not in ([b"identity"], [b"br, gzip"], [b"gzip, br"])
        or headers.keys()
        & {
            b"cookie",
            b"authorization",
            b"proxy-authorization",
            b"origin",
            b"referer",
            b"content-encoding",
            b"transfer-encoding",
        }
    ):
        raise Unconfirmed()
    (length,) = headers[b"content-length"]
    if not re.fullmatch(rb"[1-9][0-9]{0,3}", length) or not 64 < int(length) <= 2048:
        raise Unconfirmed()
    buf = bytearray()
    async with asyncio.timeout(8):
        while True:
            part = await receive()
            if part["type"] != "http.request":
                raise Unconfirmed()
            chunk = part.get("body", b"")
            if len(buf) + len(chunk) > int(length):
                raise Unconfirmed()
            buf.extend(chunk)
            if not part.get("more_body", False):
                break
    if len(buf) != int(length):
        raise Unconfirmed()
    return bytes(buf)


def _diagnose(stage: str, exc: Exception, started: bool) -> None:
    """Only closed categories can reach the service log, even on malformed input."""
    try:
        rule = "unexpected"
        if isinstance(exc, Unconfirmed):
            rule = "unconfirmed"
        elif isinstance(exc, TimeoutError):
            rule = "timeout"
        elif stage == "envelope" and isinstance(exc, (KeyError, ValueError)):
            rule = "headers"
        if isinstance(exc, presence.Refused) and exc.rule in {
            "receiver",
            "binding",
            "authority",
            "relay",
            "sequence",
            "closed",
            "timer_expired",
            "prior_lease",
            "window",
            "age",
            "interval",
        }:
            rule = exc.rule
        logging.getLogger(__name__).warning(
            "choice_rejected stage=%s rule=%s started=%s", stage, rule, started
        )
    except Exception:
        return


class ChoiceEndpoint:
    """Handle the private receiver inside the fixed origin guard."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        receiver: Receiver,
        ready: Callable[[], bool],
    ) -> None:
        self.app = app
        self.receiver = receiver
        self.ready = ready

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            try:
                await self.app(scope, receive, send)
            finally:
                self.receiver.close()
            return
        if scope["type"] != "http" or scope["path"] != wire.PATH:
            if (
                scope["type"] == "http"
                and scope["path"] == "/api/v1/session"
                and scope["method"] == "GET"
                and self.receiver.wait is not None
                and self.ready() is True
            ):
                scope["gmi.name_wait"] = self.receiver._relay
            await self.app(scope, receive, send)
            return
        started = False
        stage = "ready"

        async def guarded(message: Message) -> None:
            nonlocal stage, started
            stage = "response_ready"
            if self.ready() is not True:
                raise Unconfirmed()
            started = True
            stage = "send"
            await send(message)

        try:
            if self.ready() is not True:
                raise Unconfirmed()
            stage = "envelope"
            data = await _read(scope, receive, self.receiver.origin)
            stage = _kind(data)
            await self.receiver.respond(data, guarded)
        except Exception as exc:
            _diagnose(stage, exc, started)
            if not started:
                await Response(status_code=404, headers=PRIVATE_CACHE_HEADERS)(
                    scope, receive, send
                )
