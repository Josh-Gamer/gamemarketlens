"""Provider-neutral Runtime-2A/2B façade over bounded OIDC protocol work."""

from __future__ import annotations

import base64
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Literal
from urllib.parse import quote_plus, urlencode, urlsplit

import httpx

from game_market_intel.authentication.oidc_authorization import (
    OidcAuthorizationAdaptationOutcome,
    OidcAuthorizationAdaptationResult,
    _adapt_authorization_request,
)
from game_market_intel.authentication.oidc_discovery import (
    OidcEndpointOriginPolicy,
    ValidatedOidcDiscoveryMetadata,
    ValidatedOidcJwk,
    _MetadataOutcome,
    _OidcMetadataCache,
)
from game_market_intel.authentication.oidc_http import (
    _USER_AGENT,
    OidcHttpClient,
    OidcHttpOutcome,
    OidcHttpRequest,
    OidcHttpResource,
    OidcHttpResponse,
)
from game_market_intel.authentication.oidc_initiation import (
    OidcAuthorizationRequestIntent,
    OidcInitiationProviderConfiguration,
)
from game_market_intel.authentication.oidc_json import _parse_oidc_json_object
from game_market_intel.authentication.oidc_jwt import (
    OidcProviderClaimPolicy,
    OidcValidatedIdTokenClaims,
    _claim_validation_timestamp,
    _OidcIdTokenValidationError,
    _OidcProviderClaimPolicyError,
    _OidcProviderKeyError,
    _preparse_oidc_id_token,
    _validate_preparsed_oidc_id_token,
)
from game_market_intel.authentication.oidc_transaction import (
    _strict_canonical_base64url_decode,
)

_PROVIDER_ERROR = "invalid OIDC protocol adapter input"
_TOKEN_INPUT_ERROR = "invalid OIDC token exchange input"
_CLOSE_ERROR = "OIDC protocol adapter close failed"


def _has_control(value: str) -> bool:
    return any(
        ord(character) < 32 or 127 <= ord(character) <= 159 for character in value
    )


def _valid_utf8_text(
    value: object,
    *,
    maximum: int,
    surrounding_whitespace: bool,
) -> bool:
    if type(value) is not str or not value or _has_control(value):
        return False
    if surrounding_whitespace and value != value.strip():
        return False
    try:
        encoded = value.encode("utf-8", "strict")
    except UnicodeError:
        return False
    return len(encoded) <= maximum


def _valid_oauth_nqchar(value: object, *, maximum: int) -> bool:
    return (
        type(value) is str
        and 1 <= len(value) <= maximum
        and value.isascii()
        and all(
            ord(character) == 0x21
            or 0x23 <= ord(character) <= 0x5B
            or 0x5D <= ord(character) <= 0x7E
            for character in value
        )
    )


def _valid_pkce_verifier(value: object) -> bool:
    if type(value) is not str or len(value) != 43 or not value.isascii():
        return False
    try:
        _strict_canonical_base64url_decode(value, decoded_length=32)
    except ValueError:
        return False
    return True


class OidcProtocolOutcome(Enum):
    AVAILABLE = "available"
    PROVIDER_UNAVAILABLE = "provider_unavailable"
    PROVIDER_REJECTED = "provider_rejected"
    TOKEN_VALIDATION_FAILED = "token_validation_failed"
    CONFIGURATION_UNAVAILABLE = "configuration_unavailable"


@dataclass(frozen=True, slots=True, repr=False)
class OidcDiscoveryPreflightResult:
    outcome: OidcProtocolOutcome
    metadata: ValidatedOidcDiscoveryMetadata | None

    def __post_init__(self) -> None:
        available = (
            type(self.outcome) is OidcProtocolOutcome
            and self.outcome is OidcProtocolOutcome.AVAILABLE
            and type(self.metadata) is ValidatedOidcDiscoveryMetadata
        )
        unavailable = (
            type(self.outcome) is OidcProtocolOutcome
            and self.outcome
            in {
                OidcProtocolOutcome.PROVIDER_UNAVAILABLE,
                OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
            }
            and self.metadata is None
        )
        if not (available or unavailable):
            raise ValueError(_PROVIDER_ERROR)

    def __repr__(self) -> str:
        return "<OidcDiscoveryPreflightResult redacted>"


