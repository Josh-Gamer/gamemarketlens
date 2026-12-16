"""Wake at a retained cache deadline, not every minute while the database is idle."""

from __future__ import annotations

import logging
import threading
from abc import ABC, abstractmethod

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from game_market_intel.storage.postgresql.private_visual_schedule import admit

_LOG = logging.getLogger(__name__)
# Reconcile rolling-deploy overlap and external cache changes without keeping a
# five-minute autosuspend database awake. New private grants last thirty days.
_RECONCILE_SECONDS = 6 * 60 * 60
_FAILURE_DELAYS = (60, 300, 1800, 3600)


class DeadlineWorker(ABC):
    """Start immediately and wake on a committed change or the next deadline."""

    activity = "cleanup"

    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        self._condition = threading.Condition()
        self._closed = False
        self._generation = 0
        self._worker = threading.Thread(target=self._run, daemon=True)
        self._worker.start()

    def changed(self) -> None:
        """Wake the worker after committing a new retention deadline."""
        with self._condition:
            self._generation += 1
            self._condition.notify_all()

    @abstractmethod
    def _scan(self) -> float: ...

    def _run(self) -> None:
        failures = 0
        while True:
            with self._condition:
                if self._closed:
                    return
                generation = self._generation
            try:
                delay = self._scan()
                if failures:
                    _LOG.info("%s %s recovered.", type(self).__name__, self.activity)
                failures = 0
            except Exception:
                delay = float(_FAILURE_DELAYS[min(failures, len(_FAILURE_DELAYS) - 1)])
                failures += 1
                _LOG.warning(
                    (
                        "%s %s outcome unknown; retry in %s seconds."
                        if self.activity == "cleanup"
                        else "%s %s outcome unknown. Recheck in %s seconds."
                    ),
                    type(self).__name__,
                    self.activity,
                    int(delay),
                )
            with self._condition:
                self._condition.wait_for(
                    lambda: self._closed or self._generation != generation,
                    timeout=delay,
                )

    def close(self) -> None:
        with self._condition:
            self._closed = True
            self._condition.notify_all()
        self._worker.join(timeout=1.0)


class RetainedDataExpiry(DeadlineWorker):
    def _scan(self) -> float:
        with self.engine.begin() as connection:
            connection.execute(text("SET LOCAL statement_timeout = '1s'"))
            connection.execute(text("SET LOCAL lock_timeout = '250ms'"))
            seconds = self._remaining_seconds(connection)
        if seconds is None:
            return float(_RECONCILE_SECONDS)
        # Expired batches/locked rows are revisited after a bounded pause. SQL
        # still deletes at most 100 and never returns expired bytes to readers.
        return min(float(_RECONCILE_SECONDS), max(1.0, float(seconds)))

    @abstractmethod
    def _remaining_seconds(self, connection: Connection) -> float | None: ...


class PrivateVisualExpiry(RetainedDataExpiry):
    def __init__(self, engine: Engine) -> None:
        self._scheduled = False
        super().__init__(engine)

    def _remaining_seconds(self, connection: Connection) -> float | None:
        if (
            not self._scheduled
            and connection.scalar(
                text(
                    "SELECT to_regprocedure("
                    "'gmi.next_private_visual_expiry()') IS NOT NULL"
                )
            )
            is True
        ):
            admit(connection)
            self._scheduled = True
        connection.execute(text("SELECT gmi.expire_private_report_visuals()"))
        if not self._scheduled:
            return 60.0
        delay = connection.scalar(
            text(
                "SELECT EXTRACT(epoch FROM "
                "(gmi.next_private_visual_expiry()-clock_timestamp()))"
            )
        )
        return None if delay is None else float(delay)


class PriceRefreshExpiry(RetainedDataExpiry):
    def _remaining_seconds(self, connection: Connection) -> float | None:
        delay = connection.scalar(
            text(
                "SELECT EXTRACT(epoch FROM "
                "(gmi.price_refresh_retire_due()-clock_timestamp()))"
            )
        )
        return None if delay is None else float(delay)
