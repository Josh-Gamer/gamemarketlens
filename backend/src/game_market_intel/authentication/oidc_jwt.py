"""Strict fixed-RS256 validation for provider-neutral OIDC ID tokens."""

from __future__ import annotations

import base64
import hashlib
import hmac
import inspect
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from types import MappingProxyType
from typing import cast

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.types import Options

from game_market_intel.authentication.oidc_discovery import ValidatedOidcJwk
from game_market_intel.authentication.oidc_json import (
    _deep_freeze_oidc_json,
    _oidc_json_exact_equal,
    _parse_oidc_json_object,
)
from game_market_intel.authentication.oidc_transaction import (
    _strict_canonical_base64url_decode,
)

_ID_TOKEN_ERROR = "invalid OIDC ID token"
_PROVIDER_KEY_ERROR = "invalid OIDC provider key"
_PROVIDER_POLICY_ERROR = "invalid OIDC provider claim policy"
_BASE64URL = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
)
_PROTECTED_HEADER_MEMBERS = frozenset({"alg", "kid", "typ"})
_MAX_UNIX_SECOND = 253402300799
_PYJWT_OPTIONS: Options = {
    "verify_signature": True,
    "verify_exp": False,
    "verify_iat": False,
    "verify_nbf": False,
    "verify_aud": False,
    "verify_iss": False,
    "verify_sub": False,
    "verify_jti": False,
    "enforce_minimum_key_length": True,
    "require": [],
}


class _OidcIdTokenValidationError(ValueError):
    pass


class _OidcProviderKeyError(ValueError):
    pass


class _OidcProviderClaimPolicyError(ValueError):
    pass


def _invalid_id_token() -> _OidcIdTokenValidationError:
    return _OidcIdTokenValidationError(_ID_TOKEN_ERROR)


def _invalid_provider_key() -> _OidcProviderKeyError:
    return _OidcProviderKeyError(_PROVIDER_KEY_ERROR)


def _invalid_provider_policy() -> _OidcProviderClaimPolicyError:
    return _OidcProviderClaimPolicyError(_PROVIDER_POLICY_ERROR)


def _has_control(value: str) -> bool:
    return any(
        ord(character) < 32 or 127 <= ord(character) <= 159 for character in value
    )


def _valid_issuer(value: object) -> bool:
    if type(value) is not str or not value or "\x00" in value or _has_control(value):
        return False
    try:
        return 1 <= len(value.encode("utf-8")) <= 2048
    except UnicodeError:
        return False


def _valid_subject(value: object) -> bool:
    return (
        type(value) is str
        and 1 <= len(value) <= 255
        and value.isascii()
        and not _has_control(value)
    )


def _valid_raw_email(value: object) -> bool:
    if type(value) is not str or value.count("@") != 1 or _has_control(value):
        return False
    if any(character.isspace() for character in value):
        return False
    local_part, domain_part = value.split("@")
    if not local_part or not domain_part:
        return False
    try:
        local_bytes = local_part.encode("utf-8", "strict")
        domain_bytes = domain_part.encode("utf-8", "strict")
        total_bytes = value.encode("utf-8", "strict")
    except UnicodeError:
        return False
    return (
        1 <= len(total_bytes) <= 254
        and len(local_bytes) <= 64
        and len(domain_bytes) <= 253
    )


def _valid_nonce(value: object) -> bool:
    if type(value) is not str or len(value) != 43 or not value.isascii():
        return False
    try:
        _strict_canonical_base64url_decode(value, decoded_length=32)
    except ValueError:
        return False
    return True


def _valid_authentication_methods(value: object) -> bool:
    """Bounded internal projection of a previously verified optional AMR claim."""
    return (
        type(value) is tuple
        and len(value) <= 8
        and all(
            type(member) is str
            and 1 <= len(member) <= 64
            and member.isascii()
            and not _has_control(member)
            for member in value
        )
        and len(set(value)) == len(value)
    )


