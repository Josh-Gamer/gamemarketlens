from __future__ import annotations

import asyncio
import base64
import json
from collections.abc import Callable
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta
from typing import cast

import httpx
import pytest

import game_market_intel.authentication as authentication
from game_market_intel.authentication.oidc_authorization import (
    OidcAuthorizationAdaptationOutcome,
)
from game_market_intel.authentication.oidc_discovery import (
    OidcEndpointOriginPolicy,
    ValidatedOidcDiscoveryMetadata,
    ValidatedOidcJwk,
)
from game_market_intel.authentication.oidc_initiation import (
    OidcAuthorizationRequestIntent,
    OidcInitiationProviderConfiguration,
)
from game_market_intel.authentication.oidc_provider import (
    OidcDiscoveryPreflightResult,
    OidcJwkSelectionResult,
    OidcProtocolOutcome,
    OidcProviderProtocolAdapter,
)

_ISSUER = "https://issuer.example"
_WIRE = base64.urlsafe_b64encode(b"a" * 32).rstrip(b"=").decode()
_WALL = datetime(2026, 9, 4, 8, tzinfo=UTC)
_CONFIGURATION = OidcInitiationProviderConfiguration(
    _ISSUER,
    "client-id",
    "https://client.example/callback",
    ("openid", "email"),
)
_POLICY = OidcEndpointOriginPolicy(frozenset({_ISSUER}))


class _Clock:
    def __init__(self) -> None:
        self.value = 100.0
        self.wall_calls = 0
        self.mono_calls = 0

    def wall(self) -> datetime:
        self.wall_calls += 1
        return _WALL + timedelta(seconds=self.value - 100.0)

    def mono(self) -> float:
        self.mono_calls += 1
        return self.value


def _uint(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _discovery() -> bytes:
    return json.dumps(
        {
            "issuer": _ISSUER,
            "authorization_endpoint": _ISSUER + "/authorize",
            "token_endpoint": _ISSUER + "/token",
            "jwks_uri": _ISSUER + "/jwks",
            "response_types_supported": ["code"],
            "subject_types_supported": ["public"],
            "id_token_signing_alg_values_supported": ["RS256"],
        },
        separators=(",", ":"),
    ).encode()


def _jwks(kid: str = "key-1") -> bytes:
    return json.dumps(
        {
            "keys": [
                {
                    "kty": "RSA",
                    "kid": kid,
                    "alg": "RS256",
                    "use": "sig",
                    "n": _uint((1 << 2047) | 1),
                    "e": _uint(65537),
                }
            ]
        },
        separators=(",", ":"),
    ).encode()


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
    handler: httpx.AsyncBaseTransport | httpx.MockTransport,
    clock: _Clock | None = None,
) -> tuple[OidcProviderProtocolAdapter, _Clock]:
    used_clock = clock or _Clock()
    return (
        OidcProviderProtocolAdapter(
            provider_configuration=_CONFIGURATION,
            endpoint_origin_policy=_POLICY,
            wall_clock=used_clock.wall,
            monotonic_clock=used_clock.mono,
            transport=handler,
        ),
        used_clock,
    )


