from __future__ import annotations

import asyncio
import base64
import json
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from game_market_intel.authentication.oidc_discovery import (
    OidcEndpointOriginPolicy,
    ValidatedOidcDiscoveryMetadata,
    ValidatedOidcJwk,
    ValidatedOidcJwks,
    _build_discovery_url,
    _cache_policy,
    _MetadataOutcome,
    _OidcMetadataCache,
    _validate_discovery_document,
    _validate_jwks_document,
)
from game_market_intel.authentication.oidc_http import (
    OidcHttpClient,
    OidcHttpResponseHeaders,
)

_ISSUER = "https://issuer.example/tenant"
_AUTHORIZATION = "https://issuer.example/authorize"
_TOKEN = "https://issuer.example/token"
_JWKS = "https://keys.example/jwks"
_POLICY = OidcEndpointOriginPolicy(
    frozenset({"https://issuer.example", "https://keys.example"})
)
_WALL = datetime(2026, 9, 3, 12, tzinfo=UTC)


def _document(**changes: object) -> bytes:
    value: dict[str, object] = {
        "issuer": _ISSUER,
        "authorization_endpoint": _AUTHORIZATION,
        "token_endpoint": _TOKEN,
        "jwks_uri": _JWKS,
        "response_types_supported": ["code"],
        "subject_types_supported": ["public"],
        "id_token_signing_alg_values_supported": ["RS256"],
    }
    value.update(changes)
    return json.dumps(value, separators=(",", ":")).encode()


