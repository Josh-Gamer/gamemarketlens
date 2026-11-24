"""Provider-neutral OIDC authentication handoff application service."""

from __future__ import annotations

import hmac as _hmac
import inspect as _inspect
import re as _re
from collections.abc import Callable as _Callable
from dataclasses import dataclass as _dataclass
from dataclasses import field as _field
from datetime import UTC as _UTC
from datetime import datetime as _datetime
from datetime import timedelta as _timedelta
from enum import Enum as _Enum
from types import MappingProxyType as _MappingProxyType
from typing import Literal as _Literal
from uuid import UUID as _UUID

from game_market_intel.authentication.auth_mutation_security import (
    AuthMutationHmacKeyring as _AuthMutationHmacKeyring,
)
from game_market_intel.authentication.auth_mutation_security import (
    _AuthMutationHmacEpochRecord,
    _derive_activation_replay_digest,
    _derive_identity_lock_key,
    _derive_normalized_email_lock_key,
    _derive_session_digest_lock_key,
    _derive_sign_in_replay_digest,
    _derive_user_session_set_lock_key,
    _safe_browser_client_metadata_mapping,
)
from game_market_intel.authentication.identity_normalization import (
    NormalizedVerifiedEmail as _NormalizedVerifiedEmail,
)
from game_market_intel.authentication.identity_normalization import (
    normalize_verified_email as _normalize_verified_email,
)
from game_market_intel.authentication.oidc_callback import (
    OidcCallbackHandoffMaterial as _OidcCallbackHandoffMaterial,
)
from game_market_intel.authentication.oidc_callback import (
    OidcTransactionBoundIdentity as _OidcTransactionBoundIdentity,
)
from game_market_intel.authentication.oidc_jwt import (
    _valid_issuer,
    _valid_raw_email,
    _valid_subject,
)
from game_market_intel.authentication.password_revalidation import (
    PasswordEvidenceUnavailable as _PasswordEvidenceUnavailable,
)
from game_market_intel.authentication.password_revalidation import (
    PasswordRevalidationUnavailable as _PasswordRevalidationUnavailable,
)
from game_market_intel.authentication.research_session_policy import (
    RESEARCH_POLICIES as _RESEARCH_POLICIES,
)
from game_market_intel.authentication.research_session_policy import (
    V4 as _DEVICE_POLICY,
)
from game_market_intel.authentication.session_client_metadata import (
    SafeBrowserClientMetadata as _SafeBrowserClientMetadata,
)
from game_market_intel.authentication.session_security import (
    ApplicationSessionTokenCodec as _ApplicationSessionTokenCodec,
)
from game_market_intel.authentication.session_security import (
    _IssuedApplicationSessionToken,
    _parse_wire_token,
)
from game_market_intel.storage.auth import (
    AuthPersistenceUnitOfWork as _AuthPersistenceUnitOfWork,
)
from game_market_intel.storage.auth import (
    ExistingBindingSignInSessionRequest as _ExistingBindingSignInSessionRequest,
)
from game_market_intel.storage.auth import (
    ExistingBindingSignInSessionResult as _ExistingBindingSignInSessionResult,
)
from game_market_intel.storage.auth import (
    VerifiedSelfRegistrationActivationRequest as _ActivationRequest,
)
from game_market_intel.storage.auth import (
    VerifiedSelfRegistrationActivationResult as _ActivationResult,
)
from game_market_intel.storage.pre_auth import (
    PreAuthExternalIdentityProjection as _PreAuthExternalIdentityProjection,
)
from game_market_intel.storage.pre_auth import (
    PreAuthPersistenceUnitOfWork as _PreAuthPersistenceUnitOfWork,
)

__all__ = (
    "ApplicationSessionCredentialIntent",
    "OidcAuthenticationHandoffRequest",
    "OidcAuthenticationHandoffOutcome",
    "OidcAuthenticationHandoffResult",
    "OidcAuthenticationHandoffService",
)

_DEPENDENCY_ERROR = "OIDC authentication handoff dependency is invalid."
_INPUT_ERROR = "OIDC authentication handoff input is invalid."
_RESULT_ERROR = "OIDC authentication handoff result is invalid."
_RETURN_DESTINATION = _re.compile(r"[a-z][a-z0-9_]{0,63}").fullmatch
_INTENTS = frozenset({"sign_in", "sign_up"})
_BROWSER_FAMILIES = frozenset({"chrome", "edge", "firefox", "safari", "other"})
_OPERATING_SYSTEM_FAMILIES = frozenset(
    {"windows", "macos", "linux", "ios", "android", "other"}
)
_USER_ROLES = frozenset({"user", "operator_admin"})
_USER_STATUSES = frozenset({"active", "disabled", "deletion_pending", "deleted"})
_IDLE_LIFETIME = _timedelta(hours=12)
_ABSOLUTE_LIFETIME = _timedelta(days=30)


