"""R5 transport authentication. No database, environment or provider access."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

PATH = "/api/v1/auth/password-change-events"
NAMESPACE = "auth0-post-change-password-v1"
POLICY_VERSION = "r5-fresh-auth-300-v1"
AUTHENTICATION_SECONDS = 300
CLOCK_SKEW_SECONDS = 60
SIGNATURE_WINDOW_SECONDS = 60
MAX_BODY_BYTES = 4096
DOMAIN = "GMI-PASSWORD-CHANGE\n1"
_FIELDS = frozenset(
    {
        "v",
        "issuer",
        "tenant",
        "connection_id",
        "connection_strategy",
        "subject",
        "last_password_reset",
    }
)
_TIMESTAMP = re.compile(
    r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(?:\.([0-9]{1,9}))?Z"
)


class PasswordChangeRejected(ValueError):
    def __init__(self) -> None:
        super().__init__("Password-change notification rejected.")


def _text(value: object, maximum: int) -> str:
    if (
        type(value) is not str
        or not 1 <= len(value) <= maximum
        or not value.isascii()
        or value != value.strip()
        or any(ord(c) < 33 or ord(c) > 126 for c in value)
    ):
        raise PasswordChangeRejected()
    return value


@dataclass(frozen=True, slots=True, repr=False)
class PasswordChangeConfiguration:
    issuer: str
    target_origin: str
    tenant: str
    connection_id: str
    key_id: str
    key: bytes = field(repr=False)

    def __post_init__(self) -> None:
        for name, limit in (
            ("issuer", 2048),
            ("target_origin", 2048),
            ("tenant", 128),
            ("connection_id", 128),
            ("key_id", 32),
        ):
            _text(getattr(self, name), limit)
        for value in (self.issuer, self.target_origin):
            parsed = urlsplit(value)
            if (
                parsed.scheme != "https"
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.query
                or parsed.fragment
                or parsed.port not in (None, 443)
                or parsed.path not in ("", "/")
                or parsed.netloc != parsed.hostname
            ):
                raise PasswordChangeRejected()
        if (
            not self.issuer.endswith("/")
            or self.target_origin.endswith("/")
            or re.fullmatch(r"[A-Za-z0-9_-]{1,32}", self.key_id) is None
            or type(self.key) is not bytes
            or len(self.key) != 32
        ):
            raise PasswordChangeRejected()

    def __repr__(self) -> str:
        return "PasswordChangeConfiguration()"


def signing_bytes(
    *, origin: str, key_id: str, sent_at: str, delivery_id: str, digest: str
) -> bytes:
    if (
        re.fullmatch(r"[0-9]{1,10}", sent_at) is None
        or str(int(sent_at)) != sent_at
        or re.fullmatch(r"[A-Za-z0-9_-]{1,32}", key_id) is None
        or re.fullmatch(r"[0-9a-f]{64}", digest) is None
    ):
        raise PasswordChangeRejected()
    try:
        delivery = UUID(delivery_id)
        if str(delivery) != delivery_id or delivery.version != 4:
            raise ValueError
    except ValueError:
        raise PasswordChangeRejected() from None
    _text(origin, 2048)
    return "\n".join(
        (DOMAIN, "POST", PATH, origin, key_id, sent_at, delivery_id, digest)
    ).encode("ascii")


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise PasswordChangeRejected()
        result[key] = value
    return result


def _constant(value: str) -> None:
    del value
    raise PasswordChangeRejected()


@dataclass(frozen=True, slots=True, repr=False)
class VerifiedPasswordChange:
    delivery_id: UUID
    digest: bytes
    issuer: str
    subject: str
    reset_text: str | None
    cutoff_second: int | None
    sent_at: datetime
    received_at: datetime

    def __repr__(self) -> str:
        return "VerifiedPasswordChange()"


def reset_cutoff(value: str | None, received_at: datetime) -> int | None:
    """Retain raw precision; auth_time must exceed ceil(reset time).

    Equal/older events never advance the cutoff. Same-precision changes cannot
    be distinguished. Missing/malformed values or timestamps more than 60 seconds
    ahead have no cutoff effect.
    Reception time is only a future-value bound, never a replacement event time.
    """
    if value is None:
        return None
    match = _TIMESTAMP.fullmatch(value)
    if match is None:
        return None
    try:
        whole = int(datetime.fromisoformat(match[1] + "+00:00").timestamp())
        cutoff = whole + int(bool(match[2] and any(c != "0" for c in match[2])))
        if whole < 0 or cutoff > received_at.timestamp() + CLOCK_SKEW_SECONDS:
            return None
        return cutoff
    except (ValueError, OverflowError, OSError):
        return None


def authenticate_password_change(
    *,
    configuration: PasswordChangeConfiguration,
    method: str,
    scheme: str,
    path: str,
    raw_path: bytes,
    query: bytes,
    root_path: str,
    headers: list[tuple[bytes, bytes]],
    body: bytes,
    received_at: datetime,
) -> VerifiedPasswordChange:
    """Reject all framing/target/signature errors before any business side effect."""
    try:
        if (
            method != "POST"
            or scheme != "https"
            or path != PATH
            or raw_path != PATH.encode("ascii")
            or query
            or root_path
            or type(body) is not bytes
            or not 1 <= len(body) <= MAX_BODY_BYTES
            or received_at.tzinfo is None
            or len(headers) > 32
        ):
            raise PasswordChangeRejected()
        fields: dict[bytes, str] = {}
        size = 0
        for name, value in headers:
            size += len(name) + len(value)
            if (
                size > 8192
                or name != name.lower()
                or name in fields
                or re.fullmatch(rb"[a-z0-9-]+", name) is None
                or any(c < 32 or c > 126 for c in value)
            ):
                raise PasswordChangeRejected()
            fields[name] = value.decode("ascii")
        if any(
            name in fields
            for name in (
                b"authorization",
                b"cookie",
                b"transfer-encoding",
                b"content-encoding",
                b"x-http-method-override",
                b"x-method-override",
                b"x-http-method",
            )
        ):
            raise PasswordChangeRejected()
        if (
            fields.get(b"host") != urlsplit(configuration.target_origin).netloc
            or fields.get(b"content-type") != "application/json"
            or fields.get(b"content-length") != str(len(body))
        ):
            raise PasswordChangeRejected()
        key_id = fields[b"x-gmi-key-id"]
        sent = fields[b"x-gmi-sent-at"]
        delivery = fields[b"x-gmi-delivery-id"]
        signature = fields[b"x-gmi-signature"]
        digest = hashlib.sha256(body).digest()
        canonical = signing_bytes(
            origin=configuration.target_origin,
            key_id=key_id,
            sent_at=sent,
            delivery_id=delivery,
            digest=digest.hex(),
        )
        if (
            key_id != configuration.key_id
            or re.fullmatch(r"v1=[0-9a-f]{64}", signature) is None
            or abs(received_at.timestamp() - int(sent)) > SIGNATURE_WINDOW_SECONDS
            or not hmac.compare_digest(
                signature[3:],
                hmac.new(configuration.key, canonical, hashlib.sha256).hexdigest(),
            )
        ):
            raise PasswordChangeRejected()
        payload = json.loads(
            body.decode("utf-8", "strict"),
            object_pairs_hook=_unique,
            parse_constant=_constant,
        )
        if type(payload) is not dict or payload.keys() != _FIELDS:
            raise PasswordChangeRejected()
        if (
            type(payload["v"]) is not int
            or payload["v"] != 1
            or payload["issuer"] != configuration.issuer
            or payload["tenant"] != configuration.tenant
            or payload["connection_id"] != configuration.connection_id
            or payload["connection_strategy"] != "auth0"
        ):
            raise PasswordChangeRejected()
        subject = _text(payload["subject"], 255)
        reset = payload["last_password_reset"]
        if reset is not None:
            reset = _text(reset, 40)
        return VerifiedPasswordChange(
            UUID(delivery),
            digest,
            configuration.issuer,
            subject,
            reset,
            reset_cutoff(reset, received_at),
            datetime.fromtimestamp(int(sent), UTC),
            received_at.astimezone(UTC),
        )
    except (
        ValueError,
        TypeError,
        KeyError,
        UnicodeError,
        OverflowError,
        RecursionError,
    ):
        raise PasswordChangeRejected() from None
