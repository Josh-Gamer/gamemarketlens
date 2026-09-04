"""Pure provider-neutral security primitives for OIDC auth mutations."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import MappingProxyType
from uuid import UUID

from game_market_intel.authentication.identity_normalization import (
    NormalizedVerifiedEmail,
)
from game_market_intel.authentication.oidc_jwt import _valid_issuer, _valid_subject
from game_market_intel.authentication.session_client_metadata import (
    SafeBrowserClientMetadata,
)

__all__ = ("AuthMutationHmacKeyring",)

_CONFIGURATION_ERROR = "Auth mutation HMAC keyring configuration is invalid."
_SECURITY_INPUT_ERROR = "Auth mutation security input is invalid."
_KEY_ID = re.compile(r"[A-Za-z0-9_-]{1,16}").fullmatch
_BROWSER_FAMILIES = frozenset({"chrome", "edge", "firefox", "safari", "other"})
_OPERATING_SYSTEM_FAMILIES = frozenset(
    {"windows", "macos", "linux", "ios", "android", "other"}
)
_IDENTITY_LOCK_DOMAIN = "gmi.auth.lock.identity.v1"
_NORMALIZED_EMAIL_LOCK_DOMAIN = "gmi.auth.lock.normalized-email.v1"
_USER_SESSION_SET_LOCK_DOMAIN = "gmi.auth.lock.user-session-set.v1"
_SESSION_DIGEST_LOCK_DOMAIN = "gmi.auth.lock.session-digest.v1"
_ACTIVATION_REPLAY_DOMAIN = "gmi.auth.activation-replay.v1"
_SIGN_IN_REPLAY_DOMAIN = "gmi.auth.sign-in-session-replay.v2"
_SIGN_IN_ACTIVE_SESSION_MAXIMUM = 10
_SIGN_IN_CAPACITY_MODE = "stable-lrs-eviction-v1"
_UNIX_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def _configuration_failure() -> ValueError:
    return ValueError(_CONFIGURATION_ERROR)


def _security_failure() -> ValueError:
    return ValueError(_SECURITY_INPUT_ERROR)


def _utc(value: object, *, configuration: bool = False) -> datetime:
    failure = _configuration_failure if configuration else _security_failure
    if type(value) is not datetime or value.tzinfo is None:
        raise failure()
    try:
        if value.utcoffset() is None:
            raise failure()
        return value.astimezone(UTC)
    except (OverflowError, TypeError, ValueError):
        raise failure() from None


def _copy_key(value: object) -> bytes:
    if type(value) is not bytes or len(value) != 32:
        raise _configuration_failure()
    return memoryview(value).tobytes()


@dataclass(frozen=True, slots=True, repr=False)
class _AuthMutationHmacEpochRecord:
    key_id: str = field(repr=False)
    key_bytes: bytes = field(repr=False)
    effective_from: datetime
    effective_until: datetime | None

    def __post_init__(self) -> None:
        if type(self.key_id) is not str or _KEY_ID(self.key_id) is None:
            raise _configuration_failure()
        object.__setattr__(self, "key_bytes", _copy_key(self.key_bytes))
        object.__setattr__(
            self,
            "effective_from",
            _utc(self.effective_from, configuration=True),
        )
        if self.effective_until is not None:
            object.__setattr__(
                self,
                "effective_until",
                _utc(self.effective_until, configuration=True),
            )

    def __repr__(self) -> str:
        return "<_AuthMutationHmacEpochRecord redacted>"


@dataclass(frozen=True, slots=True, init=False, repr=False)
class AuthMutationHmacKeyring:
    _epochs: tuple[_AuthMutationHmacEpochRecord, ...] = field(repr=False)

    def __init__(
        self,
        *,
        current_key_id: str,
        current_key_bytes: bytes,
        current_effective_from: datetime,
        historical_epochs: tuple[
            tuple[str, bytes, datetime, datetime],
            ...,
        ] = (),
    ) -> None:
        try:
            if type(historical_epochs) is not tuple or len(historical_epochs) > 2:
                raise _configuration_failure()
            epochs: list[_AuthMutationHmacEpochRecord] = []
            for value in historical_epochs:
                if type(value) is not tuple or len(value) != 4:
                    raise _configuration_failure()
                key_id, key_bytes, effective_from, effective_until = value
                record = _AuthMutationHmacEpochRecord(
                    key_id,
                    key_bytes,
                    effective_from,
                    effective_until,
                )
                assert record.effective_until is not None
                if record.effective_from >= record.effective_until:
                    raise _configuration_failure()
                epochs.append(record)
            current = _AuthMutationHmacEpochRecord(
                current_key_id,
                current_key_bytes,
                current_effective_from,
                None,
            )
            epochs.append(current)
            if len({record.key_id for record in epochs}) != len(epochs):
                raise _configuration_failure()
            if len({record.key_bytes for record in epochs}) != len(epochs):
                raise _configuration_failure()
            for previous, following in zip(epochs, epochs[1:]):
                if (
                    previous.effective_until is None
                    or previous.effective_from >= following.effective_from
                    or previous.effective_until != following.effective_from
                ):
                    raise _configuration_failure()
            object.__setattr__(self, "_epochs", tuple(epochs))
        except ValueError:
            raise _configuration_failure() from None

    def __repr__(self) -> str:
        return "AuthMutationHmacKeyring()"

    def _select_epoch(
        self,
        observed_at: datetime,
    ) -> _AuthMutationHmacEpochRecord | None:
        try:
            observed = _utc(observed_at)
        except ValueError:
            return None
        matches = tuple(
            epoch
            for epoch in self._epochs
            if epoch.effective_from <= observed
            and (epoch.effective_until is None or observed < epoch.effective_until)
        )
        return matches[0] if len(matches) == 1 else None


def _safe_browser_client_metadata_mapping(
    value: SafeBrowserClientMetadata,
) -> Mapping[str, str]:
    if type(value) is not SafeBrowserClientMetadata:
        raise _security_failure()
    browser = value.browser_family
    operating_system = value.operating_system_family
    if browser is not None and (
        type(browser) is not str or browser not in _BROWSER_FAMILIES
    ):
        raise _security_failure()
    if operating_system is not None and (
        type(operating_system) is not str
        or operating_system not in _OPERATING_SYSTEM_FAMILIES
    ):
        raise _security_failure()
    mapped = {"client_kind": "browser"}
    if browser is not None:
        mapped["browser_family"] = browser
    if operating_system is not None:
        mapped["operating_system_family"] = operating_system
    return MappingProxyType(mapped)


def _epoch_key(epoch: object) -> bytes:
    if type(epoch) is not _AuthMutationHmacEpochRecord:
        raise _security_failure()
    return epoch.key_bytes


def _encode_uuid(value: object) -> bytes:
    if type(value) is not UUID:
        raise _security_failure()
    return value.bytes


def _encode_text_raw(value: object) -> bytes:
    if type(value) is not str:
        raise _security_failure()
    try:
        return value.encode("utf-8", "strict")
    except UnicodeError:
        raise _security_failure() from None


def _encode_uint32(value: object) -> bytes:
    if type(value) is not int or not 0 <= value <= 0xFFFFFFFF:
        raise _security_failure()
    return value.to_bytes(4, "big", signed=False)


def _encode_variable_bytes(value: object) -> bytes:
    if type(value) is not bytes or len(value) > 0xFFFFFFFF:
        raise _security_failure()
    return _encode_uint32(len(value)) + value


def _encode_variable_text(value: object) -> bytes:
    return _encode_variable_bytes(_encode_text_raw(value))


def _encode_signed_int64(value: object) -> bytes:
    if type(value) is not int or not -(1 << 63) <= value < (1 << 63):
        raise _security_failure()
    return value.to_bytes(8, "big", signed=True)


def _encode_timestamp(value: object) -> bytes:
    utc_value = _utc(value)
    delta = utc_value - _UNIX_EPOCH
    microseconds = (
        delta.days * 86_400_000_000 + delta.seconds * 1_000_000 + delta.microseconds
    )
    return _encode_signed_int64(microseconds)


def _validated_safe_metadata(value: object) -> dict[str, str]:
    if not isinstance(value, Mapping):
        raise _security_failure()
    try:
        copied = dict(value)
    except (TypeError, ValueError):
        raise _security_failure() from None
    if any(
        type(key) is not str or type(item) is not str for key, item in copied.items()
    ):
        raise _security_failure()
    if (
        not set(copied).issubset(
            {"client_kind", "browser_family", "operating_system_family"}
        )
        or copied.get("client_kind") != "browser"
    ):
        raise _security_failure()
    browser = copied.get("browser_family")
    operating_system = copied.get("operating_system_family")
    if browser is not None and browser not in _BROWSER_FAMILIES:
        raise _security_failure()
    if operating_system is not None and operating_system not in (
        _OPERATING_SYSTEM_FAMILIES
    ):
        raise _security_failure()
    return copied


def _encode_safe_metadata_json(value: object) -> bytes:
    copied = _validated_safe_metadata(value)
    try:
        encoded = json.dumps(
            copied,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8", "strict")
    except (TypeError, ValueError, UnicodeError):
        raise _security_failure() from None
    return encoded


def _hmac_digest(epoch: object, domain: str, message: bytes) -> bytes:
    key = _epoch_key(epoch)
    if type(domain) is not str or not domain.isascii() or type(message) is not bytes:
        raise _security_failure()
    return hmac.new(
        key,
        domain.encode("ascii") + b"\x00" + message,
        hashlib.sha256,
    ).digest()


def _lock_key(epoch: object, domain: str, message: bytes) -> int:
    return int.from_bytes(_hmac_digest(epoch, domain, message)[:8], "big", signed=True)


def _normalized_email_bytes(value: object) -> bytes:
    if type(value) is not NormalizedVerifiedEmail:
        raise _security_failure()
    try:
        canonical = NormalizedVerifiedEmail(value.normalized_email)
    except ValueError:
        raise _security_failure() from None
    return _encode_text_raw(canonical.normalized_email)


def _derive_identity_lock_key(
    epoch: _AuthMutationHmacEpochRecord,
    *,
    issuer: str,
    subject: str,
) -> int:
    if not _valid_issuer(issuer) or not _valid_subject(subject):
        raise _security_failure()
    return _lock_key(
        epoch,
        _IDENTITY_LOCK_DOMAIN,
        _encode_variable_text(issuer) + _encode_variable_text(subject),
    )


def _derive_normalized_email_lock_key(
    epoch: _AuthMutationHmacEpochRecord,
    *,
    normalized_email: NormalizedVerifiedEmail,
) -> int:
    return _lock_key(
        epoch,
        _NORMALIZED_EMAIL_LOCK_DOMAIN,
        _encode_variable_bytes(_normalized_email_bytes(normalized_email)),
    )


def _derive_user_session_set_lock_key(
    epoch: _AuthMutationHmacEpochRecord,
    *,
    user_id: UUID,
) -> int:
    return _lock_key(epoch, _USER_SESSION_SET_LOCK_DOMAIN, _encode_uuid(user_id))


def _derive_session_digest_lock_key(
    epoch: _AuthMutationHmacEpochRecord,
    *,
    session_token_hash: bytes,
) -> int:
    if type(session_token_hash) is not bytes or len(session_token_hash) != 32:
        raise _security_failure()
    return _lock_key(
        epoch,
        _SESSION_DIGEST_LOCK_DOMAIN,
        _encode_variable_bytes(session_token_hash),
    )


def _derive_activation_replay_digest(
    epoch: _AuthMutationHmacEpochRecord,
    *,
    authorization_attempt_id: UUID,
    provider_subject: str,
    normalized_email: NormalizedVerifiedEmail,
    identity_lock_key: int,
    email_lock_key: int,
    session_lock_key: int,
    user_id: UUID,
    external_identity_id: UUID,
    session_id: UUID,
    session_token_hash: bytes,
    safe_client_metadata: Mapping[str, str],
    observed_at: datetime,
    self_registration_completed_event_id: UUID,
    account_activated_event_id: UUID,
    session_issued_event_id: UUID,
    self_registration_failed_event_id: UUID,
    correlation_id: UUID,
) -> bytes:
    if not _valid_subject(provider_subject):
        raise _security_failure()
    if type(session_token_hash) is not bytes or len(session_token_hash) != 32:
        raise _security_failure()
    message = b"".join(
        (
            _encode_uuid(authorization_attempt_id),
            _encode_variable_text(provider_subject),
            _encode_variable_bytes(_normalized_email_bytes(normalized_email)),
            _encode_signed_int64(identity_lock_key),
            _encode_signed_int64(email_lock_key),
            _encode_signed_int64(session_lock_key),
            _encode_uuid(user_id),
            _encode_uuid(external_identity_id),
            _encode_uuid(session_id),
            _encode_variable_bytes(session_token_hash),
            _encode_variable_bytes(_encode_safe_metadata_json(safe_client_metadata)),
            _encode_timestamp(observed_at),
            _encode_uuid(self_registration_completed_event_id),
            _encode_uuid(account_activated_event_id),
            _encode_uuid(session_issued_event_id),
            _encode_uuid(self_registration_failed_event_id),
            _encode_uuid(correlation_id),
        )
    )
    return _hmac_digest(epoch, _ACTIVATION_REPLAY_DOMAIN, message)


def _derive_sign_in_replay_digest(
    epoch: _AuthMutationHmacEpochRecord,
    *,
    authorization_attempt_id: UUID,
    provider_issuer: str,
    provider_subject: str,
    normalized_email: NormalizedVerifiedEmail,
    identity_lock_key: int,
    email_lock_key: int,
    user_session_set_lock_key: int,
    session_digest_lock_key: int,
    expected_external_identity_id: UUID,
    expected_user_id: UUID,
    session_id: UUID,
    session_token_hash: bytes,
    safe_client_metadata: Mapping[str, str],
    observed_at: datetime,
    login_succeeded_event_id: UUID,
    session_issued_event_id: UUID,
    terminal_event_id: UUID,
    correlation_id: UUID,
) -> bytes:
    if not _valid_issuer(provider_issuer) or not _valid_subject(provider_subject):
        raise _security_failure()
    if type(session_token_hash) is not bytes or len(session_token_hash) != 32:
        raise _security_failure()
    raw_fields = (
        _encode_uuid(authorization_attempt_id),
        _encode_text_raw(provider_issuer),
        _encode_text_raw(provider_subject),
        _normalized_email_bytes(normalized_email),
        _encode_signed_int64(identity_lock_key),
        _encode_signed_int64(email_lock_key),
        _encode_signed_int64(user_session_set_lock_key),
        _encode_signed_int64(session_digest_lock_key),
        _encode_uuid(expected_external_identity_id),
        _encode_uuid(expected_user_id),
        _encode_uuid(session_id),
        session_token_hash,
        _encode_safe_metadata_json(safe_client_metadata),
        _encode_timestamp(observed_at),
        _encode_uuid(login_succeeded_event_id),
        _encode_uuid(session_issued_event_id),
        _encode_uuid(terminal_event_id),
        _encode_uuid(correlation_id),
        _encode_uint32(_SIGN_IN_ACTIVE_SESSION_MAXIMUM),
        _encode_text_raw(_SIGN_IN_CAPACITY_MODE),
    )
    message = b"".join(_encode_variable_bytes(field) for field in raw_fields)
    return _hmac_digest(epoch, _SIGN_IN_REPLAY_DOMAIN, message)
