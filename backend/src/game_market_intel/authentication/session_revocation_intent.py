"""Finite server-owned intents for the two existing sensitive session mutations."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, Protocol, runtime_checkable
from uuid import UUID

from game_market_intel.authentication.current_session import (
    CookieDisposition,
    SafeAuthenticatedSessionContext,
)
from game_market_intel.authentication.mutation_guard import (
    SessionMutationGuard,
    SessionMutationRequestMetadata,
)
from game_market_intel.authentication.session_security import (
    _derive_user_session_set_advisory_lock_key,
)
from game_market_intel.storage.auth import AuthPersistenceUnitOfWork

type RevocationPurpose = Literal["revoke_other", "revoke_all"]
type IntentAction = Literal["create", "read", "cancel", "link", "consume"]
type IntentOutcome = Literal[
    "pending",
    "empty",
    "cancelled",
    "consumed",
    "forbidden",
    "authentication_required",
    "reauthentication_required",
    "unavailable",
]


@dataclass(frozen=True, slots=True, repr=False)
class RevocationIntentCommand:
    action: IntentAction
    owner_id: UUID
    session_id: UUID
    credential_digest: bytes = field(repr=False)
    intent_id: UUID | None = None
    purpose: RevocationPurpose | None = None
    target_session_id: UUID | None = None
    authorization_attempt_id: UUID | None = None

    def __post_init__(self) -> None:
        if (
            self.action not in {"create", "read", "cancel", "link", "consume"}
            or type(self.owner_id) is not UUID
            or type(self.session_id) is not UUID
            or type(self.credential_digest) is not bytes
            or len(self.credential_digest) != 32
            or any(
                value is not None and type(value) is not UUID
                for value in (
                    self.intent_id,
                    self.target_session_id,
                    self.authorization_attempt_id,
                )
            )
            or self.purpose not in {None, "revoke_other", "revoke_all"}
            or (
                self.action == "read"
                and any(
                    value is not None
                    for value in (
                        self.intent_id,
                        self.purpose,
                        self.target_session_id,
                        self.authorization_attempt_id,
                    )
                )
            )
            or (
                self.action != "read"
                and (
                    self.intent_id is None
                    or self.purpose is None
                    or (
                        self.purpose == "revoke_other"
                        and (
                            self.target_session_id is None
                            or self.target_session_id == self.session_id
                        )
                    )
                    or (
                        self.purpose == "revoke_all"
                        and self.target_session_id is not None
                    )
                )
            )
        ):
            raise ValueError("Invalid session revocation intent.")

    @property
    def lock_key(self) -> int:
        return _derive_user_session_set_advisory_lock_key(self.owner_id)


@dataclass(frozen=True, slots=True)
class PendingRevocationIntent:
    intent_id: UUID
    purpose: RevocationPurpose
    target_session_id: UUID | None
    expires_at: datetime
    recent_authentication: bool

    def __post_init__(self) -> None:
        if (
            type(self.intent_id) is not UUID
            or self.purpose not in {"revoke_other", "revoke_all"}
            or (
                self.purpose == "revoke_other"
                and type(self.target_session_id) is not UUID
            )
            or (self.purpose == "revoke_all" and self.target_session_id is not None)
            or type(self.expires_at) is not datetime
            or self.expires_at.tzinfo is None
            or self.expires_at.utcoffset() is None
            or type(self.recent_authentication) is not bool
        ):
            raise ValueError("Invalid pending session revocation intent.")


@dataclass(frozen=True, slots=True)
class RevocationIntentResult:
    outcome: IntentOutcome
    pending: PendingRevocationIntent | None = None
    cookie_disposition: CookieDisposition = "retain_cookie"

    def __post_init__(self) -> None:
        if (
            self.outcome
            not in {
                "pending",
                "empty",
                "cancelled",
                "consumed",
                "forbidden",
                "authentication_required",
                "reauthentication_required",
                "unavailable",
            }
            or (self.outcome == "pending")
            != (type(self.pending) is PendingRevocationIntent)
            or (self.outcome != "pending" and self.pending is not None)
            or self.cookie_disposition
            != (
                "clear_cookie"
                if self.outcome == "authentication_required"
                else "retain_cookie"
            )
        ):
            raise ValueError("Invalid session revocation intent result.")


@runtime_checkable
class RevocationIntentGateway(Protocol):
    def session_revocation_intent(
        self, command: RevocationIntentCommand
    ) -> RevocationIntentResult: ...


def consume_revocation_intent(
    gateway: object,
    context: SafeAuthenticatedSessionContext,
    digest: bytes,
    intent_id: UUID | None,
    purpose: RevocationPurpose,
    target: UUID | None,
) -> (
    tuple[
        Literal[
            "rejected",
            "invalid_session",
            "reauthentication_required",
            "service_unavailable",
        ],
        CookieDisposition,
    ]
    | None
):
    if intent_id is None:
        return "reauthentication_required", "retain_cookie"
    if not isinstance(gateway, RevocationIntentGateway):
        return "service_unavailable", "retain_cookie"
    result = gateway.session_revocation_intent(
        RevocationIntentCommand(
            "consume",
            context.user_id,
            context.session_id,
            digest,
            intent_id,
            purpose,
            target,
        )
    )
    if result.outcome == "consumed":
        return None
    if result.outcome == "reauthentication_required":
        return "reauthentication_required", "retain_cookie"
    if result.outcome == "authentication_required":
        return "invalid_session", "clear_cookie"
    return (
        "rejected" if result.outcome == "forbidden" else "service_unavailable"
    ), "retain_cookie"


class SessionRevocationIntentService:
    def __init__(
        self,
        guard: SessionMutationGuard,
        *,
        auth_uow_factory: Callable[[], AuthPersistenceUnitOfWork],
        uuid_factory: Callable[[], UUID],
        enabled: bool,
        observe_read: Callable[[str, str], None] | None = None,
    ) -> None:
        if type(enabled) is not bool:
            raise ValueError("Invalid revocation intent configuration.")
        self._guard = guard
        self._factory = auth_uow_factory
        self._uuid = uuid_factory
        self._enabled = enabled
        self._observe_read = observe_read

    def _observe(self, stage: str, outcome: str) -> None:
        try:
            if self._observe_read is not None:
                self._observe_read(stage, outcome)
        except Exception:
            pass  # Observation cannot change authorization or replay a request.

    def _authorize(
        self,
        metadata: SessionMutationRequestMetadata,
        action: IntentAction,
        intent_id: UUID | None,
        purpose: RevocationPurpose | None,
        target: UUID | None,
    ) -> RevocationIntentCommand | RevocationIntentResult:
        from game_market_intel.authentication.session_revocation import (
            _authorized_material,
            _non_authorized,
        )

        if not self._enabled:
            return RevocationIntentResult("unavailable")
        material = self._guard._authorize_with_mutation_material(metadata)
        denied = _non_authorized(material)
        if denied is not None:
            outcome, cookie = denied
            if cookie == "clear_cookie" or outcome == "anonymous":
                return RevocationIntentResult(
                    "authentication_required", cookie_disposition="clear_cookie"
                )
            return RevocationIntentResult(
                "forbidden" if outcome == "rejected" else "unavailable"
            )
        context, digest, _ = _authorized_material(material)
        return RevocationIntentCommand(
            action,
            context.user_id,
            context.session_id,
            digest,
            intent_id,
            purpose,
            target,
        )

    def _run(self, command: RevocationIntentCommand) -> RevocationIntentResult:
        with self._factory() as uow:
            gateway = uow.gateway
            if not isinstance(gateway, RevocationIntentGateway):
                raise ValueError("Revocation intents unavailable.")
            result = gateway.session_revocation_intent(command)
            if result.outcome in {"pending", "cancelled"}:
                uow.commit()
            else:
                uow.rollback()
            return result

    def execute(
        self,
        metadata: SessionMutationRequestMetadata,
        *,
        action: Literal["create", "read", "cancel"],
        intent_id: UUID | None = None,
        purpose: RevocationPurpose | None = None,
        target_session_id: UUID | None = None,
    ) -> RevocationIntentResult:
        try:
            value = self._authorize(
                metadata,
                action,
                self._uuid() if action == "create" else intent_id,
                purpose,
                target_session_id,
            )
            if isinstance(value, RevocationIntentResult):
                result, stage = value, "authorization"
            else:
                result, stage = self._run(value), "stored_confirmation"
            if action == "read":
                self._observe(stage, result.outcome)
            return result
        except Exception:
            if action == "read":
                self._observe("execution", "unavailable")
            # This endpoint never performs the revocation. An uncertain create/cancel
            # is still not retried; the next explicit read can inspect current state.
            return RevocationIntentResult("unavailable")

    def reauthentication_binding(
        self,
        metadata: SessionMutationRequestMetadata,
        intent_id: UUID,
    ) -> RevocationIntentCommand | RevocationIntentResult:
        try:
            command = self._authorize(metadata, "read", None, None, None)
            if isinstance(command, RevocationIntentResult):
                return command
            result = self._run(command)
            item = result.pending
            if item is None:
                return result
            if item.intent_id != intent_id:
                return RevocationIntentResult("forbidden")
            return RevocationIntentCommand(
                "link",
                command.owner_id,
                command.session_id,
                command.credential_digest,
                item.intent_id,
                item.purpose,
                item.target_session_id,
            )
        except Exception:
            return RevocationIntentResult("unavailable")
