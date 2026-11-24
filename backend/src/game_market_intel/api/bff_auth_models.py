"""Closed authentication responses and a bounded, single-decode callback query."""

from __future__ import annotations

import re
from typing import Literal
from urllib.parse import parse_qsl, urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from game_market_intel.authentication.oidc_callback import (
    OidcAuthorizationCodeCallbackRequest,
    OidcCallbackRequest,
    OidcProviderCallbackError,
    OidcProviderErrorCallbackRequest,
)
from game_market_intel.authentication.oidc_initiation import _canonical_wire

MAX_QUERY_BYTES = 16384
MAX_QUERY_PAIRS = 6
_ERROR = "Invalid authentication HTTP input."
type BffAuthErrorCode = Literal[
    "invalid_request",
    "forbidden",
    "rate_limited",
    "service_unavailable",
    "not_found",
    "method_not_allowed",
]


class _ClosedModel(BaseModel):
    model_config = ConfigDict(
        strict=True, frozen=True, extra="forbid", hide_input_in_errors=True
    )


class BffAuthorizationStartedData(_ClosedModel):
    outcome: Literal["authorization_started"] = "authorization_started"
    authorization_url: str = Field(repr=False)

    @field_validator("authorization_url")
    @classmethod
    def validated_url(cls, value: str) -> str:
        if (
            not value.isascii()
            or not 1 <= len(value) <= 4096
            or any(ord(char) < 33 or ord(char) > 126 for char in value)
        ):
            raise ValueError(_ERROR)
        parsed = urlsplit(value)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
            or not parsed.query
        ):
            raise ValueError(_ERROR)
        return value


class BffAuthError(_ClosedModel):
    code: BffAuthErrorCode


class BffAuthenticationCapabilities(_ClosedModel):
    public_sign_up_enabled: bool
    device_login_enabled: Literal[True] | None = None


class BffCapabilitiesEnvelope(_ClosedModel):
    data: BffAuthenticationCapabilities
    warnings: tuple[()] = ()
    errors: tuple[()] = ()


class BffAuthenticationEnvelope(_ClosedModel):
    data: BffAuthorizationStartedData | None
    warnings: tuple[()] = ()
    errors: tuple[BffAuthError, ...] = ()


def callback_request(
    raw_query: bytes,
    *,
    transaction_cookie: str | None,
    issuer: str,
    correlation_id: UUID,
) -> OidcCallbackRequest:
    try:
        if (
            type(raw_query) is not bytes
            or not 1 <= len(raw_query) <= MAX_QUERY_BYTES
            or any(byte < 32 or byte > 126 for byte in raw_query)
            or transaction_cookie is None
        ):
            raise ValueError(_ERROR)
        raw = raw_query.decode("ascii")
        if re.search(r"%(?![0-9A-Fa-f]{2})", raw):
            raise ValueError(_ERROR)
        segments = raw.split("&")
        if len(segments) > MAX_QUERY_PAIRS or any(
            not part or "=" not in part for part in segments
        ):
            raise ValueError(_ERROR)
        pairs = parse_qsl(
            raw,
            keep_blank_values=True,
            strict_parsing=True,
            encoding="utf-8",
            errors="strict",
            max_num_fields=MAX_QUERY_PAIRS,
            separator="&",
        )
        values: dict[str, str] = {}
        for key, value in pairs:
            if key in values or any(
                ord(char) < 32 or 127 <= ord(char) <= 159 for char in key + value
            ):
                raise ValueError(_ERROR)
            values[key] = value
        if not _canonical_wire(values.get("state")):
            raise ValueError(_ERROR)
        if "iss" in values and values["iss"] != issuer:
            raise ValueError(_ERROR)
        keys = values.keys()
        if {"state", "code"} <= keys and keys <= {"state", "code", "iss"}:
            return OidcAuthorizationCodeCallbackRequest(
                transaction_cookie, values["state"], values["code"], correlation_id
            )
        if not (
            {"state", "error"} <= keys
            and keys <= {"state", "error", "error_description", "error_uri", "iss"}
        ):
            raise ValueError(_ERROR)
        error = values["error"]
        if not 1 <= len(error) <= 128 or not all(33 <= ord(c) <= 126 for c in error):
            raise ValueError(_ERROR)
        if len(values.get("error_description", "").encode("utf-8")) > 1024:
            raise ValueError(_ERROR)
        if len(values.get("error_uri", "").encode("utf-8")) > 2048:
            raise ValueError(_ERROR)
        category = next(
            (item for item in OidcProviderCallbackError if item.value == error),
            OidcProviderCallbackError.OTHER_PROVIDER_REJECTION,
        )
        return OidcProviderErrorCallbackRequest(
            transaction_cookie, values["state"], category, correlation_id
        )
    except Exception:
        raise ValueError(_ERROR) from None