@dataclass(frozen=True, slots=True, repr=False)
class OidcValidatedIdTokenClaims:
    """Verified signed claims only; MFA does not itself grant application access."""

    issuer: str
    subject: str
    verified_email: str
    nonce: str
    auth_time: int | None = None
    issued_at: int | None = None
    authentication_methods: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for value in (self.auth_time, self.issued_at):
            if value is not None and (
                type(value) is not int or not 0 <= value <= _MAX_UNIX_SECOND
            ):
                raise _invalid_id_token()
        if (
            not _valid_issuer(self.issuer)
            or not _valid_subject(self.subject)
            or not _valid_raw_email(self.verified_email)
            or not _valid_nonce(self.nonce)
            or not _valid_authentication_methods(self.authentication_methods)
        ):
            raise _invalid_id_token()

    def __repr__(self) -> str:
        return "<OidcValidatedIdTokenClaims redacted>"


def _is_frozen_json(value: object) -> bool:
    if type(value) is MappingProxyType:
        return all(
            type(key) is str and _is_frozen_json(child) for key, child in value.items()
        )
    if type(value) is tuple:
        return all(_is_frozen_json(child) for child in value)
    return type(value) in (type(None), bool, int, float, str) and (
        type(value) is not float or math.isfinite(value)
    )


class OidcProviderClaimPolicy:
    __slots__ = ("_validator",)

    def __init__(
        self,
        *,
        validator: Callable[[Mapping[str, object]], bool],
    ) -> None:
        call_method = getattr(validator, "__call__", None)
        if (
            not callable(validator)
            or inspect.iscoroutinefunction(validator)
            or inspect.iscoroutinefunction(call_method)
        ):
            raise _invalid_provider_policy()
        self._validator = validator

    def __repr__(self) -> str:
        return "OidcProviderClaimPolicy()"

    def validate(self, claims: Mapping[str, object]) -> bool:
        if type(claims) is not MappingProxyType or not _is_frozen_json(claims):
            raise _invalid_provider_policy()
        try:
            result = self._validator(claims)
        except Exception:
            raise _invalid_provider_policy() from None
        if type(result) is not bool:
            raise _invalid_provider_policy()
        return result


@dataclass(frozen=True, slots=True, repr=False)
class _PreparsedOidcIdToken:
    compact_token: bytes
    header: Mapping[str, object]
    payload: Mapping[str, object]
    signature: bytes
    kid: str

    def __repr__(self) -> str:
        return "<_PreparsedOidcIdToken redacted>"


def _canonical_segment_decode(
    value: str,
    *,
    decoded_limit: int,
    require_nonempty: bool = True,
) -> bytes:
    if (
        type(value) is not str
        or (require_nonempty and not value)
        or not value.isascii()
        or any(character not in _BASE64URL for character in value)
    ):
        raise _invalid_id_token()
    try:
        decoded = base64.b64decode(
            (value + "=" * (-len(value) % 4)).encode("ascii"),
            altchars=b"-_",
            validate=True,
        )
    except (UnicodeError, ValueError):
        raise _invalid_id_token() from None
    if (require_nonempty and not decoded) or len(decoded) > decoded_limit:
        raise _invalid_id_token()
    canonical = base64.urlsafe_b64encode(decoded).rstrip(b"=").decode("ascii")
    if not hmac.compare_digest(value, canonical):
        raise _invalid_id_token()
    return decoded


def _valid_kid(value: object) -> bool:
    return (
        type(value) is str
        and 1 <= len(value) <= 128
        and value.isascii()
        and all(0x21 <= ord(character) <= 0x7E for character in value)
    )


