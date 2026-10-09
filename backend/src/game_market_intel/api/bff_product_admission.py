"""Closed pre-dispatch refusal facts; no fee release or retry authority."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Literal

from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.daily_product_usage import ProductRefusal
from game_market_intel.storage.postgresql.daily_product import (
    DailyProductNotConfigured,
    DailyProductRefused,
)

type ProductAdmissionCode = Literal[
    "research_daily_reports",
    "research_daily_attempts",
    "research_daily_risk",
    "research_daily_policy_unavailable",
]
_CODES: dict[ProductRefusal, ProductAdmissionCode] = {
    "daily_reports": "research_daily_reports",
    "daily_attempts": "research_daily_attempts",
    "daily_risk": "research_daily_risk",
}


def product_admission_refusal(error: Exception) -> Response | None:
    """Only call for failure of the atomic begin, before paid work is invoked."""
    resets_at: str | None = None
    if isinstance(error, DailyProductRefused):
        if error.resets_at.tzinfo is None or error.resets_at.utcoffset() != timedelta(
            0
        ):
            raise ValueError("Product reset time is invalid.")
        code = _CODES[error.reason]
        resets_at = error.resets_at.isoformat().replace("+00:00", "Z")
        status = 429
    elif isinstance(error, DailyProductNotConfigured):
        code = "research_daily_policy_unavailable"
        status = 503
    else:
        return None
    return Response(
        json.dumps(
            {
                "data": None,
                "warnings": [],
                "errors": [{"code": code, "resets_at": resets_at}],
            },
            separators=(",", ":"),
        ),
        status_code=status,
        media_type="application/json",
        headers=dict(common.SECURITY_HEADERS),
    )
