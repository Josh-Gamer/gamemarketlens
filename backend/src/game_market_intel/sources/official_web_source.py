"""One-use Tavily transport, gated by exact durable accounting callbacks.

The owned C phase supplies each discovery/extraction call with its admitted
supplier turn, fee reservation and owner/request/lease binding. Complete-response
metadata is retained before content validation; it does not settle credits or
money. Ordinary source errors and uncertain dispatch preserve unknown fees.
"""

from __future__ import annotations

import asyncio
import logging
import math
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal, Self

import httpx
from pydantic import Field, SecretStr, model_validator

from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_web_projection import (
    OfficialWebInvalid,
    WebExtractSnapshot,
    WebSearchSnapshot,
    project_web_extract,
    project_web_search,
)
from game_market_intel.sources.official_web_request import (
    WEB_EXTRACT_BYTES,
    WEB_SEARCH_BYTES,
    OfficialWebExtract,
    OfficialWebSearch,
)
from game_market_intel.sources.official_web_response import (
    WebResponseReceipt,
    observe_web_response,
)

type WebRequest = OfficialWebSearch | OfficialWebExtract
type WebSnapshot = WebSearchSnapshot | WebExtractSnapshot
type WebFailure = Literal[
    "web_timeout",
    "web_permission",
    "web_rate_limited",
    "web_allowance",
    "web_request_rejected",
    "web_upstream",
    "web_response_invalid",
]


class WebObservation(Closed):
    """Bounded metadata, including the final rejected chunk; no fee settlement."""

    status_code: int = Field(ge=100, le=599)
    received_bytes: int = Field(ge=0, le=WEB_EXTRACT_BYTES + 8192)
    body_complete: bool
    elapsed_ms: int = Field(ge=0, le=300_000)


class WebResponseObservation(WebObservation):
    """Versioned complete-response receipt; legacy observation bytes stay intact."""

    version: Literal["official-web-response-observation-v2"] = (
        "official-web-response-observation-v2"
    )
    receipt: WebResponseReceipt

    @model_validator(mode="after")
    def complete_response(self) -> Self:
        if (
            self.status_code != 200
            or not self.body_complete
            or self.received_bytes != self.receipt.response_bytes
        ):
            raise ValueError("Web receipt differs from its complete response.")
        return self


class OfficialWebSourceError(ValueError):
    """A bounded supplier failure, separate from authority/accounting failures."""

    def __init__(self, code: WebFailure) -> None:
        self.code = code
        super().__init__(code)


class OfficialWebTransportError(OfficialWebSourceError):
    """No response headers; neither non-execution nor zero cost is established."""


class OfficialWebExecutionExpired(RuntimeError):
    """Bound execution expiry is a hard stop, not an ordinary source omission."""


@dataclass
class _Progress:
    status: int | None = None
    received: int = 0
    complete: bool = False
    receipt: WebResponseReceipt | None = None