@dataclass(frozen=True, slots=True, repr=False)
class OidcJwkSelectionResult:
    outcome: OidcProtocolOutcome
    jwk: ValidatedOidcJwk | None

    def __post_init__(self) -> None:
        available = (
            type(self.outcome) is OidcProtocolOutcome
            and self.outcome is OidcProtocolOutcome.AVAILABLE
            and type(self.jwk) is ValidatedOidcJwk
        )
        unavailable = (
            type(self.outcome) is OidcProtocolOutcome
            and self.outcome
            in {
                OidcProtocolOutcome.PROVIDER_UNAVAILABLE,
                OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
                OidcProtocolOutcome.TOKEN_VALIDATION_FAILED,
            }
            and self.jwk is None
        )
        if not (available or unavailable):
            raise ValueError(_PROVIDER_ERROR)

    def __repr__(self) -> str:
        return "<OidcJwkSelectionResult redacted>"


@dataclass(frozen=True, slots=True, repr=False)
class OidcTokenClientCredential:
    client_identity: str
    client_secret: str

    def __post_init__(self) -> None:
        if not _valid_utf8_text(
            self.client_identity,
            maximum=255,
            surrounding_whitespace=True,
        ) or not _valid_utf8_text(
            self.client_secret,
            maximum=4096,
            surrounding_whitespace=False,
        ):
            raise ValueError(_TOKEN_INPUT_ERROR)

    def __repr__(self) -> str:
        return "<OidcTokenClientCredential redacted>"


@dataclass(frozen=True, slots=True, repr=False)
class OidcAuthorizationCodeExchangeRequest:
    authorization_code: str
    pkce_verifier: str

    def __post_init__(self) -> None:
        if not _valid_oauth_nqchar(
            self.authorization_code,
            maximum=4096,
        ) or not _valid_pkce_verifier(self.pkce_verifier):
            raise ValueError(_TOKEN_INPUT_ERROR)

    def __repr__(self) -> str:
        return "<OidcAuthorizationCodeExchangeRequest redacted>"


@dataclass(frozen=True, slots=True, repr=False)
class OidcTokenExchangeResult:
    outcome: OidcProtocolOutcome
    validated_claims: OidcValidatedIdTokenClaims | None

    def __post_init__(self) -> None:
        available = (
            type(self.outcome) is OidcProtocolOutcome
            and self.outcome is OidcProtocolOutcome.AVAILABLE
            and type(self.validated_claims) is OidcValidatedIdTokenClaims
        )
        unavailable = (
            type(self.outcome) is OidcProtocolOutcome
            and self.outcome
            in {
                OidcProtocolOutcome.PROVIDER_UNAVAILABLE,
                OidcProtocolOutcome.PROVIDER_REJECTED,
                OidcProtocolOutcome.TOKEN_VALIDATION_FAILED,
                OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
            }
            and self.validated_claims is None
        )
        if not (available or unavailable):
            raise ValueError(_TOKEN_INPUT_ERROR)

    def __repr__(self) -> str:
        return "<OidcTokenExchangeResult redacted>"


@dataclass(frozen=True, slots=True, repr=False)
class _TokenSuccessResponse:
    access_token: str
    id_token: str


def _valid_json_content_type(value: str | None) -> bool:
    if type(value) is not str:
        return False
    parts = [part.strip() for part in value.split(";")]
    return parts[0].casefold() == "application/json" and (
        len(parts) == 1 or (len(parts) == 2 and parts[1].casefold() == "charset=utf-8")
    )


def _valid_scope(value: object) -> bool:
    if (
        type(value) is not str
        or not 1 <= len(value) <= 2048
        or not value.isascii()
        or value != value.strip(" ")
    ):
        return False
    tokens = value.split(" ")
    return (
        1 <= len(tokens) <= 64
        and len(tokens) == len(set(tokens))
        and all(_valid_oauth_nqchar(token, maximum=2048) for token in tokens)
    )


