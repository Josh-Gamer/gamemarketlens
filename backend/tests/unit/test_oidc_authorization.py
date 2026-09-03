from __future__ import annotations

import base64
from dataclasses import FrozenInstanceError, fields
from typing import cast
from urllib.parse import urlencode

import pytest

import game_market_intel.authentication as authentication
from game_market_intel.authentication.oidc_authorization import (
    OidcAuthorizationAdaptationOutcome,
    OidcAuthorizationAdaptationResult,
    OidcAuthorizationRedirectIntent,
    _adapt_authorization_request,
)
from game_market_intel.authentication.oidc_discovery import (
    ValidatedOidcDiscoveryMetadata,
)
from game_market_intel.authentication.oidc_initiation import (
    OidcAuthorizationRequestIntent,
)

_ISSUER = "https://issuer.example"
_WIRE = base64.urlsafe_b64encode(b"a" * 32).rstrip(b"=").decode()


def _metadata(query: str = "") -> ValidatedOidcDiscoveryMetadata:
    suffix = f"?{query}" if query else ""
    return ValidatedOidcDiscoveryMetadata(
        _ISSUER,
        "https://issuer.example/authorize" + suffix,
        "https://issuer.example/token",
        "https://issuer.example/jwks",
    )


def _intent(
    *,
    issuer: str = _ISSUER,
    redirect_uri: str = "https://client.example/callback",
) -> OidcAuthorizationRequestIntent:
    return OidcAuthorizationRequestIntent(
        issuer,
        "client-id",
        redirect_uri,
        "sign_in",
        "code",
        ("openid", "email"),
        _WIRE,
        _WIRE,
        _WIRE,
        "S256",
    )


def test_record_fields_slots_frozen_repr_and_result_matrix() -> None:
    assert [field.name for field in fields(OidcAuthorizationRedirectIntent)] == [
        "authorization_endpoint",
        "parameters",
    ]
    assert [field.name for field in fields(OidcAuthorizationAdaptationResult)] == [
        "outcome",
        "redirect_intent",
    ]
    assert not issubclass(OidcAuthorizationAdaptationOutcome, str)
    result = _adapt_authorization_request(
        metadata=_metadata(), initiation_intent=_intent()
    )
    assert result.redirect_intent is not None
    assert not hasattr(result, "__dict__")
    assert "redacted" in repr(result)
    assert "redacted" in repr(result.redirect_intent)
    with pytest.raises((FrozenInstanceError, AttributeError)):
        result.outcome = OidcAuthorizationAdaptationOutcome.CONFIGURATION_UNAVAILABLE  # type: ignore[misc]
    with pytest.raises(ValueError):
        OidcAuthorizationAdaptationResult(
            OidcAuthorizationAdaptationOutcome.AVAILABLE, None
        )
    with pytest.raises(ValueError):
        OidcAuthorizationAdaptationResult(
            OidcAuthorizationAdaptationOutcome.CONFIGURATION_UNAVAILABLE,
            result.redirect_intent,
        )
    assert not hasattr(result, "as_dict")
    assert not hasattr(result, "model_dump")


def test_standard_parameter_order_and_values_are_exact() -> None:
    result = _adapt_authorization_request(
        metadata=_metadata(), initiation_intent=_intent()
    )
    assert result.outcome is OidcAuthorizationAdaptationOutcome.AVAILABLE
    assert result.redirect_intent is not None
    assert (
        result.redirect_intent.authorization_endpoint
        == "https://issuer.example/authorize"
    )
    assert result.redirect_intent.parameters == (
        ("response_type", "code"),
        ("client_id", "client-id"),
        ("redirect_uri", "https://client.example/callback"),
        ("scope", "openid email"),
        ("state", _WIRE),
        ("nonce", _WIRE),
        ("code_challenge", _WIRE),
        ("code_challenge_method", "S256"),
    )


@pytest.mark.parametrize("count", range(1, 9))
def test_one_through_eight_provider_pairs_preserve_order(count: int) -> None:
    query = "&".join(f"provider{index}=value{index}" for index in range(count))
    result = _adapt_authorization_request(
        metadata=_metadata(query), initiation_intent=_intent()
    )
    assert result.redirect_intent is not None
    assert result.redirect_intent.parameters[:count] == tuple(
        (f"provider{index}", f"value{index}") for index in range(count)
    )
    assert len(result.redirect_intent.parameters) == 8 + count


def test_blank_plus_and_strict_utf8_query_decoding() -> None:
    result = _adapt_authorization_request(
        metadata=_metadata("blank=&message=hello+world&unicode=%E2%9C%93"),
        initiation_intent=_intent(),
    )
    assert result.redirect_intent is not None
    assert result.redirect_intent.parameters[:3] == (
        ("blank", ""),
        ("message", "hello world"),
        ("unicode", "✓"),
    )