class OfficialWebSource:
    def __init__(
        self,
        request: WebRequest,
        *,
        api_key: SecretStr,
        deadline: float,
        check: Callable[[WebRequest], None],
        before_dispatch: Callable[[WebRequest], Awaitable[None]],
        on_response: Callable[[WebObservation], Awaitable[None]],
        synthetic: bool,
        transport: httpx.AsyncBaseTransport | None = None,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if synthetic and not isinstance(transport, httpx.MockTransport):
            raise ValueError("Synthetic web acquisition requires a mock transport.")
        if not math.isfinite(deadline):
            raise ValueError("A finite bound web deadline is required.")
        key = api_key.get_secret_value()
        if not 1 <= len(key) <= 4096 or any(not 33 <= ord(c) <= 126 for c in key):
            raise ValueError("Invalid web credential format.")
        self._request = type(request).model_validate_json(request.model_dump_json())
        self._key, self._deadline = api_key, deadline
        self._dispatch, self._observe = before_dispatch, on_response
        self._transport, self._utc, self._clock = transport, utc_clock, clock
        self._attempted = False
        self._pending: WebObservation | None = None

        def current(value: WebRequest) -> None:
            try:
                check(value)
            except httpx.HTTPError:
                raise RuntimeError("Current web authority is unavailable.") from None

        self._check = current
        search = isinstance(request, OfficialWebSearch)
        self._endpoint = "https://api.tavily.com/" + ("search" if search else "extract")
        self._seconds = 10.0 if search else 12.0
        self._bytes = WEB_SEARCH_BYTES if search else WEB_EXTRACT_BYTES

    @property
    def pending_observation(self) -> WebObservation | None:
        return self._pending

    def _remaining(self) -> float:
        remaining = self._deadline - self._clock()
        if remaining <= 0:
            raise OfficialWebExecutionExpired("The bound web execution expired.")
        return remaining

    async def acquire(self) -> WebSnapshot:
        request = self._request
        self._check(request)
        self._remaining()
        if self._attempted:
            raise ValueError("A web dispatch cannot be replayed by its transport.")
        self._attempted = True
        async with asyncio.timeout(self._remaining()):
            await self._dispatch(request)
        self._check(request)
        started = self._clock()
        progress = _Progress()
        budget = asyncio.timeout(min(self._seconds, self._remaining()))
        try:
            try:
                async with budget:
                    body = await self._receive(progress, started)
            except TimeoutError:
                if not budget.expired():
                    raise
                self._remaining()
                if progress.status is None:
                    raise OfficialWebTransportError("web_timeout") from None
                raise OfficialWebSourceError("web_timeout") from None
        finally:
            if progress.status is not None:
                self._pending = WebObservation(
                    status_code=progress.status,
                    received_bytes=progress.received,
                    body_complete=progress.complete,
                    elapsed_ms=min(
                        300_000, max(0, math.ceil((self._clock() - started) * 1000))
                    ),
                )
                if progress.receipt is not None:
                    self._pending = WebResponseObservation(
                        **self._pending.model_dump(), receipt=progress.receipt
                    )
                remaining = self._deadline - self._clock()
                if remaining > 0:
                    async with asyncio.timeout(remaining):
                        await self._observe(self._pending)
                    self._pending = None
        self._check(request)
        self._remaining()
        try:
            if isinstance(request, OfficialWebSearch):
                result: WebSnapshot = project_web_search(body, request, self._utc())
            else:
                result = project_web_extract(body, request, self._utc())
        except OfficialWebInvalid:
            logging.getLogger(__name__).warning(
                "Tavily receipt stage=projection endpoint=%s result=invalid",
                "search" if isinstance(request, OfficialWebSearch) else "extract",
            )
            raise OfficialWebSourceError("web_response_invalid") from None
        self._check(request)
        self._remaining()
        return result

    async def _receive(self, progress: _Progress, started: float) -> bytes:
        try:
            transport = self._transport
            if transport is None:
                transport = httpx.AsyncHTTPTransport(retries=0, trust_env=False)
            async with httpx.AsyncClient(
                transport=transport, trust_env=False, follow_redirects=False
            ) as client:
                async with client.stream(
                    "POST",
                    self._endpoint,
                    json=self._request.parameters,
                    headers={
                        "Authorization": "Bearer " + self._key.get_secret_value(),
                        "Accept": "application/json",
                        "Accept-Encoding": "identity",
                    },
                    timeout=min(self._seconds, self._remaining()),
                ) as response:
                    progress.status = response.status_code
                    self._check(self._request)
                    codes: dict[int, WebFailure] = {
                        400: "web_request_rejected",
                        401: "web_permission",
                        403: "web_permission",
                        422: "web_request_rejected",
                        429: "web_rate_limited",
                        432: "web_allowance",
                        433: "web_allowance",
                        434: "web_rate_limited",
                    }
                    if progress.status in codes:
                        raise OfficialWebSourceError(codes[progress.status])
                    if progress.status >= 500:
                        raise OfficialWebSourceError("web_upstream")
                    length = response.headers.get("content-length")
                    if (
                        progress.status != 200
                        or response.headers.get("content-type", "")
                        .split(";")[0]
                        .strip()
                        .lower()
                        != "application/json"
                        or response.headers.get("content-encoding", "identity")
                        .strip()
                        .lower()
                        != "identity"
                        or (
                            length is not None
                            and (
                                not length.isascii()
                                or not length.isdecimal()
                                or len(length) > 10
                                or int(length) > self._bytes
                            )
                        )
                    ):
                        raise OfficialWebSourceError("web_response_invalid")
                    body = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=8192):
                        progress.received += len(chunk)
                        if progress.received > self._bytes:
                            raise OfficialWebSourceError("web_response_invalid")
                        self._check(self._request)
                        self._remaining()
                        if self._clock() - started >= self._seconds:
                            raise OfficialWebSourceError("web_timeout")
                        body.extend(chunk)
                    progress.complete = True
                    # Capture independently before projection or late expiry.
                    if body:
                        progress.receipt = observe_web_response(
                            bytes(body), self._bytes
                        )
                    self._remaining()
                    if self._clock() - started >= self._seconds:
                        raise OfficialWebSourceError("web_timeout")
                    return bytes(body)
        except httpx.TimeoutException:
            self._remaining()
            if progress.status is None:
                raise OfficialWebTransportError("web_timeout") from None
            raise OfficialWebSourceError("web_timeout") from None
        except httpx.HTTPError:
            self._remaining()
            if progress.status is None:
                raise OfficialWebTransportError("web_upstream") from None
            code: WebFailure = (
                "web_response_invalid"
                if progress.status == 200 and not progress.complete
                else "web_upstream"
            )
            raise OfficialWebSourceError(code) from None
