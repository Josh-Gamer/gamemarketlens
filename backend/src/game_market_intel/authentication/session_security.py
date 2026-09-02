"""Provider-neutral opaque application-session token security primitives."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import typing
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Literal
from uuid import UUID

if TYPE_CHECKING:
    from game_market_intel.authentication.current_session import (
        SafeAuthenticatedSessionContext,
    )

_KEYRING_ERROR = "Session HMAC keyring configuration is invalid."
_CODEC_ERROR = "Application session token codec configuration is invalid."
_KEY_ID_CHARACTERS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"
)
_PAYLOAD_CHARACTERS = _KEY_ID_CHARACTERS
_SESSION_DIGEST_DOMAIN = b"gmi.application-session.v1"
_USER_SESSION_SET_DOMAIN = b"gmi.advisory.user-session-set.v1"
_SESSION_DIGEST_LOCK_DOMAIN = b"gmi.advisory.session-digest.v1"
_RETIRING_KEY_LIFETIME = timedelta(days=31)


def _copy_bytes(value: bytes) -> bytes:
    return memoryview(value).tobytes()


def _valid_key_id(value: object) -> bool:
    return (
        type(value) is str
        and 1 <= len(value) <= 16
        and value.isascii()
        and all(character in _KEY_ID_CHARACTERS for character in value)
    )


def _aware_utc(value: object, *, message: str) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(message)
    try:
        return value.astimezone(UTC)
    except (OverflowError, ValueError):
        raise ValueError(message) from None


def _exact_bytes(value: object, length: int, *, message: str) -> bytes:
    if type(value) is not bytes or len(value) != length:
        raise ValueError(message)
    return _copy_bytes(value)


def _canonical_payload(raw_session_bytes: bytes) -> str:
    return base64.urlsafe_b64encode(raw_session_bytes).rstrip(b"=").decode("ascii")


def _strict_payload_bytes(payload: str) -> bytes | None:
    if (
        len(payload) != 43
        or not payload.isascii()
        or any(character not in _PAYLOAD_CHARACTERS for character in payload)
    ):
        return None
    try:
        decoded = base64.b64decode(
            (payload + "=").encode("ascii"),
            altchars=b"-_",
            validate=True,
        )
    except ValueError:
        return None
    if len(decoded) != 32:
        return None
    canonical = _canonical_payload(decoded)
    if not hmac.compare_digest(payload.encode("ascii"), canonical.encode("ascii")):
        return None
    return _copy_bytes(decoded)


def _parse_wire_token(token: object) -> tuple[str, bytes] | None:
    if (
        type(token) is not str
        or not 48 <= len(token) <= 63
        or not token.isascii()
        or token.count(".") != 2
    ):
        return None
    version, key_id, payload = token.split(".")
    if version != "s1" or not _valid_key_id(key_id):
        return None
    raw_session_bytes = _strict_payload_bytes(payload)
    if raw_session_bytes is None:
        return None
    return key_id, raw_session_bytes


def _derive_session_digest(key_bytes: bytes, raw_session_bytes: bytes) -> bytes:
    key = _exact_bytes(key_bytes, 32, message=_CODEC_ERROR)
    raw = _exact_bytes(raw_session_bytes, 32, message=_CODEC_ERROR)
    return hmac.digest(key, _SESSION_DIGEST_DOMAIN + b"\x00" + raw, "sha256")


def _signed_bigint_from_first_eight(value: bytes) -> int:
    first_eight = _exact_bytes(value, 8, message=_CODEC_ERROR)
    return int.from_bytes(first_eight, "big", signed=True)


def _advisory_lock_key(domain: bytes, input_bytes: bytes) -> int:
    full_digest = hashlib.sha256(domain + b"\x00" + input_bytes).digest()
    return _signed_bigint_from_first_eight(full_digest[:8])


def _derive_user_session_set_advisory_lock_key(user_id: UUID) -> int:
    if type(user_id) is not UUID:
        raise ValueError(_CODEC_ERROR)
    return _advisory_lock_key(_USER_SESSION_SET_DOMAIN, user_id.bytes)


def _derive_session_digest_advisory_lock_key(session_digest: bytes) -> int:
    digest = _exact_bytes(session_digest, 32, message=_CODEC_ERROR)
    return _advisory_lock_key(_SESSION_DIGEST_LOCK_DOMAIN, digest)


@dataclass(frozen=True, slots=True)
class _SessionHmacKeyRecord:
    key_id: str = field(repr=False)
    key_bytes: bytes = field(repr=False)
    state: Literal["active", "retiring"] = field(repr=False)
    retired_at: datetime | None = field(repr=False)

    def __post_init__(self) -> None:
        if not _valid_key_id(self.key_id):
            raise ValueError(_KEYRING_ERROR)
        object.__setattr__(
            self,
            "key_bytes",
            _exact_bytes(self.key_bytes, 32, message=_KEYRING_ERROR),
        )
        if self.state == "active":
            if self.retired_at is not None:
                raise ValueError(_KEYRING_ERROR)
        elif self.state == "retiring":
            if self.retired_at is None:
                raise ValueError(_KEYRING_ERROR)
            object.__setattr__(
                self,
                "retired_at",
                _aware_utc(self.retired_at, message=_KEYRING_ERROR),
            )
        else:
            raise ValueError(_KEYRING_ERROR)


@dataclass(frozen=True, slots=True)
class _DecodedApplicationSessionToken:
    key_id: str = field(repr=False)
    raw_session_bytes: bytes = field(repr=False)

    def __post_init__(self) -> None:
        if not _valid_key_id(self.key_id):
            raise ValueError(_CODEC_ERROR)
        object.__setattr__(
            self,
            "raw_session_bytes",
            _exact_bytes(self.raw_session_bytes, 32, message=_CODEC_ERROR),
        )


@dataclass(frozen=True, slots=True)
class _IssuedApplicationSessionToken:
    wire_token: str = field(repr=False)
    key_id: str = field(repr=False)
    raw_session_bytes: bytes = field(repr=False)
    session_digest: bytes = field(repr=False)

    def __post_init__(self) -> None:
        parsed = _parse_wire_token(self.wire_token)
        raw = _exact_bytes(self.raw_session_bytes, 32, message=_CODEC_ERROR)
        digest = _exact_bytes(self.session_digest, 32, message=_CODEC_ERROR)
        if parsed is None or parsed[0] != self.key_id:
            raise ValueError(_CODEC_ERROR)
        if not hmac.compare_digest(parsed[1], raw):
            raise ValueError(_CODEC_ERROR)
        object.__setattr__(self, "raw_session_bytes", raw)
        object.__setattr__(self, "session_digest", digest)


@dataclass(frozen=True, slots=True)
class _CurrentApplicationSessionProof:
    key_id: str = field(repr=False)
    raw_session_bytes: bytes = field(repr=False)
    session_digest: bytes = field(repr=False)
    context: SafeAuthenticatedSessionContext = field(repr=False)

    def __post_init__(self) -> None:
        from game_market_intel.authentication.current_session import (
            SafeAuthenticatedSessionContext,
        )

        if not _valid_key_id(self.key_id):
            raise ValueError(_CODEC_ERROR)
        if type(self.context) is not SafeAuthenticatedSessionContext:
            raise ValueError(_CODEC_ERROR)
        object.__setattr__(
            self,
            "raw_session_bytes",
            _exact_bytes(self.raw_session_bytes, 32, message=_CODEC_ERROR),
        )
        object.__setattr__(
            self,
            "session_digest",
            _exact_bytes(self.session_digest, 32, message=_CODEC_ERROR),
        )


@dataclass(frozen=True, slots=True, init=False, repr=False)
class SessionHmacKeyring:
    """Immutable one-active, bounded-retiring application-session keyring."""

    _active: _SessionHmacKeyRecord
    _records: tuple[_SessionHmacKeyRecord, ...]

    def __init__(
        self,
        *,
        active_key_id: str,
        active_key_bytes: bytes,
        retiring_keys: tuple[tuple[str, bytes, datetime], ...] = (),
    ) -> None:
        if type(retiring_keys) is not tuple or len(retiring_keys) > 2:
            raise ValueError(_KEYRING_ERROR)
        active = _SessionHmacKeyRecord(
            key_id=active_key_id,
            key_bytes=active_key_bytes,
            state="active",
            retired_at=None,
        )
        retiring: list[_SessionHmacKeyRecord] = []
        for item in retiring_keys:
            if type(item) is not tuple or len(item) != 3:
                raise ValueError(_KEYRING_ERROR)
            key_id, key_bytes, retired_at = item
            retiring.append(
                _SessionHmacKeyRecord(
                    key_id=key_id,
                    key_bytes=key_bytes,
                    state="retiring",
                    retired_at=retired_at,
                )
            )
        records = (active, *retiring)
        if len({record.key_id for record in records}) != len(records):
            raise ValueError(_KEYRING_ERROR)
        object.__setattr__(self, "_active", active)
        object.__setattr__(self, "_records", tuple(records))

    def __repr__(self) -> str:
        return "SessionHmacKeyring()"

    def _active_key(self) -> _SessionHmacKeyRecord:
        return self._active

    def _verification_key(
        self,
        key_id: str,
        observed_at: datetime,
    ) -> _SessionHmacKeyRecord | None:
        try:
            observed = _aware_utc(observed_at, message=_CODEC_ERROR)
        except ValueError:
            return None
        record = next(
            (candidate for candidate in self._records if candidate.key_id == key_id),
            None,
        )
        if record is None or record.state == "active":
            return record
        assert record.retired_at is not None
        try:
            boundary = record.retired_at + _RETIRING_KEY_LIFETIME
        except (OverflowError, ValueError):
            return None
        if record.retired_at <= observed < boundary:
            return record
        return None


class ApplicationSessionTokenCodec:
    """Issue, strictly decode, and digest opaque ``s1`` session tokens."""

    __slots__ = ("_entropy", "_keyring")

    def __init__(
        self,
        keyring: SessionHmacKeyring,
        *,
        entropy: typing.Callable[[], bytes] | None = None,
    ) -> None:
        if type(keyring) is not SessionHmacKeyring:
            raise ValueError(_CODEC_ERROR)
        if entropy is not None and not callable(entropy):
            raise ValueError(_CODEC_ERROR)
        self._keyring = keyring
        self._entropy = (
            entropy if entropy is not None else lambda: secrets.token_bytes(32)
        )

    def __repr__(self) -> str:
        return "ApplicationSessionTokenCodec()"

    def issue(self) -> _IssuedApplicationSessionToken:
        try:
            entropy_value = self._entropy()
        except Exception:
            raise ValueError(_CODEC_ERROR) from None
        raw_session_bytes = _exact_bytes(entropy_value, 32, message=_CODEC_ERROR)
        active = self._keyring._active_key()
        payload = _canonical_payload(raw_session_bytes)
        wire_token = f"s1.{active.key_id}.{payload}"
        session_digest = _derive_session_digest(active.key_bytes, raw_session_bytes)
        return _IssuedApplicationSessionToken(
            wire_token=wire_token,
            key_id=active.key_id,
            raw_session_bytes=raw_session_bytes,
            session_digest=session_digest,
        )

    def decode_and_digest(
        self,
        token: str,
        *,
        observed_at: datetime,
    ) -> tuple[_DecodedApplicationSessionToken, bytes] | None:
        parsed = _parse_wire_token(token)
        if parsed is None:
            return None
        key_id, raw_session_bytes = parsed
        key = self._keyring._verification_key(key_id, observed_at)
        if key is None:
            return None
        decoded = _DecodedApplicationSessionToken(
            key_id=key_id,
            raw_session_bytes=raw_session_bytes,
        )
        return decoded, _derive_session_digest(key.key_bytes, raw_session_bytes)
