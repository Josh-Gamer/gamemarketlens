"""Provider-neutral OIDC transaction security primitives."""

from __future__ import annotations

import base64
import hashlib
import hmac
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_TRANSACTION_ERROR = "invalid OIDC transaction material"
_KEY_ID_CHARACTERS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"
)
_BASE64URL_CHARACTERS = _KEY_ID_CHARACTERS
_RETIRING_LIFETIME = timedelta(minutes=10)
_HANDLE_DOMAIN = b"gmi.oidc.handle.v1"
_STATE_DOMAIN = b"gmi.oidc.state.v1"
_NONCE_DOMAIN = b"gmi.oidc.nonce.v1"
_PKCE_AAD_DOMAIN = b"gmi.oidc.pkce-envelope.v1"


def _copy_bytes(value: bytes) -> bytes:
    return memoryview(value).tobytes()


def _exact_bytes(value: object, length: int) -> bytes:
    if type(value) is not bytes or len(value) != length:
        raise ValueError(_TRANSACTION_ERROR)
    return _copy_bytes(value)


def _aware_utc(value: object) -> datetime:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(_TRANSACTION_ERROR)
    try:
        return value.astimezone(UTC)
    except (OverflowError, ValueError):
        raise ValueError(_TRANSACTION_ERROR) from None


def _valid_key_id(value: object, *, minimum: int, maximum: int) -> bool:
    return (
        type(value) is str
        and minimum <= len(value) <= maximum
        and value.isascii()
        and all(character in _KEY_ID_CHARACTERS for character in value)
    )


def _valid_bounded_text(value: object, *, maximum: int) -> bool:
    if (
        type(value) is not str
        or value != value.strip()
        or any(
            ord(character) < 32 or 127 <= ord(character) <= 159 for character in value
        )
    ):
        return False
    try:
        size = len(value.encode("utf-8"))
    except UnicodeError:
        return False
    return 1 <= size <= maximum


def _keys_are_pairwise_distinct(*values: bytes) -> bool:
    for index, value in enumerate(values):
        for other in values[index + 1 :]:
            if hmac.compare_digest(value, other):
                return False
    return True


@dataclass(frozen=True, slots=True, repr=False)
class _OidcTransactionHmacBundleRecord:
    bundle_key_id: str = field(repr=False)
    handle_key_bytes: bytes = field(repr=False)
    state_key_bytes: bytes = field(repr=False)
    nonce_key_bytes: bytes = field(repr=False)
    state: Literal["active", "retiring"] = field(repr=False)
    retired_at: datetime | None = field(repr=False)

    def __post_init__(self) -> None:
        if not _valid_key_id(self.bundle_key_id, minimum=8, maximum=8):
            raise ValueError(_TRANSACTION_ERROR)
        handle_key = _exact_bytes(self.handle_key_bytes, 32)
        state_key = _exact_bytes(self.state_key_bytes, 32)
        nonce_key = _exact_bytes(self.nonce_key_bytes, 32)
        if not _keys_are_pairwise_distinct(handle_key, state_key, nonce_key):
            raise ValueError(_TRANSACTION_ERROR)
        if self.state == "active":
            if self.retired_at is not None:
                raise ValueError(_TRANSACTION_ERROR)
        elif self.state == "retiring":
            if self.retired_at is None:
                raise ValueError(_TRANSACTION_ERROR)
            object.__setattr__(self, "retired_at", _aware_utc(self.retired_at))
        else:
            raise ValueError(_TRANSACTION_ERROR)
        object.__setattr__(self, "handle_key_bytes", handle_key)
        object.__setattr__(self, "state_key_bytes", state_key)
        object.__setattr__(self, "nonce_key_bytes", nonce_key)


