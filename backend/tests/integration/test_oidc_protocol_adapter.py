from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from collections.abc import Mapping
from dataclasses import fields
from datetime import UTC, datetime
from urllib.parse import quote_plus

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15

from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
from game_market_intel.authentication.oidc_initiation import (
    OidcInitiationProviderConfiguration,
)
from game_market_intel.authentication.oidc_jwt import OidcProviderClaimPolicy
from game_market_intel.authentication.oidc_provider import (
    OidcAuthorizationCodeExchangeRequest,
    OidcProtocolOutcome,
    OidcProviderProtocolAdapter,
    OidcTokenClientCredential,
)

_ISSUER = "https://oidc.example.test/tenant"
_DISCOVERY_PATH = "/tenant/.well-known/openid-configuration"
_TOKEN_PATH = "/oauth/token"
_JWKS_PATH = "/oauth/jwks"
_CLIENT = "synthetic-client"
_SECRET = "synthetic-secret +:ü"
_CODE = "synthetic-code"
_VERIFIER = base64.urlsafe_b64encode(b"v" * 32).rstrip(b"=").decode()
_NONCE = base64.urlsafe_b64encode(b"n" * 32).rstrip(b"=").decode()
_ACCESS = "synthetic-access-token"
_REFRESH = "synthetic-refresh-token"
_EMAIL = "synthetic@example.test"
_EXTENSION = "https://gmi.example.test/connection"
_NOW = datetime(2026, 9, 4, 8, tzinfo=UTC)
_NOW_SECONDS = int(_NOW.timestamp())
_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_ROTATED_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(scope="module")
def rsa_8192_private_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=8192)


class _Clock:
    def __init__(self) -> None:
        self.wall_calls = 0
        self.mono_calls = 0

    def wall(self) -> datetime:
        self.wall_calls += 1
        return _NOW

    def mono(self) -> float:
        self.mono_calls += 1
        return 100.0


