"""Real Logs rejects equal dates; padding never expands accounting authority."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.official_web_reconciliation import (
    WebLogUnavailable,
    official_web_log_dates,
)

if TYPE_CHECKING:
    from test_official_web_projection import NOW
    from test_official_web_reconciliation import journal, log_row, logs, verify
else:
    from tests.unit.test_official_web_projection import NOW
    from tests.unit.test_official_web_reconciliation import (
        journal,
        log_row,
        logs,
        verify,
    )


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        ("2026-11-02T10:00:00", "2026-11-02T10:00:02", ("2026-11-02", "2026-11-03")),
        ("2026-12-31T00:00:00", "2026-12-31T00:00:01", ("2026-12-31", "2027-01-01")),
        ("2024-02-28T00:00:00", "2024-02-28T00:00:01", ("2024-02-28", "2024-02-29")),
        ("2026-11-01T23:59:59", "2026-11-02T00:00:01", ("2026-11-01", "2026-11-03")),
    ],
)
def test_filter_covers_complete_original_utc_days_without_equal_dates(
    start: str, end: str, expected: tuple[str, str]
) -> None:
    assert (
        official_web_log_dates(
            datetime.fromisoformat(start).replace(tzinfo=UTC),
            datetime.fromisoformat(end).replace(tzinfo=UTC),
        )
        == expected
    )


def test_previous_day_row_cannot_be_attributed_to_current_call() -> None:
    saved = journal()
    previous = log_row(timestamp=(NOW - timedelta(days=1)).isoformat())
    with pytest.raises(WebLogUnavailable):
        verify(saved, logs([previous]))
    assert saved.credits is None and saved.actual_usd_nano is None
    verified = verify(
        saved, logs([{**previous, "request_id": "older-unrelated"}, log_row()])
    )
    assert verified.receipt.supplier_request_id == log_row()["request_id"]
    assert verified.receipt.logged_at == NOW + timedelta(seconds=1)


def test_unrepresentable_or_reversed_window_fails_closed() -> None:
    with pytest.raises(WebLogUnavailable):
        official_web_log_dates(
            datetime.max.replace(tzinfo=UTC), datetime.max.replace(tzinfo=UTC)
        )
    with pytest.raises(WebLogUnavailable):
        official_web_log_dates(start=NOW, end=NOW - timedelta(days=1))
    with pytest.raises(WebLogUnavailable):
        official_web_log_dates(NOW + timedelta(seconds=1), NOW)