def _token_success_response(value: Mapping[str, object]) -> _TokenSuccessResponse:
    if any(name in value for name in ("error", "error_description", "error_uri")):
        raise ValueError(_TOKEN_INPUT_ERROR)
    access_token = value.get("access_token")
    token_type = value.get("token_type")
    id_token = value.get("id_token")
    refresh_token = value.get("refresh_token")
    expires_in = value.get("expires_in")
    scope = value.get("scope")
    if (
        not _valid_oauth_nqchar(access_token, maximum=8192)
        or type(token_type) is not str
        or not 1 <= len(token_type) <= 32
        or not token_type.isascii()
        or token_type.casefold() != "bearer"
        or type(id_token) is not str
        or not 1 <= len(id_token) <= 32768
        or not id_token.isascii()
        or (
            "refresh_token" in value
            and not _valid_oauth_nqchar(refresh_token, maximum=8192)
        )
        or (
            "expires_in" in value
            and (type(expires_in) is not int or not 0 <= expires_in <= 2147483647)
        )
        or ("scope" in value and not _valid_scope(scope))
    ):
        raise ValueError(_TOKEN_INPUT_ERROR)
    assert type(access_token) is str
    assert type(id_token) is str
    return _TokenSuccessResponse(access_token, id_token)


def _valid_nqschar(value: object, *, minimum: int, maximum: int) -> bool:
    return (
        type(value) is str
        and minimum <= len(value) <= maximum
        and value.isascii()
        and all(
            0x20 <= ord(character) <= 0x21
            or 0x23 <= ord(character) <= 0x5B
            or 0x5D <= ord(character) <= 0x7E
            for character in value
        )
    )


def _valid_error_uri(value: object) -> bool:
    if (
        type(value) is not str
        or _has_control(value)
        or any(character.isspace() for character in value)
        or "\\" in value
        or "#" in value
    ):
        return False
    try:
        if not 1 <= len(value.encode("utf-8", "strict")) <= 2048:
            return False
        parsed = urlsplit(value)
        parsed.port
    except (UnicodeError, ValueError):
        return False
    return (
        parsed.scheme == "https"
        and bool(parsed.hostname)
        and parsed.username is None
        and parsed.password is None
        and not parsed.fragment
    )


def _oauth_error_outcome(value: Mapping[str, object]) -> OidcProtocolOutcome:
    if any(
        name in value
        for name in (
            "access_token",
            "token_type",
            "id_token",
            "refresh_token",
            "expires_in",
            "scope",
        )
    ):
        raise ValueError(_TOKEN_INPUT_ERROR)
    error = value.get("error")
    if not _valid_nqschar(error, minimum=1, maximum=128):
        raise ValueError(_TOKEN_INPUT_ERROR)
    if "error_description" in value and not _valid_nqschar(
        value["error_description"], minimum=0, maximum=1024
    ):
        raise ValueError(_TOKEN_INPUT_ERROR)
    if "error_uri" in value and not _valid_error_uri(value["error_uri"]):
        raise ValueError(_TOKEN_INPUT_ERROR)
    if error == "invalid_client":
        return OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE
    if error in {"server_error", "temporarily_unavailable"}:
        return OidcProtocolOutcome.PROVIDER_UNAVAILABLE
    return OidcProtocolOutcome.PROVIDER_REJECTED


def _prevalidation_response_outcome(
    response: OidcHttpResponse,
) -> OidcProtocolOutcome | None:
    status = response.status_code
    if status in {408, 429} or 500 <= status <= 599:
        return OidcProtocolOutcome.PROVIDER_UNAVAILABLE
    if status in {401, 404, 405} or 300 <= status <= 399:
        return OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE
    if not _valid_json_content_type(response.headers.content_type):
        return OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE
    return None