def _uint(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _discovery() -> bytes:
    return json.dumps(
        {
            "issuer": _ISSUER,
            "authorization_endpoint": "https://oidc.example.test/oauth/authorize",
            "token_endpoint": "https://oidc.example.test/oauth/token",
            "jwks_uri": "https://oidc.example.test/oauth/jwks",
            "response_types_supported": ["code"],
            "subject_types_supported": ["public"],
            "id_token_signing_alg_values_supported": ["RS256"],
            "token_endpoint_auth_methods_supported": ["client_secret_basic"],
            "scopes_supported": ["openid", "email"],
            "code_challenge_methods_supported": ["S256"],
        },
        separators=(",", ":"),
    ).encode()


def _jwk(key: rsa.RSAPrivateKey, kid: str) -> dict[str, object]:
    numbers = key.public_key().public_numbers()
    return {
        "kty": "RSA",
        "kid": kid,
        "use": "sig",
        "key_ops": ["verify"],
        "alg": "RS256",
        "n": _uint(numbers.n),
        "e": _uint(numbers.e),
    }


def _jwks(*entries: tuple[rsa.RSAPrivateKey, str]) -> bytes:
    return json.dumps(
        {"keys": [_jwk(key, kid) for key, kid in entries]},
        separators=(",", ":"),
    ).encode()


def _hash_claim(value: str) -> str:
    return (
        base64.urlsafe_b64encode(hashlib.sha256(value.encode()).digest()[:16])
        .rstrip(b"=")
        .decode()
    )


def _claims(**changes: object) -> dict[str, object]:
    claims: dict[str, object] = {
        "iss": _ISSUER,
        "sub": "synthetic-subject",
        "aud": _CLIENT,
        "azp": _CLIENT,
        "exp": _NOW_SECONDS + 300,
        "iat": _NOW_SECONDS,
        "email": _EMAIL,
        "email_verified": True,
        "nonce": _NONCE,
        "auth_time": _NOW_SECONDS - 10,
        "amr": ["pwd"],
        "at_hash": _hash_claim(_ACCESS),
        "c_hash": _hash_claim(_CODE),
        _EXTENSION: {"version": 1, "connection": "synthetic"},
    }
    claims.update(changes)
    return claims


def _id_token(
    *,
    key: rsa.RSAPrivateKey = _KEY,
    kid: str = "key-1",
    claims: dict[str, object] | None = None,
    headers: dict[str, object] | None = None,
) -> str:
    return jwt.encode(
        claims or _claims(),
        key,
        algorithm="RS256",
        headers=headers or {"kid": kid, "typ": "JWT"},
    )


def _raw_signed_token(
    *,
    key: rsa.RSAPrivateKey,
    header: bytes,
    payload: bytes,
) -> str:
    header_segment = base64.urlsafe_b64encode(header).rstrip(b"=")
    payload_segment = base64.urlsafe_b64encode(payload).rstrip(b"=")
    signing_input = header_segment + b"." + payload_segment
    signature = key.sign(signing_input, PKCS1v15(), hashes.SHA256())
    return (
        signing_input + b"." + base64.urlsafe_b64encode(signature).rstrip(b"=")
    ).decode()


def _payload_with_duplicate(name: str) -> bytes:
    claims = _claims()
    duplicate = json.dumps(
        {name: claims[name]},
        separators=(",", ":"),
    )[1:-1]
    remainder = json.dumps(claims, separators=(",", ":"))[1:]
    return f"{{{duplicate},{remainder}".encode()


def _success_body(id_token: str) -> bytes:
    return json.dumps(
        {
            "access_token": _ACCESS,
            "token_type": "Bearer",
            "id_token": id_token,
            "expires_in": 300,
            "scope": "openid email",
            "refresh_token": _REFRESH,
            "bounded_extension": {"ignored": True},
        },
        separators=(",", ":"),
    ).encode()


def _adapter(
    handler: httpx.AsyncBaseTransport,
    *,
    policy_result: bool = True,
    policy_validator: object | None = None,
) -> tuple[OidcProviderProtocolAdapter, _Clock, list[Mapping[str, object]]]:
    clock = _Clock()
    seen: list[Mapping[str, object]] = []

    def default_policy(claims: Mapping[str, object]) -> bool:
        seen.append(claims)
        return policy_result and claims.get(_EXTENSION) is not None

    validator = policy_validator if policy_validator is not None else default_policy
    return (
        OidcProviderProtocolAdapter(
            provider_configuration=OidcInitiationProviderConfiguration(
                _ISSUER,
                _CLIENT,
                "https://client.example.test/callback",
                ("openid", "email"),
            ),
            endpoint_origin_policy=OidcEndpointOriginPolicy(
                frozenset({"https://oidc.example.test"})
            ),
            wall_clock=clock.wall,
            monotonic_clock=clock.mono,
            transport=handler,
            token_client_credential=OidcTokenClientCredential(_CLIENT, _SECRET),
            provider_claim_policy=OidcProviderClaimPolicy(
                validator=validator  # type: ignore[arg-type]
            ),
        ),
        clock,
        seen,
    )


def _response(
    request: httpx.Request,
    *,
    status: int,
    body: bytes = b"",
    content_type: str | None = "application/json",
    cookie: str | None = None,
) -> httpx.Response:
    headers: list[tuple[str, str]] = []
    if content_type is not None:
        headers.append(("Content-Type", content_type))
    if cookie is not None:
        headers.append(("Set-Cookie", cookie))
    return httpx.Response(status, headers=headers, content=body, request=request)


def test_complete_exchange_validates_rs256_claims_hashes_and_discards_tokens() -> None:
    requests: list[httpx.Request] = []
    id_token = _id_token()

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.headers.get("Cookie") is None
        if request.url.path == _DISCOVERY_PATH:
            return _response(
                request,
                status=200,
                body=_discovery(),
                cookie="discovery=private",
            )
        if request.url.path == _TOKEN_PATH:
            return _response(
                request,
                status=200,
                body=_success_body(id_token),
                cookie="token=private",
            )
        assert request.url.path == _JWKS_PATH
        return _response(
            request,
            status=200,
            body=_jwks((_KEY, "key-1")),
            cookie="jwks=private",
        )

    async def run() -> None:
        adapter, clock, seen = _adapter(httpx.MockTransport(handler))
        preflight = await adapter.preflight_authorization()
        assert preflight.outcome is OidcProtocolOutcome.AVAILABLE
        wall_calls_before_exchange = clock.wall_calls
        result = await adapter.exchange_authorization_code(
            OidcAuthorizationCodeExchangeRequest(_CODE, _VERIFIER)
        )
        assert result.outcome is OidcProtocolOutcome.AVAILABLE
        assert result.validated_claims is not None
        assert (
            result.validated_claims.issuer,
            result.validated_claims.subject,
            result.validated_claims.verified_email,
            result.validated_claims.nonce,
        ) == (_ISSUER, "synthetic-subject", _EMAIL, _NONCE)
        assert len(seen) == 1
        assert clock.wall_calls == wall_calls_before_exchange + 3
        assert not hasattr(adapter, "access_token")
        assert not hasattr(adapter, "refresh_token")
        assert not hasattr(adapter, "id_token")
        await adapter.aclose()

    asyncio.run(run())
    assert [request.url.path for request in requests] == [
        _DISCOVERY_PATH,
        _TOKEN_PATH,
        _JWKS_PATH,
    ]
    token_request = requests[1]
    encoded_identity = quote_plus(_CLIENT, safe="", encoding="utf-8")
    encoded_secret = quote_plus(_SECRET, safe="", encoding="utf-8")
    basic = base64.b64encode(f"{encoded_identity}:{encoded_secret}".encode()).decode()
    assert token_request.headers["Authorization"] == f"Basic {basic}"
    assert token_request.content.decode().split("&") == [
        "grant_type=authorization_code",
        f"code={_CODE}",
        "redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback",
        f"code_verifier={_VERIFIER}",
    ]
    assert _SECRET not in token_request.content.decode()


def test_complete_exchange_accepts_full_wire_8192_bit_rs256(
    rsa_8192_private_key: rsa.RSAPrivateKey,
) -> None:
    requests: list[httpx.Request] = []
    id_token = _id_token(key=rsa_8192_private_key, kid="key-8192")
    signature_segment = id_token.rsplit(".", 1)[1]
    signature = base64.urlsafe_b64decode(signature_segment + "==")
    assert len(signature_segment) == 1366
    assert len(signature) == 1024

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.headers.get("Cookie") is None
        if request.url.path == _DISCOVERY_PATH:
            return _response(request, status=200, body=_discovery())
        if request.url.path == _TOKEN_PATH:
            return _response(request, status=200, body=_success_body(id_token))
        assert request.url.path == _JWKS_PATH
        return _response(
            request,
            status=200,
            body=_jwks((rsa_8192_private_key, "key-8192")),
        )

    async def run() -> None:
        adapter, _clock, seen = _adapter(httpx.MockTransport(handler))
        result = await adapter.exchange_authorization_code(
            OidcAuthorizationCodeExchangeRequest(_CODE, _VERIFIER)
        )
        assert result.outcome is OidcProtocolOutcome.AVAILABLE
        assert result.validated_claims is not None
        assert [field.name for field in fields(result)] == [
            "outcome",
            "validated_claims",
        ]
        assert [field.name for field in fields(result.validated_claims)] == [
            "issuer",
            "subject",
            "verified_email",
            "nonce",
            "auth_time",
            "issued_at",
            "authentication_methods",
        ]
        assert result.validated_claims.authentication_methods == ("pwd",)
        assert (
            result.validated_claims.issuer,
            result.validated_claims.subject,
            result.validated_claims.verified_email,
            result.validated_claims.nonce,
        ) == (_ISSUER, "synthetic-subject", _EMAIL, _NONCE)
        assert len(seen) == 1
        assert not hasattr(result, "access_token")
        assert not hasattr(result, "refresh_token")
        assert not hasattr(result, "id_token")
        await adapter.aclose()

    asyncio.run(run())
    assert [request.url.path for request in requests] == [
        _DISCOVERY_PATH,
        _TOKEN_PATH,
        _JWKS_PATH,
    ]


def test_unknown_kid_forces_exactly_one_refresh_and_accepts_rotated_key() -> None:
    jwks_calls = 0
    token = _id_token(key=_ROTATED_KEY, kid="rotated")

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal jwks_calls
        if request.url.path == _DISCOVERY_PATH:
            return _response(request, status=200, body=_discovery())
        if request.url.path == _TOKEN_PATH:
            return _response(request, status=200, body=_success_body(token))
        jwks_calls += 1
        body = (
            _jwks((_KEY, "old"))
            if jwks_calls == 1
            else _jwks((_ROTATED_KEY, "rotated"))
        )
        return _response(request, status=200, body=body)

    async def run() -> None:
        adapter, _clock, _seen = _adapter(httpx.MockTransport(handler))
        result = await adapter.exchange_authorization_code(
            OidcAuthorizationCodeExchangeRequest(_CODE, _VERIFIER)
        )
        assert result.outcome is OidcProtocolOutcome.AVAILABLE
        await adapter.aclose()

    asyncio.run(run())
    assert jwks_calls == 2


def test_unknown_kid_after_one_refresh_is_token_validation_failed() -> None:
    jwks_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal jwks_calls
        if request.url.path == _DISCOVERY_PATH:
            return _response(request, status=200, body=_discovery())
        if request.url.path == _TOKEN_PATH:
            return _response(
                request,
                status=200,
                body=_success_body(_id_token(kid="absent")),
            )
        jwks_calls += 1
        return _response(request, status=200, body=_jwks((_KEY, "known")))

    async def run() -> None:
        adapter, _clock, _seen = _adapter(httpx.MockTransport(handler))
        result = await adapter.exchange_authorization_code(
            OidcAuthorizationCodeExchangeRequest(_CODE, _VERIFIER)
        )
        assert result.outcome is OidcProtocolOutcome.TOKEN_VALIDATION_FAILED
        await adapter.aclose()

    asyncio.run(run())
    assert jwks_calls == 2


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("timeout", OidcProtocolOutcome.PROVIDER_UNAVAILABLE),
        ("429", OidcProtocolOutcome.PROVIDER_UNAVAILABLE),
        ("503", OidcProtocolOutcome.PROVIDER_UNAVAILABLE),
        ("invalid-grant", OidcProtocolOutcome.PROVIDER_REJECTED),
        ("invalid-client", OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE),
        ("wrong-content", OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE),
        ("invalid-json", OidcProtocolOutcome.TOKEN_VALIDATION_FAILED),
        ("missing-member", OidcProtocolOutcome.TOKEN_VALIDATION_FAILED),
    ],
)
def test_token_endpoint_failure_matrix(
    kind: str, expected: OidcProtocolOutcome
) -> None:
    token_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal token_calls
        if request.url.path == _DISCOVERY_PATH:
            return _response(request, status=200, body=_discovery())
        assert request.url.path == _TOKEN_PATH
        token_calls += 1
        if kind == "timeout":
            raise httpx.ReadTimeout("private provider")
        if kind in {"429", "503"}:
            return _response(request, status=int(kind))
        if kind in {"invalid-grant", "invalid-client"}:
            error = kind.replace("-", "_")
            return _response(
                request,
                status=400,
                body=json.dumps(
                    {"error": error, "error_description": "private provider text"}
                ).encode(),
            )
        if kind == "wrong-content":
            return _response(
                request,
                status=200,
                body=_success_body(_id_token()),
                content_type="text/plain",
            )
        if kind == "invalid-json":
            return _response(request, status=200, body=b"not-json")
        return _response(
            request,
            status=200,
            body=json.dumps({"access_token": _ACCESS}).encode(),
        )

    async def run() -> None:
        adapter, _clock, _seen = _adapter(httpx.MockTransport(handler))
        result = await adapter.exchange_authorization_code(
            OidcAuthorizationCodeExchangeRequest(_CODE, _VERIFIER)
        )
        assert result.outcome is expected and result.validated_claims is None
        assert "private provider" not in repr(result)
        await adapter.aclose()

    asyncio.run(run())
    assert token_calls == 1


