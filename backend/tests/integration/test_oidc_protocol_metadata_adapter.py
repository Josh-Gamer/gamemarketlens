from __future__ import annotations

import asyncio
import base64
import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from game_market_intel.authentication.oidc_authorization import (
    OidcAuthorizationAdaptationOutcome,
)
from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
from game_market_intel.authentication.oidc_initiation import (
    OidcAuthorizationRequestIntent,
    OidcInitiationProviderConfiguration,
)
from game_market_intel.authentication.oidc_provider import (
    OidcProtocolOutcome,
    OidcProviderProtocolAdapter,
)

_ISSUER = "https://issuer.example/tenant"
_DISCOVERY_PATH = "/tenant/.well-known/openid-configuration"
_JWKS_PATH = "/jwks"
_WIRE = base64.urlsafe_b64encode(b"a" * 32).rstrip(b"=").decode()


class _Clock:
    def __init__(self) -> None:
        self.value = 100.0

    def wall(self) -> datetime:
        return datetime(2026, 9, 4, tzinfo=UTC) + timedelta(seconds=self.value)

    def mono(self) -> float:
        return self.value


def _uint(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _discovery(
    *, issuer: str = _ISSUER, jwks_uri: str = "https://keys.example/jwks"
) -> bytes:
    return json.dumps(
        {
            "issuer": issuer,
            "authorization_endpoint": "https://issuer.example/authorize?ui=compact",
            "token_endpoint": "https://issuer.example/token",
            "jwks_uri": jwks_uri,
            "response_types_supported": ["code"],
            "subject_types_supported": ["public", "pairwise"],
            "id_token_signing_alg_values_supported": ["RS256", "ES256"],
            "token_endpoint_auth_methods_supported": ["client_secret_basic"],
            "scopes_supported": ["openid", "email"],
            "code_challenge_methods_supported": ["S256"],
        },
        separators=(",", ":"),
    ).encode()


def _jwks(kid: str) -> bytes:
    return json.dumps(
        {
            "keys": [
                {"kty": "EC", "kid": "ignored", "crv": "P-256"},
                {
                    "kty": "RSA",
                    "kid": kid,
                    "use": "sig",
                    "key_ops": ["verify"],
                    "alg": "RS256",
                    "n": _uint((1 << 2047) | 1),
                    "e": _uint(65537),
                },
            ]
        },
        separators=(",", ":"),
    ).encode()


def _configuration() -> OidcInitiationProviderConfiguration:
    return OidcInitiationProviderConfiguration(
        _ISSUER,
        "client-id",
        "https://client.example/callback",
        ("openid", "email"),
    )


def _policy() -> OidcEndpointOriginPolicy:
    return OidcEndpointOriginPolicy(
        frozenset({"https://issuer.example", "https://keys.example"})
    )


def _intent() -> OidcAuthorizationRequestIntent:
    return OidcAuthorizationRequestIntent(
        _ISSUER,
        "client-id",
        "https://client.example/callback",
        "sign_in",
        "code",
        ("openid", "email"),
        _WIRE,
        _WIRE,
        _WIRE,
        "S256",
    )


def _adapter(
    handler: httpx.AsyncBaseTransport,
    clock: _Clock,
) -> OidcProviderProtocolAdapter:
    return OidcProviderProtocolAdapter(
        provider_configuration=_configuration(),
        endpoint_origin_policy=_policy(),
        wall_clock=clock.wall,
        monotonic_clock=clock.mono,
        transport=handler,
    )


def test_complete_metadata_cache_authorization_and_rotation_flow_is_zero_cookie() -> (
    None
):
    clock = _Clock()
    discovery_calls = 0
    jwks_calls = 0
    requests: list[tuple[str, str | None, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal discovery_calls, jwks_calls
        requests.append(
            (
                request.url.path,
                request.headers.get("Cookie"),
                request.headers.get("If-None-Match"),
            )
        )
        if request.url.path == _DISCOVERY_PATH:
            discovery_calls += 1
            if discovery_calls == 2:
                return httpx.Response(
                    304,
                    headers={
                        "Cache-Control": "max-age=60",
                        "ETag": '"discovery"',
                        "Set-Cookie": "private=second",
                    },
                    request=request,
                )
            return httpx.Response(
                200,
                headers={
                    "Content-Type": "application/json",
                    "Cache-Control": "max-age=1",
                    "ETag": '"discovery"',
                    "Set-Cookie": "private=first",
                },
                content=_discovery(),
                request=request,
            )
        assert request.url.path == _JWKS_PATH
        jwks_calls += 1
        return httpx.Response(
            200,
            headers={
                "Content-Type": "application/json",
                "Cache-Control": "max-age=60",
                "Set-Cookie": "private=key",
            },
            content=_jwks("known" if jwks_calls == 1 else "rotated"),
            request=request,
        )

    async def run() -> None:
        adapter = _adapter(httpx.MockTransport(handler), clock)
        first = await adapter.preflight_authorization()
        assert (
            first.outcome is OidcProtocolOutcome.AVAILABLE
            and first.metadata is not None
        )
        assert (await adapter.preflight_authorization()).metadata == first.metadata
        adapted = adapter.adapt_authorization(
            metadata=first.metadata, initiation_intent=_intent()
        )
        assert adapted.outcome is OidcAuthorizationAdaptationOutcome.AVAILABLE
        assert adapted.redirect_intent is not None
        assert adapted.redirect_intent.parameters[0] == ("ui", "compact")
        clock.value += 2
        assert (
            await adapter.preflight_authorization()
        ).outcome is OidcProtocolOutcome.AVAILABLE
        known = await adapter.select_signing_key(kid="known")
        assert known.outcome is OidcProtocolOutcome.AVAILABLE
        rotated = await adapter.select_signing_key(kid="rotated")
        assert rotated.outcome is OidcProtocolOutcome.AVAILABLE
        await adapter.aclose()

    asyncio.run(run())
    assert discovery_calls == 2
    assert jwks_calls == 2
    assert all(cookie is None for _path, cookie, _etag in requests)
    assert requests[1:] and requests[1][2] == '"discovery"'


def test_unknown_kid_remains_absent_after_one_refresh() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        body = _discovery() if request.url.path == _DISCOVERY_PATH else _jwks("known")
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            content=body,
            request=request,
        )

    async def run() -> None:
        clock = _Clock()
        adapter = _adapter(httpx.MockTransport(handler), clock)
        result = await adapter.select_signing_key(kid="absent")
        assert result.outcome is OidcProtocolOutcome.TOKEN_VALIDATION_FAILED
        await adapter.aclose()

    asyncio.run(run())
    assert calls == [_DISCOVERY_PATH, _JWKS_PATH, _JWKS_PATH]


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("timeout", OidcProtocolOutcome.PROVIDER_UNAVAILABLE),
        ("malformed-discovery", OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE),
        ("wrong-origin", OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE),
        ("redirect", OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE),
    ],
)
def test_discovery_failure_scenarios_are_closed(
    kind: str, expected: OidcProtocolOutcome
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if kind == "timeout":
            raise httpx.ReadTimeout("private")
        if kind == "redirect":
            return httpx.Response(
                302, headers={"Location": "https://other.example"}, request=request
            )
        body = (
            _discovery(jwks_uri="https://outside.example/jwks")
            if kind == "wrong-origin"
            else b"{}"
        )
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            content=body,
            request=request,
        )

    async def run() -> None:
        clock = _Clock()
        adapter = _adapter(httpx.MockTransport(handler), clock)
        result = await adapter.preflight_authorization()
        assert result.outcome is expected
        assert result.metadata is None
        await adapter.aclose()

    asyncio.run(run())