def test_protocol_records_enums_matrices_slots_and_repr() -> None:
    assert not issubclass(OidcProtocolOutcome, str)
    assert [member.value for member in OidcProtocolOutcome] == [
        "available",
        "provider_unavailable",
        "provider_rejected",
        "token_validation_failed",
        "configuration_unavailable",
    ]
    assert [field.name for field in fields(OidcDiscoveryPreflightResult)] == [
        "outcome",
        "metadata",
    ]
    assert [field.name for field in fields(OidcJwkSelectionResult)] == [
        "outcome",
        "jwk",
    ]
    metadata = ValidatedOidcDiscoveryMetadata(
        _ISSUER, _ISSUER + "/authorize", _ISSUER + "/token", _ISSUER + "/jwks"
    )
    jwk = ValidatedOidcJwk("key", (1 << 2047) | 1, 65537)
    first = OidcDiscoveryPreflightResult(OidcProtocolOutcome.AVAILABLE, metadata)
    second = OidcJwkSelectionResult(OidcProtocolOutcome.AVAILABLE, jwk)
    assert not hasattr(first, "__dict__") and "redacted" in repr(first)
    assert not hasattr(second, "__dict__") and "redacted" in repr(second)
    with pytest.raises((FrozenInstanceError, AttributeError)):
        first.metadata = None  # type: ignore[misc]
    for outcome in (
        OidcProtocolOutcome.PROVIDER_REJECTED,
        OidcProtocolOutcome.TOKEN_VALIDATION_FAILED,
    ):
        with pytest.raises(ValueError):
            OidcDiscoveryPreflightResult(outcome, None)
    with pytest.raises(ValueError):
        OidcJwkSelectionResult(OidcProtocolOutcome.PROVIDER_REJECTED, None)


def test_constructor_validates_exact_dependencies_and_performs_zero_hidden_work() -> (
    None
):
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise AssertionError

    adapter, clock = _adapter(httpx.MockTransport(handler))
    assert repr(adapter) == "OidcProviderProtocolAdapter()"
    assert calls == clock.wall_calls == clock.mono_calls == 0
    asyncio.run(adapter.aclose())
    with pytest.raises(ValueError):
        OidcProviderProtocolAdapter(
            provider_configuration=cast(OidcInitiationProviderConfiguration, object()),
            endpoint_origin_policy=_POLICY,
            wall_clock=clock.wall,
            monotonic_clock=clock.mono,
        )
    with pytest.raises(ValueError):
        OidcProviderProtocolAdapter(
            provider_configuration=_CONFIGURATION,
            endpoint_origin_policy=OidcEndpointOriginPolicy(
                frozenset({"https://other.example"})
            ),
            wall_clock=clock.wall,
            monotonic_clock=clock.mono,
        )
    with pytest.raises(ValueError):
        OidcProviderProtocolAdapter(
            provider_configuration=_CONFIGURATION,
            endpoint_origin_policy=_POLICY,
            wall_clock=cast("Callable[[], datetime]", object()),
            monotonic_clock=clock.mono,
        )


def test_preflight_caches_discovery_and_never_fetches_jwks() -> None:
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            content=_discovery(),
            request=request,
        )

    async def run() -> None:
        adapter, _clock = _adapter(httpx.MockTransport(handler))
        first = await adapter.preflight_authorization()
        second = await adapter.preflight_authorization()
        assert first.outcome is second.outcome is OidcProtocolOutcome.AVAILABLE
        assert first.metadata == second.metadata
        await adapter.aclose()

    asyncio.run(run())
    assert paths == ["/.well-known/openid-configuration"]


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (httpx.Response(503), OidcProtocolOutcome.PROVIDER_UNAVAILABLE),
        (httpx.Response(429), OidcProtocolOutcome.PROVIDER_UNAVAILABLE),
        (httpx.Response(302), OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE),
        (
            httpx.Response(
                200, headers={"Content-Type": "text/plain"}, content=_discovery()
            ),
            OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
        ),
        (
            httpx.Response(
                200, headers={"Content-Type": "application/json"}, content=b"{}"
            ),
            OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
        ),
    ],
)
def test_preflight_closed_failure_mapping(
    response: httpx.Response, expected: OidcProtocolOutcome
) -> None:
    async def run() -> None:
        adapter, _clock = _adapter(httpx.MockTransport(lambda request: response))
        result = await adapter.preflight_authorization()
        assert result.outcome is expected and result.metadata is None
        await adapter.aclose()

    asyncio.run(run())


def test_preflight_transport_timeout_is_provider_unavailable() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("private endpoint")

    async def run() -> None:
        adapter, _clock = _adapter(httpx.MockTransport(handler))
        result = await adapter.preflight_authorization()
        assert result == OidcDiscoveryPreflightResult(
            OidcProtocolOutcome.PROVIDER_UNAVAILABLE, None
        )
        await adapter.aclose()

    asyncio.run(run())