def _utc(value: object, *, message: str) -> _datetime:
    if type(value) is not _datetime or value.tzinfo is None:
        raise ValueError(message)
    try:
        if value.utcoffset() is None:
            raise ValueError(message)
        return value.astimezone(_UTC)
    except (OverflowError, TypeError, ValueError):
        raise ValueError(message) from None


def _valid_destination(value: object) -> bool:
    return type(value) is str and _RETURN_DESTINATION(value) is not None


def _valid_sync_callable(value: object) -> bool:
    try:
        call_method = getattr(value, "__call__", None)
        return (
            callable(value)
            and not _inspect.iscoroutinefunction(value)
            and not _inspect.iscoroutinefunction(call_method)
        )
    except Exception:
        return False


def _copy_digest(value: object) -> bytes:
    if type(value) is not bytes or len(value) != 32:
        raise ValueError(_INPUT_ERROR)
    return memoryview(value).tobytes()


class OidcAuthenticationHandoffOutcome(_Enum):
    SESSION_READY = "session_ready"
    RESTART_REQUIRED = "restart_required"
    SERVICE_UNAVAILABLE = "service_unavailable"
    PASSWORD_EVIDENCE_UNAVAILABLE = "password_evidence_unavailable"
    PASSWORD_VERIFICATION_UNAVAILABLE = "password_verification_unavailable"


@_dataclass(frozen=True, slots=True, repr=False)
class ApplicationSessionCredentialIntent:
    session_cookie_value: str = _field(repr=False)
    absolute_expires_at: _datetime = _field(repr=False)

    def __post_init__(self) -> None:
        if _parse_wire_token(self.session_cookie_value) is None:
            raise ValueError(_RESULT_ERROR)
        object.__setattr__(
            self,
            "absolute_expires_at",
            _utc(self.absolute_expires_at, message=_RESULT_ERROR),
        )

    def __repr__(self) -> str:
        return "<ApplicationSessionCredentialIntent redacted>"


@_dataclass(frozen=True, slots=True, repr=False)
class OidcAuthenticationHandoffRequest:
    callback_handoff: _OidcCallbackHandoffMaterial = _field(repr=False)
    client_metadata: _SafeBrowserClientMetadata = _field(repr=False)

    def __post_init__(self) -> None:
        if (
            type(self.callback_handoff) is not _OidcCallbackHandoffMaterial
            or type(self.client_metadata) is not _SafeBrowserClientMetadata
        ):
            raise ValueError(_INPUT_ERROR)

    def __repr__(self) -> str:
        return "<OidcAuthenticationHandoffRequest redacted>"


@_dataclass(frozen=True, slots=True, repr=False)
class OidcAuthenticationHandoffResult:
    outcome: OidcAuthenticationHandoffOutcome = _field(repr=False)
    session_credential_intent: ApplicationSessionCredentialIntent | None = _field(
        repr=False
    )
    return_destination: str | None = _field(repr=False)

    def __post_init__(self) -> None:
        session_ready = (
            type(self.outcome) is OidcAuthenticationHandoffOutcome
            and self.outcome is OidcAuthenticationHandoffOutcome.SESSION_READY
            and type(self.session_credential_intent)
            is ApplicationSessionCredentialIntent
            and _valid_destination(self.return_destination)
        )
        restart_required = (
            type(self.outcome) is OidcAuthenticationHandoffOutcome
            and self.outcome
            in {
                OidcAuthenticationHandoffOutcome.RESTART_REQUIRED,
                OidcAuthenticationHandoffOutcome.SERVICE_UNAVAILABLE,
                OidcAuthenticationHandoffOutcome.PASSWORD_EVIDENCE_UNAVAILABLE,
                OidcAuthenticationHandoffOutcome.PASSWORD_VERIFICATION_UNAVAILABLE,
            }
            and self.session_credential_intent is None
            and self.return_destination is None
        )
        if not (session_ready or restart_required):
            raise ValueError(_RESULT_ERROR)

    def __repr__(self) -> str:
        return "<OidcAuthenticationHandoffResult redacted>"


