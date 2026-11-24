"""Provider-neutral authentication persistence contracts and bounded projections."""

from __future__ import annotations

import json
import math
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import MappingProxyType, TracebackType
from typing import Literal, Protocol, Self
from uuid import UUID

type OidcAuthorizationIntent = Literal["sign_in", "sign_up", "operator_step_up"]
type OidcAuthorizationFailureCategory = Literal[
    "callback_rejected",
    "provider_unavailable",
    "provider_rejected",
    "token_validation_failed",
    "sealed_verifier_unavailable",
]
type OidcAuthorizationConsumeOutcome = Literal["consumed", "unavailable"]
type OidcAuthorizationFailureOutcome = Literal["failed", "unavailable"]
type VerifiedSelfRegistrationActivationOutcome = Literal[
    "activated", "binding_ready", "unavailable"
]
type ExistingBindingSignInSessionOutcome = Literal["issued", "unavailable"]
type CurrentApplicationSessionTouchOutcome = Literal["available", "unavailable"]
type CurrentApplicationSessionRevocationOutcome = Literal["revoked", "unavailable"]
type ApplicationSessionRotationOutcome = Literal["rotated", "unavailable"]
type OtherApplicationSessionRevocationOutcome = Literal["revoked", "unavailable"]
type AllApplicationSessionsRevocationOutcome = Literal["revoked", "unavailable"]
type _JsonSafeScalar = str | int | float | bool | None

_SIGNED_BIGINT_MIN = -(2**63)
_SIGNED_BIGINT_MAX = 2**63 - 1
_CLIENT_METADATA_KEYS = frozenset(
    {"client_kind", "browser_family", "operating_system_family"}
)
_BROWSER_FAMILIES = frozenset({"chrome", "edge", "firefox", "safari", "other"})
_OPERATING_SYSTEM_FAMILIES = frozenset(
    {"windows", "macos", "linux", "ios", "android", "other"}
)


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Auth persistence timestamps must be timezone-aware.")
    return value.astimezone(UTC)


def _optional_utc(value: datetime | None) -> datetime | None:
    return None if value is None else _utc(value)


def _copy_bytes(value: bytes) -> bytes:
    return memoryview(value).tobytes()


def _optional_copy_bytes(value: bytes | None) -> bytes | None:
    return None if value is None else _copy_bytes(value)


def _uuid(value: UUID) -> UUID:
    if not isinstance(value, UUID):
        raise ValueError("Auth persistence identifier is invalid.")
    return value


def _bounded_text(value: str, *, minimum: int, maximum: int) -> str:
    if type(value) is not str or value != value.strip():
        raise ValueError("Auth persistence text is invalid.")
    try:
        byte_length = len(value.encode("utf-8"))
    except UnicodeEncodeError:
        raise ValueError("Auth persistence text is invalid.") from None
    if not minimum <= byte_length <= maximum or any(
        unicodedata.category(character) == "Cc" for character in value
    ):
        raise ValueError("Auth persistence text is invalid.")
    return value


def _normalized_email(value: str) -> str:
    normalized = _bounded_text(value, minimum=3, maximum=320)
    if normalized.count("@") != 1:
        raise ValueError("Normalized email is invalid.")
    local, domain = normalized.split("@")
    if (
        not local
        or not domain
        or domain.startswith(".")
        or domain.endswith(".")
        or ".." in domain
        or any(
            character not in "abcdefghijklmnopqrstuvwxyz0123456789.-"
            for character in domain
        )
    ):
        raise ValueError("Normalized email is invalid.")
    return normalized


def _signed_bigint(value: int) -> int:
    if type(value) is not int or not _SIGNED_BIGINT_MIN <= value <= _SIGNED_BIGINT_MAX:
        raise ValueError("Auth persistence lock key is invalid.")
    return value


def _exact_bytes(value: bytes, length: int) -> bytes:
    if type(value) is not bytes or len(value) != length:
        raise ValueError("Auth persistence opaque bytes are invalid.")
    return _copy_bytes(value)


