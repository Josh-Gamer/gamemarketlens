"""One guarded history request; immutable projected events and exact scope."""

from __future__ import annotations

import asyncio
import hashlib
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

import httpx
from pydantic import SecretStr

from game_market_intel.sources.itad_history_contract import (
    HISTORY_BYTES,
    HISTORY_EVENTS,
    HISTORY_SECONDS,
    HistoryEvent,
    HistoryRequest,
    HistorySnapshot,
    HistoryUse,
)
from game_market_intel.sources.itad_prices import ItadSourceError, bounded_json
from game_market_intel.sources.itad_projection import as_object, invalid


def project_history(
    body: bytes, request: HistoryRequest, use: HistoryUse, retrieved_at: datetime
) -> HistorySnapshot:
    if not 0 < len(body) <= HISTORY_BYTES:
        raise invalid()
    raw = bounded_json(body, maximum_items=HISTORY_EVENTS, maximum_nodes=32768)
    if type(raw) is not list:
        raise invalid()
    events = []
    for value in raw:
        row = as_object(value)
        timestamp = row["timestamp"]
        if type(timestamp) is not str or len(timestamp) > 40:
            raise invalid()
        observed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        if observed.tzinfo is None:
            raise invalid()
        events.append(
            HistoryEvent.model_validate(
                {
                    "timestamp": observed.astimezone(UTC),
                    "shop": row["shop"],
                    "deal": row["deal"],
                }
            )
        )
    return HistorySnapshot(
        request=request,
        use=use,
        retrieved_at=retrieved_at,
        response_sha256=hashlib.sha256(body).hexdigest(),
        response_bytes=len(body),
        events=tuple(sorted(events, key=lambda event: event.timestamp)),
    )


class ItadHistoryTransportError(ItadSourceError):
    """No response was received after acknowledged dispatch; never a receipt."""

    def __init__(self, category: Literal["itad_timeout", "itad_upstream"]) -> None:
        super().__init__(category)


@dataclass
class _Progress:
    dispatch_acknowledged: bool = False
    response_started: bool = False


class ItadHistorySource:
    """The caller's dispatch hook must claim the run's exact reserved request.

    History does not infer new-purpose permission from the existing prices key.
    Errors contain no key, response body, URL or raw HTTP exception.
    """

    def __init__(
        self,
        key: SecretStr,
        *,
        before_dispatch: Callable[[HistoryRequest], Awaitable[None]],
        on_response: Callable[[int, int, bool], Awaitable[None]] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if type(key) is not SecretStr or not key.get_secret_value().strip():
            raise invalid()
        self._key = key
        self._before_dispatch = before_dispatch
        self._on_response = on_response
        self._transport = transport
        self._utc_clock, self._clock = utc_clock, clock

    def __repr__(self) -> str:
        return "ItadHistorySource()"

    async def acquire(
        self, request: HistoryRequest, use: HistoryUse
    ) -> HistorySnapshot:
        # Permission and budget precede transport creation. Synthetic execution
        # cannot accidentally fall back to a real provider transport.
        use.authorize(request, self._utc_clock())
        if use.synthetic and not isinstance(self._transport, httpx.MockTransport):
            raise ValueError("Synthetic history requires an explicit mock transport.")
        deadline = self._clock() + HISTORY_SECONDS
        progress = _Progress()
        budget = asyncio.timeout(HISTORY_SECONDS)
        try:
            async with budget:
                await self._before_dispatch(request)
                progress.dispatch_acknowledged = True
                use.authorize(request, self._utc_clock())
                return await self._receive(request, use, deadline, progress)
        except TimeoutError:
            # A callback's timeout is an accounting/authority failure, not a
            # provider timeout. The caller must preserve that unknown outcome.
            if not budget.expired():
                raise
            if progress.dispatch_acknowledged and not progress.response_started:
                raise ItadHistoryTransportError("itad_timeout") from None
            raise ItadSourceError("itad_timeout") from None

    async def _receive(
        self,
        request: HistoryRequest,
        use: HistoryUse,
        deadline: float,
        progress: _Progress,
    ) -> HistorySnapshot:
        status: int | None = None
        received = 0
        complete = False
        try:
            remaining = deadline - self._clock()
            if remaining <= 0:
                raise ItadHistoryTransportError("itad_timeout")
            since = request.since
            if since.microsecond:
                since = since.replace(microsecond=0) + timedelta(seconds=1)
            async with httpx.AsyncClient(
                transport=self._transport, trust_env=False, follow_redirects=False
            ) as client:
                async with client.stream(
                    "GET",
                    "https://api.isthereanydeal.com/games/history/v2",
                    params={
                        "id": request.binding.itad_id,
                        "country": request.country,
                        "shops": str(request.shop),
                        # The provider can anchor its first record at this bound.
                        # Round inward; retained request and event times stay exact.
                        "since": since.isoformat(timespec="seconds"),
                    },
                    headers={
                        "ITAD-API-Key": self._key.get_secret_value(),
                        "Accept": "application/json",
                        "Accept-Encoding": "identity",
                    },
                    timeout=remaining,
                ) as response:
                    status = response.status_code
                    progress.response_started = True
                    if status in (401, 403):
                        raise ItadSourceError("itad_permission")
                    if status == 429:
                        raise ItadSourceError("itad_rate_limited")
                    if status == 404:
                        raise ItadSourceError("itad_unavailable")
                    if status == 400:
                        raise ItadSourceError("itad_request_rejected")
                    if status >= 500:
                        raise ItadSourceError("itad_upstream")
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
                        raise invalid()
                    body = bytearray()
                    async for chunk in response.aiter_bytes(chunk_size=8192):
                        if len(body) + len(chunk) > HISTORY_BYTES:
                            raise invalid()
                        body.extend(chunk)
                        received = len(body)
                    complete = True
                    result = project_history(
                        bytes(body), request, use, self._utc_clock()
                    )
                    if self._clock() >= deadline:
                        raise ItadSourceError("itad_timeout")
                    return result
        except ItadSourceError:
            raise
        except (TimeoutError, httpx.TimeoutException):
            if status is None:
                raise ItadHistoryTransportError("itad_timeout") from None
            raise ItadSourceError("itad_timeout") from None
        except httpx.HTTPError:
            if status is None:
                raise ItadHistoryTransportError("itad_upstream") from None
            raise ItadSourceError("itad_upstream") from None
        except (ValueError, TypeError, KeyError, OverflowError):
            raise ItadSourceError("itad_response_invalid") from None
        finally:
            # Preserve actual headers and bounded retained bytes even when the
            # body fails. Never invent a response for a pre-header failure.
            # Callback failures escape this classifier as accounting failures.
            if status is not None and self._on_response is not None:
                await self._on_response(status, received, complete)