def test_adaptation_delegates_without_network_clock_or_cache_mutation() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        raise AssertionError

    adapter, clock = _adapter(httpx.MockTransport(handler))
    metadata = ValidatedOidcDiscoveryMetadata(
        _ISSUER, _ISSUER + "/authorize", _ISSUER + "/token", _ISSUER + "/jwks"
    )
    result = adapter.adapt_authorization(metadata=metadata, initiation_intent=_intent())
    assert result.outcome is OidcAuthorizationAdaptationOutcome.AVAILABLE
    assert clock.wall_calls == clock.mono_calls == 0
    asyncio.run(adapter.aclose())


def test_known_key_selection_uses_discovery_and_jwks_caches() -> None:
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        body = (
            _discovery()
            if request.url.path.endswith("openid-configuration")
            else _jwks()
        )
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            content=body,
            request=request,
        )

    async def run() -> None:
        adapter, _clock = _adapter(httpx.MockTransport(handler))
        first = await adapter.select_signing_key(kid="key-1")
        second = await adapter.select_signing_key(kid="key-1")
        assert first.outcome is second.outcome is OidcProtocolOutcome.AVAILABLE
        assert first.jwk == second.jwk
        await adapter.aclose()

    asyncio.run(run())
    assert paths == ["/.well-known/openid-configuration", "/jwks"]


def test_unknown_kid_gets_one_forced_refresh_and_rotated_key() -> None:
    jwks_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal jwks_calls
        if request.url.path.endswith("openid-configuration"):
            body = _discovery()
        else:
            jwks_calls += 1
            body = _jwks("old" if jwks_calls == 1 else "rotated")
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            content=body,
            request=request,
        )

    async def run() -> None:
        adapter, _clock = _adapter(httpx.MockTransport(handler))
        result = await adapter.select_signing_key(kid="rotated")
        assert result.outcome is OidcProtocolOutcome.AVAILABLE
        assert result.jwk is not None and result.jwk.kid == "rotated"
        await adapter.aclose()

    asyncio.run(run())
    assert jwks_calls == 2


def test_unknown_kid_after_successful_refresh_is_token_validation_failed() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        body = (
            _discovery()
            if request.url.path.endswith("openid-configuration")
            else _jwks()
        )
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            content=body,
            request=request,
        )

    async def run() -> None:
        adapter, _clock = _adapter(httpx.MockTransport(handler))
        result = await adapter.select_signing_key(kid="absent")
        assert result == OidcJwkSelectionResult(
            OidcProtocolOutcome.TOKEN_VALIDATION_FAILED, None
        )
        await adapter.aclose()

    asyncio.run(run())
    assert calls == 3


def test_concurrent_unknown_kid_callers_share_forced_refresh() -> None:
    jwks_calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal jwks_calls
        await asyncio.sleep(0)
        if request.url.path.endswith("openid-configuration"):
            body = _discovery()
        else:
            jwks_calls += 1
            body = _jwks("old")
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            content=body,
            request=request,
        )

    async def run() -> None:
        adapter, _clock = _adapter(httpx.MockTransport(handler))
        results = await asyncio.gather(
            *(adapter.select_signing_key(kid="absent") for _ in range(8))
        )
        assert all(
            result.outcome is OidcProtocolOutcome.TOKEN_VALIDATION_FAILED
            for result in results
        )
        await adapter.aclose()

    asyncio.run(run())
    assert jwks_calls == 2