def _preparse_oidc_id_token(id_token: str) -> _PreparsedOidcIdToken:
    if type(id_token) is not str:
        raise _invalid_id_token()
    try:
        compact_token = id_token.encode("ascii", "strict")
    except UnicodeError:
        raise _invalid_id_token() from None
    if (
        not 1 <= len(compact_token) <= 32768
        or id_token.count(".") != 2
        or any(character.isspace() for character in id_token)
    ):
        raise _invalid_id_token()
    header_segment, payload_segment, signature_segment = id_token.split(".")
    if (
        not 1 <= len(header_segment) <= 4096
        or not 1 <= len(payload_segment) <= 24576
        or not 1 <= len(signature_segment) <= 1366
    ):
        raise _invalid_id_token()
    header_bytes = _canonical_segment_decode(header_segment, decoded_limit=3072)
    payload_bytes = _canonical_segment_decode(payload_segment, decoded_limit=18432)
    signature = _canonical_segment_decode(signature_segment, decoded_limit=1024)
    try:
        header = _parse_oidc_json_object(header_bytes)
        payload = _parse_oidc_json_object(payload_bytes)
    except ValueError:
        raise _invalid_id_token() from None
    if set(header) - _PROTECTED_HEADER_MEMBERS:
        raise _invalid_id_token()
    algorithm = header.get("alg")
    kid = header.get("kid")
    token_type = header.get("typ")
    if (
        type(algorithm) is not str
        or algorithm != "RS256"
        or not _valid_kid(kid)
        or ("typ" in header and (type(token_type) is not str or token_type != "JWT"))
    ):
        raise _invalid_id_token()
    assert type(kid) is str
    return _PreparsedOidcIdToken(
        compact_token,
        MappingProxyType(dict(header)),
        MappingProxyType(dict(payload)),
        signature,
        kid,
    )


def _claim_validation_timestamp(value: object) -> int:
    if type(value) is not datetime or value.tzinfo is None or value.utcoffset() is None:
        raise _invalid_provider_key()
    try:
        normalized = value.astimezone(UTC)
        timestamp = normalized.timestamp()
    except (OverflowError, OSError, ValueError):
        raise _invalid_provider_key() from None
    if not math.isfinite(timestamp):
        raise _invalid_provider_key()
    result = int(timestamp)
    if not 0 <= result <= _MAX_UNIX_SECOND:
        raise _invalid_provider_key()
    return result


def _construct_rsa_public_key(
    preparsed: _PreparsedOidcIdToken,
    jwk: ValidatedOidcJwk,
) -> rsa.RSAPublicKey:
    if (
        type(preparsed) is not _PreparsedOidcIdToken
        or type(jwk) is not ValidatedOidcJwk
        or not _valid_kid(jwk.kid)
        or type(jwk.modulus) is not int
        or not 2048 <= jwk.modulus.bit_length() <= 8192
        or jwk.modulus % 2 != 1
        or type(jwk.exponent) is not int
        or not 3 <= jwk.exponent <= 4294967295
        or jwk.exponent % 2 != 1
        or preparsed.kid != jwk.kid
    ):
        raise _invalid_provider_key()
    signature_length = (jwk.modulus.bit_length() + 7) // 8
    if len(preparsed.signature) != signature_length:
        raise _invalid_id_token()
    try:
        return rsa.RSAPublicNumbers(jwk.exponent, jwk.modulus).public_key()
    except Exception:
        raise _invalid_provider_key() from None


def _numeric_date(claims: Mapping[str, object], name: str) -> int:
    value = claims.get(name)
    if type(value) is not int or not 0 <= value <= _MAX_UNIX_SECOND:
        raise _invalid_id_token()
    return value


def _validate_audience(claims: Mapping[str, object], client_identity: str) -> None:
    audience = claims.get("aud")
    valid_string = type(audience) is str and audience == client_identity
    valid_list = (
        type(audience) is list
        and len(audience) == 1
        and type(audience[0]) is str
        and audience[0] == client_identity
    )
    if not (valid_string or valid_list):
        raise _invalid_id_token()
    if "azp" in claims:
        azp = claims["azp"]
        if type(azp) is not str or azp != client_identity:
            raise _invalid_id_token()


def _validate_times(claims: Mapping[str, object], now: int) -> None:
    expires = _numeric_date(claims, "exp")
    issued_at = _numeric_date(claims, "iat")
    if now >= expires + 60 or not now - 300 <= issued_at <= now + 60:
        raise _invalid_id_token()
    if "nbf" in claims and _numeric_date(claims, "nbf") > now + 60:
        raise _invalid_id_token()
    if "auth_time" in claims and _numeric_date(claims, "auth_time") > now + 60:
        raise _invalid_id_token()


def _validate_amr(claims: Mapping[str, object]) -> None:
    if "amr" not in claims:
        return
    value = claims["amr"]
    if type(value) is not list or not 1 <= len(value) <= 8:
        raise _invalid_id_token()
    if any(
        type(member) is not str
        or not 1 <= len(member) <= 64
        or not member.isascii()
        or _has_control(member)
        for member in value
    ) or len(set(value)) != len(value):
        raise _invalid_id_token()


