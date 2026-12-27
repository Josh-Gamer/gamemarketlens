"""Pinned, offline SDK preparation for anonymous Responses requests.

The SDK's non-streaming request transformer and JSON encoder are also used
by the one-shot async transport. Compare the exact final HTTP body before
network I/O. This does not change the signed logical request representation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from openai import __version__
from openai._utils import maybe_transform
from openai._utils._json import openapi_dumps
from openai.types.responses.response_create_params import (
    ResponseCreateParamsNonStreaming,
)

MAX_BLIND_BYTES = 512 * 1024
SDK_VERSION = __version__
type WireCode = Literal["request_size", "sdk_version", "sdk_shape", "sdk_body"]


@dataclass(frozen=True, slots=True)
class BlindWirePolicy:
    """A release may impose a tighter limit, never expand this authorization."""

    limit: int = MAX_BLIND_BYTES

    def __post_init__(self) -> None:
        if type(self.limit) is not int or not 0 < self.limit <= MAX_BLIND_BYTES:
            raise ValueError("Invalid blind request limit.")


POLICY = BlindWirePolicy()


class BlindWireError(ValueError):
    """Safe refusal metadata only. No material or identities."""

    comparison_side: Literal["baseline", "candidate"] | None = None

    def __init__(self, code: WireCode, size: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.size = size
        self.limit = POLICY.limit


def citation_request(request: dict[str, object]) -> bool:
    text = request.get("text")
    form = text.get("format") if isinstance(text, dict) else None
    return isinstance(form, dict) and form.get("name") in (
        "CitationResponse",
        "ChoiceResponse",
    )


def _check_size(body: bytes) -> None:
    if len(body) > POLICY.limit:
        raise BlindWireError("request_size", len(body))


def request_body(request: dict[str, object]) -> bytes:
    """Use the pinned SDK order and transformation, with no client or I/O."""
    if SDK_VERSION != "2.54.0":
        raise BlindWireError("sdk_version")
    try:
        # All admitted fields are named parameters, supplied explicitly.
        # SDK 2.54.0 orders these top-level arguments lexically. Do not
        # reorder nested keys (in particular, the structured output schema).
        ordered = dict(sorted(request.items()))
        data = maybe_transform(ordered, ResponseCreateParamsNonStreaming)
        if data != request:
            raise BlindWireError("sdk_shape")
        body = openapi_dumps(data)
    except BlindWireError:
        raise
    except (TypeError, ValueError, AttributeError, RecursionError):
        raise BlindWireError("sdk_shape") from None
    _check_size(body)
    return body


def require_body(expected: bytes, actual: bytes) -> None:
    """Fail closed on any SDK addition or change, including same-size drift."""
    _check_size(actual)
    if expected != actual:
        raise BlindWireError("sdk_body", len(actual))