def _safe_client_metadata(
    value: Mapping[str, _JsonSafeScalar],
) -> Mapping[str, _JsonSafeScalar]:
    if not isinstance(value, Mapping):
        raise ValueError("Safe client metadata is invalid.")
    copied: dict[str, _JsonSafeScalar] = {}
    for key, item in value.items():
        if type(key) is not str or key not in _CLIENT_METADATA_KEYS:
            raise ValueError("Safe client metadata is invalid.")
        if isinstance(item, (Mapping, list, tuple, set)):
            raise ValueError("Safe client metadata is invalid.")
        if type(item) is float and not math.isfinite(item):
            raise ValueError("Safe client metadata is invalid.")
        copied[key] = item
    if copied.get("client_kind") != "browser":
        raise ValueError("Safe client metadata is invalid.")
    browser = copied.get("browser_family")
    if browser is not None and (
        type(browser) is not str or browser not in _BROWSER_FAMILIES
    ):
        raise ValueError("Safe client metadata is invalid.")
    operating_system = copied.get("operating_system_family")
    if operating_system is not None and (
        type(operating_system) is not str
        or operating_system not in _OPERATING_SYSTEM_FAMILIES
    ):
        raise ValueError("Safe client metadata is invalid.")
    try:
        encoded = json.dumps(
            copied,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError):
        raise ValueError("Safe client metadata is invalid.") from None
    if len(encoded) > 512:
        raise ValueError("Safe client metadata is invalid.")
    return MappingProxyType(copied)


@dataclass(frozen=True, slots=True)
class VerifiedSelfRegistrationActivationRequest:
    """Validated opaque inputs for one absent-binding activation transaction."""

    authorization_attempt_id: UUID = field(repr=False)
    provider_subject: str = field(repr=False)
    normalized_email: str = field(repr=False)
    identity_lock_key: int = field(repr=False)
    email_lock_key: int = field(repr=False)
    session_lock_key: int = field(repr=False)
    user_id: UUID = field(repr=False)
    external_identity_id: UUID = field(repr=False)
    session_id: UUID = field(repr=False)
    session_token_hash: bytes = field(repr=False)
    activation_replay_digest: bytes = field(repr=False)
    safe_client_metadata: Mapping[str, _JsonSafeScalar] = field(repr=False)
    observed_at: datetime = field(repr=False)
    self_registration_completed_event_id: UUID = field(repr=False)
    account_activated_event_id: UUID = field(repr=False)
    session_issued_event_id: UUID = field(repr=False)
    self_registration_failed_event_id: UUID = field(repr=False)
    correlation_id: UUID = field(repr=False)
    verified_auth_time: int | None = field(default=None, repr=False)
    verified_issued_at: int | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        for value in (self.verified_auth_time, self.verified_issued_at):
            if value is not None and (
                type(value) is not int or not 0 <= value <= 253402300799
            ):
                raise ValueError("Verified authentication time is invalid.")
        for name in (
            "authorization_attempt_id",
            "user_id",
            "external_identity_id",
            "session_id",
            "self_registration_completed_event_id",
            "account_activated_event_id",
            "session_issued_event_id",
            "self_registration_failed_event_id",
            "correlation_id",
        ):
            object.__setattr__(self, name, _uuid(getattr(self, name)))
        object.__setattr__(
            self,
            "provider_subject",
            _bounded_text(self.provider_subject, minimum=1, maximum=512),
        )
        object.__setattr__(
            self, "normalized_email", _normalized_email(self.normalized_email)
        )
        for name in ("identity_lock_key", "email_lock_key", "session_lock_key"):
            object.__setattr__(self, name, _signed_bigint(getattr(self, name)))
        object.__setattr__(
            self, "session_token_hash", _exact_bytes(self.session_token_hash, 32)
        )
        object.__setattr__(
            self,
            "activation_replay_digest",
            _exact_bytes(self.activation_replay_digest, 32),
        )
        object.__setattr__(
            self,
            "safe_client_metadata",
            _safe_client_metadata(self.safe_client_metadata),
        )
        object.__setattr__(self, "observed_at", _utc(self.observed_at))