def _uint(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _rsa(
    kid: str = "key-1", bits: int = 2048, exponent: int = 65537
) -> dict[str, object]:
    return {
        "kty": "RSA",
        "kid": kid,
        "use": "sig",
        "alg": "RS256",
        "n": _uint((1 << (bits - 1)) | 1),
        "e": _uint(exponent),
    }


def _jwks(*keys: dict[str, object]) -> bytes:
    return json.dumps({"keys": list(keys)}, separators=(",", ":")).encode()


def _headers(**changes: object) -> OidcHttpResponseHeaders:
    values: dict[str, object] = {
        "content_type": "application/json",
        "cache_control": (),
        "age": None,
        "date": None,
        "expires": None,
        "etag": None,
        "last_modified": None,
    }
    values.update(changes)
    return OidcHttpResponseHeaders(**values)  # type: ignore[arg-type]


def test_record_fields_are_exact_frozen_slots_and_redacted() -> None:
    assert [field.name for field in fields(OidcEndpointOriginPolicy)] == [
        "allowed_origins"
    ]
    assert [field.name for field in fields(ValidatedOidcDiscoveryMetadata)] == [
        "issuer",
        "authorization_endpoint",
        "token_endpoint",
        "jwks_uri",
    ]
    assert [field.name for field in fields(ValidatedOidcJwk)] == [
        "kid",
        "modulus",
        "exponent",
    ]
    assert [field.name for field in fields(ValidatedOidcJwks)] == [
        "issuer",
        "jwks_uri",
        "keys",
    ]
    metadata = _validate_discovery_document(
        _document(), configured_issuer=_ISSUER, origin_policy=_POLICY
    )
    jwk = ValidatedOidcJwk("key", (1 << 2047) | 1, 65537)
    jwks = ValidatedOidcJwks(_ISSUER, _JWKS, (jwk,))
    for value in (_POLICY, metadata, jwk, jwks):
        assert not hasattr(value, "__dict__")
        assert "redacted" in repr(value)
    with pytest.raises((FrozenInstanceError, AttributeError)):
        metadata.issuer = "https://other.example"  # type: ignore[misc]


@pytest.mark.parametrize(
    "origins",
    [
        set(["https://issuer.example"]),
        frozenset(),
        frozenset(f"https://host-{index}.example" for index in range(5)),
        frozenset({"http://issuer.example"}),
        frozenset({"https://ISSUER.example"}),
        frozenset({"https://issuer.example:443"}),
        frozenset({"https://issuer.example/"}),
        frozenset({"https://user@issuer.example"}),
        frozenset({"https://127.0.0.1"}),
        frozenset({"https://localhost"}),
        frozenset({"https://service.local"}),
        frozenset({"https://éxample.test"}),
    ],
)
def test_origin_policy_rejects_noncanonical_or_untrusted_shapes(
    origins: object,
) -> None:
    with pytest.raises(ValueError, match="^invalid OIDC metadata$"):
        OidcEndpointOriginPolicy(origins)  # type: ignore[arg-type]


def test_origin_policy_accepts_one_to_four_canonical_origins_and_explicit_port() -> (
    None
):
    policy = OidcEndpointOriginPolicy(
        frozenset(
            {
                "https://a.example",
                "https://b.example:8443",
                "https://c.example",
                "https://d.example",
            }
        )
    )
    assert policy._validate_uri("https://b.example:8443/path", allow_query=False)
    with pytest.raises(ValueError):
        policy._validate_uri("https://b.example/path", allow_query=False)


@pytest.mark.parametrize(
    ("issuer", "expected"),
    [
        (
            "https://issuer.example",
            "https://issuer.example/.well-known/openid-configuration",
        ),
        (_ISSUER, _ISSUER + "/.well-known/openid-configuration"),
        (_ISSUER + "/", _ISSUER + "/.well-known/openid-configuration"),
    ],
)
def test_well_known_construction_retains_path_and_removes_one_slash(
    issuer: str, expected: str
) -> None:
    assert _build_discovery_url(issuer) == expected


@pytest.mark.parametrize(
    ("changes", "valid"),
    [
        ({}, True),
        ({"token_endpoint_auth_methods_supported": ["client_secret_basic"]}, True),
        ({"scopes_supported": ["openid", "email"]}, True),
        ({"code_challenge_methods_supported": ["S256"]}, True),
        ({"claims_supported": []}, True),
        ({"issuer": _ISSUER + "/"}, False),
        ({"response_types_supported": []}, False),
        ({"response_types_supported": ["token"]}, False),
        ({"response_types_supported": ["code", "code"]}, False),
        ({"subject_types_supported": ["public", "invalid"]}, False),
        ({"id_token_signing_alg_values_supported": ["ES256"]}, False),
        ({"token_endpoint_auth_methods_supported": ["client_secret_post"]}, False),
        ({"scopes_supported": ["email"]}, False),
        ({"code_challenge_methods_supported": ["plain"]}, False),
        ({"claims_supported": [str(index) for index in range(33)]}, False),
        ({"authorization_endpoint": "https://outside.example/authorize"}, False),
        ({"token_endpoint": _TOKEN + "?query=1"}, False),
        ({"jwks_uri": _JWKS + "#fragment"}, False),
    ],
)
def test_discovery_required_optional_and_origin_matrices(
    changes: dict[str, object], valid: bool
) -> None:
    if valid:
        result = _validate_discovery_document(
            _document(**changes), configured_issuer=_ISSUER, origin_policy=_POLICY
        )
        assert type(result) is ValidatedOidcDiscoveryMetadata
    else:
        with pytest.raises(ValueError, match="^invalid OIDC metadata$"):
            _validate_discovery_document(
                _document(**changes), configured_issuer=_ISSUER, origin_policy=_POLICY
            )


def test_authorization_endpoint_query_is_the_only_discovered_query_allowed() -> None:
    metadata = _validate_discovery_document(
        _document(authorization_endpoint=_AUTHORIZATION + "?provider=value"),
        configured_issuer=_ISSUER,
        origin_policy=_POLICY,
    )
    assert metadata.authorization_endpoint.endswith("?provider=value")


@pytest.mark.parametrize("count", [1, 16])
def test_jwks_one_and_sixteen_key_boundaries(count: int) -> None:
    value = _validate_jwks_document(
        _jwks(*(_rsa(f"key-{index}") for index in range(count))),
        issuer=_ISSUER,
        jwks_uri=_JWKS,
    )
    assert len(value.keys) == count


def test_jwks_rejects_seventeen_keys_and_duplicate_kid() -> None:
    with pytest.raises(ValueError):
        _validate_jwks_document(
            _jwks(*(_rsa(f"key-{index}") for index in range(17))),
            issuer=_ISSUER,
            jwks_uri=_JWKS,
        )
    unsupported: dict[str, object] = {"kty": "EC", "kid": "same"}
    with pytest.raises(ValueError):
        _validate_jwks_document(
            _jwks(_rsa("same"), unsupported),
            issuer=_ISSUER,
            jwks_uri=_JWKS,
        )


def test_unsupported_and_missing_kid_keys_count_but_are_not_retained() -> None:
    unsupported: dict[str, object] = {
        "kty": "EC",
        "crv": "P-256",
        "x": "a",
        "y": "b",
    }
    value = _validate_jwks_document(
        _jwks(unsupported, _rsa()), issuer=_ISSUER, jwks_uri=_JWKS
    )
    assert tuple(key.kid for key in value.keys) == ("key-1",)


def test_rsa_key_without_kid_is_validated_but_unselectable() -> None:
    missing = _rsa()
    del missing["kid"]
    value = _validate_jwks_document(
        _jwks(missing, _rsa("selectable")), issuer=_ISSUER, jwks_uri=_JWKS
    )
    assert tuple(key.kid for key in value.keys) == ("selectable",)


@pytest.mark.parametrize(
    "change",
    [
        {"d": "private"},
        {"jku": "https://keys.example/other"},
        {"x5u": "https://keys.example/cert"},
        {"use": "enc"},
        {"alg": "RS512"},
        {"key_ops": ["sign"]},
        {"n": "AAE"},
        {"n": _uint((1 << 2046) | 1)},
        {"n": _uint(1 << 2047)},
        {"n": _uint((1 << 8192) | 1)},
        {"e": _uint(2)},
        {"e": _uint(4294967297)},
        {"e": _uint(4)},
        {"x5c": ["a"] * 5},
    ],
)
def test_rsa_policy_rejects_private_url_noncanonical_and_bound_violations(
    change: dict[str, object],
) -> None:
    key = _rsa()
    key.update(change)
    with pytest.raises(ValueError, match="^invalid OIDC metadata$"):
        _validate_jwks_document(_jwks(key), issuer=_ISSUER, jwks_uri=_JWKS)


@pytest.mark.parametrize(
    ("bits", "exponent"), [(2048, 3), (2048, 4294967295), (8192, 65537)]
)
def test_rsa_modulus_and_exponent_inclusive_boundaries(
    bits: int, exponent: int
) -> None:
    result = _validate_jwks_document(
        _jwks(_rsa(bits=bits, exponent=exponent)), issuer=_ISSUER, jwks_uri=_JWKS
    )
    assert result.keys[0].modulus.bit_length() == bits
    assert result.keys[0].exponent == exponent


@pytest.mark.parametrize(
    ("cache_control", "age", "date", "expires", "expected_seconds", "malformed"),
    [
        (("max-age=600",), None, None, None, 600.0, False),
        (('max-age="600"',), None, None, None, 600.0, False),
        ((), None, None, None, 300.0, False),
        (("max-age=999999",), None, None, None, 21600.0, False),
        (("max-age=600",), "100", None, None, 500.0, False),
        (("max-age=nope",), None, None, None, 0.0, True),
        (("max-age=1, max-age=2",), None, None, None, 0.0, True),
        (("no-cache",), None, None, None, 0.0, False),
        (("no-store",), None, None, None, 300.0, False),
    ],
)
def test_cache_freshness_directives_and_boundaries(
    cache_control: tuple[str, ...],
    age: str | None,
    date: str | None,
    expires: str | None,
    expected_seconds: float,
    malformed: bool,
) -> None:
    policy = _cache_policy(
        _headers(cache_control=cache_control, age=age, date=date, expires=expires),
        request_wall=_WALL,
        request_monotonic=100.0,
        response_wall=_WALL,
        response_monotonic=100.0,
    )
    assert policy.deadline - 100.0 == expected_seconds
    assert policy.malformed is malformed
    assert policy.no_store is ("no-store" in cache_control)


def test_date_expires_and_response_delay_follow_rfc_age_math() -> None:
    date = "Thu, 03 Sep 2026 12:00:00 GMT"
    expires = "Thu, 03 Sep 2026 12:10:00 GMT"
    policy = _cache_policy(
        _headers(date=date, expires=expires, age="10"),
        request_wall=_WALL,
        request_monotonic=100.0,
        response_wall=_WALL + timedelta(seconds=20),
        response_monotonic=105.0,
    )
    assert policy.deadline == 105.0 + 580.0


class _Clock:
    def __init__(self) -> None:
        self.monotonic = 100.0

    def wall(self) -> datetime:
        return _WALL + timedelta(seconds=self.monotonic - 100.0)

    def mono(self) -> float:
        return self.monotonic


def test_concurrent_discovery_miss_is_single_flight_and_cancelled_waiter_isolated() -> (
    None
):
    calls = 0
    started = asyncio.Event()
    release = asyncio.Event()

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        started.set()
        await release.wait()
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            content=_document(),
            request=request,
        )

    async def run() -> None:
        clock = _Clock()
        client = OidcHttpClient(transport=httpx.MockTransport(handler))
        cache = _OidcMetadataCache(
            issuer=_ISSUER,
            origin_policy=_POLICY,
            http_client=client,
            wall_clock=clock.wall,
            monotonic_clock=clock.mono,
        )
        first = asyncio.create_task(cache.discovery())
        second = asyncio.create_task(cache.discovery())
        await started.wait()
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        release.set()
        assert (await second).outcome is _MetadataOutcome.AVAILABLE
        assert (await cache.discovery()).outcome is _MetadataOutcome.AVAILABLE
        await cache.aclose()

    asyncio.run(run())
    assert calls == 1