@_dataclass(frozen=True, slots=True, repr=False)
class _ResolvedBinding:
    external_identity_id: _UUID
    user_id: _UUID


@_dataclass(frozen=True, slots=True, repr=False)
class _IssuedTokenMaterial:
    wire_token: str = _field(repr=False)
    session_digest: bytes = _field(repr=False)


@_dataclass(frozen=True, slots=True, repr=False)
class _ActivationPrepared:
    request: _ActivationRequest
    expected_user_id: _UUID
    expected_external_identity_id: _UUID
    expected_session_id: _UUID


@_dataclass(frozen=True, slots=True, repr=False)
class _SignInPrepared:
    request: _ExistingBindingSignInSessionRequest
    expected_user_id: _UUID
    expected_external_identity_id: _UUID
    expected_session_id: _UUID


@_dataclass(frozen=True, slots=True, repr=False)
class _MutationValidation:
    outcome: _Literal["success", "binding_ready", "unavailable", "malformed"]
    absolute_expires_at: _datetime | None


def _restart_result(*, unavailable: bool = False) -> OidcAuthenticationHandoffResult:
    return OidcAuthenticationHandoffResult(
        OidcAuthenticationHandoffOutcome.SERVICE_UNAVAILABLE
        if unavailable
        else OidcAuthenticationHandoffOutcome.RESTART_REQUIRED,
        None,
        None,
    )


def _password_failure(
    error: _PasswordRevalidationUnavailable,
) -> OidcAuthenticationHandoffResult:
    return OidcAuthenticationHandoffResult(
        OidcAuthenticationHandoffOutcome.PASSWORD_EVIDENCE_UNAVAILABLE
        if isinstance(error, _PasswordEvidenceUnavailable)
        else OidcAuthenticationHandoffOutcome.PASSWORD_VERIFICATION_UNAVAILABLE,
        None,
        None,
    )


def _validate_public_request(value: object) -> None:
    if type(value) is not OidcAuthenticationHandoffRequest:
        raise ValueError(_INPUT_ERROR)
    handoff = value.callback_handoff
    metadata = value.client_metadata
    if (
        type(handoff) is not _OidcCallbackHandoffMaterial
        or type(handoff.authorization_attempt_id) is not _UUID
        or type(handoff.intent) is not str
        or handoff.intent not in _INTENTS
        or type(handoff.identity) is not _OidcTransactionBoundIdentity
        or not _valid_destination(handoff.return_destination)
        or type(handoff.correlation_id) is not _UUID
        or type(metadata) is not _SafeBrowserClientMetadata
    ):
        raise ValueError(_INPUT_ERROR)
    identity = handoff.identity
    if (
        not _valid_issuer(identity.issuer)
        or not _valid_subject(identity.subject)
        or not _valid_raw_email(identity.raw_verified_email)
    ):
        raise ValueError(_INPUT_ERROR)
    if metadata.browser_family is not None and (
        type(metadata.browser_family) is not str
        or metadata.browser_family not in _BROWSER_FAMILIES
    ):
        raise ValueError(_INPUT_ERROR)
    if metadata.operating_system_family is not None and (
        type(metadata.operating_system_family) is not str
        or metadata.operating_system_family not in _OPERATING_SYSTEM_FAMILIES
    ):
        raise ValueError(_INPUT_ERROR)


def _validate_projection(value: object) -> _ResolvedBinding | None:
    if value is None:
        return None
    if (
        type(value) is not _PreAuthExternalIdentityProjection
        or type(value.external_identity_id) is not _UUID
        or type(value.user_id) is not _UUID
        or type(value.user_role) is not str
        or value.user_role not in _USER_ROLES
        or type(value.user_status) is not str
        or value.user_status not in _USER_STATUSES
    ):
        raise ValueError(_INPUT_ERROR)
    _utc(value.user_updated_at, message=_INPUT_ERROR)
    if value.user_status == "deleted":
        _utc(value.user_deleted_at, message=_INPUT_ERROR)
    elif value.user_deleted_at is not None:
        raise ValueError(_INPUT_ERROR)
    return _ResolvedBinding(value.external_identity_id, value.user_id)