@dataclass(frozen=True, slots=True)
class VerifiedSelfRegistrationActivationResult:
    """Bounded activation success or generic unavailable projection."""

    outcome: VerifiedSelfRegistrationActivationOutcome
    authorization_attempt_id: UUID | None = field(repr=False)
    user_id: UUID | None = field(repr=False)
    external_identity_id: UUID | None = field(repr=False)
    session_id: UUID | None = field(repr=False)
    activated_at: datetime | None
    session_created_at: datetime | None
    idle_expires_at: datetime | None
    absolute_expires_at: datetime | None
    replayed: bool
    password_policy_applied: bool = False
    session_policy_version: str = "r5-fresh-auth-300-v1"

    def __post_init__(self) -> None:
        from game_market_intel.authentication.research_session_policy import POLICIES

        if (
            type(self.replayed) is not bool
            or type(self.password_policy_applied) is not bool
            or self.session_policy_version not in POLICIES
        ):
            raise ValueError("Activation replay state is invalid.")
        identifiers = (
            self.authorization_attempt_id,
            self.user_id,
            self.external_identity_id,
            self.session_id,
        )
        timestamps = (
            self.activated_at,
            self.session_created_at,
            self.idle_expires_at,
            self.absolute_expires_at,
        )
        if self.outcome == "activated":
            if any(value is None for value in identifiers + timestamps):
                raise ValueError("Activated result must be complete.")
            for value in identifiers:
                _uuid(value)  # type: ignore[arg-type]
            for name in (
                "activated_at",
                "session_created_at",
                "idle_expires_at",
                "absolute_expires_at",
            ):
                object.__setattr__(self, name, _utc(getattr(self, name)))
        elif self.outcome == "binding_ready":
            for value in identifiers[:3]:
                if value is None:
                    raise ValueError("First binding identity must be complete.")
                _uuid(value)
            if (
                self.activated_at is None
                or self.session_id is not None
                or any(value is not None for value in timestamps[1:])
                or self.replayed
                or self.password_policy_applied
            ):
                raise ValueError("First binding cannot publish a session.")
            object.__setattr__(self, "activated_at", _utc(self.activated_at))
        elif self.outcome == "unavailable":
            if any(value is not None for value in identifiers + timestamps):
                raise ValueError("Unavailable activation result must be empty.")
        else:
            raise ValueError("Activation outcome is invalid.")


@dataclass(frozen=True, slots=True)
class ExistingBindingSignInSessionRequest:
    """Validated opaque inputs for one existing-binding sign-in transaction."""

    authorization_attempt_id: UUID = field(repr=False)
    provider_subject: str = field(repr=False)
    normalized_email: str = field(repr=False)
    identity_lock_key: int = field(repr=False)
    email_lock_key: int = field(repr=False)
    user_session_set_lock_key: int = field(repr=False)
    session_digest_lock_key: int = field(repr=False)
    expected_external_identity_id: UUID = field(repr=False)
    expected_user_id: UUID = field(repr=False)
    session_id: UUID = field(repr=False)
    session_token_hash: bytes = field(repr=False)
    sign_in_replay_digest: bytes = field(repr=False)
    safe_client_metadata: Mapping[str, _JsonSafeScalar] = field(repr=False)
    observed_at: datetime = field(repr=False)
    login_succeeded_event_id: UUID = field(repr=False)
    session_issued_event_id: UUID = field(repr=False)
    terminal_event_id: UUID = field(repr=False)
    correlation_id: UUID = field(repr=False)
    verified_auth_time: int | None = field(default=None, repr=False)
    verified_issued_at: int | None = field(default=None, repr=False)
    device_session_mode: Literal["start", "continue"] | None = field(
        default=None, repr=False
    )

    def __post_init__(self) -> None:
        if self.device_session_mode not in (None, "start", "continue"):
            raise ValueError("Device session choice is invalid.")
        for value in (self.verified_auth_time, self.verified_issued_at):
            if value is not None and (
                type(value) is not int or not 0 <= value <= 253402300799
            ):
                raise ValueError("Verified authentication time is invalid.")
        for name in (
            "authorization_attempt_id",
            "expected_external_identity_id",
            "expected_user_id",
            "session_id",
            "login_succeeded_event_id",
            "session_issued_event_id",
            "terminal_event_id",
            "correlation_id",
        ):
            object.__setattr__(self, name, _uuid(getattr(self, name)))
        object.__setattr__(
            self,
            "provider_subject",
            _bounded_text(self.provider_subject, minimum=1, maximum=512),
        )
        object.__setattr__(
            self, "normalized_email", _normalized_email(self.normalized_email)
        )
        for name in (
            "identity_lock_key",
            "email_lock_key",
            "user_session_set_lock_key",
            "session_digest_lock_key",
        ):
            object.__setattr__(self, name, _signed_bigint(getattr(self, name)))
        object.__setattr__(
            self, "session_token_hash", _exact_bytes(self.session_token_hash, 32)
        )
        object.__setattr__(
            self,
            "sign_in_replay_digest",
            _exact_bytes(self.sign_in_replay_digest, 32),
        )
        object.__setattr__(
            self,
            "safe_client_metadata",
            _safe_client_metadata(self.safe_client_metadata),
        )
        object.__setattr__(self, "observed_at", _utc(self.observed_at))


