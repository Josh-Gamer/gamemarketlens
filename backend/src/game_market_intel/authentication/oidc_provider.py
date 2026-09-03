"""Provider-neutral Runtime-2A façade over OIDC protocol metadata."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Literal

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
from game_market_intel.authentication.oidc_http import OidcHttpClient
from game_market_intel.authentication.oidc_initiation import (
    OidcAuthorizationRequestIntent,
    OidcInitiationProviderConfiguration,
)

_PROVIDER_ERROR = "invalid OIDC protocol adapter input"
_CLOSE_ERROR = "OIDC protocol adapter close failed"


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
    """Bounded façade for discovery, authorization adaptation, and key selection."""

    __slots__ = ("_cache", "_closed", "_provider_configuration")

    def __init__(
        self,
        *,
        provider_configuration: OidcInitiationProviderConfiguration,
        endpoint_origin_policy: OidcEndpointOriginPolicy,
        wall_clock: Callable[[], datetime],
        monotonic_clock: Callable[[], float],
        transport: httpx.AsyncBaseTransport | None = None,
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
            current = await self._cache.jwks(discovery.value, force=False)
            if current.outcome is not _MetadataOutcome.AVAILABLE:
                return OidcJwkSelectionResult(
                    _mapped_outcome(current.outcome),
                    None,
                )
            assert current.value is not None
            selected = next(
                (candidate for candidate in current.value.keys if candidate.kid == kid),
                None,
            )
            if selected is not None:
                return OidcJwkSelectionResult(
                    OidcProtocolOutcome.AVAILABLE,
                    selected,
                )
            refreshed = await self._cache.jwks(
                discovery.value,
                force=True,
                observed=current.value,
            )
            if refreshed.outcome is not _MetadataOutcome.AVAILABLE:
                return OidcJwkSelectionResult(
                    _mapped_outcome(refreshed.outcome),
                    None,
                )
            assert refreshed.value is not None
            selected = next(
                (
                    candidate
                    for candidate in refreshed.value.keys
                    if candidate.kid == kid
                ),
                None,
            )
            if selected is None:
                return OidcJwkSelectionResult(
                    OidcProtocolOutcome.TOKEN_VALIDATION_FAILED,
                    None,
                )
            return OidcJwkSelectionResult(OidcProtocolOutcome.AVAILABLE, selected)
        except Exception:
            return OidcJwkSelectionResult(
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