def _validate_metadata_mapping(value: object) -> _MappingProxyType[str, str]:
    if type(value) is not _MappingProxyType:
        raise ValueError(_INPUT_ERROR)
    copied = dict(value)
    if (
        any(
            type(key) is not str or type(item) is not str
            for key, item in copied.items()
        )
        or not set(copied).issubset(
            {"client_kind", "browser_family", "operating_system_family"}
        )
        or copied.get("client_kind") != "browser"
    ):
        raise ValueError(_INPUT_ERROR)
    browser = copied.get("browser_family")
    operating_system = copied.get("operating_system_family")
    if browser is not None and browser not in _BROWSER_FAMILIES:
        raise ValueError(_INPUT_ERROR)
    if operating_system is not None and operating_system not in (
        _OPERATING_SYSTEM_FAMILIES
    ):
        raise ValueError(_INPUT_ERROR)
    return value


def _validate_issued_token(value: object) -> _IssuedTokenMaterial:
    if type(value) is not _IssuedApplicationSessionToken:
        raise ValueError(_INPUT_ERROR)
    parsed = _parse_wire_token(value.wire_token)
    if (
        parsed is None
        or type(value.key_id) is not str
        or parsed[0] != value.key_id
        or type(value.raw_session_bytes) is not bytes
        or len(value.raw_session_bytes) != 32
        or not _hmac.compare_digest(parsed[1], value.raw_session_bytes)
    ):
        raise ValueError(_INPUT_ERROR)
    digest = _copy_digest(value.session_digest)
    return _IssuedTokenMaterial(value.wire_token, digest)


def _next_uuid(factory: _Callable[[], _UUID]) -> _UUID:
    value = factory()
    if type(value) is not _UUID:
        raise ValueError(_INPUT_ERROR)
    return value


def _prepare_activation(
    *,
    handoff: _OidcCallbackHandoffMaterial,
    normalized_email: _NormalizedVerifiedEmail,
    metadata: _MappingProxyType[str, str],
    observed_at: _datetime,
    epoch: _AuthMutationHmacEpochRecord,
    token: _IssuedTokenMaterial,
    uuid_factory: _Callable[[], _UUID],
) -> _ActivationPrepared:
    user_id = _next_uuid(uuid_factory)
    external_identity_id = _next_uuid(uuid_factory)
    session_id = _next_uuid(uuid_factory)
    self_registration_completed_event_id = _next_uuid(uuid_factory)
    account_activated_event_id = _next_uuid(uuid_factory)
    session_issued_event_id = _next_uuid(uuid_factory)
    self_registration_failed_event_id = _next_uuid(uuid_factory)

    identity_lock_key = _derive_identity_lock_key(
        epoch,
        issuer=handoff.identity.issuer,
        subject=handoff.identity.subject,
    )
    email_lock_key = _derive_normalized_email_lock_key(
        epoch,
        normalized_email=normalized_email,
    )
    session_lock_key = _derive_session_digest_lock_key(
        epoch,
        session_token_hash=token.session_digest,
    )
    replay_digest = _derive_activation_replay_digest(
        epoch,
        authorization_attempt_id=handoff.authorization_attempt_id,
        provider_subject=handoff.identity.subject,
        normalized_email=normalized_email,
        identity_lock_key=identity_lock_key,
        email_lock_key=email_lock_key,
        session_lock_key=session_lock_key,
        user_id=user_id,
        external_identity_id=external_identity_id,
        session_id=session_id,
        session_token_hash=token.session_digest,
        safe_client_metadata=metadata,
        observed_at=observed_at,
        self_registration_completed_event_id=self_registration_completed_event_id,
        account_activated_event_id=account_activated_event_id,
        session_issued_event_id=session_issued_event_id,
        self_registration_failed_event_id=self_registration_failed_event_id,
        correlation_id=handoff.correlation_id,
    )
    request = _ActivationRequest(
        authorization_attempt_id=handoff.authorization_attempt_id,
        provider_subject=handoff.identity.subject,
        normalized_email=normalized_email.normalized_email,
        identity_lock_key=identity_lock_key,
        email_lock_key=email_lock_key,
        session_lock_key=session_lock_key,
        user_id=user_id,
        external_identity_id=external_identity_id,
        session_id=session_id,
        session_token_hash=token.session_digest,
        activation_replay_digest=replay_digest,
        safe_client_metadata=metadata,
        observed_at=observed_at,
        self_registration_completed_event_id=self_registration_completed_event_id,
        account_activated_event_id=account_activated_event_id,
        session_issued_event_id=session_issued_event_id,
        self_registration_failed_event_id=self_registration_failed_event_id,
        correlation_id=handoff.correlation_id,
        verified_auth_time=handoff.identity.auth_time,
        verified_issued_at=handoff.identity.issued_at,
    )
    return _ActivationPrepared(request, user_id, external_identity_id, session_id)