def test_malformed_jwks_is_configuration_unavailable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = _discovery() if request.url.path == _DISCOVERY_PATH else b'{"keys":[]}'
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            content=body,
            request=request,
        )

    async def run() -> None:
        clock = _Clock()
        adapter = _adapter(httpx.MockTransport(handler), clock)
        result = await adapter.select_signing_key(kid="known")
        assert result.outcome is OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE
        await adapter.aclose()

    asyncio.run(run())


def test_concurrent_discovery_and_unknown_kid_calls_are_each_single_flight() -> None:
    discovery_calls = 0
    jwks_calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal discovery_calls, jwks_calls
        await asyncio.sleep(0.01)
        if request.url.path == _DISCOVERY_PATH:
            discovery_calls += 1
            body = _discovery()
        else:
            jwks_calls += 1
            body = _jwks("known")
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            content=body,
            request=request,
        )

    async def run() -> None:
        clock = _Clock()
        adapter = _adapter(httpx.MockTransport(handler), clock)
        preflights = await asyncio.gather(
            *(adapter.preflight_authorization() for _ in range(8))
        )
        assert all(
            result.outcome is OidcProtocolOutcome.AVAILABLE for result in preflights
        )
        selections = await asyncio.gather(
            *(adapter.select_signing_key(kid="absent") for _ in range(8))
        )
        assert all(
            result.outcome is OidcProtocolOutcome.TOKEN_VALIDATION_FAILED
            for result in selections
        )
        await adapter.aclose()

    asyncio.run(run())
    assert discovery_calls == 1
    assert jwks_calls == 2


def test_mock_transport_is_the_only_network_surface() -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            content=_discovery(),
            request=request,
        )
    )
    clock = _Clock()

    async def run() -> None:
        adapter = _adapter(transport, clock)
        assert (
            await adapter.preflight_authorization()
        ).outcome is OidcProtocolOutcome.AVAILABLE
        await adapter.aclose()

    asyncio.run(run())