@dataclass(frozen=True, slots=True, init=False, repr=False)
class OidcTransactionHmacKeyring:
    """Immutable active and bounded-retiring OIDC transaction HMAC bundles."""

    _active: _OidcTransactionHmacBundleRecord
    _records: tuple[_OidcTransactionHmacBundleRecord, ...]

    def __init__(
        self,
        *,
        active_bundle_key_id: str,
        active_handle_key_bytes: bytes,
        active_state_key_bytes: bytes,
        active_nonce_key_bytes: bytes,
        retiring_bundles: tuple[
            tuple[str, bytes, bytes, bytes, datetime],
            ...,
        ] = (),
    ) -> None:
        if type(retiring_bundles) is not tuple or len(retiring_bundles) > 2:
            raise ValueError(_TRANSACTION_ERROR)
        active = _OidcTransactionHmacBundleRecord(
            bundle_key_id=active_bundle_key_id,
            handle_key_bytes=active_handle_key_bytes,
            state_key_bytes=active_state_key_bytes,
            nonce_key_bytes=active_nonce_key_bytes,
            state="active",
            retired_at=None,
        )
        retiring: list[_OidcTransactionHmacBundleRecord] = []
        for item in retiring_bundles:
            if type(item) is not tuple or len(item) != 5:
                raise ValueError(_TRANSACTION_ERROR)
            bundle_key_id, handle_key, state_key, nonce_key, retired_at = item
            retiring.append(
                _OidcTransactionHmacBundleRecord(
                    bundle_key_id=bundle_key_id,
                    handle_key_bytes=handle_key,
                    state_key_bytes=state_key,
                    nonce_key_bytes=nonce_key,
                    state="retiring",
                    retired_at=retired_at,
                )
            )
        records = (active, *retiring)
        if len({record.bundle_key_id for record in records}) != len(records):
            raise ValueError(_TRANSACTION_ERROR)
        object.__setattr__(self, "_active", active)
        object.__setattr__(self, "_records", tuple(records))

    def __repr__(self) -> str:
        return "OidcTransactionHmacKeyring()"

    def _active_bundle(self) -> _OidcTransactionHmacBundleRecord:
        return self._active

    def _verification_bundle(
        self,
        bundle_key_id: str,
        *,
        observed_at: datetime,
    ) -> _OidcTransactionHmacBundleRecord | None:
        if not _valid_key_id(bundle_key_id, minimum=8, maximum=8):
            return None
        try:
            observed = _aware_utc(observed_at)
        except ValueError:
            return None
        record = next(
            (
                candidate
                for candidate in self._records
                if candidate.bundle_key_id == bundle_key_id
            ),
            None,
        )
        if record is None or record.state == "active":
            return record
        assert record.retired_at is not None
        try:
            deadline = record.retired_at + _RETIRING_LIFETIME
        except (OverflowError, ValueError):
            return None
        return record if record.retired_at <= observed < deadline else None


@dataclass(frozen=True, slots=True, repr=False)
class _OidcPkceSealingKeyRecord:
    key_id: str = field(repr=False)
    key_bytes: bytes = field(repr=False)
    state: Literal["active", "retiring"] = field(repr=False)
    retired_at: datetime | None = field(repr=False)

    def __post_init__(self) -> None:
        if not _valid_key_id(self.key_id, minimum=1, maximum=16):
            raise ValueError(_TRANSACTION_ERROR)
        object.__setattr__(self, "key_bytes", _exact_bytes(self.key_bytes, 32))
        if self.state == "active":
            if self.retired_at is not None:
                raise ValueError(_TRANSACTION_ERROR)
        elif self.state == "retiring":
            if self.retired_at is None:
                raise ValueError(_TRANSACTION_ERROR)
            object.__setattr__(self, "retired_at", _aware_utc(self.retired_at))
        else:
            raise ValueError(_TRANSACTION_ERROR)


@dataclass(frozen=True, slots=True, init=False, repr=False)
class OidcPkceSealingKeyring:
    """Immutable active and bounded-retiring PKCE AES-GCM sealing keys."""

    _active: _OidcPkceSealingKeyRecord
    _records: tuple[_OidcPkceSealingKeyRecord, ...]

    def __init__(
        self,
        *,
        active_key_id: str,
        active_key_bytes: bytes,
        retiring_keys: tuple[tuple[str, bytes, datetime], ...] = (),
    ) -> None:
        if type(retiring_keys) is not tuple or len(retiring_keys) > 2:
            raise ValueError(_TRANSACTION_ERROR)
        active = _OidcPkceSealingKeyRecord(
            key_id=active_key_id,
            key_bytes=active_key_bytes,
            state="active",
            retired_at=None,
        )
        retiring: list[_OidcPkceSealingKeyRecord] = []
        for item in retiring_keys:
            if type(item) is not tuple or len(item) != 3:
                raise ValueError(_TRANSACTION_ERROR)
            key_id, key_bytes, retired_at = item
            retiring.append(
                _OidcPkceSealingKeyRecord(
                    key_id=key_id,
                    key_bytes=key_bytes,
                    state="retiring",
                    retired_at=retired_at,
                )
            )
        records = (active, *retiring)
        if len({record.key_id for record in records}) != len(records):
            raise ValueError(_TRANSACTION_ERROR)
        object.__setattr__(self, "_active", active)
        object.__setattr__(self, "_records", tuple(records))

    def __repr__(self) -> str:
        return "OidcPkceSealingKeyring()"

    def _active_key(self) -> _OidcPkceSealingKeyRecord:
        return self._active

    def _decryption_key(
        self,
        key_id: str,
        *,
        observed_at: datetime,
    ) -> _OidcPkceSealingKeyRecord | None:
        if not _valid_key_id(key_id, minimum=1, maximum=16):
            return None
        try:
            observed = _aware_utc(observed_at)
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
            deadline = record.retired_at + _RETIRING_LIFETIME
        except (OverflowError, ValueError):
            return None
        return record if record.retired_at <= observed < deadline else None