def _prepare_sign_in(
    *,
    handoff: _OidcCallbackHandoffMaterial,
    binding: _ResolvedBinding | None,
    normalized_email: _NormalizedVerifiedEmail,
    metadata: _MappingProxyType[str, str],
    observed_at: _datetime,
    epoch: _AuthMutationHmacEpochRecord,
    token: _IssuedTokenMaterial,
    uuid_factory: _Callable[[], _UUID],
) -> _SignInPrepared:
    if binding is None:
        expected_external_identity_id = _next_uuid(uuid_factory)
        expected_user_id = _next_uuid(uuid_factory)
    else:
        expected_external_identity_id = binding.external_identity_id
        expected_user_id = binding.user_id
    session_id = _next_uuid(uuid_factory)
    login_succeeded_event_id = _next_uuid(uuid_factory)
    session_issued_event_id = _next_uuid(uuid_factory)
    terminal_event_id = _next_uuid(uuid_factory)

    identity_lock_key = _derive_identity_lock_key(
        epoch,
        issuer=handoff.identity.issuer,
        subject=handoff.identity.subject,
    )
    email_lock_key = _derive_normalized_email_lock_key(
        epoch,
        normalized_email=normalized_email,
    )
    user_session_set_lock_key = _derive_user_session_set_lock_key(
        epoch,
        user_id=expected_user_id,
    )
    session_digest_lock_key = _derive_session_digest_lock_key(
        epoch,
        session_token_hash=token.session_digest,
    )
    replay_digest = _derive_sign_in_replay_digest(
        epoch,
        authorization_attempt_id=handoff.authorization_attempt_id,
        provider_issuer=handoff.identity.issuer,
        provider_subject=handoff.identity.subject,
        normalized_email=normalized_email,
        identity_lock_key=identity_lock_key,
        email_lock_key=email_lock_key,
        user_session_set_lock_key=user_session_set_lock_key,
        session_digest_lock_key=session_digest_lock_key,
        expected_external_identity_id=expected_external_identity_id,
        expected_user_id=expected_user_id,
        session_id=session_id,
        session_token_hash=token.session_digest,
        safe_client_metadata=metadata,
        observed_at=observed_at,
        login_succeeded_event_id=login_succeeded_event_id,
        session_issued_event_id=session_issued_event_id,
        terminal_event_id=terminal_event_id,
        correlation_id=handoff.correlation_id,
    )
    device_mode: _Literal["start", "continue"] | None = None
    if handoff.return_destination == "research_device":
        device_mode = "start"
    elif handoff.return_destination == "administration_device":
        device_mode = "continue"
    request = _ExistingBindingSignInSessionRequest(
        authorization_attempt_id=handoff.authorization_attempt_id,
        provider_subject=handoff.identity.subject,
        normalized_email=normalized_email.normalized_email,
        identity_lock_key=identity_lock_key,
        email_lock_key=email_lock_key,
        user_session_set_lock_key=user_session_set_lock_key,
        session_digest_lock_key=session_digest_lock_key,
        expected_external_identity_id=expected_external_identity_id,
        expected_user_id=expected_user_id,
        session_id=session_id,
        session_token_hash=token.session_digest,
        sign_in_replay_digest=replay_digest,
        safe_client_metadata=metadata,
        observed_at=observed_at,
        login_succeeded_event_id=login_succeeded_event_id,
        session_issued_event_id=session_issued_event_id,
        terminal_event_id=terminal_event_id,
        correlation_id=handoff.correlation_id,
        verified_auth_time=handoff.identity.auth_time,
        verified_issued_at=handoff.identity.issued_at,
        device_session_mode=device_mode,
    )
    return _SignInPrepared(
        request,
        expected_user_id,
        expected_external_identity_id,
        session_id,
    )


def _result_time(value: object) -> _datetime | None:
    try:
        return _utc(value, message=_INPUT_ERROR)
    except Exception:
        return None


