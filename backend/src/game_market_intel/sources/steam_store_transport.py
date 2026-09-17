"""Exact one-request transport for a confirmed Steam Store AppID."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Literal, Protocol

import httpx

from game_market_intel.sources.steam_store_html import UINT32_MAX

STEAM_STORE_HOST = "store.steampowered.com"
STEAM_STORE_MAX_BYTES = 1_048_576
STEAM_STORE_OVERALL_TIMEOUT_SECONDS = 10.0
STEAM_STORE_USER_AGENT = (
    "GameMarketIntelligenceAgent/Phase-6G-G9B "
    "(controlled bounded experimental source adapter; no browser impersonation)"
)
STEAM_STORE_HEADERS = {
    "User-Agent": STEAM_STORE_USER_AGENT,
    "Accept": "text/html",
    "Accept-Encoding": "identity",
    "Accept-Language": "en-US,en;q=0.9",
    "Connection": "close",
}
STEAM_STORE_TIMEOUT = httpx.Timeout(connect=3.0, read=8.0, write=8.0, pool=3.0)
_ASCII_DECIMAL = re.compile(r"^[0-9]+$", re.ASCII)


@dataclass(frozen=True)
class SteamStoreHttpResponse:
    status_code: int
    content_type: str | None
    content_encoding: str | None
    content_length: str | None
    body: bytes = field(repr=False)
    location_headers: tuple[str, ...] = field(default=(), repr=False)


class SteamStoreTransport(Protocol):
    async def fetch_product_page(self, steam_app_id: int) -> SteamStoreHttpResponse: ...


class SteamStoreTransportTimeoutError(Exception):
    """The exact bounded request exceeded a configured deadline."""


class SteamStoreTransportUpstreamError(Exception):
    """The exact bounded request failed without a trusted HTTP response."""


@dataclass
class SteamStoreTransportResponseError(Exception):
    """The HTTP response violated its byte or encoding contract."""

    category: Literal[
        "source_response_too_large",
        "source_content_type",
        "source_content_encoding",
    ]


def _declared_length(value: str | None) -> int | None:
    if value is None:
        return None
    if not value.isascii() or _ASCII_DECIMAL.fullmatch(value) is None:
        raise SteamStoreTransportResponseError("source_response_too_large")
    declared = int(value, 10)
    if declared > STEAM_STORE_MAX_BYTES:
        raise SteamStoreTransportResponseError("source_response_too_large")
    return declared


def _validate_content_headers(
    content_type: str | None,
    content_encoding: str | None,
) -> None:
    if content_encoding is not None and content_encoding.strip().lower() != "identity":
        raise SteamStoreTransportResponseError("source_content_encoding")
    if content_type is None:
        raise SteamStoreTransportResponseError("source_content_type")
    parts = [part.strip() for part in content_type.split(";")]
    if not parts or parts[0].lower() != "text/html":
        raise SteamStoreTransportResponseError("source_content_type")
    parameters = parts[1:]
    if len(parameters) > 1:
        raise SteamStoreTransportResponseError("source_content_type")
    if parameters:
        name, separator, value = parameters[0].partition("=")
        if separator != "=" or name.strip().lower() != "charset":
            raise SteamStoreTransportResponseError("source_content_type")
        charset = value.strip().strip('"').lower()
        if charset != "utf-8":
            raise SteamStoreTransportResponseError("source_content_encoding")


class HttpxSteamStoreTransport:
    """No-generic-URL production adapter for the sole approved Store request."""

    def __init__(
        self,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        request_hook: Callable[[httpx.Request], Awaitable[None]] | None = None,
    ) -> None:
        self._transport = transport
        self._request_hook = request_hook

    async def _observe_request(self, request: httpx.Request) -> None:
        if self._request_hook is not None:
            try:
                await self._request_hook(request)
            except Exception:
                # Observation failure is closed, sanitized, and never retried.
                raise SteamStoreTransportUpstreamError() from None

    async def fetch_product_page(self, steam_app_id: int) -> SteamStoreHttpResponse:
        if type(steam_app_id) is not int or not 1 <= steam_app_id <= UINT32_MAX:
            raise ValueError("steam_app_id is outside uint32")
        try:
            return await asyncio.wait_for(
                self._fetch_product_page(steam_app_id),
                timeout=STEAM_STORE_OVERALL_TIMEOUT_SECONDS,
            )
        except SteamStoreTransportResponseError:
            raise
        except (TimeoutError, httpx.TimeoutException) as exc:
            raise SteamStoreTransportTimeoutError from exc
        except httpx.HTTPError as exc:
            raise SteamStoreTransportUpstreamError from exc

    async def _fetch_product_page(self, steam_app_id: int) -> SteamStoreHttpResponse:
        exact_url = f"https://{STEAM_STORE_HOST}/app/{steam_app_id}/"
        transport = self._transport or httpx.AsyncHTTPTransport(retries=0)
        async with httpx.AsyncClient(
            transport=transport,
            follow_redirects=False,
            trust_env=False,
            timeout=STEAM_STORE_TIMEOUT,
            headers=STEAM_STORE_HEADERS,
            cookies=None,
            auth=None,
            event_hooks={"request": [self._observe_request]},
        ) as client:
            async with client.stream("GET", exact_url) as response:
                content_type = response.headers.get("Content-Type")
                content_encoding = response.headers.get("Content-Encoding")
                content_length = response.headers.get("Content-Length")
                location_headers = tuple(response.headers.get_list("Location"))
                if response.status_code != 200:
                    return SteamStoreHttpResponse(
                        status_code=response.status_code,
                        content_type=content_type,
                        content_encoding=content_encoding,
                        content_length=content_length,
                        body=b"",
                        location_headers=location_headers,
                    )
                _validate_content_headers(content_type, content_encoding)
                declared = _declared_length(content_length)
                chunks: list[bytes] = []
                received = 0
                async for chunk in response.aiter_raw():
                    received += len(chunk)
                    if received > STEAM_STORE_MAX_BYTES:
                        raise SteamStoreTransportResponseError(
                            "source_response_too_large"
                        )
                    if declared is not None and received > declared:
                        raise SteamStoreTransportResponseError(
                            "source_response_too_large"
                        )
                    chunks.append(chunk)
                if declared is not None and received != declared:
                    raise SteamStoreTransportResponseError("source_response_too_large")
                return SteamStoreHttpResponse(
                    status_code=200,
                    content_type=content_type,
                    content_encoding=content_encoding,
                    content_length=content_length,
                    body=b"".join(chunks),
                )