def _validate_hash_claim(
    claims: Mapping[str, object],
    name: str,
    source: str,
) -> None:
    if name not in claims:
        return
    value = claims[name]
    if type(value) is not str or len(value) != 22 or not value.isascii():
        raise _invalid_id_token()
    try:
        _strict_canonical_base64url_decode(value, decoded_length=16)
        expected = (
            base64.urlsafe_b64encode(
                hashlib.sha256(source.encode("ascii")).digest()[:16]
            )
            .rstrip(b"=")
            .decode("ascii")
        )
    except (UnicodeError, ValueError):
        raise _invalid_id_token() from None
    if not hmac.compare_digest(value, expected):
        raise _invalid_id_token()


def _validate_preparsed_oidc_id_token(
    preparsed: _PreparsedOidcIdToken,
    *,
    jwk: ValidatedOidcJwk,
    expected_issuer: str,
    client_identity: str,
    now: int,
    access_token: str,
    authorization_code: str,
    provider_claim_policy: OidcProviderClaimPolicy,
) -> OidcValidatedIdTokenClaims:
    if (
        type(preparsed) is not _PreparsedOidcIdToken
        or not _valid_issuer(expected_issuer)
        or type(client_identity) is not str
        or not client_identity
        or type(now) is not int
        or not 0 <= now <= _MAX_UNIX_SECOND
        or type(access_token) is not str
        or type(authorization_code) is not str
        or type(provider_claim_policy) is not OidcProviderClaimPolicy
    ):
        raise _invalid_id_token()
    public_key = _construct_rsa_public_key(preparsed, jwk)
    try:
        decoded = jwt.decode_complete(
            preparsed.compact_token,
            key=public_key,
            algorithms=["RS256"],
            options=cast(Options, dict(_PYJWT_OPTIONS)),
        )
    except jwt.PyJWTError:
        raise _invalid_id_token() from None
    except Exception:
        raise _invalid_id_token() from None
    if type(decoded) is not dict or set(decoded) != {"payload", "header", "signature"}:
        raise _invalid_id_token()
    header = decoded["header"]
    payload = decoded["payload"]
    signature = decoded["signature"]
    if (
        not isinstance(header, Mapping)
        or not isinstance(payload, Mapping)
        or type(signature) is not bytes
        or not _oidc_json_exact_equal(header, preparsed.header)
        or not _oidc_json_exact_equal(payload, preparsed.payload)
        or not hmac.compare_digest(signature, preparsed.signature)
    ):
        raise _invalid_id_token()
    claims = preparsed.payload
    issuer = claims.get("iss")
    if type(issuer) is not str or issuer != expected_issuer:
        raise _invalid_id_token()
    _validate_audience(claims, client_identity)
    _validate_times(claims, now)
    subject = claims.get("sub")
    email = claims.get("email")
    verified = claims.get("email_verified")
    nonce = claims.get("nonce")
    if (
        not _valid_subject(subject)
        or not _valid_raw_email(email)
        or type(verified) is not bool
        or verified is not True
        or not _valid_nonce(nonce)
    ):
        raise _invalid_id_token()
    _validate_amr(claims)
    _validate_hash_claim(claims, "at_hash", access_token)
    _validate_hash_claim(claims, "c_hash", authorization_code)
    frozen = _deep_freeze_oidc_json(dict(claims))
    if not isinstance(frozen, Mapping):
        raise _invalid_id_token()
    frozen_claims = cast(Mapping[str, object], frozen)
    if not provider_claim_policy.validate(frozen_claims):
        raise _invalid_id_token()
    assert type(issuer) is str
    assert type(subject) is str
    assert type(email) is str
    assert type(nonce) is str
    return OidcValidatedIdTokenClaims(
        issuer,
        subject,
        email,
        nonce,
        _numeric_date(claims, "auth_time") if "auth_time" in claims else None,
        _numeric_date(claims, "iat"),
        tuple(cast(list[str], claims.get("amr", []))),
    )