@pytest.mark.parametrize(
    "query",
    [
        "bad=%",
        "bad=%0",
        "bad=%GG",
        "bad=%FF",
        "a=1;b=2",
        "=blank",
        "a=1&a=2",
        "response_type=token",
        "client_id=other",
        "redirect_uri=value",
        "scope=value",
        "state=value",
        "nonce=value",
        "code_challenge=value",
        "code_challenge_method=value",
        "bad=%00",
        "&",
        "a=1&",
        "&a=1",
    ],
)
def test_malformed_duplicate_reserved_and_control_queries_fail_closed(
    query: str,
) -> None:
    result = _adapt_authorization_request(
        metadata=_metadata(query), initiation_intent=_intent()
    )
    assert result == OidcAuthorizationAdaptationResult(
        OidcAuthorizationAdaptationOutcome.CONFIGURATION_UNAVAILABLE,
        None,
    )


def test_query_pair_and_raw_bounds() -> None:
    assert (
        _adapt_authorization_request(
            metadata=_metadata("n=" + "x" * 1024), initiation_intent=_intent()
        ).outcome
        is OidcAuthorizationAdaptationOutcome.AVAILABLE
    )
    assert (
        _adapt_authorization_request(
            metadata=_metadata("n=" + "x" * 1025), initiation_intent=_intent()
        ).outcome
        is OidcAuthorizationAdaptationOutcome.CONFIGURATION_UNAVAILABLE
    )
    assert (
        _adapt_authorization_request(
            metadata=_metadata("n" * 256 + "=x"), initiation_intent=_intent()
        ).outcome
        is OidcAuthorizationAdaptationOutcome.AVAILABLE
    )
    assert (
        _adapt_authorization_request(
            metadata=_metadata("n" * 257 + "=x"), initiation_intent=_intent()
        ).outcome
        is OidcAuthorizationAdaptationOutcome.CONFIGURATION_UNAVAILABLE
    )
    raw = "n=" + "x" * 2046
    assert len(raw) == 2048
    metadata = _metadata()
    object.__setattr__(
        metadata,
        "authorization_endpoint",
        "https://issuer.example/authorize?" + raw,
    )
    assert (
        _adapt_authorization_request(
            metadata=metadata, initiation_intent=_intent()
        ).outcome
        is OidcAuthorizationAdaptationOutcome.CONFIGURATION_UNAVAILABLE
    )


def test_exact_type_and_issuer_parity_fail_before_adaptation() -> None:
    mismatch = _adapt_authorization_request(
        metadata=_metadata(), initiation_intent=_intent(issuer="https://other.example")
    )
    assert (
        mismatch.outcome is OidcAuthorizationAdaptationOutcome.CONFIGURATION_UNAVAILABLE
    )
    wrong_metadata = _adapt_authorization_request(
        metadata=cast(ValidatedOidcDiscoveryMetadata, object()),
        initiation_intent=_intent(),
    )
    assert (
        wrong_metadata.outcome
        is OidcAuthorizationAdaptationOutcome.CONFIGURATION_UNAVAILABLE
    )
    wrong_intent = _adapt_authorization_request(
        metadata=_metadata(),
        initiation_intent=cast(OidcAuthorizationRequestIntent, object()),
    )
    assert (
        wrong_intent.outcome
        is OidcAuthorizationAdaptationOutcome.CONFIGURATION_UNAVAILABLE
    )


def test_future_uri_4096_boundary_is_validated_but_not_returned() -> None:
    base = "https://issuer.example/authorize"
    zero = _intent(redirect_uri="https://client.example/callback?pad=")
    standard = (
        ("response_type", "code"),
        ("client_id", zero.client_identity),
        ("redirect_uri", zero.redirect_uri),
        ("scope", "openid email"),
        ("state", zero.state),
        ("nonce", zero.nonce),
        ("code_challenge", zero.code_challenge),
        ("code_challenge_method", "S256"),
    )
    padding = 4096 - len(base + "?" + urlencode(standard))
    exact = _intent(redirect_uri=zero.redirect_uri + "x" * padding)
    over = _intent(redirect_uri=zero.redirect_uri + "x" * (padding + 1))
    accepted = _adapt_authorization_request(
        metadata=_metadata(), initiation_intent=exact
    )
    rejected = _adapt_authorization_request(
        metadata=_metadata(), initiation_intent=over
    )
    assert accepted.outcome is OidcAuthorizationAdaptationOutcome.AVAILABLE
    assert (
        rejected.outcome is OidcAuthorizationAdaptationOutcome.CONFIGURATION_UNAVAILABLE
    )
    assert accepted.redirect_intent is not None
    assert not hasattr(accepted.redirect_intent, "url")


def test_no_auth0_specific_parameters_or_package_root_exports() -> None:
    result = _adapt_authorization_request(
        metadata=_metadata(), initiation_intent=_intent()
    )
    assert result.redirect_intent is not None
    names = {name for name, _value in result.redirect_intent.parameters}
    assert not names.intersection(
        {"screen_hint", "connection", "organization", "invitation", "prompt"}
    )
    assert not {
        "OidcAuthorizationRedirectIntent",
        "OidcAuthorizationAdaptationOutcome",
        "OidcAuthorizationAdaptationResult",
    }.intersection(authentication.__all__)
