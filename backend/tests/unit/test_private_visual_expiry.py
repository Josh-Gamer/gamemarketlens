"""Idle scheduling, restart discovery and failed cleanup cannot lose wakeups."""

import threading
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from game_market_intel.storage.postgresql.private_visual_expiry import (
    PrivateVisualExpiry,
)

MODULE = "game_market_intel.storage.postgresql.private_visual_expiry"


@pytest.mark.parametrize(
    ("seconds", "delay"),
    [(None, 21600), (Decimal("3600"), 3600), (-1, 1), (0, 1), (90000, 21600)],
)
def test_deadline_is_database_relative_and_connection_released(
    seconds: Decimal | int | None, delay: int
) -> None:
    engine = MagicMock()
    connection = engine.begin.return_value.__enter__.return_value
    connection.scalar.side_effect = [True, seconds]
    with patch(MODULE + ".threading.Thread"), patch(MODULE + ".admit") as admit:
        expiry = PrivateVisualExpiry(engine)
        assert expiry._scan() == delay
        admit.assert_called_once_with(connection)
        assert str(connection.execute.call_args_list[-1].args[0]) == (
            "SELECT gmi.expire_private_report_visuals()"
        )
        engine.begin.return_value.__exit__.assert_called_once()
        expiry.close()


def test_pre_migration_compatibility_preserves_cleanup() -> None:
    engine = MagicMock()
    connection = engine.begin.return_value.__enter__.return_value
    connection.scalar.return_value = False
    with patch(MODULE + ".threading.Thread"), patch(MODULE + ".admit") as admit:
        expiry = PrivateVisualExpiry(engine)
        assert expiry._scan() == 60
        admit.assert_not_called()
        assert [str(call.args[0]) for call in connection.execute.call_args_list] == [
            "SET LOCAL statement_timeout = '1s'",
            "SET LOCAL lock_timeout = '250ms'",
            "SELECT gmi.expire_private_report_visuals()",
        ]
        expiry.close()


def test_notification_during_scan_is_not_lost_and_idle_does_not_poll() -> None:
    entered, release, second = threading.Event(), threading.Event(), threading.Event()
    calls = 0

    def scan(self: PrivateVisualExpiry) -> float:
        nonlocal calls
        calls += 1
        if calls == 1:
            entered.set()
            assert release.wait(3)
        else:
            second.set()
        return 21600

    with patch.object(PrivateVisualExpiry, "_scan", scan):
        expiry = PrivateVisualExpiry(MagicMock())
        try:
            assert entered.wait(3)
            expiry.changed()
            release.set()
            assert second.wait(3)
            # A real thread waits without holding a database connection. This is
            # not a wall-clock six-hour or hosted Neon autosuspend acceptance.
            assert calls == 2
        finally:
            release.set()
            expiry.close()
        assert not expiry._worker.is_alive()
        expiry.changed()
        assert calls == 2


def test_failed_cleanup_has_bounded_backoff_and_can_recover(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with patch(MODULE + ".threading.Thread"):
        expiry = PrivateVisualExpiry(MagicMock())
    observed: list[float] = []

    def wait(predicate: object, *, timeout: float) -> bool:
        observed.append(timeout)
        if len(observed) == 5:
            expiry._closed = True
        return True

    with (
        patch.object(
            expiry, "_scan", side_effect=[RuntimeError("SECRET-SENTINEL")] * 4 + [21600]
        ),
        patch.object(expiry._condition, "wait_for", side_effect=wait),
    ):
        expiry._run()
    assert observed == [60, 300, 1800, 3600, 21600]
    assert "outcome unknown; retry" in caplog.text
    assert "SECRET-SENTINEL" not in caplog.text


def test_catalog_mismatch_does_not_enable_scheduler() -> None:
    engine = MagicMock()
    engine.begin.return_value.__enter__.return_value.scalar.return_value = True
    with (
        patch(MODULE + ".threading.Thread"),
        patch(MODULE + ".admit", side_effect=ValueError),
    ):
        expiry = PrivateVisualExpiry(engine)
        with pytest.raises(ValueError):
            expiry._scan()
        assert not expiry._scheduled
        expiry.close()