def _expected_expiries(
    observed_at: _datetime,
    *,
    policy_applied: bool = False,
    verified_auth_time: int | None = None,
    policy_version: str = "r5-fresh-auth-300-v1",
) -> tuple[_datetime, _datetime] | None:
    try:
        idle = observed_at + _IDLE_LIFETIME
        absolute = observed_at + _ABSOLUTE_LIFETIME
        if policy_applied:
            if type(verified_auth_time) is not int:
                return None
            from game_market_intel.authentication.research_session_policy import (
                issuance_deadlines,
            )

            idle, absolute = issuance_deadlines(
                policy_version, observed_at, verified_auth_time
            )
        return idle, absolute
    except (OverflowError, ValueError):
        return None


def _validate_activation_result(
    value: object,
    prepared: _ActivationPrepared,
    *,
    authorization_attempt_id: _UUID,
    observed_at: _datetime,
) -> _MutationValidation:
    if (
        type(value) is not _ActivationResult
        or type(value.outcome) is not str
        or type(value.replayed) is not bool
    ):
        return _MutationValidation("malformed", None)
    if value.outcome == "unavailable":
        empty = (
            value.authorization_attempt_id,
            value.user_id,
            value.external_identity_id,
            value.session_id,
            value.activated_at,
            value.session_created_at,
            value.idle_expires_at,
            value.absolute_expires_at,
        )
        return _MutationValidation(
            "unavailable" if all(item is None for item in empty) else "malformed",
            None,
        )
    if value.outcome == "binding_ready":
        valid_binding = (
            value.authorization_attempt_id == authorization_attempt_id
            and value.user_id == prepared.expected_user_id
            and value.external_identity_id == prepared.expected_external_identity_id
            and _result_time(value.activated_at) == observed_at
            and value.session_id is None
            and value.session_created_at is None
            and value.idle_expires_at is None
            and value.absolute_expires_at is None
            and not value.replayed
            and not value.password_policy_applied
        )
        return _MutationValidation(
            "binding_ready" if valid_binding else "malformed", None
        )
    if value.outcome != "activated" or value.session_policy_version == _DEVICE_POLICY:
        return _MutationValidation("malformed", None)
    session_issued_at = observed_at
    if value.session_policy_version in _RESEARCH_POLICIES:
        created = _result_time(value.session_created_at)
        if (
            not value.password_policy_applied
            or created is None
            or created < observed_at
        ):
            return _MutationValidation("malformed", None)
        session_issued_at = created
    expected_expiries = _expected_expiries(
        session_issued_at,
        policy_applied=value.password_policy_applied,
        verified_auth_time=prepared.request.verified_auth_time,
        policy_version=value.session_policy_version,
    )
    if expected_expiries is None:
        return _MutationValidation("malformed", None)
    idle_expiry, absolute_expiry = expected_expiries
    identifiers_match = (
        type(value.authorization_attempt_id) is _UUID
        and value.authorization_attempt_id == authorization_attempt_id
        and type(value.user_id) is _UUID
        and value.user_id == prepared.expected_user_id
        and type(value.external_identity_id) is _UUID
        and value.external_identity_id == prepared.expected_external_identity_id
        and type(value.session_id) is _UUID
        and value.session_id == prepared.expected_session_id
    )
    timestamps_match = (
        _result_time(value.activated_at) == observed_at
        and _result_time(value.session_created_at) == session_issued_at
        and _result_time(value.idle_expires_at) == idle_expiry
        and _result_time(value.absolute_expires_at) == absolute_expiry
    )
    if not identifiers_match or not timestamps_match:
        return _MutationValidation("malformed", None)
    return _MutationValidation("success", absolute_expiry)


