"""Canonical bounded paging positions, always applied inside owner isolation."""

from __future__ import annotations

import base64
import binascii
import re
from datetime import datetime

from game_market_intel.storage.persistence_errors import PersistenceValidationError
from game_market_intel.storage.report_history_page import ReportHistoryCursor


def encode_cursor(value: ReportHistoryCursor) -> str:
    if type(value) is not ReportHistoryCursor:
        raise ValueError("Report cursor is invalid.")
    raw = (
        "1|" + value.saved_at.isoformat(timespec="microseconds") + "|" + value.report_id
    ).encode("ascii")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(value: str) -> ReportHistoryCursor:
    if type(value) is not str or re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value) is None:
        raise ValueError("Report cursor is invalid.")
    try:
        raw = base64.b64decode(
            value + "=" * (-len(value) % 4), altchars=b"-_", validate=True
        ).decode("ascii")
        version, timestamp, report_id = raw.split("|")
        if version != "1":
            raise ValueError
        parsed = ReportHistoryCursor(datetime.fromisoformat(timestamp), report_id)
        if encode_cursor(parsed) != value:
            raise ValueError
        return parsed
    except (ValueError, UnicodeError, binascii.Error, PersistenceValidationError):
        raise ValueError("Report cursor is invalid.") from None
