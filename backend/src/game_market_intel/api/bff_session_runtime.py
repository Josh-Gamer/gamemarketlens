"""Explicit dependency composition of the accepted synchronous session services."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from game_market_intel.api.request_diagnostics import diagnostic_session_confirmation
from game_market_intel.authentication.account_display import current_account_email
from game_market_intel.authentication.csrf import (
    CsrfHmacKeyring,
    SessionCsrfBootstrapService,
)
from game_market_intel.authentication.current_session import (
    CurrentSessionService,
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationGuard,
    http_origin_matches,
)
from game_market_intel.authentication.session_inventory import (
    OwnSessionInventoryService,
)
from game_market_intel.authentication.session_revocation import (
    OwnSessionRevocationService,
)
from game_market_intel.authentication.session_revocation_intent import (
    SessionRevocationIntentService,
)
from game_market_intel.authentication.session_rotation import (
    CurrentSessionRotationService,
)
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec,
)
from game_market_intel.storage.auth import AuthPersistenceUnitOfWork
from game_market_intel.storage.pre_auth import PreAuthPersistenceUnitOfWork
from game_market_intel.storage.unit_of_work import AuthenticatedPersistenceUnitOfWork

_CONFIG_ERROR = "BFF session configuration is invalid."
_RUNTIME_ERROR = "BFF session runtime is unavailable."


def canonical_origin(value: object) -> bool:
    return type(value) is str and http_origin_matches(
        value, origin=value, referer=None, sec_fetch_site="same-origin"
    )


@dataclass(frozen=True, slots=True)
class BffSessionHttpConfig:
    mode: Literal["disabled", "auth0"] = "disabled"
    expected_origin: str | None = None

    def __post_init__(self) -> None:
        if (
            type(self.mode) is not str
            or self.mode not in ("disabled", "auth0")
            or (self.mode == "disabled" and self.expected_origin is not None)
            or (
                self.expected_origin is not None
                and not canonical_origin(self.expected_origin)
            )
        ):
            raise ValueError(_CONFIG_ERROR)


@dataclass(frozen=True, slots=True, init=False, repr=False)
class BffSessionRuntime:
    """Constructible only from explicit dependencies, never a mixed service bundle."""

    expected_origin: str
    current_session: CurrentSessionService = field(repr=False)
    bootstrap: SessionCsrfBootstrapService = field(repr=False)
    mutation_guard: SessionMutationGuard = field(repr=False)
    inventory: OwnSessionInventoryService = field(repr=False)
    rotation: CurrentSessionRotationService = field(repr=False)
    revocation: OwnSessionRevocationService = field(repr=False)
    revocation_intents: SessionRevocationIntentService = field(repr=False)
    research_session_v2: bool
    _authenticated_uow_factory: Callable[[UUID], AuthenticatedPersistenceUnitOfWork] = (
        field(repr=False)
    )
    _clock: Callable[[], datetime] = field(repr=False)
    _uuid_factory: Callable[[], UUID] = field(repr=False)

    def __init__(
        self,
        *,
        token_codec: ApplicationSessionTokenCodec,
        csrf_keyring: CsrfHmacKeyring,
        pre_auth_uow_factory: Callable[[], PreAuthPersistenceUnitOfWork],
        auth_uow_factory: Callable[[], AuthPersistenceUnitOfWork],
        authenticated_uow_factory: Callable[[UUID], AuthenticatedPersistenceUnitOfWork],
        clock: Callable[[], datetime],
        uuid_factory: Callable[[], UUID],
        expected_origin: str,
        research_session_v2: bool = False,
    ) -> None:
        if not canonical_origin(expected_origin):
            raise ValueError(_CONFIG_ERROR)
        current = CurrentSessionService(
            token_codec,
            pre_auth_uow_factory=pre_auth_uow_factory,
            auth_uow_factory=auth_uow_factory,
            clock=clock,
            uuid_factory=uuid_factory,
        )
        bootstrap = SessionCsrfBootstrapService(current, csrf_keyring=csrf_keyring)
        guard = SessionMutationGuard(
            current,
            csrf_keyring=csrf_keyring,
            expected_origin=expected_origin,
            clock=clock,
        )
        inventory = OwnSessionInventoryService(
            current, authenticated_uow_factory=authenticated_uow_factory, clock=clock
        )
        rotation = CurrentSessionRotationService(
            guard,
            token_codec=token_codec,
            auth_uow_factory=auth_uow_factory,
            uuid_factory=uuid_factory,
        )
        revocation = OwnSessionRevocationService(
            guard,
            auth_uow_factory=auth_uow_factory,
            uuid_factory=uuid_factory,
            requires_intent=research_session_v2,
        )
        intents = SessionRevocationIntentService(
            guard,
            auth_uow_factory=auth_uow_factory,
            uuid_factory=uuid_factory,
            enabled=research_session_v2,
            observe_read=diagnostic_session_confirmation,
        )
        object.__setattr__(self, "research_session_v2", research_session_v2)
        object.__setattr__(self, "revocation_intents", intents)
        object.__setattr__(self, "expected_origin", expected_origin)
        object.__setattr__(self, "current_session", current)
        object.__setattr__(self, "bootstrap", bootstrap)
        object.__setattr__(self, "mutation_guard", guard)
        object.__setattr__(self, "inventory", inventory)
        object.__setattr__(self, "rotation", rotation)
        object.__setattr__(self, "revocation", revocation)
        object.__setattr__(self, "_clock", clock)
        object.__setattr__(self, "_uuid_factory", uuid_factory)
        object.__setattr__(
            self, "_authenticated_uow_factory", authenticated_uow_factory
        )

    def account_email(self, context: SafeAuthenticatedSessionContext) -> str | None:
        return current_account_email(
            context,
            factory=self._authenticated_uow_factory,
            observed_at=self.completed_at(),
        )

    def __repr__(self) -> str:
        return "BffSessionRuntime()"

    def correlation_id(self) -> UUID:
        value = self._uuid_factory()
        if type(value) is not UUID:
            raise ValueError(_RUNTIME_ERROR)
        return value

    def completed_at(self) -> datetime:
        value = self._clock()
        if (
            type(value) is not datetime
            or value.tzinfo is None
            or value.utcoffset() is None
        ):
            raise ValueError(_RUNTIME_ERROR)
        return value.astimezone(UTC)


def build_bff_session_runtime(
    *,
    token_codec: ApplicationSessionTokenCodec,
    csrf_keyring: CsrfHmacKeyring,
    pre_auth_uow_factory: Callable[[], PreAuthPersistenceUnitOfWork],
    auth_uow_factory: Callable[[], AuthPersistenceUnitOfWork],
    authenticated_uow_factory: Callable[[UUID], AuthenticatedPersistenceUnitOfWork],
    clock: Callable[[], datetime],
    uuid_factory: Callable[[], UUID],
    expected_origin: str,
    research_session_v2: bool = False,
) -> BffSessionRuntime:
    return BffSessionRuntime(
        token_codec=token_codec,
        csrf_keyring=csrf_keyring,
        pre_auth_uow_factory=pre_auth_uow_factory,
        auth_uow_factory=auth_uow_factory,
        authenticated_uow_factory=authenticated_uow_factory,
        clock=clock,
        uuid_factory=uuid_factory,
        expected_origin=expected_origin,
        research_session_v2=research_session_v2,
    )