@dataclass(frozen=True, slots=True, repr=False)
class _DecodedOidcTransactionCookie:
    bundle_key_id: str = field(repr=False)
    raw_handle: bytes = field(repr=False)

    def __post_init__(self) -> None:
        if not _valid_key_id(self.bundle_key_id, minimum=8, maximum=8):
            raise ValueError(_TRANSACTION_ERROR)
        object.__setattr__(self, "raw_handle", _exact_bytes(self.raw_handle, 32))


def _canonical_base64url_encode(value: bytes, *, decoded_length: int) -> str:
    raw = _exact_bytes(value, decoded_length)
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _strict_canonical_base64url_decode(
    value: str,
    *,
    decoded_length: int,
) -> bytes:
    if (
        type(value) is not str
        or not value
        or not value.isascii()
        or any(character not in _BASE64URL_CHARACTERS for character in value)
    ):
        raise ValueError(_TRANSACTION_ERROR)
    padding = "=" * (-len(value) % 4)
    try:
        decoded = base64.b64decode(
            (value + padding).encode("ascii"),
            altchars=b"-_",
            validate=True,
        )
    except (ValueError, UnicodeError):
        raise ValueError(_TRANSACTION_ERROR) from None
    raw = _exact_bytes(decoded, decoded_length)
    canonical = _canonical_base64url_encode(raw, decoded_length=decoded_length)
    if not hmac.compare_digest(value.encode("ascii"), canonical.encode("ascii")):
        raise ValueError(_TRANSACTION_ERROR)
    return raw


def _encode_transaction_cookie(bundle_key_id: str, raw_handle: bytes) -> str:
    if not _valid_key_id(bundle_key_id, minimum=8, maximum=8):
        raise ValueError(_TRANSACTION_ERROR)
    handle = _canonical_base64url_encode(raw_handle, decoded_length=32)
    wire = f"t1.{bundle_key_id}.{handle}"
    if len(wire) != 55 or not wire.isascii() or wire.count(".") != 2:
        raise ValueError(_TRANSACTION_ERROR)
    return wire


def _decode_transaction_cookie_wire(
    cookie_value: object,
) -> _DecodedOidcTransactionCookie:
    if (
        type(cookie_value) is not str
        or len(cookie_value) != 55
        or not cookie_value.isascii()
        or cookie_value.count(".") != 2
    ):
        raise ValueError(_TRANSACTION_ERROR)
    version, bundle_key_id, payload = cookie_value.split(".")
    if version != "t1" or not _valid_key_id(bundle_key_id, minimum=8, maximum=8):
        raise ValueError(_TRANSACTION_ERROR)
    raw_handle = _strict_canonical_base64url_decode(payload, decoded_length=32)
    return _DecodedOidcTransactionCookie(
        bundle_key_id=bundle_key_id,
        raw_handle=raw_handle,
    )


def _decode_transaction_cookie(
    cookie_value: object,
    *,
    keyring: OidcTransactionHmacKeyring,
    observed_at: datetime,
) -> tuple[_DecodedOidcTransactionCookie, _OidcTransactionHmacBundleRecord]:
    if type(keyring) is not OidcTransactionHmacKeyring:
        raise ValueError(_TRANSACTION_ERROR)
    decoded = _decode_transaction_cookie_wire(cookie_value)
    bundle = keyring._verification_bundle(
        decoded.bundle_key_id,
        observed_at=observed_at,
    )
    if bundle is None:
        raise ValueError(_TRANSACTION_ERROR)
    return decoded, bundle


def _derive_hmac_digest(key_bytes: bytes, raw_value: bytes, *, domain: bytes) -> bytes:
    key = _exact_bytes(key_bytes, 32)
    raw = _exact_bytes(raw_value, 32)
    return hmac.digest(key, domain + b"\x00" + raw, "sha256")


def _derive_handle_digest(key_bytes: bytes, raw_handle: bytes) -> bytes:
    return _derive_hmac_digest(key_bytes, raw_handle, domain=_HANDLE_DOMAIN)


def _derive_state_digest(key_bytes: bytes, raw_state: bytes) -> bytes:
    return _derive_hmac_digest(key_bytes, raw_state, domain=_STATE_DOMAIN)