@dataclass(frozen=True, slots=True)
class ExistingBindingSignInSessionResult:
    """Bounded existing-binding sign-in result or generic unavailable result."""

    outcome: ExistingBindingSignInSessionOutcome
    authorization_attempt_id: UUID | None = field(repr=False)
    user_id: UUID | None = field(repr=False)
    external_identity_id: UUID | None = field(repr=False)
    session_id: UUID | None = field(repr=False)
    signed_in_at: datetime | None
    session_created_at: datetime | None
    idle_expires_at: datetime | None
    absolute_expires_at: datetime | None
    replayed: bool
    password_policy_applied: bool = False
    session_policy_version: str = "r5-fresh-auth-300-v1"

    def __post_init__(self) -> None:
        from game_market_intel.authentication.research_session_policy import POLICIES

        if (
            type(self.replayed) is not bool
            or type(self.password_policy_applied) is not bool
            or self.session_policy_version not in POLICIES
        ):
            raise ValueError("Sign-in replay state is invalid.")
        identifiers = (
            self.authorization_attempt_id,
            self.user_id,
            self.external_identity_id,
            self.session_id,
        )
        timestamps = (
            self.signed_in_at,
            self.session_created_at,
            self.idle_expires_at,
            self.absolute_expires_at,
        )
        if self.outcome == "issued":
            if any(value is None for value in identifiers + timestamps):
                raise ValueError("Issued sign-in result must be complete.")
            for value in identifiers:
                _uuid(value)  # type: ignore[arg-type]
            for name in (
                "signed_in_at",
                "session_created_at",
                "idle_expires_at",
                "absolute_expires_at",
            ):
                object.__setattr__(self, name, _utc(getattr(self, name)))
        elif self.outcome == "unavailable":
            if any(value is not None for value in identifiers + timestamps):
                raise ValueError("Unavailable sign-in result must be empty.")
        else:
            raise ValueError("Sign-in outcome is invalid.")


@dataclass(frozen=True, slots=True)
class CurrentApplicationSessionTouchRequest:
    """Validated opaque inputs for one current-session touch transaction."""

    expected_user_id: UUID = field(repr=False)
    current_session_id: UUID = field(repr=False)
    current_session_token_hash: bytes = field(repr=False)
    user_session_set_lock_key: int = field(repr=False)
    observed_at: datetime = field(repr=False)
    session_touched_event_id: UUID = field(repr=False)
    correlation_id: UUID = field(repr=False)
    business_activity: bool = False

    def __post_init__(self) -> None:
        if type(self.business_activity) is not bool:
            raise ValueError("Session activity is invalid.")
        for name in (
            "expected_user_id",
            "current_session_id",
            "session_touched_event_id",
            "correlation_id",
        ):
            object.__setattr__(self, name, _uuid(getattr(self, name)))
        object.__setattr__(
            self,
            "current_session_token_hash",
            _exact_bytes(self.current_session_token_hash, 32),
        )
        object.__setattr__(
            self,
            "user_session_set_lock_key",
            _signed_bigint(self.user_session_set_lock_key),
        )
        object.__setattr__(self, "observed_at", _utc(self.observed_at))