def _validate_sign_in_result(
    value: object,
    prepared: _SignInPrepared,
    *,
    authorization_attempt_id: _UUID,
    observed_at: _datetime,
) -> _MutationValidation:
    if (
        type(value) is not _ExistingBindingSignInSessionResult
        or type(value.outcome) is not str
        or type(value.replayed) is not bool
    ):
        return _MutationValidation("malformed", None)
    if value.outcome == "unavailable":
        empty = (
            value.authorization_attempt_id,
            value.user_id,
            value.external_identity_id,
            value.session_id,
            value.signed_in_at,
            value.session_created_at,
            value.idle_expires_at,
            value.absolute_expires_at,
        )
        return _MutationValidation(
            "unavailable" if all(item is None for item in empty) else "malformed",
            None,
        )
    if value.outcome != "issued" or (
        (prepared.request.device_session_mode is not None)
        != (value.session_policy_version == _DEVICE_POLICY)
    ):
        return _MutationValidation("malformed", None)
    session_issued_at = observed_at
    if value.session_policy_version in _RESEARCH_POLICIES:
        created = _result_time(value.session_created_at)
        if (
            not value.password_policy_applied
            or created is None
            or created < observed_at
        ):
            return _MutationValidation("malformed", None)
        session_issued_at = created
    expected_expiries = _expected_expiries(
        session_issued_at,
        policy_applied=value.password_policy_applied,
        verified_auth_time=prepared.request.verified_auth_time,
        policy_version=value.session_policy_version,
    )
    if expected_expiries is None:
        return _MutationValidation("malformed", None)
    idle_expiry, absolute_expiry = expected_expiries
    if prepared.request.device_session_mode == "continue":
        # Issuance and management confirmation both verify the prior deadline.
        inherited = _result_time(value.absolute_expires_at)
        if inherited is None or not session_issued_at < inherited <= absolute_expiry:
            return _MutationValidation("malformed", None)
        idle_expiry = absolute_expiry = inherited
    identifiers_match = (
        type(value.authorization_attempt_id) is _UUID
        and value.authorization_attempt_id == authorization_attempt_id
        and type(value.user_id) is _UUID
        and value.user_id == prepared.expected_user_id
        and type(value.external_identity_id) is _UUID
        and value.external_identity_id == prepared.expected_external_identity_id
        and type(value.session_id) is _UUID
        and value.session_id == prepared.expected_session_id
    )
    timestamps_match = (
        _result_time(value.signed_in_at) == observed_at
        and _result_time(value.session_created_at) == session_issued_at
        and _result_time(value.idle_expires_at) == idle_expiry
        and _result_time(value.absolute_expires_at) == absolute_expiry
    )
    if not identifiers_match or not timestamps_match:
        return _MutationValidation("malformed", None)
    return _MutationValidation("success", absolute_expiry)