@pytest.mark.parametrize(
    ("changes", "policy_result"),
    [
        ({"iss": "https://wrong.example.test"}, True),
        ({"aud": "other-client"}, True),
        ({"exp": _NOW_SECONDS - 60}, True),
        ({"email_verified": False}, True),
        ({}, False),
    ],
)
def test_signed_claim_and_provider_policy_failures_are_closed(
    changes: dict[str, object], policy_result: bool
) -> None:
    token = _id_token(claims=_claims(**changes))

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _DISCOVERY_PATH:
            return _response(request, status=200, body=_discovery())
        if request.url.path == _TOKEN_PATH:
            return _response(request, status=200, body=_success_body(token))
        return _response(request, status=200, body=_jwks((_KEY, "key-1")))

    async def run() -> None:
        adapter, _clock, seen = _adapter(
            httpx.MockTransport(handler), policy_result=policy_result
        )
        result = await adapter.exchange_authorization_code(
            OidcAuthorizationCodeExchangeRequest(_CODE, _VERIFIER)
        )
        assert result.outcome is OidcProtocolOutcome.TOKEN_VALIDATION_FAILED
        if changes:
            assert seen == []
        await adapter.aclose()

    asyncio.run(run())


def test_invalid_signature_is_token_validation_failed() -> None:
    token = _id_token(key=_ROTATED_KEY, kid="key-1")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _DISCOVERY_PATH:
            return _response(request, status=200, body=_discovery())
        if request.url.path == _TOKEN_PATH:
            return _response(request, status=200, body=_success_body(token))
        return _response(request, status=200, body=_jwks((_KEY, "key-1")))

    async def run() -> None:
        adapter, _clock, _seen = _adapter(httpx.MockTransport(handler))
        result = await adapter.exchange_authorization_code(
            OidcAuthorizationCodeExchangeRequest(_CODE, _VERIFIER)
        )
        assert result.outcome is OidcProtocolOutcome.TOKEN_VALIDATION_FAILED
        await adapter.aclose()

    asyncio.run(run())


