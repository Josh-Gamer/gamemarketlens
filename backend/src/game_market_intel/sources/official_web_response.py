"""Bounded response-accounting metadata, independent of page-content validity.

This is an observed supplier claim, not verified credits or money. It preserves
the exact response/request correlation needed by a separate accounting owner.
Raw page text, queries, keys and unrelated response fields are never retained.
"""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Literal, Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.strategy_contract import Hash
from game_market_intel.sources.itad_projection import Closed
from game_market_intel.sources.official_web_projection import (
    OfficialWebInvalid,
    WebUsage,
    _payload,
    _usage,
)
from game_market_intel.sources.official_web_request import WEB_EXTRACT_BYTES


class WebResponseReceipt(Closed):
    response_sha256: Hash
    response_bytes: int = Field(gt=0, le=WEB_EXTRACT_BYTES)
    request_id_status: Literal["reported", "not_reported", "invalid"]
    request_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$",
    )
    usage: WebUsage

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if (self.request_id_status == "reported") != (self.request_id is not None):
            raise ValueError("Supplier request correlation is inconsistent.")
        return self


def observe_web_response(body: bytes, maximum: int) -> WebResponseReceipt:
    """Keep billable-call metadata even when the later page projection fails.

    Invalid JSON cannot supply a trustworthy request ID or usage. It still has
    an exact digest/length; absence and invalidity never become a zero charge.
    """
    if type(body) is not bytes or not 0 < len(body) <= maximum <= WEB_EXTRACT_BYTES:
        raise ValueError("Web accounting response is outside its receive bound.")
    status: Literal["reported", "not_reported", "invalid"] = "invalid"
    request_id: str | None = None
    usage = WebUsage(status="invalid", reported_credits=None)
    try:
        payload = _payload(body, maximum)
    except OfficialWebInvalid:
        logging.getLogger(__name__).warning(
            "Tavily receipt stage=envelope result=unreadable bytes=%d", len(body)
        )
    else:
        usage = _usage(payload)
        if "request_id" not in payload:
            status = "not_reported"
        else:
            value = payload["request_id"]
            if isinstance(value, str) and re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", value
            ):
                status, request_id = "reported", value
        if status != "reported" or usage.status != "reported":
            logging.getLogger(__name__).warning(
                "Tavily receipt stage=fields request_id=%s usage=%s",
                status,
                usage.status,
            )
    return WebResponseReceipt(
        response_sha256=hashlib.sha256(body).hexdigest(),
        response_bytes=len(body),
        request_id_status=status,
        request_id=request_id,
        usage=usage,
    )
