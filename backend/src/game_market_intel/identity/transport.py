"""Dedicated bounded Twitch/IGDB transport for identity-only resolution."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal, Protocol, TypedDict

import httpx

from game_market_intel import igdb_maintenance

TOKEN_URL = "https://id.twitch.tv/oauth2/token"
VALIDATE_URL = "https://id.twitch.tv/oauth2/validate"
GAMES_URL = "https://api.igdb.com/v4/games"
REVOKE_URL = "https://id.twitch.tv/oauth2/revoke"
TOKEN_RESPONSE_BYTES = 8 * 1024
VALIDATE_RESPONSE_BYTES = 8 * 1024
GAMES_RESPONSE_BYTES = 512 * 1024
REVOKE_RESPONSE_BYTES = 1024

IdentityStage = Literal["token", "validate", "games", "revoke"]


@dataclass(frozen=True)
class IdentityHttpResponse:
    status_code: int
    content_type: str | None
    content_length: str | None
    body: bytes


class IdentityTransportTimeoutError(Exception):
    """A bounded upstream stage exceeded its deadline."""


class IdentityTransportUpstreamError(Exception):
    """A bounded upstream stage failed without a trusted HTTP response."""


class IdentityTransportResponseInvalidError(Exception):
    """A response exceeded its byte contract or declared an invalid length."""


class IdentityTransport(Protocol):
    async def acquire_app_token(
        self,
        client_id: str,
        client_secret: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse: ...

    async def validate_app_token(
        self,
        token: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse: ...

    async def query_games(
        self,
        client_id: str,
        token: str,
        query: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse: ...

    async def revoke_app_token(
        self,
        client_id: str,
        token: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse: ...


_STAGE_CAPS: dict[IdentityStage, int] = {
    "token": TOKEN_RESPONSE_BYTES,
    "validate": VALIDATE_RESPONSE_BYTES,
    "games": GAMES_RESPONSE_BYTES,
    "revoke": REVOKE_RESPONSE_BYTES,
}


def _validate_declared_length(value: str | None, cap: int) -> None:
    if value is None:
        return
    try:
        declared = int(value, 10)
    except ValueError as exc:
        raise IdentityTransportResponseInvalidError from exc
    if declared < 0 or declared > cap:
        raise IdentityTransportResponseInvalidError


class _TransportOptions(TypedDict, total=False):
    transport: httpx.AsyncBaseTransport


class HttpxIgdbIdentityTransport:
    """Production per-call transport for only the four fixed upstream methods."""

    def __init__(
        self,
        on_request: Callable[[httpx.Request], Awaitable[None]] | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._on_request = on_request
        self._transport_options: _TransportOptions = (
            {} if transport is None else {"transport": transport}
        )

    def _check_stage(self, stage: IdentityStage) -> None:
        # Ordinary transports cannot acquire, validate or query during a hold.
        if stage != "revoke" and igdb_maintenance.issuance.held():
            raise IdentityTransportUpstreamError("IGDB access paused locally.")

    _identity_encoding: bool = False

    def _limit(self, stage: IdentityStage) -> int:
        return _STAGE_CAPS[stage]

    async def _request(
        self,
        stage: IdentityStage,
        method: Literal["GET", "POST"],
        url: str,
        *,
        timeout_seconds: float,
        headers: dict[str, str] | None = None,
        data: dict[str, str] | None = None,
        content: str | None = None,
    ) -> IdentityHttpResponse:
        self._check_stage(stage)
        cap = min(_STAGE_CAPS[stage], self._limit(stage))
        if self._identity_encoding:
            headers = {**(headers or {}), "Accept-Encoding": "identity"}
        if type(cap) is not int or cap <= 0:
            raise IdentityTransportResponseInvalidError

        try:
            async with httpx.AsyncClient(
                **self._transport_options,
                cookies={},
                follow_redirects=False,
                timeout=httpx.Timeout(timeout_seconds),
                trust_env=False,
                event_hooks=(
                    {"request": [self._on_request]} if self._on_request else None
                ),
            ) as client:
                async with client.stream(
                    method,
                    url,
                    headers=headers,
                    data=data,
                    content=content,
                ) as response:
                    if (
                        self._identity_encoding
                        and response.headers.get("Content-Encoding", "identity")
                        .strip()
                        .lower()
                        != "identity"
                    ):
                        raise IdentityTransportResponseInvalidError
                    content_type = response.headers.get("Content-Type")
                    content_length = response.headers.get("Content-Length")
                    _validate_declared_length(content_length, cap)
                    chunks: list[bytes] = []
                    received = 0
                    async for chunk in response.aiter_bytes():
                        received += len(chunk)
                        if received > cap:
                            raise IdentityTransportResponseInvalidError
                        chunks.append(chunk)
                    return IdentityHttpResponse(
                        status_code=response.status_code,
                        content_type=content_type,
                        content_length=content_length,
                        body=b"".join(chunks),
                    )
        except IdentityTransportResponseInvalidError:
            raise
        except httpx.TimeoutException as exc:
            raise IdentityTransportTimeoutError from exc
        except httpx.HTTPError as exc:
            raise IdentityTransportUpstreamError from exc

    async def acquire_app_token(
        self,
        client_id: str,
        client_secret: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        return await self._request(
            "token",
            "POST",
            TOKEN_URL,
            timeout_seconds=timeout_seconds,
            headers={"Accept": "application/json"},
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "grant_type": "client_credentials",
            },
        )

    async def validate_app_token(
        self,
        token: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        return await self._request(
            "validate",
            "GET",
            VALIDATE_URL,
            timeout_seconds=timeout_seconds,
            headers={
                "Accept": "application/json",
                "Authorization": f"OAuth {token}",
            },
        )

    async def query_games(
        self,
        client_id: str,
        token: str,
        query: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        return await self._request(
            "games",
            "POST",
            GAMES_URL,
            timeout_seconds=timeout_seconds,
            headers={
                "Accept": "application/json",
                "Authorization": f"Bearer {token}",
                "Client-ID": client_id,
                "Content-Type": "text/plain; charset=utf-8",
            },
            content=query,
        )

    async def revoke_app_token(
        self,
        client_id: str,
        token: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        return await self._request(
            "revoke",
            "POST",
            REVOKE_URL,
            timeout_seconds=timeout_seconds,
            headers={"Accept": "application/json"},
            data={"client_id": client_id, "token": token},
        )
