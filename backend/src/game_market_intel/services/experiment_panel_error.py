"""Bounded, non-authoritative diagnostics for the current blind HTTP error."""

from __future__ import annotations

import asyncio
import json
import math
import re
import time
from collections.abc import AsyncGenerator, Callable
from contextlib import aclosing
from typing import NoReturn

import httpx

_LIMIT = 4096
_TYPES = {"server_error", "invalid_request_error", "api_error", "rate_limit_error"}
_CODES = {
    "server_error",
    "rate_limit_exceeded",
    "context_length_exceeded",
    "invalid_json_schema",
    "invalid_value",
    "insufficient_quota",
    "model_not_found",
}
_UNKNOWN = {"missing", "invalid", "other"}
_STOPS = {
    "unavailable",
    "encoding",
    "media_type",
    "length_missing",
    "length_invalid",
    "oversize",
    "incomplete",
    "invalid_json",
    "invalid_envelope",
    "timeout",
    "interrupted",
}
_UNAVAILABLE = ("unavailable", "unavailable", "unavailable")


def sanitize_labels(value: object) -> tuple[str, str, str]:
    """Recheck even a substituted classifier's output at the audit boundary."""
    if type(value) is tuple and len(value) == 3 and all(type(v) is str for v in value):
        state, kind, code = value
        if state == "parsed":
            if kind in _TYPES | _UNKNOWN and code in _CODES | _UNKNOWN:
                return state, kind, code
        elif state in _STOPS and kind == code == "unavailable":
            return state, kind, code
    return _UNAVAILABLE


def _length(response: httpx.Response) -> int | str:
    if not response.is_error or response.is_closed or response.is_stream_consumed:
        return "unavailable"
    headers = response.headers
    encoding = headers.get_list("content-encoding")
    if encoding and (len(encoding) != 1 or encoding[0].lower() != "identity"):
        return "encoding"
    if "transfer-encoding" in headers:
        return "length_invalid"
    media = headers.get_list("content-type")
    if len(media) != 1 or not re.fullmatch(
        r'application/json(?:[ \t]*;[ \t]*charset=(?:utf-8|"utf-8"))?',
        media[0],
        re.ASCII | re.IGNORECASE,
    ):
        return "media_type"
    lengths = headers.get_list("content-length")
    if not lengths:
        return "length_missing"
    if len(lengths) != 1 or not re.fullmatch(r"0|[1-9][0-9]*", lengths[0]):
        return "length_invalid"
    if len(lengths[0]) > 4 or int(lengths[0]) > _LIMIT:
        return "oversize"
    return int(lengths[0])


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def _reject_constant(_: str) -> NoReturn:
    raise ValueError


def _label(value: object, allowed: set[str]) -> str:
    if value is None:
        return "missing"
    if type(value) is not str or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", value):
        return "invalid"
    return value if value in allowed else "other"


def _parse(body: bytearray) -> tuple[str, str, str]:
    try:
        obj = json.loads(
            body.decode("utf-8"),
            object_pairs_hook=_unique,
            parse_constant=_reject_constant,
        )
    except (ValueError, RecursionError):
        return "invalid_json", "unavailable", "unavailable"
    error = obj.get("error") if isinstance(obj, dict) else None
    if not isinstance(error, dict):
        return "invalid_envelope", "unavailable", "unavailable"
    kind = _label(error.get("type"), _TYPES)
    return "parsed", kind, _label(error.get("code"), _CODES)


async def classify_error(
    response: httpx.Response, end: float, current: Callable[[], bool]
) -> tuple[str, str, str]:
    """Consume only a bounded identity frame. The caller owns response cleanup."""
    body = bytearray()
    try:
        size = _length(response)
        if isinstance(size, str):
            return size, "unavailable", "unavailable"
        remaining = end - time.monotonic()
        if not math.isfinite(remaining) or remaining <= 0:
            return "timeout", "unavailable", "unavailable"
        if not size:
            return "incomplete", "unavailable", "unavailable"
        raw = response.aiter_raw()
        if not isinstance(raw, AsyncGenerator):
            return _UNAVAILABLE
        async with asyncio.timeout(remaining), aclosing(raw):
            while current() is True:
                chunk = await anext(raw, None)
                if current() is not True:
                    return _UNAVAILABLE
                if chunk is None:
                    break
                if time.monotonic() >= end:
                    return "timeout", "unavailable", "unavailable"
                if len(chunk) > size - len(body):
                    return "length_invalid", "unavailable", "unavailable"
                body.extend(chunk)
                # No extra pull beyond the transport's declared frame, even at the cap.
                if len(body) == size:
                    break
            else:
                return _UNAVAILABLE
        if current() is not True:
            return _UNAVAILABLE
        if time.monotonic() >= end:
            return "timeout", "unavailable", "unavailable"
        if len(body) != size:
            return "incomplete", "unavailable", "unavailable"
        labels = _parse(body)
        if current() is not True:
            return _UNAVAILABLE
        if time.monotonic() >= end:
            return "timeout", "unavailable", "unavailable"
        return labels
    except (TimeoutError, httpx.TimeoutException):
        return "timeout", "unavailable", "unavailable"
    except Exception:
        return "interrupted", "unavailable", "unavailable"
    finally:
        body.clear()