@dataclass(frozen=True, slots=True)
class CurrentApplicationSessionTouchResult:
    """Bounded current-session availability and persisted-touch projection."""

    outcome: CurrentApplicationSessionTouchOutcome
    user_id: UUID | None = field(repr=False)
    session_id: UUID | None = field(repr=False)
    last_seen_at: datetime | None
    idle_expires_at: datetime | None
    timestamps_updated: bool
    policy_version: str = "r5-fresh-auth-300-v1"
    database_checked_at: datetime | None = None

    def __post_init__(self) -> None:
        if type(self.timestamps_updated) is not bool:
            raise ValueError("Touch timestamp update state is invalid.")
        identifiers = (self.user_id, self.session_id)
        timestamps = (self.last_seen_at, self.idle_expires_at)
        if self.outcome == "available":
            if any(value is None for value in identifiers + timestamps):
                raise ValueError("Available touch result must be complete.")
            for value in identifiers:
                _uuid(value)  # type: ignore[arg-type]
            for name in ("last_seen_at", "idle_expires_at"):
                object.__setattr__(self, name, _utc(getattr(self, name)))
        elif self.outcome == "unavailable":
            if (
                any(value is not None for value in identifiers + timestamps)
                or self.timestamps_updated
            ):
                raise ValueError("Unavailable touch result must be empty.")
        else:
            raise ValueError("Touch outcome is invalid.")


@dataclass(frozen=True, slots=True)
class CurrentApplicationSessionRevocationRequest:
    """Validated opaque inputs for one current-session revocation transaction."""

    expected_user_id: UUID = field(repr=False)
    current_session_id: UUID = field(repr=False)
    current_session_token_hash: bytes = field(repr=False)
    user_session_set_lock_key: int = field(repr=False)
    observed_at: datetime = field(repr=False)
    session_revoked_event_id: UUID = field(repr=False)
    correlation_id: UUID = field(repr=False)

    def __post_init__(self) -> None:
        for name in (
            "expected_user_id",
            "current_session_id",
            "session_revoked_event_id",
            "correlation_id",
        ):
            object.__setattr__(self, name, _uuid(getattr(self, name)))
        object.__setattr__(
            self,
            "current_session_token_hash",
            _exact_bytes(self.current_session_token_hash, 32),
        )
        object.__setattr__(
            self,
            "user_session_set_lock_key",
            _signed_bigint(self.user_session_set_lock_key),
        )
        object.__setattr__(self, "observed_at", _utc(self.observed_at))


@dataclass(frozen=True, slots=True)
class CurrentApplicationSessionRevocationResult:
    """Bounded current-session revocation or generic unavailable projection."""

    outcome: CurrentApplicationSessionRevocationOutcome
    user_id: UUID | None = field(repr=False)
    session_id: UUID | None = field(repr=False)
    revoked_at: datetime | None
    revocation_reason: str | None

    def __post_init__(self) -> None:
        identifiers = (self.user_id, self.session_id)
        if self.outcome == "revoked":
            if (
                any(value is None for value in identifiers)
                or self.revoked_at is None
                or self.revocation_reason != "user_logout"
            ):
                raise ValueError("Revoked session result must be complete.")
            for value in identifiers:
                _uuid(value)  # type: ignore[arg-type]
            object.__setattr__(self, "revoked_at", _utc(self.revoked_at))
        elif self.outcome == "unavailable":
            if (
                any(value is not None for value in identifiers)
                or self.revoked_at is not None
                or self.revocation_reason is not None
            ):
                raise ValueError("Unavailable revocation result must be empty.")
        else:
            raise ValueError("Revocation outcome is invalid.")


@dataclass(frozen=True, slots=True)
class OtherApplicationSessionRevocationRequest:
    """Validated opaque inputs for revoking one other own session."""

    expected_user_id: UUID = field(repr=False)
    current_session_id: UUID = field(repr=False)
    current_session_token_hash: bytes = field(repr=False)
    target_session_id: UUID = field(repr=False)
    user_session_set_lock_key: int = field(repr=False)
    observed_at: datetime = field(repr=False)
    session_revoked_event_id: UUID = field(repr=False)
    correlation_id: UUID = field(repr=False)

    def __post_init__(self) -> None:
        for name in (
            "expected_user_id",
            "current_session_id",
            "target_session_id",
            "session_revoked_event_id",
            "correlation_id",
        ):
            object.__setattr__(self, name, _uuid(getattr(self, name)))
        object.__setattr__(
            self,
            "current_session_token_hash",
            _exact_bytes(self.current_session_token_hash, 32),
        )
        object.__setattr__(
            self,
            "user_session_set_lock_key",
            _signed_bigint(self.user_session_set_lock_key),
        )
        object.__setattr__(self, "observed_at", _utc(self.observed_at))


