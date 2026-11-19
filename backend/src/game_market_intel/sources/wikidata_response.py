"""Decode bounded MediaWiki replies and distinguish explicit provider stop signals."""

from __future__ import annotations

import json
import logging
from typing import Any, Literal

_LOG = logging.getLogger(__name__)

type StopReason = Literal[
    "http_429", "api_ratelimited", "api_maxlag", "retry_after", "upstream", "invalid"
]
_MESSAGES: dict[StopReason, str] = {
    "http_429": "Wikidata rate-limited this request.",
    "api_ratelimited": "Wikidata rate-limited this request.",
    "api_maxlag": "A Wikidata database replica was lagging. The request was deferred.",
    "retry_after": "Wikidata returned an upstream error and asked the client to wait.",
    "upstream": "Wikidata could not complete the request.",
    "invalid": "Wikidata returned an invalid bounded response.",
}


class WikidataReplyError(Exception):
    def __init__(self, reason: StopReason) -> None:
        self.reason = reason
        if reason in ("http_429", "api_ratelimited"):
            self.status = 429
        elif reason == "invalid":
            self.status = 502
        else:
            self.status = 503
        super().__init__(_MESSAGES[reason])


def decode_wikidata_reply(
    status: int,
    content_type: str | None,
    body: bytes,
    retry_after: bool,
    *,
    allow_null_error: bool,
) -> dict[str, Any]:
    """Callers enforce their endpoint's byte cap before inspecting the body."""
    payload: Any = None
    media_type = (content_type or "").split(";", 1)[0].strip().lower()
    if status != 429 and media_type == "application/json":
        try:
            payload = json.loads(body.decode("utf-8", "strict"))
        except (ValueError, RecursionError):
            pass
    error = payload.get("error") if isinstance(payload, dict) else None
    api_code = error.get("code") if isinstance(error, dict) else None
    reason: StopReason
    if status == 429:
        reason = "http_429"
    elif api_code == "ratelimited":
        reason = "api_ratelimited"
    elif api_code == "maxlag":
        reason = "api_maxlag"
    elif status != 200:
        reason = "retry_after" if retry_after else "upstream"
    elif not isinstance(payload, dict):
        reason = "invalid"
    elif "error" in payload and (error is not None or not allow_null_error):
        reason = "upstream"
    else:
        return payload

    # Finite wire evidence only. No query, QID, header value or supplier text.
    _LOG.warning(
        "Wikidata response stopped http_status=%d reason=%s retry_after=%s",
        status,
        reason,
        retry_after,
    )
    raise WikidataReplyError(reason)
