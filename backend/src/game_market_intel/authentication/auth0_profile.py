"""Pure Auth0 profile over the existing provider-neutral OIDC boundaries."""

from __future__ import annotations

import re as _re
from collections.abc import Mapping as _Mapping
from dataclasses import dataclass as _dataclass
from types import MappingProxyType as _MappingProxyType
from urllib.parse import urlsplit as _urlsplit

from game_market_intel.authentication.oidc_authorization import (
    OidcAuthorizationAdaptationOutcome as _Outcome,
)
from game_market_intel.authentication.oidc_authorization import (
    OidcAuthorizationAdaptationResult as _Result,
)
from game_market_intel.authentication.oidc_authorization import (
    OidcAuthorizationRedirectIntent as _Redirect,
)
from game_market_intel.authentication.oidc_discovery import (
    OidcEndpointOriginPolicy as _OriginPolicy,
)
from game_market_intel.authentication.oidc_initiation import (
    OidcAuthorizationRequestIntent as _Intent,
)
from game_market_intel.authentication.oidc_jwt import (
    OidcProviderClaimPolicy as _ClaimPolicy,
)

__all__ = (
    "Auth0ProviderProfileConfiguration",
    "adapt_auth0_authorization_request",
    "build_auth0_provider_claim_policy",
)

_ERROR = "invalid Auth0 provider profile configuration"
_CONNECTION_NAME = _re.compile(
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,33}[A-Za-z0-9])?"
).fullmatch
_URI_PATH = _re.compile(r"(?:[A-Za-z0-9._~!$&'()*+,;=:@/-]|%[0-9A-Fa-f]{2})*").fullmatch
_CLAIM_PATH = "/claims/auth0-session-attestation"
_PROVIDER_NAMESPACES = ("auth0.com", "webtask.io", "webtask.run")
_CLAIM_KEYS = frozenset(
    {"v", "connection_id", "connection_strategy", "password_method_present"}
)


def _has_control(value: str) -> bool:
    return any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in value)


def _validate_endpoint(value: str) -> None:
    """Validate a query-free URI without repairing or resolving it."""
    if (
        type(value) is not str
        or not value.isascii()
        or _has_control(value)
        or any(char.isspace() for char in value)
        or any(char in value for char in "?#\\")
    ):
        raise ValueError(_ERROR)
    parsed = _urlsplit(value)
    host = parsed.hostname
    port = parsed.port
    if (
        parsed.scheme != "https"
        or host is None
        or parsed.username is not None
        or parsed.password is not None
        or _URI_PATH(parsed.path) is None
    ):
        raise ValueError(_ERROR)
    origin = "https://" + host
    if port is not None and port != 443:
        origin += ":" + str(port)
    _OriginPolicy(frozenset({origin}))
    # Reject empty, padded or otherwise repaired port representations.
    if parsed.netloc.lower() not in {host, host + ":" + str(port)}:
        raise ValueError(_ERROR)


def _validate_namespace(value: str) -> None:
    if type(value) is not str or not 1 <= len(value.encode("utf-8")) <= 2048:
        raise ValueError(_ERROR)
    _validate_endpoint(value)
    parsed = _urlsplit(value)
    host = parsed.hostname
    assert host is not None
    if (
        not value.startswith("https://")
        or parsed.netloc not in {host, host + ":443"}
        or parsed.port not in {None, 443}
        or parsed.path != _CLAIM_PATH
        or any(
            host == name or host.endswith("." + name) for name in _PROVIDER_NAMESPACES
        )
    ):
        raise ValueError(_ERROR)


@_dataclass(frozen=True, slots=True, repr=False)
class Auth0ProviderProfileConfiguration:
    """Lexical configuration only; namespace ownership requires later readback."""

    client_identity: str
    connection_id: str
    connection_name: str
    attestation_claim_name: str

    def __post_init__(self) -> None:
        try:
            if (
                type(self.client_identity) is not str
                or not 1 <= len(self.client_identity.encode("utf-8")) <= 255
                or self.client_identity != self.client_identity.strip()
                or _has_control(self.client_identity)
                or type(self.connection_id) is not str
                or not 1 <= len(self.connection_id) <= 128
                or not all(0x21 <= ord(char) <= 0x7E for char in self.connection_id)
                or type(self.connection_name) is not str
                or _CONNECTION_NAME(self.connection_name) is None
            ):
                raise ValueError(_ERROR)
            _validate_namespace(self.attestation_claim_name)
        except Exception:
            raise ValueError(_ERROR) from None

    def __repr__(self) -> str:
        return "<Auth0ProviderProfileConfiguration redacted>"