@dataclass(frozen=True, slots=True)
class OtherApplicationSessionRevocationResult:
    """Bounded target-session revocation or generic unavailable projection."""

    outcome: OtherApplicationSessionRevocationOutcome
    user_id: UUID | None = field(repr=False)
    session_id: UUID | None = field(repr=False)
    revoked_at: datetime | None
    revocation_reason: str | None

    def __post_init__(self) -> None:
        identifiers = (self.user_id, self.session_id)
        if self.outcome == "revoked":
            if (
                any(value is None for value in identifiers)
                or self.revoked_at is None
                or self.revocation_reason != "user_revoked_session"
            ):
                raise ValueError("Revoked other-session result must be complete.")
            for value in identifiers:
                _uuid(value)  # type: ignore[arg-type]
            object.__setattr__(self, "revoked_at", _utc(self.revoked_at))
        elif self.outcome == "unavailable":
            if (
                any(value is not None for value in identifiers)
                or self.revoked_at is not None
                or self.revocation_reason is not None
            ):
                raise ValueError("Unavailable other-session result must be empty.")
        else:
            raise ValueError("Other-session revocation outcome is invalid.")


@dataclass(frozen=True, slots=True)
class AllApplicationSessionsRevocationRequest:
    """Validated opaque inputs for revoking every active own session."""

    expected_user_id: UUID = field(repr=False)
    current_session_id: UUID = field(repr=False)
    current_session_token_hash: bytes = field(repr=False)
    user_session_set_lock_key: int = field(repr=False)
    observed_at: datetime = field(repr=False)
    all_sessions_revoked_event_id: UUID = field(repr=False)
    correlation_id: UUID = field(repr=False)

    def __post_init__(self) -> None:
        for name in (
            "expected_user_id",
            "current_session_id",
            "all_sessions_revoked_event_id",
            "correlation_id",
        ):
            object.__setattr__(self, name, _uuid(getattr(self, name)))
        object.__setattr__(
            self,
            "current_session_token_hash",
            _exact_bytes(self.current_session_token_hash, 32),
        )
        object.__setattr__(
            self,
            "user_session_set_lock_key",
            _signed_bigint(self.user_session_set_lock_key),
        )
        object.__setattr__(self, "observed_at", _utc(self.observed_at))


@dataclass(frozen=True, slots=True)
class AllApplicationSessionsRevocationResult:
    """Bounded all-session revocation count or generic unavailable projection."""

    outcome: AllApplicationSessionsRevocationOutcome
    user_id: UUID | None = field(repr=False)
    revoked_at: datetime | None
    revoked_count: int | None

    def __post_init__(self) -> None:
        if self.outcome == "revoked":
            if (
                self.user_id is None
                or self.revoked_at is None
                or type(self.revoked_count) is not int
                or not 1 <= self.revoked_count <= 10
            ):
                raise ValueError("Revoked all-session result must be complete.")
            _uuid(self.user_id)
            object.__setattr__(self, "revoked_at", _utc(self.revoked_at))
        elif self.outcome == "unavailable":
            if (
                self.user_id is not None
                or self.revoked_at is not None
                or self.revoked_count is not None
            ):
                raise ValueError("Unavailable all-session result must be empty.")
        else:
            raise ValueError("All-session revocation outcome is invalid.")


@dataclass(frozen=True, slots=True)
class ApplicationSessionRotationRequest:
    """Validated opaque inputs for one same-row session rotation."""

    expected_user_id: UUID = field(repr=False)
    current_session_id: UUID = field(repr=False)
    current_session_token_hash: bytes = field(repr=False)
    new_session_token_hash: bytes = field(repr=False)
    user_session_set_lock_key: int = field(repr=False)
    new_session_digest_lock_key: int = field(repr=False)
    safe_client_metadata: Mapping[str, _JsonSafeScalar] = field(repr=False)
    observed_at: datetime = field(repr=False)
    session_rotated_event_id: UUID = field(repr=False)
    correlation_id: UUID = field(repr=False)

    def __post_init__(self) -> None:
        for name in (
            "expected_user_id",
            "current_session_id",
            "session_rotated_event_id",
            "correlation_id",
        ):
            object.__setattr__(self, name, _uuid(getattr(self, name)))
        for name in (
            "current_session_token_hash",
            "new_session_token_hash",
        ):
            object.__setattr__(self, name, _exact_bytes(getattr(self, name), 32))
        if self.current_session_token_hash == self.new_session_token_hash:
            raise ValueError("Session rotation digests must differ.")
        for name in (
            "user_session_set_lock_key",
            "new_session_digest_lock_key",
        ):
            object.__setattr__(self, name, _signed_bigint(getattr(self, name)))
        object.__setattr__(
            self,
            "safe_client_metadata",
            _safe_client_metadata(self.safe_client_metadata),
        )
        object.__setattr__(self, "observed_at", _utc(self.observed_at))


