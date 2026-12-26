"""Read one stored response without creation, retry, retention or SDK coercion."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Iterable

from openai import APIStatusError, OpenAI

from game_market_intel.research_reports.automatic_model_recovery import (
    RECOVERY_HTTP_SECONDS,
    RECOVERY_RESPONSE_BYTES,
    ResponseLookupInvalid,
    ResponseLookupMissing,
    ResponseLookupUnavailable,
)


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ResponseLookupInvalid()
        result[key] = value
    return result


def _no_nonfinite(value: str) -> object:
    raise ResponseLookupInvalid()


def read_bounded_response(chunks: Iterable[bytes], deadline: float) -> object:
    """Read the provider's original JSON, including exact numeric usage fields."""
    content = bytearray()
    for chunk in chunks:
        if (
            time.monotonic() >= deadline
            or len(content) + len(chunk) > RECOVERY_RESPONSE_BYTES
        ):
            raise ResponseLookupInvalid()
        content.extend(chunk)
    if time.monotonic() >= deadline:
        raise ResponseLookupInvalid()
    return decode_response(content)


def decode_response(content: bytearray) -> object:
    """Decode a completed, size-checked body with the same strict JSON rules."""
    if len(content) > RECOVERY_RESPONSE_BYTES:
        raise ResponseLookupInvalid()
    return json.loads(
        content, object_pairs_hook=_unique_object, parse_constant=_no_nonfinite
    )


class OpenAIResponseLookup:
    def __init__(self, client: OpenAI) -> None:
        if (
            str(client.base_url) != "https://api.openai.com/v1/"
            or client.max_retries != 0
        ):
            raise ValueError("Recovery requires the fixed origin and zero SDK retries.")
        self._client = client

    def retrieve(self, response_id: str, request_id: str, timeout: float) -> object:
        return self._request(response_id, request_id, timeout, cancel=False)

    def cancel_once(self, response_id: str, request_id: str, timeout: float) -> object:
        """Send a single POST for the matching committed follow-up intent."""
        return self._request(response_id, request_id, timeout, cancel=True)

    def _request(
        self, response_id: str, request_id: str, timeout: float, *, cancel: bool
    ) -> object:
        prefix = "gml-cancel-" if cancel else "gml-recovery-"
        if (
            re.fullmatch(r"resp_[A-Za-z0-9_-]{1,160}", response_id) is None
            or re.fullmatch(prefix + r"[0-9a-f-]{36}", request_id) is None
            or not 0 < timeout <= RECOVERY_HTTP_SECONDS
        ):
            raise ResponseLookupInvalid()
        deadline = time.monotonic() + timeout
        try:
            # This wrapper streams the HTTP body without requesting SSE generation.
            # Per-phase timeout bounds a stalled read; elapsed time is also checked
            # between chunks. The durable lease independently fences late storage.
            api = self._client.responses.with_streaming_response
            headers = {"X-Client-Request-Id": request_id}
            bounded_timeout = min(5.0, timeout)
            if cancel:
                wire = api.cancel(
                    response_id, timeout=bounded_timeout, extra_headers=headers
                )
            else:
                wire = api.retrieve(
                    response_id,
                    stream=False,
                    timeout=bounded_timeout,
                    extra_headers=headers,
                )
            with wire as response:
                return read_bounded_response(
                    response.iter_bytes(chunk_size=16384), deadline
                )
        except APIStatusError as error:
            if error.status_code == 404:
                raise ResponseLookupMissing() from None
            raise ResponseLookupUnavailable() from None
        except ResponseLookupInvalid:
            raise
        except (ValueError, UnicodeError):
            raise ResponseLookupInvalid() from None
        except Exception:
            raise ResponseLookupUnavailable() from None
