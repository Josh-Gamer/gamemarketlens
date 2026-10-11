"""Real OIDC adapter, RS256 and C1 acceptance using only MockTransport."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import fields, replace
from datetime import UTC, datetime
from types import MappingProxyType
from typing import cast
from urllib.parse import parse_qsl, quote_plus

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.authentication.auth0_profile import (
    Auth0ProviderProfileConfiguration,
    adapt_auth0_authorization_request,
    build_auth0_provider_claim_policy,
)
from game_market_intel.authentication.oidc_authorization import (
    OidcAuthorizationAdaptationOutcome,
)
from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
from game_market_intel.authentication.oidc_initiation import (
    OidcAuthorizationRequestIntent,
    OidcInitiationProviderConfiguration,
)
from game_market_intel.authentication.oidc_jwt import (
    OidcProviderClaimPolicy,
    OidcValidatedIdTokenClaims,
)
from game_market_intel.authentication.oidc_provider import (
    OidcAuthorizationCodeExchangeRequest,
    OidcProviderProtocolAdapter,
    OidcTokenClientCredential,
)
from game_market_intel.authentication.oidc_provider import (
    OidcProtocolOutcome as Outcome,
)

_ISSUER = "https://synthetic-tenant.example"
_CLIENT = "synthetic-client:+ id"
_SECRET = "synthetic-secret:+ value"
_REDIRECT = "https://synthetic-app.example/callback"
_CLAIM = "https://synthetic-claims.example/claims/auth0-session-attestation"
_WALL = datetime(2026, 9, 6, 8, tzinfo=UTC)
_NOW = int(_WALL.timestamp())


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _hash(value: str) -> str:
    return _b64(hashlib.sha256(value.encode("ascii")).digest()[:16])


def _profile() -> Auth0ProviderProfileConfiguration:
    return Auth0ProviderProfileConfiguration(
        _CLIENT, "synthetic-connection-id", "Synthetic-Database", _CLAIM
    )


def _child() -> dict[str, object]:
    return {
        "v": 1,
        "connection_id": "synthetic-connection-id",
        "connection_strategy": "auth0",
        "password_method_present": True,
    }


@pytest.fixture(scope="module")
def keys() -> tuple[rsa.RSAPrivateKey, rsa.RSAPrivateKey]:
    return (
        rsa.generate_private_key(public_exponent=65537, key_size=2048),
        rsa.generate_private_key(public_exponent=65537, key_size=2048),
    )


class _TrackedTransport(httpx.MockTransport):
    def __init__(self, handler: Callable[[httpx.Request], httpx.Response]) -> None:
        super().__init__(handler)
        self.close_count = 0

    async def aclose(self) -> None:
        self.close_count += 1
        await super().aclose()


def _response(value: object, status: int = 200) -> httpx.Response:
    return httpx.Response(
        status,
        headers={"Content-Type": "application/json", "Cache-Control": "max-age=300"},
        stream=httpx.ByteStream(
            json.dumps(value, separators=(",", ":")).encode("utf-8")
        ),
    )


def _jwk(key: rsa.RSAPrivateKey, kid: str) -> dict[str, object]:
    public = key.public_key().public_numbers()
    return {
        "kty": "RSA",
        "kid": kid,
        "alg": "RS256",
        "use": "sig",
        "n": _b64(public.n.to_bytes((public.n.bit_length() + 7) // 8, "big")),
        "e": _b64(public.e.to_bytes((public.e.bit_length() + 7) // 8, "big")),
    }


async def _exercise(
    case: str,
    kind: str,
    keys: tuple[rsa.RSAPrivateKey, rsa.RSAPrivateKey],
    record_property: Callable[[str, object], None],
) -> None:
    # Every parameterized case owns its attempt, code, transport and cache.
    attempt = (case + "-" + kind).encode("ascii")
    state = _b64(hashlib.sha256(b"state-" + attempt).digest())
    nonce = _b64(hashlib.sha256(b"nonce-" + attempt).digest())
    verifier = _b64(hashlib.sha256(b"verifier-" + attempt).digest())
    code = "synthetic-code-" + case + "-" + kind
    access = "synthetic-access-" + case
    challenge = _b64(hashlib.sha256(verifier.encode("ascii")).digest())
    intent = OidcAuthorizationRequestIntent(
        _ISSUER,
        _CLIENT,
        _REDIRECT,
        kind,
        "code",
        ("openid", "email"),
        state,
        nonce,
        challenge,
        "S256",
    )
    claims: dict[str, object] = {
        "iss": _ISSUER,
        "sub": "synthetic-subject",
        "aud": _CLIENT,
        "azp": _CLIENT,
        "iat": _NOW,
        "exp": _NOW + 300,
        "nonce": nonce,
        "email": "synthetic-user@example.com",
        "email_verified": True,
        "at_hash": _hash(access),
        "c_hash": _hash(code),
        _CLAIM: _child(),
        "unrelated": {"items": [True, None]},
    }
    expected = Outcome.AVAILABLE
    child = _child()
    changes: dict[str, tuple[str, object]] = {
        "extra": ("extra", None),
        "version": ("v", 2),
        "bool-version": ("v", True),
        "float-version": ("v", 1.0),
        "wrong-id": ("connection_id", "wrong"),
        "wrong-strategy": ("connection_strategy", "google-oauth2"),
        "wrong-bool": ("password_method_present", False),
        "integer-bool": ("password_method_present", 1),
        "string-bool": ("password_method_present", "true"),
    }
    if case in changes:
        name, value = changes[case]
        child[name] = value
        claims[_CLAIM] = child
        expected = Outcome.TOKEN_VALIDATION_FAILED
    elif case == "missing":
        del claims[_CLAIM]
        expected = Outcome.TOKEN_VALIDATION_FAILED
    elif case == "missing-key":
        del child["connection_strategy"]
        claims[_CLAIM] = child
        expected = Outcome.TOKEN_VALIDATION_FAILED
    elif case == "wrong-child":
        claims[_CLAIM] = []
        expected = Outcome.TOKEN_VALIDATION_FAILED
    standard_changes: dict[str, tuple[str, object]] = {
        "issuer": ("iss", "https://different.example"),
        "audience": ("aud", "different-client"),
        "azp": ("azp", "different-client"),
        "expired": ("exp", _NOW - 60),
        "old-iat": ("iat", _NOW - 301),
        "unverified": ("email_verified", False),
        "nonce": ("nonce", "malformed"),
        "at-hash": ("at_hash", _hash("wrong")),
        "c-hash": ("c_hash", _hash("wrong")),
    }
    if case in standard_changes:
        name, value = standard_changes[case]
        claims[name] = value
        expected = Outcome.TOKEN_VALIDATION_FAILED
    key = (
        keys[1]
        if case in {"bad-signature", "unknown-found", "unknown-missing"}
        else keys[0]
    )
    kid = "rotated" if case.startswith("unknown-") else "initial"
    token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": kid})
    if case == "bad-signature":
        expected = Outcome.TOKEN_VALIDATION_FAILED
    if case == "wrong-algorithm":
        token = jwt.encode(
            claims,
            "synthetic-hmac-secret-" * 4,
            algorithm="HS256",
            headers={"kid": kid},
        )
        expected = Outcome.TOKEN_VALIDATION_FAILED
    if case == "unknown-missing":
        expected = Outcome.TOKEN_VALIDATION_FAILED
    policy = build_auth0_provider_claim_policy(_profile())
    if case == "policy-false":
        policy = OidcProviderClaimPolicy(validator=lambda _claims: False)
        expected = Outcome.TOKEN_VALIDATION_FAILED
    elif case == "policy-exception":

        def fail(_claims: Mapping[str, object]) -> bool:
            raise RuntimeError("synthetic-sensitive-policy-value")

        policy = OidcProviderClaimPolicy(validator=fail)
        expected = Outcome.CONFIGURATION_UNAVAILABLE
    elif case == "policy-nonbool":
        policy = OidcProviderClaimPolicy(
            validator=cast(Callable[[Mapping[str, object]], bool], lambda _claims: 1)
        )
        expected = Outcome.CONFIGURATION_UNAVAILABLE
    policy_inputs: list[Mapping[str, object]] = []
    original_policy = policy

    def observed_policy(payload: Mapping[str, object]) -> bool:
        assert type(payload) is MappingProxyType
        nested = payload["unrelated"]
        assert type(nested) is MappingProxyType and type(nested["items"]) is tuple
        policy_inputs.append(payload)
        return original_policy.validate(payload)

    policy = OidcProviderClaimPolicy(validator=observed_policy)
    ledger: list[tuple[str, str]] = []
    responses: list[httpx.Response] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        ledger.append((request.method, path))
        assert request.url.host == "synthetic-tenant.example"
        assert "cookie" not in request.headers
        if path == "/.well-known/openid-configuration":
            assert request.method == "GET"
            response = _response(
                {
                    "issuer": _ISSUER,
                    "authorization_endpoint": _ISSUER + "/authorize",
                    "token_endpoint": _ISSUER + "/oauth/token",
                    "jwks_uri": _ISSUER + "/.well-known/jwks.json",
                    "response_types_supported": ["code"],
                    "subject_types_supported": ["public"],
                    "id_token_signing_alg_values_supported": ["RS256"],
                    "token_endpoint_auth_methods_supported": ["client_secret_basic"],
                    "code_challenge_methods_supported": ["S256"],
                    "scopes_supported": ["openid", "email"],
                }
            )
        elif path == "/.well-known/jwks.json":
            assert request.method == "GET"
            gets = ledger.count(("GET", path))
            rotated = case == "unknown-found" and gets == 2
            response = _response(
                {
                    "keys": [
                        _jwk(keys[1], "rotated")
                        if rotated
                        else _jwk(keys[0], "initial")
                    ]
                }
            )
        elif path == "/oauth/token":
            assert request.method == "POST"
            assert ledger.count(("POST", path)) == 1
            expected_basic = base64.b64encode(
                (quote_plus(_CLIENT) + ":" + quote_plus(_SECRET)).encode("ascii")
            ).decode("ascii")
            assert request.headers["authorization"] == "Basic " + expected_basic
            assert (
                request.headers["content-type"] == "application/x-www-form-urlencoded"
            )
            assert parse_qsl(request.content.decode("ascii")) == [
                ("grant_type", "authorization_code"),
                ("code", code),
                ("redirect_uri", _REDIRECT),
                ("code_verifier", verifier),
            ]
            assert "client_secret" not in request.content.decode("ascii")
            if case == "outage":
                response = _response({}, 503)
            elif case == "timeout":
                raise httpx.ReadTimeout("synthetic timeout", request=request)
            elif case in {"provider-rejected", "invalid-client"}:
                response = _response(
                    {
                        "error": "invalid_client"
                        if case == "invalid-client"
                        else "access_denied"
                    },
                    400,
                )
            else:
                body = {
                    "access_token": access,
                    "token_type": "Bearer",
                    "id_token": token,
                    "scope": "openid email",
                }
                if case == "optional-refresh-field":
                    body["refresh_token"] = "synthetic-unused-refresh"
                response = _response(body)
        else:
            raise AssertionError("unexpected mock request")
        responses.append(response)
        return response

    if case in {"outage", "timeout"}:
        expected = Outcome.PROVIDER_UNAVAILABLE
    elif case == "provider-rejected":
        expected = Outcome.PROVIDER_REJECTED
    elif case == "invalid-client":
        expected = Outcome.CONFIGURATION_UNAVAILABLE
    transport = _TrackedTransport(handler)
    adapter = OidcProviderProtocolAdapter(
        provider_configuration=OidcInitiationProviderConfiguration(
            _ISSUER, _CLIENT, _REDIRECT, ("openid", "email")
        ),
        endpoint_origin_policy=OidcEndpointOriginPolicy(frozenset({_ISSUER})),
        wall_clock=lambda: _WALL,
        monotonic_clock=lambda: 100.0,
        transport=transport,
        token_client_credential=OidcTokenClientCredential(_CLIENT, _SECRET),
        provider_claim_policy=policy,
    )
    async with adapter:
        preflight = await adapter.preflight_authorization()
        assert preflight.outcome is Outcome.AVAILABLE and preflight.metadata is not None
        assert ledger == [("GET", "/.well-known/openid-configuration")]
        generic = adapter.adapt_authorization(
            metadata=preflight.metadata, initiation_intent=intent
        )
        decorated = adapt_auth0_authorization_request(
            profile=_profile(), generic_result=generic, initiation_intent=intent
        )
        assert decorated.outcome is OidcAuthorizationAdaptationOutcome.AVAILABLE
        assert (
            generic.redirect_intent is not None
            and decorated.redirect_intent is not None
        )
        prefix: tuple[tuple[str, str], ...] = (
            ("connection", "Synthetic-Database"),
            ("ui_locales", "en"),
        )
        if kind == "sign_up":
            prefix += (("screen_hint", "signup"), ("prompt", "login"))
        assert decorated.redirect_intent.parameters == prefix + (
            ("response_type", "code"),
            ("client_id", _CLIENT),
            ("redirect_uri", _REDIRECT),
            ("scope", "openid email"),
            ("state", state),
            ("nonce", nonce),
            ("code_challenge", challenge),
            ("code_challenge_method", "S256"),
        )
        assert len(ledger) == 1
        result = await adapter.exchange_authorization_code(
            OidcAuthorizationCodeExchangeRequest(code, verifier)
        )
        assert result.outcome is expected
        if expected is Outcome.AVAILABLE:
            assert type(result.validated_claims) is OidcValidatedIdTokenClaims
            assert tuple(field.name for field in fields(result.validated_claims)) == (
                "issuer",
                "subject",
                "verified_email",
                "nonce",
                "auth_time",
                "issued_at",
                "authentication_methods",
            )
            assert result.validated_claims.authentication_methods == ()
            assert result.validated_claims == OidcValidatedIdTokenClaims(
                _ISSUER,
                "synthetic-subject",
                "synthetic-user@example.com",
                nonce,
                None,
                _NOW,
            )
            assert len(policy_inputs) == 1
            assert not hasattr(result.validated_claims, "__dict__")
        else:
            assert result.validated_claims is None
        assert repr(result) == "<OidcTokenExchangeResult redacted>"
        assert token not in repr(result) and access not in repr(result)
    assert transport.close_count == 1
    assert (
        adapter._closed and adapter._cache._closed and adapter._http._client.is_closed
    )
    assert all(response.is_closed for response in responses)
    await adapter.aclose()
    assert transport.close_count == 1
    assert (
        await adapter.preflight_authorization()
    ).outcome is Outcome.CONFIGURATION_UNAVAILABLE
    jwks_count = (
        0
        if case
        in {
            "outage",
            "timeout",
            "provider-rejected",
            "invalid-client",
            "wrong-algorithm",
        }
        else (2 if case.startswith("unknown-") else 1)
    )
    assert ledger == [
        ("GET", "/.well-known/openid-configuration"),
        ("POST", "/oauth/token"),
        *[("GET", "/.well-known/jwks.json")] * jwks_count,
    ]
    record_property("mock_ledger", json.dumps(ledger))
    record_property("mock_requests", len(ledger))
    record_property("token_posts", 1)
    record_property("jwks_gets", jwks_count)
    record_property("live_provider_calls", 0)
    # Payloads and tokens remain local; no fixture or artifact retains them.
    policy_inputs.clear()


@pytest.mark.parametrize("kind", ["sign_in", "sign_up"])
@pytest.mark.parametrize(
    "case",
    [
        "valid",
        "missing",
        "extra",
        "version",
        "bool-version",
        "float-version",
        "wrong-id",
        "wrong-strategy",
        "wrong-bool",
        "integer-bool",
        "string-bool",
        "missing-key",
        "wrong-child",
        "bad-signature",
        "wrong-algorithm",
        "issuer",
        "audience",
        "azp",
        "expired",
        "old-iat",
        "unverified",
        "nonce",
        "at-hash",
        "c-hash",
        "policy-false",
        "policy-exception",
        "policy-nonbool",
        "provider-rejected",
        "invalid-client",
        "outage",
        "timeout",
        "unknown-found",
        "unknown-missing",
        "optional-refresh-field",
    ],
)
def test_protocol_profile_attempt(
    case: str,
    kind: str,
    keys: tuple[rsa.RSAPrivateKey, rsa.RSAPrivateKey],
    record_property: Callable[[str, object], None],
) -> None:
    asyncio.run(_exercise(case, kind, keys, record_property))


def test_invalid_profile_blocks_policy_before_any_protocol_construction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def forbidden(*_args: object, **_kwargs: object) -> None:
        calls.append("adapter")
        raise AssertionError("unexpected adapter construction")

    monkeypatch.setattr(OidcProviderProtocolAdapter, "__init__", forbidden)
    profile = replace(_profile())
    object.__setattr__(profile, "connection_id", None)
    with pytest.raises(
        ValueError, match="^invalid Auth0 provider profile configuration$"
    ):
        build_auth0_provider_claim_policy(profile)
    assert calls == []