def _mapped_outcome(outcome: _MetadataOutcome) -> OidcProtocolOutcome:
    if outcome is _MetadataOutcome.AVAILABLE:
        return OidcProtocolOutcome.AVAILABLE
    if outcome is _MetadataOutcome.PROVIDER_UNAVAILABLE:
        return OidcProtocolOutcome.PROVIDER_UNAVAILABLE
    return OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE


def _valid_kid(value: object) -> bool:
    return (
        type(value) is str
        and 1 <= len(value) <= 128
        and value.isascii()
        and all(0x21 <= ord(character) <= 0x7E for character in value)
    )


class OidcProviderProtocolAdapter:
    """Bounded façade for metadata, adaptation, keys, and token validation."""

    __slots__ = (
        "_cache",
        "_closed",
        "_http",
        "_provider_claim_policy",
        "_provider_configuration",
        "_token_client_credential",
        "_wall_clock",
    )

    def __init__(
        self,
        *,
        provider_configuration: OidcInitiationProviderConfiguration,
        endpoint_origin_policy: OidcEndpointOriginPolicy,
        wall_clock: Callable[[], datetime],
        monotonic_clock: Callable[[], float],
        transport: httpx.AsyncBaseTransport | None = None,
        token_client_credential: OidcTokenClientCredential | None = None,
        provider_claim_policy: OidcProviderClaimPolicy | None = None,
    ) -> None:
        if (
            type(provider_configuration) is not OidcInitiationProviderConfiguration
            or type(endpoint_origin_policy) is not OidcEndpointOriginPolicy
            or not callable(wall_clock)
            or not callable(monotonic_clock)
            or (
                transport is not None
                and not isinstance(transport, httpx.AsyncBaseTransport)
            )
            or (token_client_credential is None and provider_claim_policy is not None)
            or (token_client_credential is not None and provider_claim_policy is None)
            or (
                token_client_credential is not None
                and type(token_client_credential) is not OidcTokenClientCredential
            )
            or (
                provider_claim_policy is not None
                and type(provider_claim_policy) is not OidcProviderClaimPolicy
            )
            or (
                type(token_client_credential) is OidcTokenClientCredential
                and token_client_credential.client_identity
                != provider_configuration.client_identity
            )
        ):
            raise ValueError(_PROVIDER_ERROR)
        try:
            endpoint_origin_policy._validate_uri(
                provider_configuration.provider_issuer,
                allow_query=False,
            )
        except ValueError:
            raise ValueError(_PROVIDER_ERROR) from None
        http_client = OidcHttpClient(transport=transport)
        self._provider_configuration = provider_configuration
        self._http = http_client
        self._wall_clock = wall_clock
        self._token_client_credential = token_client_credential
        self._provider_claim_policy = provider_claim_policy
        self._cache = _OidcMetadataCache(
            issuer=provider_configuration.provider_issuer,
            origin_policy=endpoint_origin_policy,
            http_client=http_client,
            wall_clock=wall_clock,
            monotonic_clock=monotonic_clock,
        )
        self._closed = False

    def __repr__(self) -> str:
        return "OidcProviderProtocolAdapter()"

    async def preflight_authorization(self) -> OidcDiscoveryPreflightResult:
        if self._closed:
            return OidcDiscoveryPreflightResult(
                OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
                None,
            )
        try:
            result = await self._cache.discovery()
        except Exception:
            return OidcDiscoveryPreflightResult(
                OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
                None,
            )
        outcome = _mapped_outcome(result.outcome)
        return OidcDiscoveryPreflightResult(outcome, result.value)

    def adapt_authorization(
        self,
        *,
        metadata: ValidatedOidcDiscoveryMetadata,
        initiation_intent: OidcAuthorizationRequestIntent,
    ) -> OidcAuthorizationAdaptationResult:
        if self._closed:
            return OidcAuthorizationAdaptationResult(
                OidcAuthorizationAdaptationOutcome.CONFIGURATION_UNAVAILABLE,
                None,
            )
        return _adapt_authorization_request(
            metadata=metadata,
            initiation_intent=initiation_intent,
        )

    async def select_signing_key(self, *, kid: str) -> OidcJwkSelectionResult:
        if self._closed:
            return OidcJwkSelectionResult(
                OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
                None,
            )
        if not _valid_kid(kid):
            return OidcJwkSelectionResult(
                OidcProtocolOutcome.TOKEN_VALIDATION_FAILED,
                None,
            )
        try:
            discovery = await self._cache.discovery()
            if discovery.outcome is not _MetadataOutcome.AVAILABLE:
                return OidcJwkSelectionResult(
                    _mapped_outcome(discovery.outcome),
                    None,
                )
            assert discovery.value is not None
            return await self._select_signing_key_with_metadata(
                metadata=discovery.value,
                kid=kid,
            )
        except Exception:
            return OidcJwkSelectionResult(
                OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
                None,
            )

    async def _select_signing_key_with_metadata(
        self,
        *,
        metadata: ValidatedOidcDiscoveryMetadata,
        kid: str,
    ) -> OidcJwkSelectionResult:
        current = await self._cache.jwks(metadata, force=False)
        if current.outcome is not _MetadataOutcome.AVAILABLE:
            return OidcJwkSelectionResult(_mapped_outcome(current.outcome), None)
        assert current.value is not None
        selected = next(
            (candidate for candidate in current.value.keys if candidate.kid == kid),
            None,
        )
        if selected is not None:
            return OidcJwkSelectionResult(OidcProtocolOutcome.AVAILABLE, selected)
        refreshed = await self._cache.jwks(
            metadata,
            force=True,
            observed=current.value,
        )
        if refreshed.outcome is not _MetadataOutcome.AVAILABLE:
            return OidcJwkSelectionResult(_mapped_outcome(refreshed.outcome), None)
        assert refreshed.value is not None
        selected = next(
            (candidate for candidate in refreshed.value.keys if candidate.kid == kid),
            None,
        )
        if selected is None:
            return OidcJwkSelectionResult(
                OidcProtocolOutcome.TOKEN_VALIDATION_FAILED,
                None,
            )
        return OidcJwkSelectionResult(OidcProtocolOutcome.AVAILABLE, selected)

    def _token_request(
        self,
        request: OidcAuthorizationCodeExchangeRequest,
        *,
        metadata: ValidatedOidcDiscoveryMetadata,
        credential: OidcTokenClientCredential,
    ) -> OidcHttpRequest:
        encoded_identity = quote_plus(
            credential.client_identity,
            safe="",
            encoding="utf-8",
            errors="strict",
        )
        encoded_secret = quote_plus(
            credential.client_secret,
            safe="",
            encoding="utf-8",
            errors="strict",
        )
        basic = base64.b64encode(
            f"{encoded_identity}:{encoded_secret}".encode()
        ).decode("ascii")
        authorization = f"Basic {basic}"
        if len(authorization) > 16384 or "\r" in authorization or "\n" in authorization:
            raise ValueError(_TOKEN_INPUT_ERROR)
        body = urlencode(
            (
                ("grant_type", "authorization_code"),
                ("code", request.authorization_code),
                ("redirect_uri", self._provider_configuration.redirect_uri),
                ("code_verifier", request.pkce_verifier),
            ),
            doseq=False,
            encoding="utf-8",
            errors="strict",
        ).encode("ascii")
        return OidcHttpRequest(
            "POST",
            metadata.token_endpoint,
            OidcHttpResource.TOKEN,
            (
                ("Accept", "application/json"),
                ("Accept-Encoding", "identity"),
                ("User-Agent", _USER_AGENT),
                ("Content-Type", "application/x-www-form-urlencoded"),
                ("Authorization", authorization),
            ),
            body,
        )

    async def exchange_authorization_code(
        self,
        request: OidcAuthorizationCodeExchangeRequest,
    ) -> OidcTokenExchangeResult:
        if type(request) is not OidcAuthorizationCodeExchangeRequest:
            raise ValueError(_TOKEN_INPUT_ERROR)
        if self._closed:
            return OidcTokenExchangeResult(
                OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
                None,
            )
        credential = self._token_client_credential
        claim_policy = self._provider_claim_policy
        if (
            type(credential) is not OidcTokenClientCredential
            or type(claim_policy) is not OidcProviderClaimPolicy
        ):
            return OidcTokenExchangeResult(
                OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
                None,
            )
        try:
            discovery = await self._cache.discovery()
            if discovery.outcome is not _MetadataOutcome.AVAILABLE:
                return OidcTokenExchangeResult(
                    _mapped_outcome(discovery.outcome),
                    None,
                )
            assert discovery.value is not None
            try:
                token_request = self._token_request(
                    request,
                    metadata=discovery.value,
                    credential=credential,
                )
            except ValueError:
                return OidcTokenExchangeResult(
                    OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
                    None,
                )
            http_result = await self._http.send(token_request)
            if http_result.outcome is OidcHttpOutcome.PROVIDER_UNAVAILABLE:
                return OidcTokenExchangeResult(
                    OidcProtocolOutcome.PROVIDER_UNAVAILABLE,
                    None,
                )
            if http_result.outcome is OidcHttpOutcome.POLICY_REJECTED:
                return OidcTokenExchangeResult(
                    OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
                    None,
                )
            assert http_result.response is not None
            response = http_result.response
            outcome = _prevalidation_response_outcome(response)
            if outcome is not None:
                return OidcTokenExchangeResult(outcome, None)
            value = _parse_oidc_json_object(response.body)
            if response.status_code == 400:
                return OidcTokenExchangeResult(_oauth_error_outcome(value), None)
            if 400 <= response.status_code <= 499:
                return OidcTokenExchangeResult(
                    OidcProtocolOutcome.PROVIDER_REJECTED,
                    None,
                )
            if response.status_code != 200:
                return OidcTokenExchangeResult(
                    OidcProtocolOutcome.TOKEN_VALIDATION_FAILED,
                    None,
                )
            token = _token_success_response(value)
            preparsed = _preparse_oidc_id_token(token.id_token)
            selected = await self._select_signing_key_with_metadata(
                metadata=discovery.value,
                kid=preparsed.kid,
            )
            if selected.outcome is not OidcProtocolOutcome.AVAILABLE:
                return OidcTokenExchangeResult(selected.outcome, None)
            assert selected.jwk is not None
            now = _claim_validation_timestamp(self._wall_clock())
            claims = _validate_preparsed_oidc_id_token(
                preparsed,
                jwk=selected.jwk,
                expected_issuer=discovery.value.issuer,
                client_identity=credential.client_identity,
                now=now,
                access_token=token.access_token,
                authorization_code=request.authorization_code,
                provider_claim_policy=claim_policy,
            )
            return OidcTokenExchangeResult(OidcProtocolOutcome.AVAILABLE, claims)
        except _OidcProviderKeyError:
            return OidcTokenExchangeResult(
                OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
                None,
            )
        except _OidcProviderClaimPolicyError:
            return OidcTokenExchangeResult(
                OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
                None,
            )
        except _OidcIdTokenValidationError:
            return OidcTokenExchangeResult(
                OidcProtocolOutcome.TOKEN_VALIDATION_FAILED,
                None,
            )
        except ValueError:
            return OidcTokenExchangeResult(
                OidcProtocolOutcome.TOKEN_VALIDATION_FAILED,
                None,
            )
        except Exception:
            return OidcTokenExchangeResult(
                OidcProtocolOutcome.CONFIGURATION_UNAVAILABLE,
                None,
            )

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            await self._cache.aclose()
        except Exception:
            raise RuntimeError(_CLOSE_ERROR) from None

    async def __aenter__(self) -> OidcProviderProtocolAdapter:
        return self

    async def __aexit__(
        self,
        exc_type: object,
        _exc_value: object,
        _traceback: object,
    ) -> Literal[False]:
        if exc_type is None:
            await self.aclose()
        else:
            try:
                await self.aclose()
            except BaseException:
                return False
        return False