def _validated_profile(
    value: Auth0ProviderProfileConfiguration,
) -> Auth0ProviderProfileConfiguration:
    try:
        if type(value) is not Auth0ProviderProfileConfiguration:
            raise ValueError(_ERROR)
        return Auth0ProviderProfileConfiguration(
            value.client_identity,
            value.connection_id,
            value.connection_name,
            value.attestation_claim_name,
        )
    except Exception:
        raise ValueError(_ERROR) from None


def adapt_auth0_authorization_request(
    *,
    profile: Auth0ProviderProfileConfiguration,
    generic_result: _Result,
    initiation_intent: _Intent,
    controlled_account_activation: bool = False,
    fresh_authentication: bool = False,
    ui_locale: str | None = None,
) -> _Result:
    """Decorate the same intent; only explicit controlled activation uses login."""
    unavailable = _Result(_Outcome.CONFIGURATION_UNAVAILABLE, None)
    try:
        if (
            type(controlled_account_activation) is not bool
            or type(fresh_authentication) is not bool
        ):
            return unavailable
        checked_profile = _validated_profile(profile)
        if (
            type(initiation_intent) is not _Intent
            or type(generic_result) is not _Result
        ):
            return unavailable
        intent = _Intent(
            initiation_intent.provider_issuer,
            initiation_intent.client_identity,
            initiation_intent.redirect_uri,
            initiation_intent.intent,
            initiation_intent.response_type,
            initiation_intent.scope,
            initiation_intent.state,
            initiation_intent.nonce,
            initiation_intent.code_challenge,
            initiation_intent.code_challenge_method,
        )
        if checked_profile.client_identity != intent.client_identity:
            return unavailable
        result = _Result(generic_result.outcome, generic_result.redirect_intent)
        if result.outcome is _Outcome.CONFIGURATION_UNAVAILABLE:
            return unavailable
        redirect = result.redirect_intent
        assert type(redirect) is _Redirect
        # Reconstruct to enforce the generic tuple, exact-string and URL bounds.
        checked = _Redirect(redirect.authorization_endpoint, redirect.parameters)
        expected = (
            ("response_type", intent.response_type),
            ("client_id", intent.client_identity),
            ("redirect_uri", intent.redirect_uri),
            ("scope", " ".join(intent.scope)),
            ("state", intent.state),
            ("nonce", intent.nonce),
            ("code_challenge", intent.code_challenge),
            ("code_challenge_method", intent.code_challenge_method),
        )
        if len(checked.parameters) != 8 or checked.parameters != expected:
            return unavailable
        _validate_endpoint(checked.authorization_endpoint)
        # A presentation preference only; never changes the signed identity or intent.
        locale = (
            ui_locale
            if type(ui_locale) is str and ui_locale in ("en", "zh-CN", "zh-TW")
            else "en"
        )
        prefix: tuple[tuple[str, str], ...] = (
            ("connection", checked_profile.connection_name),
            ("ui_locales", locale),
        )
        if intent.intent == "sign_up":
            if not controlled_account_activation:
                prefix += (("screen_hint", "signup"),)
            prefix += (("prompt", "login"),)
        if fresh_authentication:
            prefix += (("max_age", "0"),)
        # The existing constructor validates the complete ASCII URL after encoding.
        decorated = _Redirect(checked.authorization_endpoint, prefix + expected)
        return _Result(_Outcome.AVAILABLE, decorated)
    except Exception:
        return unavailable


def build_auth0_provider_claim_policy(
    profile: Auth0ProviderProfileConfiguration,
) -> _ClaimPolicy:
    """Check signed C1 only; pwd evidence does not establish fresh auth or MFA."""
    checked = _validated_profile(profile)
    claim_name = checked.attestation_claim_name
    connection_id = checked.connection_id

    def validate(claims: _Mapping[str, object]) -> bool:
        child = claims.get(claim_name)
        return (
            type(child) is _MappingProxyType
            and child.keys() == _CLAIM_KEYS
            and type(child["v"]) is int
            and child["v"] == 1
            and type(child["connection_id"]) is str
            and child["connection_id"] == connection_id
            and type(child["connection_strategy"]) is str
            and child["connection_strategy"] == "auth0"
            and type(child["password_method_present"]) is bool
            and child["password_method_present"] is True
        )

    return _ClaimPolicy(validator=validate)