def _derive_nonce_digest(key_bytes: bytes, raw_nonce: bytes) -> bytes:
    return _derive_hmac_digest(key_bytes, raw_nonce, domain=_NONCE_DOMAIN)


def _encode_pkce_verifier(raw_verifier: bytes) -> str:
    verifier = _canonical_base64url_encode(raw_verifier, decoded_length=32)
    if len(verifier) != 43:
        raise ValueError(_TRANSACTION_ERROR)
    return verifier


def _derive_pkce_challenge(verifier: str) -> str:
    raw_verifier = _strict_canonical_base64url_decode(verifier, decoded_length=32)
    canonical_verifier = _encode_pkce_verifier(raw_verifier)
    digest = hashlib.sha256(canonical_verifier.encode("ascii")).digest()
    challenge = _canonical_base64url_encode(digest, decoded_length=32)
    if len(challenge) != 43:
        raise ValueError(_TRANSACTION_ERROR)
    return challenge


def _build_pkce_aad(
    *,
    authorization_attempt_id: UUID,
    provider_issuer: str,
    client_identity: str,
    sealing_key_id: str,
) -> bytes:
    if (
        type(authorization_attempt_id) is not UUID
        or not _valid_bounded_text(provider_issuer, maximum=2048)
        or not _valid_bounded_text(client_identity, maximum=255)
        or not _valid_key_id(sealing_key_id, minimum=1, maximum=16)
    ):
        raise ValueError(_TRANSACTION_ERROR)
    try:
        issuer_bytes = provider_issuer.encode("utf-8")
        client_bytes = client_identity.encode("utf-8")
        key_id_bytes = sealing_key_id.encode("ascii")
        aad = (
            _PKCE_AAD_DOMAIN
            + b"\x00"
            + authorization_attempt_id.bytes
            + len(issuer_bytes).to_bytes(2, "big")
            + issuer_bytes
            + len(client_bytes).to_bytes(2, "big")
            + client_bytes
            + len(key_id_bytes).to_bytes(1, "big")
            + key_id_bytes
        )
    except (OverflowError, UnicodeError, ValueError):
        raise ValueError(_TRANSACTION_ERROR) from None
    if not 50 <= len(aad) <= 2366:
        raise ValueError(_TRANSACTION_ERROR)
    return aad


def _seal_pkce_verifier(
    raw_verifier: bytes,
    *,
    nonce: bytes,
    key_bytes: bytes,
    aad: bytes,
) -> bytes:
    raw = _exact_bytes(raw_verifier, 32)
    seal_nonce = _exact_bytes(nonce, 12)
    key = _exact_bytes(key_bytes, 32)
    if type(aad) is not bytes or not 50 <= len(aad) <= 2366:
        raise ValueError(_TRANSACTION_ERROR)
    aad_copy = _copy_bytes(aad)
    try:
        ciphertext_and_tag = AESGCM(key).encrypt(seal_nonce, raw, aad_copy)
    except Exception:
        raise ValueError(_TRANSACTION_ERROR) from None
    if type(ciphertext_and_tag) is not bytes or len(ciphertext_and_tag) != 48:
        raise ValueError(_TRANSACTION_ERROR)
    envelope = b"\x01" + seal_nonce + ciphertext_and_tag
    if len(envelope) != 61:
        raise ValueError(_TRANSACTION_ERROR)
    return envelope


def _unseal_pkce_verifier(
    envelope: bytes,
    *,
    key_bytes: bytes,
    aad: bytes,
) -> bytes:
    sealed = _exact_bytes(envelope, 61)
    key = _exact_bytes(key_bytes, 32)
    if sealed[0] != 1 or type(aad) is not bytes or not 50 <= len(aad) <= 2366:
        raise ValueError(_TRANSACTION_ERROR)
    aad_copy = _copy_bytes(aad)
    try:
        plaintext = AESGCM(key).decrypt(sealed[1:13], sealed[13:], aad_copy)
    except InvalidTag:
        raise ValueError(_TRANSACTION_ERROR) from None
    except Exception:
        raise ValueError(_TRANSACTION_ERROR) from None
    return _exact_bytes(plaintext, 32)


def _unseal_pkce_verifier_from_keyring(
    envelope: bytes,
    *,
    sealing_key_id: str,
    keyring: OidcPkceSealingKeyring,
    observed_at: datetime,
    aad: bytes,
) -> bytes:
    if type(keyring) is not OidcPkceSealingKeyring:
        raise ValueError(_TRANSACTION_ERROR)
    key = keyring._decryption_key(sealing_key_id, observed_at=observed_at)
    if key is None:
        raise ValueError(_TRANSACTION_ERROR)
    return _unseal_pkce_verifier(envelope, key_bytes=key.key_bytes, aad=aad)
