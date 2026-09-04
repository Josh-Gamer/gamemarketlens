"""Provider-neutral verified-email normalization primitives."""

from __future__ import annotations

import sys
import unicodedata
from dataclasses import dataclass, field

import idna

__all__ = (
    "NormalizedVerifiedEmail",
    "normalize_verified_email",
)

_NORMALIZER_PROFILE_ID = "gmi_verified_email_v1"
_EXPECTED_IDNA_UNICODE_VERSION = "17.0.0"
_NORMALIZATION_ERROR = "Verified email normalization failed."
_DOMAIN_EDGE_SEPARATORS = frozenset({".", "\u3002", "\uff0e", "\uff61"})
_DOMAIN_CHARACTERS = frozenset("abcdefghijklmnopqrstuvwxyz0123456789.-")


def _normalizer_runtime_profile() -> tuple[str, str, str, str, str]:
    return (
        _NORMALIZER_PROFILE_ID,
        f"{sys.version_info.major}.{sys.version_info.minor}",
        unicodedata.unidata_version,
        idna.__version__,
        idna.unicode_version,
    )


def _normalization_failure() -> ValueError:
    return ValueError(_NORMALIZATION_ERROR)


def _require_expected_profile() -> None:
    if idna.unicode_version != _EXPECTED_IDNA_UNICODE_VERSION:
        raise _normalization_failure()


def _is_noncharacter(code_point: int) -> bool:
    return 0xFDD0 <= code_point <= 0xFDEF or (
        code_point <= 0x10FFFF and code_point & 0xFFFF in {0xFFFE, 0xFFFF}
    )


def _safe_text_bytes(value: object) -> bytes:
    if type(value) is not str:
        raise _normalization_failure()
    try:
        encoded = value.encode("utf-8", "strict")
    except UnicodeError:
        raise _normalization_failure() from None
    for character in value:
        code_point = ord(character)
        if (
            code_point == 0
            or code_point < 32
            or 127 <= code_point <= 159
            or character.isspace()
            or _is_noncharacter(code_point)
            or unicodedata.category(character) == "Cn"
        ):
            raise _normalization_failure()
    return encoded


def _bounded_safe_text_bytes(value: object, *, minimum: int, maximum: int) -> bytes:
    encoded = _safe_text_bytes(value)
    if not minimum <= len(encoded) <= maximum:
        raise _normalization_failure()
    return encoded


def _canonical_ascii_domain(raw_domain: str) -> str:
    if raw_domain[0] in _DOMAIN_EDGE_SEPARATORS or raw_domain[-1] in (
        _DOMAIN_EDGE_SEPARATORS
    ):
        raise _normalization_failure()
    try:
        remapped_domain = idna.uts46_remap(
            raw_domain,
            std3_rules=True,
        )
    except idna.IDNAError:
        raise _normalization_failure() from None
    if (
        not remapped_domain
        or remapped_domain.startswith(".")
        or remapped_domain.endswith(".")
        or ".." in remapped_domain
        or any(not label for label in remapped_domain.split("."))
    ):
        raise _normalization_failure()
    try:
        ascii_domain_bytes = idna.encode(
            remapped_domain,
            strict=True,
            uts46=False,
        )
    except idna.IDNAError:
        raise _normalization_failure() from None
    try:
        ascii_domain = ascii_domain_bytes.decode("ascii", "strict")
    except UnicodeError:
        raise _normalization_failure() from None
    if ascii_domain != ascii_domain.lower():
        raise _normalization_failure()
    labels = ascii_domain_bytes.split(b".")
    if not 1 <= len(ascii_domain_bytes) <= 253 or any(
        not 1 <= len(label) <= 63 for label in labels
    ):
        raise _normalization_failure()
    try:
        unicode_domain = idna.decode(
            ascii_domain_bytes,
            strict=True,
            uts46=False,
            display=False,
        )
        round_trip = idna.encode(
            unicode_domain,
            strict=True,
            uts46=False,
        )
    except idna.IDNAError:
        raise _normalization_failure() from None
    if round_trip != ascii_domain_bytes:
        raise _normalization_failure()
    return ascii_domain


def _storage_lexical_boundary(value: str) -> bool:
    try:
        encoded = value.encode("utf-8", "strict")
    except UnicodeError:
        return False
    if not 3 <= len(encoded) <= 320 or value.count("@") != 1:
        return False
    local_part, domain_part = value.split("@")
    return (
        bool(local_part)
        and bool(domain_part)
        and domain_part.isascii()
        and all(character in _DOMAIN_CHARACTERS for character in domain_part)
        and not domain_part.startswith(".")
        and not domain_part.endswith(".")
        and ".." not in domain_part
    )


def _normalize_to_text(value: object) -> str:
    _require_expected_profile()
    raw_bytes = _bounded_safe_text_bytes(value, minimum=3, maximum=254)
    assert type(value) is str
    if value.count("@") != 1:
        raise _normalization_failure()
    raw_local, raw_domain = value.split("@")
    if not raw_local or not raw_domain:
        raise _normalization_failure()
    _bounded_safe_text_bytes(raw_local, minimum=1, maximum=64)
    _safe_text_bytes(raw_domain)
    if len(raw_bytes) < 3:
        raise _normalization_failure()

    nfc_local = unicodedata.normalize("NFC", raw_local)
    _bounded_safe_text_bytes(nfc_local, minimum=1, maximum=64)
    folded_local = nfc_local.casefold()
    _bounded_safe_text_bytes(folded_local, minimum=1, maximum=64)

    ascii_domain = _canonical_ascii_domain(raw_domain)
    normalized = f"{folded_local}@{ascii_domain}"
    _bounded_safe_text_bytes(normalized, minimum=3, maximum=254)
    if not _storage_lexical_boundary(normalized):
        raise _normalization_failure()
    return normalized


@dataclass(frozen=True, slots=True, repr=False)
class NormalizedVerifiedEmail:
    normalized_email: str = field(repr=False)

    def __post_init__(self) -> None:
        try:
            canonical = _normalize_to_text(self.normalized_email)
        except ValueError:
            raise _normalization_failure() from None
        if canonical != self.normalized_email:
            raise _normalization_failure()

    def __repr__(self) -> str:
        return "<NormalizedVerifiedEmail redacted>"


def normalize_verified_email(value: str) -> NormalizedVerifiedEmail:
    try:
        normalized = _normalize_to_text(value)
        return NormalizedVerifiedEmail(normalized)
    except ValueError:
        raise _normalization_failure() from None
