from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import urlsplit

import httpx
import pytest
from pytest import MonkeyPatch

from game_market_intel.identity import transport


class _FakeStream:
    def __init__(
        self,
        *,
        status_code: int = 200,
        headers: dict[str, str] | None = None,
        chunks: list[bytes] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.status_code = status_code
        self.headers = httpx.Headers(headers or {})
        self.chunks = chunks or []
        self.error = error

    async def __aenter__(self) -> _FakeStream:
        if self.error is not None:
            raise self.error
        return self

    async def __aexit__(self, *_args: Any) -> None:
        return None

    async def aiter_bytes(self) -> AsyncIterator[bytes]:
        for chunk in self.chunks:
            yield chunk


class _FakeAsyncClient:
    def __init__(
        self,
        streams: list[_FakeStream],
        record: dict[str, Any],
        **kwargs: Any,
    ) -> None:
        self.streams = streams
        self.record = record
        self.record.setdefault("client_kwargs", []).append(kwargs)

    async def __aenter__(self) -> _FakeAsyncClient:
        return self

    async def __aexit__(self, *_args: Any) -> None:
        return None

    def stream(self, method: str, url: str, **kwargs: Any) -> _FakeStream:
        self.record.setdefault("stream_calls", []).append((method, url, kwargs))
        return self.streams.pop(0)


def _install_fake(
    monkeypatch: MonkeyPatch,
    streams: list[_FakeStream],
) -> dict[str, Any]:
    record: dict[str, Any] = {}

    def factory(**kwargs: Any) -> _FakeAsyncClient:
        return _FakeAsyncClient(streams, record, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", factory)
    return record


def test_transport_uses_only_four_fixed_calls_and_private_form_bodies(
    monkeypatch: MonkeyPatch,
) -> None:
    streams = [_FakeStream() for _ in range(4)]
    record = _install_fake(monkeypatch, streams)
    client = transport.HttpxIgdbIdentityTransport()

    async def exercise() -> None:
        await client.acquire_app_token(
            "synthetic-client",
            "synthetic-secret",
            timeout_seconds=4,
        )
        await client.validate_app_token("synthetic-token", timeout_seconds=3)
        await client.query_games(
            "synthetic-client",
            "synthetic-token",
            "fields id,release_dates.status.name; limit 1;",
            timeout_seconds=8,
        )
        await client.revoke_app_token(
            "synthetic-client",
            "synthetic-token",
            timeout_seconds=4,
        )

    asyncio.run(exercise())

    calls = record["stream_calls"]
    assert [(method, url) for method, url, _kwargs in calls] == [
        ("POST", transport.TOKEN_URL),
        ("GET", transport.VALIDATE_URL),
        ("POST", transport.GAMES_URL),
        ("POST", transport.REVOKE_URL),
    ]
    assert all(urlsplit(url).query == "" for _method, url, _kwargs in calls)
    assert calls[0][2]["data"] == {
        "client_id": "synthetic-client",
        "client_secret": "synthetic-secret",
        "grant_type": "client_credentials",
    }
    assert calls[1][2]["headers"]["Authorization"] == "OAuth synthetic-token"
    assert calls[2][2]["headers"] == {
        "Accept": "application/json",
        "Authorization": "Bearer synthetic-token",
        "Client-ID": "synthetic-client",
        "Content-Type": "text/plain; charset=utf-8",
    }
    assert calls[2][2]["content"] == ("fields id,release_dates.status.name; limit 1;")
    assert calls[3][2]["data"] == {
        "client_id": "synthetic-client",
        "token": "synthetic-token",
    }
    assert all(kwargs["cookies"] == {} for kwargs in record["client_kwargs"])
    assert all(
        kwargs["follow_redirects"] is False for kwargs in record["client_kwargs"]
    )
    assert all(kwargs["trust_env"] is False for kwargs in record["client_kwargs"])
    assert len(record["client_kwargs"]) == 4
    assert all(
        all(header.casefold() != "cookie" for header in call_kwargs.get("headers", {}))
        for _method, _url, call_kwargs in calls
    )


def test_transport_streams_and_enforces_declared_and_actual_byte_caps(
    monkeypatch: MonkeyPatch,
) -> None:
    cap = transport.REVOKE_RESPONSE_BYTES
    streams = [
        _FakeStream(headers={"Content-Length": str(cap + 1)}),
        _FakeStream(chunks=[b"a" * cap, b"b"]),
        _FakeStream(headers={"Content-Length": "not-an-integer"}),
    ]
    _install_fake(monkeypatch, streams)
    client = transport.HttpxIgdbIdentityTransport()

    async def revoke() -> None:
        await client.revoke_app_token("client", "token", timeout_seconds=4)

    for _case in range(3):
        with pytest.raises(transport.IdentityTransportResponseInvalidError):
            asyncio.run(revoke())


def test_games_transport_uses_bounded_512_kib_compatibility_envelope(
    monkeypatch: MonkeyPatch,
) -> None:
    cap = transport.GAMES_RESPONSE_BYTES
    streams = [
        _FakeStream(
            headers={"Content-Length": str(cap)},
            chunks=[b"a" * cap],
        ),
        _FakeStream(headers={"Content-Length": str(cap + 1)}),
    ]
    _install_fake(monkeypatch, streams)
    client = transport.HttpxIgdbIdentityTransport()

    async def query() -> transport.IdentityHttpResponse:
        return await client.query_games(
            "synthetic-client",
            "synthetic-token",
            "fields id; limit 20;",
            timeout_seconds=8,
        )

    assert cap == 512 * 1024
    assert len(asyncio.run(query()).body) == cap
    with pytest.raises(transport.IdentityTransportResponseInvalidError):
        asyncio.run(query())


def test_transport_maps_timeout_and_network_failures_without_response_data(
    monkeypatch: MonkeyPatch,
) -> None:
    request = httpx.Request("POST", transport.TOKEN_URL)
    streams = [
        _FakeStream(error=httpx.ReadTimeout("bounded", request=request)),
        _FakeStream(error=httpx.ConnectError("offline", request=request)),
    ]
    _install_fake(monkeypatch, streams)
    client = transport.HttpxIgdbIdentityTransport()

    async def acquire() -> None:
        await client.acquire_app_token("client", "secret", timeout_seconds=4)

    with pytest.raises(transport.IdentityTransportTimeoutError):
        asyncio.run(acquire())
    with pytest.raises(transport.IdentityTransportUpstreamError):
        asyncio.run(acquire())
