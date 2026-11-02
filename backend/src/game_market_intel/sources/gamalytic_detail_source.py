"""One bounded Gamalytic detail read; not a runtime grant or fee settlement."""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

import httpx
from pydantic import SecretStr

from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.gamalytic_collection_binding import (
    GamalyticSourceWindowExpired,
)
from game_market_intel.sources.gamalytic_detail import (
    GAMALYTIC_DETAIL_BYTES,
    GamalyticDetailInvalid,
    GamalyticDetailRequest,
    GamalyticDetailSnapshot,
    project_gamalytic_detail,
)

GAMALYTIC_DETAIL_SECONDS = 10.0
GAMALYTIC_DETAIL_ENDPOINT = "https://api.gamalytic.com/game/"
type GamalyticFailure = Literal[
    "gamalytic_timeout",
    "gamalytic_permission",
    "gamalytic_rate_limited",
    "gamalytic_unavailable",
    "gamalytic_request_rejected",
    "gamalytic_upstream",
    "gamalytic_response_invalid",
]
type GamalyticTransportFailure = Literal["gamalytic_timeout", "gamalytic_upstream"]


class GamalyticDetailSourceError(ValueError):
    def __init__(self, code: GamalyticFailure) -> None:
        self.code = code
        super().__init__(code)


class GamalyticDetailTransportError(GamalyticDetailSourceError):
    """No response headers; does not establish supplier consumption or cost."""

    def __init__(self, reason: GamalyticTransportFailure) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass
class _Progress:
    status: int | None = None
    received: int = 0
    complete: bool = False


