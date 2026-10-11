"""Exact-identity Management reads; no scheduler, notification or public endpoint."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from threading import Lock
from time import monotonic
from typing import Any, Literal
from urllib.parse import quote

import httpx
from pydantic import SecretStr

from game_market_intel.authentication.auth0_domains import auth0_origin

OBSERVATION_SECONDS = 600
CHECK_SECONDS = 10
_LOG = logging.getLogger(__name__)
# The exact-user endpoint rejects last_password_reset in its inclusion list.
# Exclude unrelated fields; parse_observation still rejects every extra field.
EXCLUDED_FIELDS = (
    "phone_number,email,email_verified,picture,username,name,nickname,created_at,"
    "app_metadata,user_metadata,last_ip,last_login,logins_count,updated_at,blocked,"
    "family_name,given_name"
)


class PasswordRevalidationUnavailable(RuntimeError):
    def __init__(self) -> None:
        super().__init__("Password safety verification unavailable.")


class PasswordEvidenceUnavailable(PasswordRevalidationUnavailable):
    """A validated absent observation was explicitly not accepted; not a cause."""


class _RejectedObservation(PasswordRevalidationUnavailable):
    """Finite diagnostic metadata; never retain provider text or field values."""

    def __init__(
        self,
        reason: Literal["http_status", "headers", "body", "profile_fields", "identity"],
        *,
        status: int = 0,
        fields: int = 0,
    ) -> None:
        super().__init__()
        self.reason = reason
        self.status = status
        self.fields = fields


# Bits describe known optional top-level fields, never their contents. Bit 64
# means any other extra field; its name may itself contain private input.
_PROFILE_DIAGNOSTIC_FIELDS = (
    "phone_verified",
    "multifactor",
    "guardian_authenticators",
    "blocked_for",
    "passkeys",
    "passwords",
)


@dataclass(frozen=True, slots=True, repr=False)
class ManagementConfiguration:
    issuer: str
    connection: str
    client_id: str
    client_secret: SecretStr
    tenant_issuer: str | None = None

    def __post_init__(self) -> None:
        auth0_origin(self.issuer, tenant=self.tenant_issuer is None)
        if self.tenant_issuer is not None:
            auth0_origin(self.tenant_issuer, tenant=True)
        if (
            re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.connection) is None
            or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.client_id) is None
            or not isinstance(self.client_secret, SecretStr)
            or not 16 <= len(self.client_secret.get_secret_value()) <= 4096
        ):
            raise ValueError("Password verification configuration invalid.")

    @property
    def management_origin(self) -> str:
        return self.tenant_issuer if self.tenant_issuer is not None else self.issuer

    @property
    def audience(self) -> str:
        return self.management_origin + "api/v2/"


@dataclass(frozen=True, slots=True, repr=False)
class PasswordObservation:
    reset_text: str
    reset_value: Decimal
    cutoff_second: int
    received_at: datetime
    digest: bytes = field(repr=False)


@dataclass(frozen=True, slots=True, repr=False)
class AbsentPasswordObservation:
    """This exact response omitted the field; it asserts no historical fact."""

    received_at: datetime
    digest: bytes = field(repr=False)


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise PasswordRevalidationUnavailable()
        result[key] = value
    return result


def _json(raw: bytes) -> dict[str, Any]:
    # Check nesting before parsing, including adversarial tiny deeply nested JSON.
    depth = 0
    quoted = escaped = False
    for byte in raw:
        if quoted:
            if escaped:
                escaped = False
            elif byte == 92:
                escaped = True
            elif byte == 34:
                quoted = False
        elif byte == 34:
            quoted = True
        elif byte in (91, 123):
            depth += 1
            if depth > 5:
                raise PasswordRevalidationUnavailable()
        elif byte in (93, 125):
            depth -= 1
    value = json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=_unique)
    if type(value) is not dict:
        raise PasswordRevalidationUnavailable()
    return value


def parse_observation(
    raw: bytes, *, subject: str, connection: str, received_at: datetime
) -> PasswordObservation | AbsentPasswordObservation:
    """Validate a closed response; absence still needs committed local admission."""
    try:
        if len(raw) > 8192 or received_at.tzinfo is None:
            raise PasswordRevalidationUnavailable()
        value = _json(raw)
        identities = value.get("identities")
        if set(value) not in (
            {"user_id", "last_password_reset", "identities"},
            {"user_id", "identities"},
        ):
            extras = set(value) - {"user_id", "last_password_reset", "identities"}
            fields = sum(
                1 << index
                for index, name in enumerate(_PROFILE_DIAGNOSTIC_FIELDS)
                if name in extras
            )
            if extras - set(_PROFILE_DIAGNOSTIC_FIELDS):
                fields |= 64
            raise _RejectedObservation("profile_fields", fields=fields)
        if (
            value["user_id"] != subject
            or type(identities) is not list
            or len(identities) != 1
            or type(identities[0]) is not dict
            or identities[0].get("isSocial") is not False
            or identities[0]
            != {
                "connection": connection,
                "provider": "auth0",
                "user_id": subject.removeprefix("auth0|"),
                "isSocial": False,
            }
            or not subject.startswith("auth0|")
        ):
            raise _RejectedObservation("identity")
        if "last_password_reset" not in value:
            return AbsentPasswordObservation(
                received_at.astimezone(UTC), hashlib.sha256(raw).digest()
            )
        reset = value["last_password_reset"]
        if (
            type(reset) is not str
            or re.fullmatch(
                r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?Z", reset
            )
            is None
        ):
            raise PasswordRevalidationUnavailable()
        whole, _, fraction = reset[:-1].partition(".")
        epoch = int(datetime.fromisoformat(whole).replace(tzinfo=UTC).timestamp())
        numeric = Decimal(epoch) + (Decimal("0." + fraction) if fraction else 0)
        now = Decimal(str(received_at.timestamp()))
        if numeric < 0 or numeric > now:
            raise PasswordRevalidationUnavailable()
        cutoff = int(numeric.to_integral_value(rounding="ROUND_CEILING"))
        return PasswordObservation(
            reset,
            numeric,
            cutoff,
            received_at.astimezone(UTC),
            hashlib.sha256(raw).digest(),
        )
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
        raise PasswordRevalidationUnavailable() from None


class ManagementPasswordClient:
    """One total deadline, bounded bodies and no redirect/retry/cookie reuse."""

    def __init__(
        self,
        configuration: ManagementConfiguration,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._configuration = configuration
        self._transport = transport
        self._token: SecretStr | None = None
        self._token_until = 0.0
        # Synchronous business owners use separate event loops and threads.
        # Never bind this coordination primitive to one asyncio loop.
        self._token_lock = Lock()
        self._closed = False
        self.token_lifetime_seconds: int | None = None

    def __repr__(self) -> str:
        return "ManagementPasswordClient()"

    def close(self) -> None:
        self._closed = True
        self._token = None
        self._token_until = 0.0
        self.token_lifetime_seconds = None

    async def _read(
        self, client: httpx.AsyncClient, method: str, url: str, **kwargs: Any
    ) -> bytes:
        async with client.stream(method, url, **kwargs) as response:
            headers = response.headers
            length = headers.get("content-length")
            transfer = headers.get("transfer-encoding")
            if response.status_code != 200:
                raise _RejectedObservation("http_status", status=response.status_code)
            if (
                headers.get("content-encoding", "identity") != "identity"
                or headers.get("content-type", "").lower()
                not in {"application/json", "application/json; charset=utf-8"}
                or len(headers.get_list("content-length")) > 1
                or (
                    length is not None
                    and (
                        re.fullmatch(r"[0-9]{1,4}", length) is None
                        or int(length) > 8192
                    )
                )
                or (
                    transfer is not None
                    and (transfer != "chunked" or length is not None)
                )
            ):
                raise _RejectedObservation("headers")
            body = bytearray()
            async for chunk in response.aiter_bytes():
                body.extend(chunk)
                if len(body) > 8192:
                    raise _RejectedObservation("body")
            if length is not None and len(body) != int(length):
                raise _RejectedObservation("body")
            return bytes(body)

    async def _access_token(
        self,
        client: httpx.AsyncClient,
        permit: Callable[[Literal["token", "user"]], Awaitable[None]],
    ) -> SecretStr:
        while not self._token_lock.acquire(blocking=False):
            if self._closed:
                raise PasswordRevalidationUnavailable()
            await asyncio.sleep(0.01)
        try:
            if self._closed:
                raise PasswordRevalidationUnavailable()
            if self._token is None or self._token_until <= monotonic():
                await permit("token")
                cfg = self._configuration
                started = monotonic()
                requested_at = datetime.now(UTC)
                raw = await self._read(
                    client,
                    "POST",
                    cfg.management_origin + "oauth/token",
                    json={
                        "grant_type": "client_credentials",
                        "client_id": cfg.client_id,
                        "client_secret": cfg.client_secret.get_secret_value(),
                        "audience": cfg.audience,
                        "scope": "read:users",
                    },
                )
                received_at = datetime.now(UTC)
                token = _json(raw)
                if (
                    token.keys()
                    != {"access_token", "expires_in", "scope", "token_type"}
                    or token["scope"] != "read:users"
                    or token["token_type"] != "Bearer"
                    or type(token["expires_in"]) is not int
                    or not 1 <= token["expires_in"] <= 86400
                    or type(token["access_token"]) is not str
                    or re.fullmatch(r"[A-Za-z0-9_.-]{16,7000}", token["access_token"])
                    is None
                    or self._closed
                ):
                    raise PasswordRevalidationUnavailable()
                self._token = SecretStr(token["access_token"])
                self._token_until = started + token["expires_in"] - 1
                self.token_lifetime_seconds = token["expires_in"]
                if self._token_until > monotonic():
                    # Bounded audit metadata uses the service's existing warning
                    # sink. No raw object, credential, identity or token digest.
                    _LOG.warning(
                        "password_revalidation_token_metadata "
                        "purpose=independent-password-check expires_in=%s "
                        "scope=read:users token_type=Bearer "
                        "requested_at=%s received_at=%s",
                        self.token_lifetime_seconds,
                        requested_at.isoformat(),
                        received_at.isoformat(),
                    )
            if self._token_until <= monotonic() or self._token is None:
                raise PasswordRevalidationUnavailable()
            return self._token
        finally:
            self._token_lock.release()

    async def observe(
        self,
        subject: str,
        *,
        deadline: float,
        permit: Callable[[Literal["token", "user"]], Awaitable[None]],
    ) -> PasswordObservation | AbsentPasswordObservation:
        cfg = self._configuration
        if (
            type(subject) is not str
            or not 7 <= len(subject) <= 255
            or not subject.startswith("auth0|")
            or not subject.isascii()
            or any(ord(c) < 33 or ord(c) > 126 for c in subject)
        ):
            raise PasswordRevalidationUnavailable()
        remaining = min(CHECK_SECONDS, deadline - monotonic())
        if remaining <= 0:
            raise PasswordRevalidationUnavailable()
        stage = "client"
        try:
            async with asyncio.timeout(remaining):
                async with httpx.AsyncClient(
                    transport=self._transport,
                    trust_env=False,
                    follow_redirects=False,
                    timeout=httpx.Timeout(remaining),
                    headers={
                        "Accept": "application/json",
                        "Accept-Encoding": "identity",
                    },
                ) as client:
                    stage = "token"
                    access_token = await self._access_token(client, permit)
                    stage = "user_permit"
                    await permit("user")
                    if self._closed or self._token_until <= monotonic():
                        raise PasswordRevalidationUnavailable()
                    # Never transmit a cookie set by the token endpoint.
                    client.cookies.clear()
                    stage = "user_read"
                    raw = await self._read(
                        client,
                        "GET",
                        cfg.audience + "users/" + quote(subject, safe=""),
                        params={
                            "fields": EXCLUDED_FIELDS,
                            "include_fields": "false",
                        },
                        headers={
                            "Authorization": "Bearer " + access_token.get_secret_value()
                        },
                    )
                    stage = "user_parse"
                    return parse_observation(
                        raw,
                        subject=subject,
                        connection=cfg.connection,
                        received_at=datetime.now(UTC),
                    )
        except asyncio.CancelledError:
            raise
        except Exception as error:
            reason = (
                error.reason
                if type(error) is _RejectedObservation
                else "timeout"
                if isinstance(error, TimeoutError | httpx.TimeoutException)
                else "transport"
                if isinstance(error, httpx.TransportError)
                else "unavailable"
            )
            status = error.status if type(error) is _RejectedObservation else 0
            fields = error.fields if type(error) is _RejectedObservation else 0
            _LOG.warning(
                "password_revalidation_failed stage=%s reason=%s status=%s fields=%s",
                stage,
                reason,
                status,
                fields,
            )
            # No raw response, request, bearer, token or private exception survives.
            raise PasswordRevalidationUnavailable() from None
