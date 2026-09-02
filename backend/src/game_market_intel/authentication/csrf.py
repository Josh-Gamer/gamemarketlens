"""Provider-neutral session-bound CSRF bootstrap primitives."""

from __future__ import annotations

import base64
import hmac
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from game_market_intel.authentication.current_session import (
    CurrentSessionResolution,
    CurrentSessionService,
    _CurrentSessionProofResolution,
)
from game_market_intel.authentication.session_security import (
    _CurrentApplicationSessionProof,
)

_KEYRING_ERROR = "CSRF HMAC keyring configuration is invalid."
_CODEC_ERROR = "Session-bound CSRF token codec configuration is invalid."
_SERVICE_CONFIG_ERROR = "Session CSRF bootstrap service configuration is invalid."
_SERVICE_INPUT_ERROR = "Session CSRF bootstrap service input is invalid."
_RESULT_ERROR = "Session CSRF bootstrap result is invalid."
_KEY_ID_CHARACTERS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"
)
_PAYLOAD_CHARACTERS = _KEY_ID_CHARACTERS
_CSRF_HMAC_DOMAIN = b"gmi.csrf.v1"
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


def _canonical_payload(value: bytes) -> str:
    exact = _exact_bytes(value, 32, message=_CODEC_ERROR)
    return base64.urlsafe_b64encode(exact).rstrip(b"=").decode("ascii")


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
    if version != "c1" or not _valid_key_id(key_id):
        return None
    csrf_hmac = _strict_payload_bytes(payload)
    if csrf_hmac is None:
        return None
    return key_id, csrf_hmac


def _derive_csrf_hmac(key_bytes: bytes, raw_session_bytes: bytes) -> bytes:
    key = _exact_bytes(key_bytes, 32, message=_CODEC_ERROR)
    raw = _exact_bytes(raw_session_bytes, 32, message=_CODEC_ERROR)
    return hmac.digest(key, _CSRF_HMAC_DOMAIN + b"\x00" + raw, "sha256")


@dataclass(frozen=True, slots=True)
class _CsrfHmacKeyRecord:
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
class _DecodedCsrfToken:
    key_id: str = field(repr=False)
    csrf_hmac: bytes = field(repr=False)

    def __post_init__(self) -> None:
        if not _valid_key_id(self.key_id):
            raise ValueError(_CODEC_ERROR)
        object.__setattr__(
            self,
            "csrf_hmac",
            _exact_bytes(self.csrf_hmac, 32, message=_CODEC_ERROR),
        )