def test_monotonic_reversal_is_configuration_failure_without_network() -> None:
    values = iter([100.0, 99.0])
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            content=_document(),
            request=request,
        )

    async def run() -> None:
        client = OidcHttpClient(transport=httpx.MockTransport(handler))
        cache = _OidcMetadataCache(
            issuer=_ISSUER,
            origin_policy=_POLICY,
            http_client=client,
            wall_clock=lambda: _WALL,
            monotonic_clock=lambda: next(values),
        )
        result = await cache.discovery()
        assert result.outcome is _MetadataOutcome.CONFIGURATION_UNAVAILABLE
        await cache.aclose()

    asyncio.run(run())
    assert calls == 0


@pytest.mark.parametrize("kind", ["without-entry", "with-body", "malformed"])
def test_invalid_304_revalidation_never_returns_stale_semantics(kind: str) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if kind == "without-entry" or calls > 1:
            headers: list[tuple[str, str]] = [("ETag", '"tag"')]
            if kind == "malformed":
                headers.append(("Cache-Control", "max-age=1, max-age=2"))
            return httpx.Response(
                304,
                headers=headers,
                content=b"x" if kind == "with-body" else b"",
                request=request,
            )
        return httpx.Response(
            200,
            headers={
                "Content-Type": "application/json",
                "Cache-Control": "max-age=0",
                "ETag": '"tag"',
            },
            content=_document(),
            request=request,
        )

    async def run() -> None:
        clock = _Clock()
        client = OidcHttpClient(transport=httpx.MockTransport(handler))
        cache = _OidcMetadataCache(
            issuer=_ISSUER,
            origin_policy=_POLICY,
            http_client=client,
            wall_clock=clock.wall,
            monotonic_clock=clock.mono,
        )
        if kind != "without-entry":
            assert (await cache.discovery()).outcome is _MetadataOutcome.AVAILABLE
        assert (
            await cache.discovery()
        ).outcome is _MetadataOutcome.CONFIGURATION_UNAVAILABLE
        await cache.aclose()

    asyncio.run(run())


def test_last_modified_is_used_only_when_etag_is_absent() -> None:
    requests: list[tuple[str | None, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(
            (
                request.headers.get("If-None-Match"),
                request.headers.get("If-Modified-Since"),
            )
        )
        if len(requests) == 1:
            return httpx.Response(
                200,
                headers={
                    "Content-Type": "application/json",
                    "Cache-Control": "max-age=0",
                    "Last-Modified": "Thu, 03 Sep 2026 12:00:00 GMT",
                },
                content=_document(),
                request=request,
            )
        return httpx.Response(304, request=request)

    async def run() -> None:
        clock = _Clock()
        client = OidcHttpClient(transport=httpx.MockTransport(handler))
        cache = _OidcMetadataCache(
            issuer=_ISSUER,
            origin_policy=_POLICY,
            http_client=client,
            wall_clock=clock.wall,
            monotonic_clock=clock.mono,
        )
        assert (await cache.discovery()).outcome is _MetadataOutcome.AVAILABLE
        assert (await cache.discovery()).outcome is _MetadataOutcome.AVAILABLE
        await cache.aclose()

    asyncio.run(run())
    assert requests == [
        (None, None),
        (None, "Thu, 03 Sep 2026 12:00:00 GMT"),
    ]
