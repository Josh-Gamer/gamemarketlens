"""Explicit ownership and composition of the accepted OIDC and session services."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Literal
from uuid import UUID

import httpx

from game_market_intel.administration_recovery_execution import (
    ManualRecoveryLookupFactory,
)
from game_market_intel.api.bff_administration_identity import BffAdministrationIdentity
from game_market_intel.api.bff_auth_admission import BffAuthAdmission
from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.api.bff_session_runtime import (
    BffSessionRuntime,
    build_bff_session_runtime,
    canonical_origin,
)
from game_market_intel.authentication.auth0_profile import (
    Auth0ProviderProfileConfiguration,
    build_auth0_provider_claim_policy,
)
from game_market_intel.authentication.auth_mutation_security import (
    AuthMutationHmacKeyring,
)
from game_market_intel.authentication.csrf import CsrfHmacKeyring
from game_market_intel.authentication.oidc_callback import (
    OidcCallbackOrchestrationService,
)
from game_market_intel.authentication.oidc_discovery import OidcEndpointOriginPolicy
from game_market_intel.authentication.oidc_handoff import (
    OidcAuthenticationHandoffService,
)
from game_market_intel.authentication.oidc_initiation import (
    OidcAuthorizationInitiationService,
    OidcInitiationProviderConfiguration,
)
from game_market_intel.authentication.oidc_provider import (
    OidcProviderProtocolAdapter,
    OidcTokenClientCredential,
)
from game_market_intel.authentication.oidc_transaction import (
    OidcPkceSealingKeyring,
    OidcTransactionHmacKeyring,
)
from game_market_intel.authentication.research_session_policy import (
    DEFAULT_POLICIES,
    RESEARCH_POLICIES,
    V3,
)
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.storage.auth import AuthPersistenceUnitOfWork
from game_market_intel.storage.postgresql.administration import PostgresqlAdministration
from game_market_intel.storage.postgresql.allowance_notifications import (
    PostgresqlAllowanceNotifications,
)
from game_market_intel.storage.pre_auth import PreAuthPersistenceUnitOfWork
from game_market_intel.storage.unit_of_work import AuthenticatedPersistenceUnitOfWork

_ERROR = "BFF authentication configuration is invalid."
CALLBACK_PATH = "/api/v1/auth/callback"


@dataclass(frozen=True, slots=True, repr=False)
class BffAuthenticationHttpConfig:
    mode: Literal["disabled", "auth0"] = "disabled"
    expected_origin: str | None = None
    provider_configuration: OidcInitiationProviderConfiguration | None = None
    profile: Auth0ProviderProfileConfiguration | None = None
    controlled_account_activation: bool = False
    public_sign_up_enabled: bool = False
    password_candidate: bool = False
    research_session_policy: str = "r5-fresh-auth-300-v1"
    administration_enabled: bool = False
    device_login_enabled: bool = False

    def __post_init__(self) -> None:
        if self.research_session_policy not in DEFAULT_POLICIES or (
            self.research_session_policy in RESEARCH_POLICIES
            and not self.password_candidate
        ):
            raise ValueError(_ERROR)
        try:
            if (
                type(self.controlled_account_activation) is not bool
                or type(self.device_login_enabled) is not bool
                or (self.device_login_enabled and self.research_session_policy != V3)
                or type(self.administration_enabled) is not bool
                or (self.administration_enabled and not self.password_candidate)
                or type(self.password_candidate) is not bool
                or (self.password_candidate and self.mode != "auth0")
                or type(self.public_sign_up_enabled) is not bool
                or (
                    self.public_sign_up_enabled
                    and (self.controlled_account_activation or self.mode != "auth0")
                )
            ):
                raise ValueError(_ERROR)
            if type(self.mode) is not str or self.mode not in ("disabled", "auth0"):
                raise ValueError(_ERROR)
            if self.mode == "disabled":
                if self.controlled_account_activation or any(
                    value is not None
                    for value in (
                        self.expected_origin,
                        self.provider_configuration,
                        self.profile,
                    )
                ):
                    raise ValueError(_ERROR)
                return
            if self.expected_origin is not None and not canonical_origin(
                self.expected_origin
            ):
                raise ValueError(_ERROR)
            provider = self.provider_configuration
            profile = self.profile
            if provider is not None:
                if type(provider) is not OidcInitiationProviderConfiguration:
                    raise ValueError(_ERROR)
                provider = replace(provider)
                if (
                    self.expected_origin is None
                    or provider.redirect_uri != self.expected_origin + CALLBACK_PATH
                    or provider.scope != ("openid", "email")
                    or any(char in provider.provider_issuer for char in "?#")
                ):
                    raise ValueError(_ERROR)
                object.__setattr__(self, "provider_configuration", provider)
            if profile is not None:
                if type(profile) is not Auth0ProviderProfileConfiguration:
                    raise ValueError(_ERROR)
                profile = replace(profile)
                object.__setattr__(self, "profile", profile)
            if (
                provider is not None
                and profile is not None
                and (provider.client_identity != profile.client_identity)
            ):
                raise ValueError(_ERROR)
        except Exception:
            raise ValueError(_ERROR) from None

    def __repr__(self) -> str:
        return "BffAuthenticationHttpConfig()"

    def require_enabled(self) -> None:
        if (
            self.mode != "auth0"
            or self.expected_origin is None
            or self.provider_configuration is None
            or self.profile is None
        ):
            raise ValueError(_ERROR)


@dataclass(frozen=True, slots=True, init=False, repr=False)
class BffAuthenticationRuntime:
    config: BffAuthenticationHttpConfig
    session: BffSessionRuntime
    administration: BffAdministrationIdentity | None
    allowance_notices: PostgresqlAllowanceNotifications | None
    initiation: OidcAuthorizationInitiationService
    provider_adapter: OidcProviderProtocolAdapter
    callback: OidcCallbackOrchestrationService
    handoff: OidcAuthenticationHandoffService
    admission: BffAuthAdmission
    endpoint_origin_policy: OidcEndpointOriginPolicy
    _loop: asyncio.AbstractEventLoop
    _closed: bool

    def __init__(self) -> None:
        raise ValueError("Use the explicit authentication runtime builder.")

    def __repr__(self) -> str:
        return "BffAuthenticationRuntime()"

    def require_available(self) -> None:
        if self._closed or asyncio.get_running_loop() is not self._loop:
            raise RuntimeError("BFF authentication runtime is unavailable.")

    async def aclose(self) -> None:
        if self._closed:
            return
        self.require_available()
        object.__setattr__(self, "_closed", True)
        await self.provider_adapter.aclose()


async def build_bff_authentication_runtime(
    config: BffAuthenticationHttpConfig,
    *,
    token_codec: ApplicationSessionTokenCodec,
    csrf_keyring: CsrfHmacKeyring,
    transaction_hmac_keyring: OidcTransactionHmacKeyring,
    pkce_sealing_keyring: OidcPkceSealingKeyring,
    auth_mutation_hmac_keyring: AuthMutationHmacKeyring,
    pre_auth_uow_factory: Callable[[], PreAuthPersistenceUnitOfWork],
    auth_uow_factory: Callable[[], AuthPersistenceUnitOfWork],
    authenticated_uow_factory: Callable[[UUID], AuthenticatedPersistenceUnitOfWork],
    clock: Callable[[], datetime],
    monotonic_clock: Callable[[], float],
    uuid_factory: Callable[[], UUID],
    entropy_source: Callable[[int], bytes],
    endpoint_origin_policy: OidcEndpointOriginPolicy,
    token_client_credential: OidcTokenClientCredential,
    transport: httpx.AsyncBaseTransport | None = None,
    administration_store: PostgresqlAdministration | None = None,
    administration_recovery_lookup: ManualRecoveryLookupFactory | None = None,
    allowance_notice_store: PostgresqlAllowanceNotifications | None = None,
) -> BffAuthenticationRuntime:
    if type(config) is not BffAuthenticationHttpConfig:
        raise ValueError(_ERROR)
    selected = replace(config)
    selected.require_enabled()
    if selected.administration_enabled != (administration_store is not None) or (
        administration_store is not None
        and type(administration_store) is not PostgresqlAdministration
    ):
        raise ValueError(_ERROR)
    if allowance_notice_store is not None and (
        type(allowance_notice_store) is not PostgresqlAllowanceNotifications
        or not selected.password_candidate
    ):
        raise ValueError(_ERROR)
    if administration_recovery_lookup is not None and (
        administration_store is None or not callable(administration_recovery_lookup)
    ):
        raise ValueError(_ERROR)
    provider = selected.provider_configuration
    profile = selected.profile
    origin = selected.expected_origin
    assert provider is not None and profile is not None and origin is not None
    if (
        type(endpoint_origin_policy) is not OidcEndpointOriginPolicy
        or type(token_client_credential) is not OidcTokenClientCredential
        or replace(token_client_credential).client_identity != provider.client_identity
    ):
        raise ValueError(_ERROR)
    policy = replace(endpoint_origin_policy)
    policy._validate_uri(provider.provider_issuer, allow_query=False)
    session = build_bff_session_runtime(
        token_codec=token_codec,
        csrf_keyring=csrf_keyring,
        pre_auth_uow_factory=pre_auth_uow_factory,
        auth_uow_factory=auth_uow_factory,
        authenticated_uow_factory=authenticated_uow_factory,
        clock=clock,
        uuid_factory=uuid_factory,
        expected_origin=origin,
        research_session_v2=selected.research_session_policy in RESEARCH_POLICIES,
    )
    destinations = {"research"}
    if administration_store is not None:
        destinations.update(("administration", "administration_device"))
    if selected.device_login_enabled:
        destinations.add("research_device")
    initiation = OidcAuthorizationInitiationService(
        auth_uow_factory=auth_uow_factory,
        uuid_factory=uuid_factory,
        entropy_source=entropy_source,
        clock=clock,
        transaction_hmac_keyring=transaction_hmac_keyring,
        pkce_sealing_keyring=pkce_sealing_keyring,
        provider_configuration=provider,
        return_destinations=frozenset(destinations),
    )
    handoff = OidcAuthenticationHandoffService(
        pre_auth_uow_factory=pre_auth_uow_factory,
        auth_uow_factory=auth_uow_factory,
        session_token_codec=token_codec,
        auth_mutation_hmac_keyring=auth_mutation_hmac_keyring,
        wall_clock=clock,
        uuid_factory=uuid_factory,
    )
    admission = BffAuthAdmission(monotonic_clock)
    adapter = OidcProviderProtocolAdapter(
        provider_configuration=provider,
        endpoint_origin_policy=policy,
        wall_clock=clock,
        monotonic_clock=monotonic_clock,
        transport=transport,
        token_client_credential=token_client_credential,
        provider_claim_policy=build_auth0_provider_claim_policy(profile),
    )
    try:
        callback = OidcCallbackOrchestrationService(
            transaction_hmac_keyring=transaction_hmac_keyring,
            pkce_sealing_keyring=pkce_sealing_keyring,
            auth_uow_factory=auth_uow_factory,
            provider_adapter=adapter,
            wall_clock=clock,
            uuid_factory=uuid_factory,
            executor=BffWorkerExecutor(),
        )
        runtime = object.__new__(BffAuthenticationRuntime)
        for name, value in (
            ("config", selected),
            ("session", session),
            ("allowance_notices", allowance_notice_store),
            (
                "administration",
                BffAdministrationIdentity(
                    session,
                    administration_store,
                    recovery_lookup=administration_recovery_lookup,
                )
                if administration_store is not None
                else None,
            ),
            ("initiation", initiation),
            ("provider_adapter", adapter),
            ("callback", callback),
            ("handoff", handoff),
            ("admission", admission),
            ("endpoint_origin_policy", policy),
            ("_loop", asyncio.get_running_loop()),
            ("_closed", False),
        ):
            object.__setattr__(runtime, name, value)
        return runtime
    except BaseException:
        await adapter.aclose()
        raise