@pytest.mark.parametrize(
    ("second", "expected"),
    [
        (httpx.Response(503), OidcProtocolOutcome.PROVIDER_UNAVAILABLE),
        (
            httpx.Response(
                200, headers={"Content-Type": "application/json"}, content=b"{}"
            ),
            OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
        ),
    ],
)
def test_forced_refresh_failure_mapping(
    second: httpx.Response, expected: OidcProtocolOutcome
) -> None:
    jwks_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal jwks_calls
        if request.url.path.endswith("openid-configuration"):
            return httpx.Response(
                200,
                headers={"Content-Type": "application/json"},
                content=_discovery(),
                request=request,
            )
        jwks_calls += 1
        if jwks_calls == 1:
            return httpx.Response(
                200,
                headers={"Content-Type": "application/json"},
                content=_jwks(),
                request=request,
            )
        return second

    async def run() -> None:
        adapter, _clock = _adapter(httpx.MockTransport(handler))
        result = await adapter.select_signing_key(kid="absent")
        assert result.outcome is expected
        await adapter.aclose()

    asyncio.run(run())


def test_invalid_kid_and_post_close_operations_perform_zero_hidden_work() -> None:
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise AssertionError

    async def run() -> None:
        adapter, clock = _adapter(httpx.MockTransport(handler))
        invalid = await adapter.select_signing_key(kid="")
        assert invalid.outcome is OidcProtocolOutcome.TOKEN_VALIDATION_FAILED
        assert clock.wall_calls == clock.mono_calls == 0
        await adapter.aclose()
        await adapter.aclose()
        assert (
            await adapter.preflight_authorization()
        ).outcome is OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE
        assert (
            await adapter.select_signing_key(kid="key")
        ).outcome is OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE
        metadata = ValidatedOidcDiscoveryMetadata(
            _ISSUER, _ISSUER + "/authorize", _ISSUER + "/token", _ISSUER + "/jwks"
        )
        assert (
            adapter.adapt_authorization(
                metadata=metadata, initiation_intent=_intent()
            ).outcome
            is OidcAuthorizationAdaptationOutcome.CONFIGURATION_UNAVAILABLE
        )

    asyncio.run(run())
    assert calls == 0


class _CloseFailureTransport(httpx.AsyncBaseTransport):
    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, request=request)

    async def aclose(self) -> None:
        raise RuntimeError("private transport")


def test_close_failure_is_value_free_and_preexisting_exception_is_preserved() -> None:
    async def direct() -> None:
        adapter, _clock = _adapter(_CloseFailureTransport())
        with pytest.raises(
            RuntimeError, match="^OIDC protocol adapter close failed$"
        ) as error:
            await adapter.aclose()
        assert "private" not in repr(error.value)

    asyncio.run(direct())

    async def context() -> None:
        with pytest.raises(KeyboardInterrupt):
            async with _adapter(_CloseFailureTransport())[0]:
                raise KeyboardInterrupt

    asyncio.run(context())


def test_non_exception_base_exception_from_transport_propagates() -> None:
    class CancellingTransport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            raise asyncio.CancelledError

    async def run() -> None:
        adapter, _clock = _adapter(CancellingTransport())
        try:
            with pytest.raises(asyncio.CancelledError):
                await adapter.preflight_authorization()
        finally:
            await adapter.aclose()

    asyncio.run(run())


def test_close_cancels_and_awaits_an_owned_discovery_flight() -> None:
    started = asyncio.Event()
    cancelled = asyncio.Event()

    async def handler(request: httpx.Request) -> httpx.Response:
        started.set()
        try:
            await asyncio.Future[None]()
        except asyncio.CancelledError:
            cancelled.set()
            raise
        raise AssertionError

    async def run() -> None:
        adapter, _clock = _adapter(httpx.MockTransport(handler))
        waiter = asyncio.create_task(adapter.preflight_authorization())
        await started.wait()
        await adapter.aclose()
        assert cancelled.is_set()
        with pytest.raises(asyncio.CancelledError):
            await waiter

    asyncio.run(run())


def test_runtime_two_names_are_absent_from_package_root() -> None:
    assert not {
        "OidcProtocolOutcome",
        "OidcDiscoveryPreflightResult",
        "OidcJwkSelectionResult",
        "OidcProviderProtocolAdapter",
    }.intersection(authentication.__all__)