@dataclass(frozen=True, slots=True)
class ApplicationSessionRotationResult:
    """Bounded same-row rotation or generic unavailable projection."""

    outcome: ApplicationSessionRotationOutcome
    user_id: UUID | None = field(repr=False)
    session_id: UUID | None = field(repr=False)
    last_seen_at: datetime | None
    idle_expires_at: datetime | None
    absolute_expires_at: datetime | None
    rotation_counter: int | None

    def __post_init__(self) -> None:
        identifiers = (self.user_id, self.session_id)
        timestamps = (
            self.last_seen_at,
            self.idle_expires_at,
            self.absolute_expires_at,
        )
        if self.outcome == "rotated":
            if any(value is None for value in identifiers + timestamps):
                raise ValueError("Rotated session result must be complete.")
            for value in identifiers:
                _uuid(value)  # type: ignore[arg-type]
            for name in (
                "last_seen_at",
                "idle_expires_at",
                "absolute_expires_at",
            ):
                object.__setattr__(self, name, _utc(getattr(self, name)))
            if (
                type(self.rotation_counter) is not int
                or not 1 <= self.rotation_counter <= 2_147_483_647
            ):
                raise ValueError("Session rotation counter is invalid.")
        elif self.outcome == "unavailable":
            if any(value is not None for value in identifiers + timestamps) or (
                self.rotation_counter is not None
            ):
                raise ValueError("Unavailable rotation result must be empty.")
        else:
            raise ValueError("Session rotation outcome is invalid.")


@dataclass(frozen=True, slots=True)
class OidcAuthorizationAttemptCreateResult:
    """Safe result of creating or exactly replaying one authorization attempt."""

    authorization_attempt_id: UUID
    created_at: datetime
    expires_at: datetime
    replayed: bool

    def __post_init__(self) -> None:
        object.__setattr__(self, "created_at", _utc(self.created_at))
        object.__setattr__(self, "expires_at", _utc(self.expires_at))


@dataclass(frozen=True, slots=True)
class OidcAuthorizationAttemptConsumeResult:
    """Private consume projection or one generic unavailable result."""

    outcome: OidcAuthorizationConsumeOutcome
    authorization_attempt_id: UUID | None
    provider_issuer: str | None = field(repr=False)
    client_identity: str | None = field(repr=False)
    intent: OidcAuthorizationIntent | None
    nonce_digest: bytes | None = field(repr=False)
    sealed_pkce_verifier: bytes | None = field(repr=False)
    sealing_key_id: str | None = field(repr=False)
    return_destination: str | None
    created_at: datetime | None
    expires_at: datetime | None
    consumed_at: datetime | None

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "nonce_digest", _optional_copy_bytes(self.nonce_digest)
        )
        object.__setattr__(
            self,
            "sealed_pkce_verifier",
            _optional_copy_bytes(self.sealed_pkce_verifier),
        )
        object.__setattr__(self, "created_at", _optional_utc(self.created_at))
        object.__setattr__(self, "expires_at", _optional_utc(self.expires_at))
        object.__setattr__(self, "consumed_at", _optional_utc(self.consumed_at))
        private_values = (
            self.authorization_attempt_id,
            self.provider_issuer,
            self.client_identity,
            self.intent,
            self.nonce_digest,
            self.sealed_pkce_verifier,
            self.sealing_key_id,
            self.return_destination,
            self.created_at,
            self.expires_at,
            self.consumed_at,
        )
        if self.outcome == "consumed":
            if any(value is None for value in private_values):
                raise ValueError("Consumed auth projection must be complete.")
        elif self.outcome == "unavailable":
            if any(value is not None for value in private_values):
                raise ValueError("Unavailable auth projection must be empty.")
        else:
            raise ValueError("Auth consume outcome is invalid.")


