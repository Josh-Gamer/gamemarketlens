"""One synchronous-protocol ballot over cancellable, non-storing HTTP.

The BFF opens the dedicated SDK client before the journal issues a contact.
This does not enable vendor background mode, storage, polling or retries.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterable, Callable
from contextvars import copy_context
from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from uuid import UUID

import httpx
from openai import APIConnectionError, APITimeoutError, AsyncOpenAI

from game_market_intel.daily_product_usage import require_utc
from game_market_intel.research_reports import blind_wire
from game_market_intel.research_reports.automatic_model_lookup import (
    decode_response,
)
from game_market_intel.research_reports.automatic_model_recovery import (
    RECOVERY_RESPONSE_BYTES,
    ResponseLookupInvalid,
)
from game_market_intel.research_reports.cost_provider import (
    MODEL_DISPATCH_MINIMUM_SECONDS,
)
from game_market_intel.research_reports.quality_pair.content import Row

from .experiment_timing import blind_trace, margin, request_reference

BLIND_HTTP_SECONDS = 120.0
_SETUP_SECONDS = 30.0
_MIN_SETTLE_SECONDS = 7.0


class WireDeadline(TimeoutError):
    """One total deadline, even when the last operation still has time."""


class HeaderTimeout(TimeoutError):
    """Read timed out before the SDK handed off a response."""


class BodyTimeout(TimeoutError):
    """Read timed out inside the streaming response."""


class InterruptedBody(ConnectionError):
    """The headers were obtained but the payload was interrupted."""


class ResponseStatus(ResponseLookupInvalid):
    """Stop at non-success headers before the SDK buffers an error body."""


class ResponseTooLarge(ResponseLookupInvalid):
    """The decoded byte limit was exceeded."""


class ResponseMalformed(ResponseLookupInvalid):
    """The delivered body was not a valid unique-key JSON document."""


class ResponseEncoding(ResponseMalformed):
    """The response cannot be decoded safely."""


class ResponseStructure(ResponseMalformed):
    """Valid JSON without the required response object."""


@dataclass
class _Progress:
    size: int = 0
    stage: str = "setup"
    status: int | None = None
    received: float | None = None

    def report(self, start: float, end: float, error: BaseException | None) -> None:
        try:
            now = self.received if self.received is not None else time.monotonic()
            logger = logging.getLogger(__name__)
            emit = (
                logger.warning
                if error or self.stage.startswith("close_")
                else logger.info
            )
            emit(
                "study_blind_wire request_id=%s stage=%s elapsed_ms=%d limit_ms=%d "
                "remaining_ms=%d decoded_bytes=%d http=%s outcome=%s",
                request_reference(),
                self.stage,
                int((now - start) * 1000),
                int((end - start) * 1000),
                max(0, int((end - now) * 1000)),
                self.size,
                self.status,
                (reason(error) or "unknown") if error else "read",
            )
        except Exception:
            pass


def reason(error: BaseException) -> str | None:
    if isinstance(error, WireDeadline):
        return "request_timeout"
    if isinstance(error, ResponseTooLarge):
        return "response_size"
    if isinstance(error, ResponseStatus):
        return "provider_status"
    if isinstance(error, ResponseEncoding):
        return "response_encoding"
    if isinstance(error, ResponseStructure):
        return "response_structure"
    if isinstance(error, ResponseMalformed):
        return "response_parse"
    if isinstance(error, HeaderTimeout):
        return "headers_timeout"
    if isinstance(error, BodyTimeout):
        return "body_timeout"
    if isinstance(error, InterruptedBody):
        return "response_interrupted"
    if isinstance(error, APITimeoutError):
        if isinstance(error.__cause__, httpx.ConnectTimeout):
            return "connect_timeout"
        if isinstance(error.__cause__, httpx.WriteTimeout):
            return "write_timeout"
        if isinstance(error.__cause__, httpx.PoolTimeout):
            return "pool_timeout"
        return None
    if isinstance(error, APIConnectionError):
        return "connection"
    if isinstance(error, PermissionError):
        return "permission"
    return None


@dataclass(frozen=True)
class BlindBudget:
    """One absolute business cutoff. Dispatch-only fences remain separate."""

    started: datetime
    until: datetime
    ceiling: float = BLIND_HTTP_SECONDS
    send_until: datetime | None = None

    def __post_init__(self) -> None:
        require_utc(self.started)
        require_utc(self.until)
        if self.send_until is not None:
            require_utc(self.send_until)
        if not MODEL_DISPATCH_MINIMUM_SECONDS <= self.ceiling <= BLIND_HTTP_SECONDS:
            raise ValueError("Invalid review timeout.")

    def allowance(self, now: datetime, deadline: datetime) -> float:
        return self.window(now, deadline)[0]

    def window(self, now: datetime, deadline: datetime) -> tuple[float, float]:
        """Separate the per-request cap from the absolute business budget."""
        require_utc(now)
        require_utc(deadline)
        elapsed = (now - self.started).total_seconds()
        # A new read, two writes and their readbacks still have to fit.
        # Use the observed authorization/issue/confirmation duration once.
        tail = max(_MIN_SETTLE_SECONDS, elapsed)
        room = (min(self.until, deadline) - now).total_seconds() - tail
        limited = min(room, self.ceiling)
        short = elapsed < 0 or limited < MODEL_DISPATCH_MINIMUM_SECONDS
        margin("model_settle_margin", tail)
        margin("model_wire_budget", limited, insufficient=short)
        if short:
            raise PermissionError("Insufficient review and settlement time.")
        return limited, room


def _remaining(end: float) -> float:
    remaining = end - time.monotonic()
    if remaining <= 0:
        raise WireDeadline()
    return remaining


async def _read(
    chunks: AsyncIterable[bytes], end: float, progress: _Progress | None = None
) -> bytearray:
    content = bytearray()
    async for chunk in chunks:
        _remaining(end)
        if progress is not None:
            progress.size += len(chunk)
        if len(content) + len(chunk) > RECOVERY_RESPONSE_BYTES:
            raise ResponseTooLarge()
        content.extend(chunk)
    received = time.monotonic()
    if received >= end:
        raise WireDeadline()
    if progress is not None:
        progress.received = received
    return content


def _decode(content: bytearray) -> object:
    try:
        value = decode_response(content)
    except UnicodeDecodeError:
        raise ResponseEncoding() from None
    except (ResponseLookupInvalid, ValueError, RecursionError):
        raise ResponseMalformed() from None
    if not isinstance(value, dict):
        raise ResponseStructure()
    return value


class BlindResponses:
    """A fresh, single-use transport owned by the synchronous panel Worker."""

    def __init__(
        self, client: AsyncOpenAI, http: httpx.AsyncClient, runner: asyncio.Runner
    ) -> None:
        if (
            str(client.base_url) != "https://api.openai.com/v1/"
            or client.max_retries != 0
            or http.follow_redirects
            or http.trust_env
        ):
            raise PermissionError("Invalid blind transport.")
        self.http = http
        self.runner = runner
        self.api = client.responses.with_streaming_response
        self.used = False
        self._guard: Callable[[], None] | None = None

    def arm(self, guard: Callable[[], None], *, until: float) -> None:
        if self._guard is not None or self.used:
            raise PermissionError("Repeated blind guard.")
        if not isfinite(until):
            raise PermissionError("Invalid absolute network cutoff.")
        self._guard = guard
        self._until = until

    def retrieve(self, identifier: UUID, response: str, seconds: float) -> object:
        raise PermissionError("No blind retrieval.")

    def create(self, operation: UUID, wire: Row, seconds: float) -> object:
        if (
            self.used
            or self._guard is None
            or wire.get("background") is not False
            or wire.get("store") is not False
            or wire.get("stream", False) is not False
            or not isfinite(seconds)
            or not 0 < seconds <= BLIND_HTTP_SECONDS
        ):
            raise PermissionError("Invalid or repeated blind transmission.")
        self.used = True
        start = time.monotonic()
        end = min(self._until, start + seconds)
        if self._until - start < MODEL_DISPATCH_MINIMUM_SECONDS:
            raise PermissionError("Insufficient time after dispatch preparation.")
        return self.runner.run(
            self._post(operation, wire, start, end), context=copy_context()
        )

    async def _post(
        self, operation: UUID, wire: Row, start: float, end: float
    ) -> object:
        guard = self._guard
        if guard is None:
            raise PermissionError("Missing blind guard.")
        expected = (
            blind_wire.request_body(wire) if blind_wire.citation_request(wire) else None
        )
        progress = _Progress()
        trace = blind_trace()

        async def record(name: str, info: object) -> None:
            if name in (
                "http11.send_request_headers.started",
                "http2.send_request_headers.started",
            ):
                _remaining(end)
                guard()
            if trace is not None:
                try:
                    await trace.trace(name, None)
                    if trace.pending:
                        progress.stage = next(reversed(trace.pending))
                except Exception:
                    pass

        async def observe(request: httpx.Request) -> None:
            _remaining(end)
            guard()
            if expected is not None:
                blind_wire.require_body(expected, request.content)
            request.extensions["trace"] = record

        async def headers(response: httpx.Response) -> None:
            progress.status = response.status_code
            progress.stage = "headers"
            _remaining(end)
            # The SDK otherwise eagerly reads arbitrary error bodies.
            if not response.is_success:
                raise ResponseStatus()
            if response.headers.get("content-encoding", "identity") != "identity":
                raise ResponseEncoding()
            progress.stage = "body"

        self.http.event_hooks["request"].insert(0, observe)
        self.http.event_hooks["response"].append(headers)
        failure: BaseException | None = None
        content: bytearray | None = None
        first_read: Exception | None = None
        try:
            cutoff = asyncio.timeout(_remaining(end))
            try:
                async with cutoff:
                    remaining = _remaining(end)
                    short = min(_SETUP_SECONDS, remaining)
                    timeout = httpx.Timeout(
                        remaining, connect=short, pool=short, write=short
                    )
                    async with self.api.create(
                        **wire,
                        timeout=timeout,
                        extra_headers={
                            "X-Client-Request-Id": f"gml-study-{operation}",
                            "Accept-Encoding": "identity",
                        },
                    ) as response:
                        _remaining(end)
                        # Identity encoding only. HTTPX's convenience iterator waits
                        # for aclose before exposing EOF. Read the transport stream
                        # directly so clean EOF and teardown are distinct events.
                        stream = response.http_response.stream
                        if not isinstance(stream, httpx.AsyncByteStream):
                            raise ResponseStructure()
                        try:
                            content = await _read(stream, end, progress)
                        except Exception as error:
                            first_read = error
                            raise
                        progress.stage = "closing"
            except Exception as cleanup:
                if first_read is not None and first_read is not cleanup:
                    raise first_read from None
                if content is None:
                    raise
                progress.stage = (
                    "close_timeout"
                    if isinstance(cleanup, TimeoutError)
                    else "close_error"
                )
            else:
                progress.stage = "parse"
            return _decode(content)
        except APIConnectionError as error:
            if isinstance(error, APITimeoutError) and isinstance(
                error.__cause__, httpx.ReadTimeout
            ):
                failure = HeaderTimeout()
                raise failure from None
            if isinstance(
                error.__cause__,
                (
                    ResponseStatus,
                    ResponseMalformed,
                    PermissionError,
                    WireDeadline,
                    blind_wire.BlindWireError,
                ),
            ):
                failure = error.__cause__
                raise failure from None
            failure = error
            raise
        except httpx.ReadTimeout:
            failure = BodyTimeout()
            raise failure from None
        except (httpx.RemoteProtocolError, httpx.ReadError) as error:
            if progress.stage != "body":
                failure = error
                raise
            failure = InterruptedBody()
            raise failure from None
        except TimeoutError:
            failure = WireDeadline()
            raise failure from None
        except BaseException as error:
            failure = error
            raise
        finally:
            try:
                self.http.event_hooks["request"].remove(observe)
                self.http.event_hooks["response"].remove(headers)
                if trace is not None:
                    timed = isinstance(failure, APITimeoutError)
                    trace.finish(TimeoutError() if timed else failure)
            except Exception:
                pass
            progress.report(start, end, failure)