@pytest.mark.parametrize(
    "token",
    [
        _raw_signed_token(
            key=_KEY,
            header=b'{"alg":"RS256","alg":"RS256","kid":"key-1"}',
            payload=json.dumps(_claims()).encode(),
        ),
        _raw_signed_token(
            key=_KEY,
            header=b'{"alg":"RS256","kid":"key-1","kid":"key-1"}',
            payload=json.dumps(_claims()).encode(),
        ),
        _raw_signed_token(
            key=_KEY,
            header=b'{"alg":"RS256","kid":"key-1"}',
            payload=(
                b'{"iss":"https://oidc.example.test/tenant",'
                b'"iss":"https://oidc.example.test/tenant"}'
            ),
        ),
        _raw_signed_token(
            key=_KEY,
            header=b'{"alg":"RS256","kid":"key-1"}',
            payload=_payload_with_duplicate("aud"),
        ),
        _raw_signed_token(
            key=_KEY,
            header=b'{"alg":"RS256","kid":"key-1"}',
            payload=_payload_with_duplicate("exp"),
        ),
        _raw_signed_token(
            key=_KEY,
            header=b'{"alg":"RS256","kid":"key-1"}',
            payload=_payload_with_duplicate("email_verified"),
        ),
        _id_token(headers={"kid": "key-1", "b64": False, "crit": ["b64"]}),
        _id_token(headers={"kid": "key-1", "crit": ["unknown"]}),
        _id_token(headers={"kid": "key-1", "jku": "https://bad.example"}),
        _id_token(headers={"kid": "key-1", "x5u": "https://bad.example"}),
        _id_token(headers={"kid": "key-1", "jwk": _jwk(_KEY, "key-1")}),
        _raw_signed_token(
            key=_KEY,
            header=b'{"alg":"HS256","kid":"key-1"}',
            payload=json.dumps(_claims()).encode(),
        ),
        _raw_signed_token(
            key=_KEY,
            header=b'{"alg":"none","kid":"key-1"}',
            payload=json.dumps(_claims()).encode(),
        ),
        "A" * 32769,
        _id_token() + "=",
    ],
    ids=(
        "duplicate-alg",
        "duplicate-kid",
        "duplicate-iss",
        "duplicate-aud",
        "duplicate-exp",
        "duplicate-email-verified",
        "b64-false",
        "crit",
        "jku",
        "x5u",
        "embedded-jwk",
        "hs256-confusion",
        "none",
        "oversized",
        "noncanonical-base64url",
    ),
)
def test_compact_parser_and_header_security_cases_are_closed(token: str) -> None:
    jwks_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal jwks_calls
        if request.url.path == _DISCOVERY_PATH:
            return _response(request, status=200, body=_discovery())
        if request.url.path == _TOKEN_PATH:
            return _response(request, status=200, body=_success_body(token))
        jwks_calls += 1
        return _response(request, status=200, body=_jwks((_KEY, "key-1")))

    async def run() -> None:
        adapter, _clock, _seen = _adapter(httpx.MockTransport(handler))
        result = await adapter.exchange_authorization_code(
            OidcAuthorizationCodeExchangeRequest(_CODE, _VERIFIER)
        )
        assert result.outcome is OidcProtocolOutcome.TOKEN_VALIDATION_FAILED
        await adapter.aclose()

    asyncio.run(run())
    assert jwks_calls == 0


def test_policy_base_exception_propagates_and_private_material_is_not_exposed(
    capsys: pytest.CaptureFixture[str],
) -> None:
    token = _id_token()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == _DISCOVERY_PATH:
            return _response(request, status=200, body=_discovery())
        if request.url.path == _TOKEN_PATH:
            return _response(request, status=200, body=_success_body(token))
        return _response(request, status=200, body=_jwks((_KEY, "key-1")))

    def control(_claims: object) -> bool:
        raise KeyboardInterrupt

    async def run() -> None:
        adapter, _clock, _seen = _adapter(
            httpx.MockTransport(handler), policy_validator=control
        )
        try:
            with pytest.raises(KeyboardInterrupt):
                await adapter.exchange_authorization_code(
                    OidcAuthorizationCodeExchangeRequest(_CODE, _VERIFIER)
                )
        finally:
            await adapter.aclose()

    asyncio.run(run())
    captured = capsys.readouterr()
    combined = captured.out + captured.err
    for private in (
        _SECRET,
        _CODE,
        _VERIFIER,
        _ACCESS,
        _REFRESH,
        token,
        _EMAIL,
        _NONCE,
    ):
        assert private not in combined
