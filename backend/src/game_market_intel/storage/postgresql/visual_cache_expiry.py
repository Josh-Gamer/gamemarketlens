"""One exact-admission expiry cleanup, without a queue, retries or provider access."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.engine import Engine

from game_market_intel.publication.visual_configuration import (
    SavedReportVisualConfiguration,
)

LOGGER = logging.getLogger(__name__)


class SavedVisualExpiry:
    def __init__(
        self,
        engine: Engine,
        config: SavedReportVisualConfiguration,
        clock: Callable[[], datetime],
    ) -> None:
        self.engine, self.config = engine, config
        self.closed = threading.Event()
        self.timer: threading.Timer | None = None
        if config.release_ends_at is None:
            return
        delay = max(0.0, (config.release_ends_at - clock()).total_seconds())
        self.timer = threading.Timer(delay, self.expire)
        self.timer.daemon = True
        self.timer.start()

    def expire(self) -> None:
        if self.closed.is_set():
            return
        try:
            with self.engine.begin() as connection:
                connection.execute(text("SET LOCAL statement_timeout = '1s'"))
                connection.execute(text("SET LOCAL lock_timeout = '250ms'"))
                connection.execute(
                    text("SELECT gmi.expire_saved_report_visual_cache(:id)"),
                    {"id": self.config.admission_id},
                )
        except Exception:
            # No credential, SQL parameter, raw driver exception or automatic retry.
            LOGGER.warning("Private visual expiry cleanup outcome unknown.")

    def close(self) -> None:
        self.closed.set()
        if self.timer is not None:
            self.timer.cancel()
        # Existing finite DB connection/statement bounds govern an in-flight cleanup.
        # A deployment stop preserves unexpired bytes; it must never close permission.