class OidcAuthenticationHandoffService:
    """Complete one validated Runtime-3 handoff through one AuthDB-2 mutation."""

    __slots__ = (
        "_auth_mutation_hmac_keyring",
        "_auth_uow_factory",
        "_pre_auth_uow_factory",
        "_session_token_codec",
        "_uuid_factory",
        "_wall_clock",
    )

    def __init__(
        self,
        *,
        pre_auth_uow_factory: _Callable[[], _PreAuthPersistenceUnitOfWork],
        auth_uow_factory: _Callable[[], _AuthPersistenceUnitOfWork],
        session_token_codec: _ApplicationSessionTokenCodec,
        auth_mutation_hmac_keyring: _AuthMutationHmacKeyring,
        wall_clock: _Callable[[], _datetime],
        uuid_factory: _Callable[[], _UUID],
    ) -> None:
        if (
            not _valid_sync_callable(pre_auth_uow_factory)
            or not _valid_sync_callable(auth_uow_factory)
            or type(session_token_codec) is not _ApplicationSessionTokenCodec
            or type(auth_mutation_hmac_keyring) is not _AuthMutationHmacKeyring
            or not _valid_sync_callable(wall_clock)
            or not _valid_sync_callable(uuid_factory)
        ):
            raise ValueError(_DEPENDENCY_ERROR)
        self._pre_auth_uow_factory = pre_auth_uow_factory
        self._auth_uow_factory = auth_uow_factory
        self._session_token_codec = session_token_codec
        self._auth_mutation_hmac_keyring = auth_mutation_hmac_keyring
        self._wall_clock = wall_clock
        self._uuid_factory = uuid_factory

    def __repr__(self) -> str:
        return "OidcAuthenticationHandoffService()"

    def complete_handoff(
        self,
        request: OidcAuthenticationHandoffRequest,
    ) -> OidcAuthenticationHandoffResult:
        _validate_public_request(request)
        handoff = request.callback_handoff

        try:
            normalized_email = _normalize_verified_email(
                handoff.identity.raw_verified_email
            )
        except ValueError:
            return _restart_result()
        except Exception:
            return _restart_result(unavailable=True)
        if type(normalized_email) is not _NormalizedVerifiedEmail:
            return _restart_result(unavailable=True)

        try:
            with self._pre_auth_uow_factory() as pre_auth_uow:
                resolver = pre_auth_uow.resolver
                projection = resolver.resolve_external_identity(
                    handoff.identity.issuer,
                    handoff.identity.subject,
                )
                binding = _validate_projection(projection)
        except Exception:
            return _restart_result(unavailable=True)
        if (handoff.intent == "sign_in" and binding is None) or (
            projection is not None and projection.user_status != "active"
        ):
            # Do not spend independent provider budget on a known-ineligible owner.
            # Concurrent changes still belong to the guarded database operation.
            return _restart_result()

        try:
            metadata = _validate_metadata_mapping(
                _safe_browser_client_metadata_mapping(request.client_metadata)
            )
            observed_at = _utc(self._wall_clock(), message=_INPUT_ERROR)
            epoch = self._auth_mutation_hmac_keyring._select_epoch(observed_at)
            if type(epoch) is not _AuthMutationHmacEpochRecord:
                raise ValueError(_INPUT_ERROR)
            token = _validate_issued_token(self._session_token_codec.issue())
            if handoff.intent == "sign_up":
                prepared: _ActivationPrepared | _SignInPrepared = _prepare_activation(
                    handoff=handoff,
                    normalized_email=normalized_email,
                    metadata=metadata,
                    observed_at=observed_at,
                    epoch=epoch,
                    token=token,
                    uuid_factory=self._uuid_factory,
                )
            else:
                prepared = _prepare_sign_in(
                    handoff=handoff,
                    binding=binding,
                    normalized_email=normalized_email,
                    metadata=metadata,
                    observed_at=observed_at,
                    epoch=epoch,
                    token=token,
                    uuid_factory=self._uuid_factory,
                )
        except Exception:
            return _restart_result(unavailable=True)

        from game_market_intel.authentication.business_session import (
            SessionAuthorizationRequired,
        )

        validation: _MutationValidation | None = None
        try:
            with self._auth_uow_factory() as auth_uow:
                gateway = auth_uow.gateway
                if type(prepared) is _ActivationPrepared:
                    activation_result = (
                        gateway.activate_verified_self_registered_account(
                            prepared.request
                        )
                    )
                    validation = _validate_activation_result(
                        activation_result,
                        prepared,
                        authorization_attempt_id=handoff.authorization_attempt_id,
                        observed_at=observed_at,
                    )
                else:
                    assert type(prepared) is _SignInPrepared
                    sign_in_result = (
                        gateway.sign_in_existing_binding_and_issue_application_session(
                            prepared.request
                        )
                    )
                    validation = _validate_sign_in_result(
                        sign_in_result,
                        prepared,
                        authorization_attempt_id=handoff.authorization_attempt_id,
                        observed_at=observed_at,
                    )
                if validation.outcome == "malformed":
                    auth_uow.rollback()
                else:
                    auth_uow.commit()
        except SessionAuthorizationRequired:
            return _restart_result()
        except _PasswordRevalidationUnavailable as error:
            return _password_failure(error)
        except Exception:
            return _restart_result(unavailable=True)

        if validation is not None and validation.outcome == "binding_ready":
            if type(prepared) is not _ActivationPrepared:
                return _restart_result(unavailable=True)
            from game_market_intel.authentication.password_revalidation_scope import (
                completing_first_binding,
            )

            try:
                with (
                    completing_first_binding(prepared.expected_user_id),
                    self._auth_uow_factory() as completion_uow,
                ):
                    gateway = completion_uow.gateway
                    completed = gateway.activate_verified_self_registered_account(
                        prepared.request
                    )
                    validation = _validate_activation_result(
                        completed,
                        prepared,
                        authorization_attempt_id=handoff.authorization_attempt_id,
                        observed_at=observed_at,
                    )
                    if validation.outcome in {"malformed", "binding_ready"}:
                        completion_uow.rollback()
                        return _restart_result(unavailable=True)
                    completion_uow.commit()
            except SessionAuthorizationRequired:
                return _restart_result()
            except _PasswordRevalidationUnavailable as error:
                return _password_failure(error)
            except Exception:
                return _restart_result(unavailable=True)

        if validation is not None and validation.outcome == "unavailable":
            return _restart_result()
        if (
            validation is None
            or validation.outcome != "success"
            or validation.absolute_expires_at is None
        ):
            return _restart_result(unavailable=True)
        try:
            credential = ApplicationSessionCredentialIntent(
                session_cookie_value=token.wire_token,
                absolute_expires_at=validation.absolute_expires_at,
            )
            return OidcAuthenticationHandoffResult(
                OidcAuthenticationHandoffOutcome.SESSION_READY,
                credential,
                handoff.return_destination,
            )
        except Exception:
            return _restart_result(unavailable=True)