class GamalyticDetailSource:
    """One-use transport with a fixed caller deadline and mandatory accounting.

    The caller owns current account/identity/source permission, shared scheduling,
    supplier allowance, execution fencing and durable compare-and-set dispatch.
    The monotonic deadline must come from that already-bound execution, not be
    refreshed on recovery. Journal timeouts/cancellation are never ordinary
    source omissions; no result is released without acknowledged observation.
    Production construction remains absent until those owners are integrated.
    """

    def __init__(
        self,
        request: GamalyticDetailRequest,
        *,
        api_key: SecretStr,
        deadline: float,
        check: Callable[[GamalyticDetailRequest], None],
        before_dispatch: Callable[[GamalyticDetailRequest], Awaitable[None]],
        on_response: Callable[[CollectionObservation], Awaitable[None]],
        synthetic: bool,
        transport: httpx.AsyncBaseTransport | None = None,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if synthetic and not isinstance(transport, httpx.MockTransport):
            raise ValueError("Synthetic Gamalytic requires an explicit mock transport.")
        if not math.isfinite(deadline):
            raise ValueError("A finite bound execution deadline is required.")
        key = api_key.get_secret_value()
        if not 1 <= len(key) <= 4096 or any(not 33 <= ord(char) <= 126 for char in key):
            raise ValueError("Invalid Gamalytic credential format.")
        self._request = GamalyticDetailRequest.model_validate_json(
            request.model_dump_json()
        )

        def check_authority(value: GamalyticDetailRequest) -> None:
            try:
                check(value)
            except httpx.HTTPError:
                # A current-authority dependency is not the supplier transport.
                raise RuntimeError(
                    "Current Gamalytic authority could not be confirmed."
                ) from None

        self._key, self._deadline = api_key, deadline
        self._check = check_authority
        self._dispatch, self._observe = before_dispatch, on_response
        self._transport, self._utc, self._clock = transport, utc_clock, clock
        self._attempted = False
        self._pending_observation: CollectionObservation | None = None

    @property
    def pending_observation(self) -> CollectionObservation | None:
        """Bounded response metadata awaiting acknowledgement, never raw content."""
        return self._pending_observation

    def _remaining(self) -> float:
        remaining = self._deadline - self._clock()
        if remaining <= 0:
            # Execution expiry is independent of an ordinary provider timeout.
            raise GamalyticSourceWindowExpired(
                "The bound Gamalytic execution deadline expired."
            )
        return remaining

    async def acquire(self) -> GamalyticDetailSnapshot:
        request = self._request
        self._check(request)
        self._remaining()
        if self._attempted:
            raise ValueError(
                "A Gamalytic dispatch cannot be replayed by its transport."
            )
        self._attempted = True
        async with asyncio.timeout(self._remaining()):
            await self._dispatch(request)
        self._check(request)
        started = self._clock()
        progress = _Progress()
        budget = asyncio.timeout(min(GAMALYTIC_DETAIL_SECONDS, self._remaining()))
        try:
            try:
                async with budget:
                    body = await self._receive(progress, started)
            except TimeoutError:
                if not budget.expired():
                    raise
                self._remaining()
                if progress.status is None:
                    raise GamalyticDetailTransportError("gamalytic_timeout") from None
                raise GamalyticDetailSourceError("gamalytic_timeout") from None
        finally:
            if progress.status is not None:
                observation = CollectionObservation(
                    status_code=progress.status,
                    received_bytes=progress.received,
                    body_complete=progress.complete,
                    elapsed_ms=min(
                        300_000, max(0, math.ceil((self._clock() - started) * 1000))
                    ),
                )
                # Preserve observed headers even when the source clock ends.
                # The owning collection may acknowledge them through its bounded
                # completion path; never extend collection or overwrite a denial
                # or external cancellation with a finally-block timeout.
                self._pending_observation = observation
                remaining = self._deadline - self._clock()
                if remaining > 0:
                    async with asyncio.timeout(remaining):
                        await self._observe(observation)
                    self._pending_observation = None
        self._check(request)
        self._remaining()
        try:
            result = project_gamalytic_detail(body, request, self._utc())
        except GamalyticDetailInvalid:
            raise GamalyticDetailSourceError("gamalytic_response_invalid") from None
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
                    "GET",
                    GAMALYTIC_DETAIL_ENDPOINT + str(self._request.steam_app_id),
                    params={"fields": self._request.fields},
                    headers={
                        "api-key": self._key.get_secret_value(),
                        "Accept": "application/json",
                        "Accept-Encoding": "identity",
                    },
                    timeout=min(GAMALYTIC_DETAIL_SECONDS, self._remaining()),
                ) as response:
                    progress.status = response.status_code
                    self._check(self._request)
                    codes: dict[int, GamalyticFailure] = {
                        400: "gamalytic_request_rejected",
                        401: "gamalytic_permission",
                        403: "gamalytic_permission",
                        404: "gamalytic_unavailable",
                        429: "gamalytic_rate_limited",
                    }
                    if progress.status in codes:
                        raise GamalyticDetailSourceError(codes[progress.status])
                    if progress.status >= 500:
                        raise GamalyticDetailSourceError("gamalytic_upstream")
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
                                or int(length) > GAMALYTIC_DETAIL_BYTES
                            )
                        )
                    ):
                        raise GamalyticDetailSourceError("gamalytic_response_invalid")
                    body = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=8192):
                        progress.received += len(chunk)
                        if progress.received > GAMALYTIC_DETAIL_BYTES:
                            raise GamalyticDetailSourceError(
                                "gamalytic_response_invalid"
                            )
                        self._check(self._request)
                        self._remaining()
                        if self._clock() - started >= GAMALYTIC_DETAIL_SECONDS:
                            raise GamalyticDetailSourceError("gamalytic_timeout")
                        body.extend(chunk)
                    progress.complete = True
                    self._remaining()
                    if self._clock() - started >= GAMALYTIC_DETAIL_SECONDS:
                        raise GamalyticDetailSourceError("gamalytic_timeout")
                    return bytes(body)
        except httpx.TimeoutException:
            self._remaining()
            if progress.status is None:
                raise GamalyticDetailTransportError("gamalytic_timeout") from None
            raise GamalyticDetailSourceError("gamalytic_timeout") from None
        except httpx.HTTPError:
            self._remaining()
            if progress.status is None:
                raise GamalyticDetailTransportError("gamalytic_upstream") from None
            code: GamalyticFailure = (
                "gamalytic_response_invalid"
                if progress.status == 200 and not progress.complete
                else "gamalytic_upstream"
            )
            raise GamalyticDetailSourceError(code) from None