@dataclass(frozen=True, slots=True, init=False, repr=False)
class CsrfHmacKeyring:
    """Immutable one-active, bounded-retiring CSRF HMAC keyring."""

    _active: _CsrfHmacKeyRecord
    _records: tuple[_CsrfHmacKeyRecord, ...]

    def __init__(
        self,
        *,
        active_key_id: str,
        active_key_bytes: bytes,
        retiring_keys: tuple[tuple[str, bytes, datetime], ...] = (),
    ) -> None:
        if type(retiring_keys) is not tuple or len(retiring_keys) > 2:
            raise ValueError(_KEYRING_ERROR)
        active = _CsrfHmacKeyRecord(
            key_id=active_key_id,
            key_bytes=active_key_bytes,
            state="active",
            retired_at=None,
        )
        retiring: list[_CsrfHmacKeyRecord] = []
        for item in retiring_keys:
            if type(item) is not tuple or len(item) != 3:
                raise ValueError(_KEYRING_ERROR)
            key_id, key_bytes, retired_at = item
            retiring.append(
                _CsrfHmacKeyRecord(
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
        return "CsrfHmacKeyring()"

    def _active_key(self) -> _CsrfHmacKeyRecord:
        return self._active

    def _verification_key(
        self,
        key_id: str,
        observed_at: datetime,
    ) -> _CsrfHmacKeyRecord | None:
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


class _SessionBoundCsrfTokenCodec:
    __slots__ = ("_keyring",)

    def __init__(self, keyring: CsrfHmacKeyring) -> None:
        if type(keyring) is not CsrfHmacKeyring:
            raise ValueError(_CODEC_ERROR)
        self._keyring = keyring

    def __repr__(self) -> str:
        return "_SessionBoundCsrfTokenCodec()"

    def issue(self, proof: _CurrentApplicationSessionProof) -> str:
        if type(proof) is not _CurrentApplicationSessionProof:
            raise ValueError(_CODEC_ERROR)
        active = self._keyring._active_key()
        csrf_hmac = _derive_csrf_hmac(active.key_bytes, proof.raw_session_bytes)
        return f"c1.{active.key_id}.{_canonical_payload(csrf_hmac)}"

    def verify(
        self,
        token: str,
        *,
        proof: _CurrentApplicationSessionProof,
        observed_at: datetime,
    ) -> bool:
        if type(proof) is not _CurrentApplicationSessionProof:
            return False
        parsed = _parse_wire_token(token)
        if parsed is None:
            return False
        key_id, supplied_hmac = parsed
        key = self._keyring._verification_key(key_id, observed_at)
        if key is None:
            return False
        try:
            expected_hmac = _derive_csrf_hmac(
                key.key_bytes,
                proof.raw_session_bytes,
            )
        except ValueError:
            return False
        decoded = _DecodedCsrfToken(key_id=key_id, csrf_hmac=supplied_hmac)
        return hmac.compare_digest(decoded.csrf_hmac, expected_hmac)


@dataclass(frozen=True, slots=True)
class SessionCsrfBootstrapResult:
    session_resolution: CurrentSessionResolution
    csrf_token: str | None = field(repr=False)

    def __post_init__(self) -> None:
        if type(self.session_resolution) is not CurrentSessionResolution:
            raise ValueError(_RESULT_ERROR)
        if self.session_resolution.outcome == "authenticated":
            if (
                type(self.csrf_token) is not str
                or _parse_wire_token(self.csrf_token) is None
            ):
                raise ValueError(_RESULT_ERROR)
        elif self.csrf_token is not None:
            raise ValueError(_RESULT_ERROR)


class SessionCsrfBootstrapService:
    """Resolve one current session and issue one proof-bound CSRF token."""

    __slots__ = ("_codec", "_current_session_service")

    def __init__(
        self,
        current_session_service: CurrentSessionService,
        *,
        csrf_keyring: CsrfHmacKeyring,
    ) -> None:
        if (
            type(current_session_service) is not CurrentSessionService
            or type(csrf_keyring) is not CsrfHmacKeyring
        ):
            raise ValueError(_SERVICE_CONFIG_ERROR)
        self._current_session_service = current_session_service
        self._codec = _SessionBoundCsrfTokenCodec(csrf_keyring)

    def __repr__(self) -> str:
        return "SessionCsrfBootstrapService()"

    def bootstrap(
        self,
        session_cookie: str | None,
        *,
        correlation_id: UUID,
    ) -> SessionCsrfBootstrapResult:
        if type(correlation_id) is not UUID or (
            session_cookie is not None and type(session_cookie) is not str
        ):
            raise ValueError(_SERVICE_INPUT_ERROR)
        try:
            proof_resolution = self._current_session_service._resolve_with_proof(
                session_cookie,
                correlation_id=correlation_id,
            )
            if type(proof_resolution) is not _CurrentSessionProofResolution:
                raise ValueError(_SERVICE_CONFIG_ERROR)
            resolution = proof_resolution.resolution
            if type(resolution) is not CurrentSessionResolution:
                raise ValueError(_SERVICE_CONFIG_ERROR)
            if resolution.outcome != "authenticated":
                if proof_resolution.proof is not None:
                    raise ValueError(_SERVICE_CONFIG_ERROR)
                return SessionCsrfBootstrapResult(resolution, None)
            proof = proof_resolution.proof
            if (
                type(proof) is not _CurrentApplicationSessionProof
                or proof.context != resolution.context
            ):
                raise ValueError(_SERVICE_CONFIG_ERROR)
            token = self._codec.issue(proof)
            return SessionCsrfBootstrapResult(resolution, token)
        except Exception:
            return SessionCsrfBootstrapResult(
                CurrentSessionResolution(
                    outcome="service_unavailable",
                    cookie_disposition="retain_cookie",
                    context=None,
                ),
                None,
            )
