"""One bounded Steam News request; C product/journal integration remains separate."""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Literal

import httpx

from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.sources.steam_news import (
    NEWS_BYTES,
    NEWS_EXCERPT_CHARACTERS,
    SteamNewsInvalid,
    SteamNewsRequest,
    SteamNewsSnapshot,
    project_steam_news,
)

if TYPE_CHECKING:
    from game_market_intel.research_reports.news_collection_completion import (
        NewsTransportFailure,
    )

NEWS_SECONDS = 8.0
NEWS_ENDPOINT = "https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/"
type NewsFailure = Literal[
    "news_timeout",
    "news_permission",
    "news_rate_limited",
    "news_unavailable",
    "news_request_rejected",
    "news_upstream",
    "news_response_invalid",
]


class SteamNewsSourceError(ValueError):
    def __init__(self, code: NewsFailure) -> None:
        self.code = code
        super().__init__(code)


class SteamNewsTransportError(SteamNewsSourceError):
    """A completed local transport failure, not an uncertain journal commit."""

    def __init__(self, reason: NewsTransportFailure) -> None:
        super().__init__(reason)
        self.reason = reason


class SteamNewsSource:
    """A one-use transport, not an authority or durable accounting implementation.

    check must enforce the current exact owner, identity, policy, collection and
    storage permission, execution deadline and quota. before_dispatch commits the
    reserved request's dispatch and rejects replay. on_response commits only safe
    observations; it does not prove evidence validity or fee settlement. A typed
    no-response transport failure is distinct from cancellation or journal failure;
    only the durable owner can classify its explicitly included source price.
    No route or runtime composition instantiates this preparatory C adapter yet.
    """

    def __init__(
        self,
        request: SteamNewsRequest,
        *,
        check: Callable[[SteamNewsRequest], None],
        before_dispatch: Callable[[SteamNewsRequest], Awaitable[None]],
        on_response: Callable[[CollectionObservation], Awaitable[None]],
        synthetic: bool,
        transport: httpx.AsyncBaseTransport | None = None,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if synthetic and not isinstance(transport, httpx.MockTransport):
            raise ValueError("Synthetic news requires an explicit mock transport.")
        self._request, self._check = request, check
        self._dispatch, self._observe = before_dispatch, on_response
        self._transport, self._utc, self._clock = transport, utc_clock, clock
        self._attempted = False
        self._dispatch_acknowledged = False
        self._response_started = False

    async def acquire(self) -> SteamNewsSnapshot:
        request = self._request
        self._check(request)
        # Steam's cutoff is exclusive and second-grained. Include the final
        # requested second, then apply the exact retained publication window.
        enddate = math.floor(request.window_end.timestamp()) + 1
        if request.window_end > self._utc() or not 0 < enddate <= 4_294_967_295:
            raise SteamNewsSourceError("news_request_rejected")
        if self._attempted:
            raise ValueError("A news dispatch cannot be replayed by its transport.")
        self._attempted = True
        started = self._clock()
        budget = asyncio.timeout(NEWS_SECONDS)
        try:
            async with budget:
                await self._dispatch(request)
                self._dispatch_acknowledged = True
                self._check(request)
                result = await self._receive(enddate, started)
                self._check(request)
                if self._clock() - started >= NEWS_SECONDS:
                    raise SteamNewsSourceError("news_timeout")
                return result
        except TimeoutError:
            if not budget.expired():
                raise
            if self._dispatch_acknowledged and not self._response_started:
                raise SteamNewsTransportError("news_timeout") from None
            raise SteamNewsSourceError("news_timeout") from None

    async def _receive(self, enddate: int, started: float) -> SteamNewsSnapshot:
        status: int | None = None
        received = 0
        complete = False
        try:
            remaining = NEWS_SECONDS - (self._clock() - started)
            if remaining <= 0:
                raise SteamNewsSourceError("news_timeout")
            async with httpx.AsyncClient(
                transport=self._transport, trust_env=False, follow_redirects=False
            ) as client:
                async with client.stream(
                    "GET",
                    NEWS_ENDPOINT,
                    params={
                        "appid": str(self._request.steam_app_id),
                        "count": str(self._request.count),
                        "maxlength": str(NEWS_EXCERPT_CHARACTERS),
                        "enddate": str(enddate),
                    },
                    headers={
                        "Accept": "application/json",
                        "Accept-Encoding": "identity",
                    },
                    timeout=remaining,
                ) as response:
                    status = response.status_code
                    self._response_started = True
                    codes: dict[int, NewsFailure] = {
                        400: "news_request_rejected",
                        401: "news_permission",
                        403: "news_permission",
                        404: "news_unavailable",
                        429: "news_rate_limited",
                    }
                    if status in codes:
                        raise SteamNewsSourceError(codes[status])
                    if status >= 500:
                        raise SteamNewsSourceError("news_upstream")
                    if (
                        status != 200
                        or response.headers.get("content-type", "")
                        .split(";")[0]
                        .strip()
                        .lower()
                        != "application/json"
                        or response.headers.get("content-encoding", "identity")
                        .strip()
                        .lower()
                        != "identity"
                    ):
                        raise SteamNewsSourceError("news_response_invalid")
                    body = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=8192):
                        received += len(chunk)
                        if received > NEWS_BYTES:
                            raise SteamNewsSourceError("news_response_invalid")
                        body.extend(chunk)
                    complete = True
                    result = project_steam_news(bytes(body), self._request, self._utc())
                    if self._clock() - started >= NEWS_SECONDS:
                        raise SteamNewsSourceError("news_timeout")
                    return result
        except httpx.TimeoutException:
            if status is None:
                raise SteamNewsTransportError("news_timeout") from None
            raise SteamNewsSourceError("news_timeout") from None
        except httpx.HTTPError:
            if status is None:
                raise SteamNewsTransportError("news_upstream") from None
            # Headers identify this call, but an interrupted 200 body is not a
            # usable projection. Keep the observation and classify that failure.
            if status == 200 and not complete:
                raise SteamNewsSourceError("news_response_invalid") from None
            raise SteamNewsSourceError("news_upstream") from None
        except SteamNewsInvalid:
            raise SteamNewsSourceError("news_response_invalid") from None
        finally:
            # Only received responses become observations. The durable owner may
            # classify a typed transport failure against an explicit included
            # price; cancellation or ambiguous accounting is never inferred safe.
            if status is not None:
                await self._observe(
                    CollectionObservation(
                        status_code=status,
                        received_bytes=received,
                        body_complete=complete,
                        elapsed_ms=min(
                            300_000, max(0, math.ceil((self._clock() - started) * 1000))
                        ),
                    )
                )
