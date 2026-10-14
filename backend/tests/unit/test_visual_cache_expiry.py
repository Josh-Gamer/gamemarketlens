"""Expiry is exact, bounded and never an implicit acquisition or retry."""

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest

from game_market_intel.storage.postgresql.visual_cache_expiry import SavedVisualExpiry


def test_expiry_schedules_once_and_close_preserves_unexpired_cache() -> None:
    now = datetime(2026, 9, 28, tzinfo=UTC)
    config = MagicMock(release_ends_at=now + timedelta(days=2))
    engine = MagicMock()
    with patch(
        "game_market_intel.storage.postgresql.visual_cache_expiry.threading.Timer"
    ) as timer:
        expiry = SavedVisualExpiry(engine, config, lambda: now)
        timer.assert_called_once_with(172800.0, expiry.expire)
        timer.return_value.start.assert_called_once_with()
        assert timer.return_value.daemon is True
        expiry.close()
        expiry.expire()
        timer.return_value.cancel.assert_called_once_with()
        engine.begin.assert_not_called()


def test_manual_custody_schedules_no_expiry() -> None:
    now = datetime(2026, 9, 28, tzinfo=UTC)
    config = MagicMock(release_ends_at=None)
    engine = MagicMock()
    with patch(
        "game_market_intel.storage.postgresql.visual_cache_expiry.threading.Timer"
    ) as timer:
        expiry = SavedVisualExpiry(engine, config, lambda: now)
        assert expiry.timer is None
        expiry.close()
        timer.assert_not_called()
        engine.begin.assert_not_called()


def test_expired_startup_uses_exact_id_and_failure_is_sanitized(
    caplog: pytest.LogCaptureFixture,
) -> None:
    now = datetime(2026, 9, 28, tzinfo=UTC)
    config = MagicMock(release_ends_at=now - timedelta(seconds=1))
    config.admission_id = "synthetic-admission"
    engine = MagicMock()
    connection = engine.begin.return_value.__enter__.return_value
    with patch(
        "game_market_intel.storage.postgresql.visual_cache_expiry.threading.Timer"
    ) as timer:
        expiry = SavedVisualExpiry(engine, config, lambda: now)
        timer.assert_called_once_with(0.0, expiry.expire)
        expiry.expire()
        calls = connection.execute.call_args_list
        assert [str(call.args[0]) for call in calls] == [
            "SET LOCAL statement_timeout = '1s'",
            "SET LOCAL lock_timeout = '250ms'",
            "SELECT gmi.expire_saved_report_visual_cache(:id)",
        ]
        assert calls[-1].args[1] == {"id": "synthetic-admission"}
        engine.begin.side_effect = RuntimeError("SECRET-SENTINEL")
        expiry.expire()
        assert "cleanup outcome unknown" in caplog.text
        assert "SECRET-SENTINEL" not in caplog.text
        timer.return_value.start.assert_called_once_with()
        expiry.close()