@dataclass(frozen=True, slots=True)
class OidcAuthorizationAttemptFailureResult:
    """Safe result of recording or replaying a bounded terminal failure."""

    outcome: OidcAuthorizationFailureOutcome
    failed_at: datetime | None
    replayed: bool

    def __post_init__(self) -> None:
        object.__setattr__(self, "failed_at", _optional_utc(self.failed_at))
        if self.outcome == "failed":
            if self.failed_at is None:
                raise ValueError("Failed auth result requires a timestamp.")
        elif self.outcome == "unavailable":
            if self.failed_at is not None or self.replayed:
                raise ValueError("Unavailable auth failure result must be empty.")
        else:
            raise ValueError("Auth failure outcome is invalid.")


@dataclass(frozen=True, slots=True)
class OidcAuthorizationAttemptCleanupResult:
    """Bounded count returned by AuthDB-1 attempt cleanup."""

    deleted_count: int

    def __post_init__(self) -> None:
        if (
            isinstance(self.deleted_count, bool)
            or not isinstance(self.deleted_count, int)
            or not 0 <= self.deleted_count <= 500
        ):
            raise ValueError("Auth cleanup count is invalid.")


class AuthPersistenceGateway(Protocol):
    def revoke_one_other_own_application_session(
        self,
        request: OtherApplicationSessionRevocationRequest,
    ) -> OtherApplicationSessionRevocationResult: ...

    def revoke_all_application_sessions(
        self,
        request: AllApplicationSessionsRevocationRequest,
    ) -> AllApplicationSessionsRevocationResult: ...

    def rotate_application_session(
        self,
        request: ApplicationSessionRotationRequest,
    ) -> ApplicationSessionRotationResult: ...

    def touch_current_application_session(
        self,
        request: CurrentApplicationSessionTouchRequest,
    ) -> CurrentApplicationSessionTouchResult: ...

    def revoke_current_application_session(
        self,
        request: CurrentApplicationSessionRevocationRequest,
    ) -> CurrentApplicationSessionRevocationResult: ...

    def sign_in_existing_binding_and_issue_application_session(
        self,
        request: ExistingBindingSignInSessionRequest,
    ) -> ExistingBindingSignInSessionResult: ...

    def activate_verified_self_registered_account(
        self,
        request: VerifiedSelfRegistrationActivationRequest,
    ) -> VerifiedSelfRegistrationActivationResult: ...

    def create_oidc_authorization_attempt(
        self,
        *,
        authorization_attempt_id: UUID,
        handle_digest: bytes,
        provider_issuer: str,
        client_identity: str,
        intent: OidcAuthorizationIntent,
        state_digest: bytes,
        nonce_digest: bytes,
        sealed_pkce_verifier: bytes,
        sealing_key_id: str,
        return_destination: str,
        created_at: datetime,
        expires_at: datetime,
        correlation_id: UUID,
        authorization_started_event_id: UUID,
        self_registration_started_event_id: UUID | None,
    ) -> OidcAuthorizationAttemptCreateResult: ...

    def consume_oidc_authorization_attempt(
        self,
        *,
        handle_digest: bytes,
        state_digest: bytes,
        observed_at: datetime,
        audit_event_id: UUID,
        correlation_id: UUID,
    ) -> OidcAuthorizationAttemptConsumeResult: ...

    def record_oidc_authorization_attempt_failure(
        self,
        *,
        authorization_attempt_id: UUID,
        failure_category: OidcAuthorizationFailureCategory,
        observed_at: datetime,
        audit_event_id: UUID,
        correlation_id: UUID,
    ) -> OidcAuthorizationAttemptFailureResult: ...

    def cleanup_oidc_authorization_attempts(
        self,
        *,
        observed_at: datetime,
        max_rows: int,
    ) -> OidcAuthorizationAttemptCleanupResult: ...


class AuthPersistenceUnitOfWork(Protocol):
    @property
    def gateway(self) -> AuthPersistenceGateway: ...

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...
