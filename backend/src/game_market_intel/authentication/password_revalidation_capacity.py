"""Finite durable-permit responses and non-identifying operator warnings."""

import logging
import math
from typing import Literal

from game_market_intel.authentication.password_revalidation import (
    CHECK_SECONDS,
    PasswordRevalidationUnavailable,
)

_LOG = logging.getLogger(__name__)


def permit_delay(result: object, kind: Literal["token", "user"]) -> float | None:
    """None is a committed permit; a positive delay spends no upstream budget."""
    if result is True:  # Unchanged r5ir0022 database during code-first delivery.
        return None
    if type(result) is not dict:
        raise PasswordRevalidationUnavailable()
    if result.keys() == {"outcome", "seconds"} and result["outcome"] == "wait":
        seconds = result["seconds"]
        if type(seconds) not in (int, float) or not math.isfinite(seconds):
            raise PasswordRevalidationUnavailable()
        if not 0 < seconds < CHECK_SECONDS:
            raise PasswordRevalidationUnavailable()
        return float(seconds)
    if (
        result.keys() != {"outcome", "kind", "used", "limit", "alerts"}
        or result["outcome"] != "allowed"
        or result["kind"] != kind
        or type(result["used"]) is not int
        or type(result["limit"]) is not int
        or not 1
        <= result["used"]
        <= result["limit"]
        <= (24 if kind == "token" else 3000)
        or type(result["alerts"]) is not list
        or any(
            type(level) is not int or level not in (70, 90)
            for level in result["alerts"]
        )
        or result["alerts"] != sorted(set(result["alerts"]))
        or any(
            result["used"] * 100 < result["limit"] * level for level in result["alerts"]
        )
    ):
        raise PasswordRevalidationUnavailable()
    for level in result["alerts"]:
        # The DB threshold flag is durable even if this post-commit log is lost.
        # Never attach owners, subject, token, response body or configuration.
        _LOG.warning(
            "password_revalidation_budget kind=%s threshold=%s used=%s limit=%s",
            kind,
            level,
            result["used"],
            result["limit"],
        )
    return None
