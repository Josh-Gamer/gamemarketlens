"""Short recovery transactions and application-owned background work."""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from game_market_intel.research_reports.automatic_model_recovery import (
    RecoveryCheck,
    RecoveryLease,
    ResponseLookup,
    check_response,
)
from game_market_intel.storage.postgresql.model_followup_store import (
    PostgresqlFollowupStore,
)

_LOG = logging.getLogger(__name__)

_RECONCILE_SECONDS = 6 * 60 * 60
_FAILURE_SECONDS = (60.0, 300.0, 1800.0, 3600.0)


class RecoveryStore(Protocol):
    def claim(self) -> RecoveryLease | None: ...
    def finish(self, lease: RecoveryLease, result: RecoveryCheck) -> bool: ...
    def next_delay(self) -> float: ...


def _bound(connection: Connection) -> None:
    connection.execute(text("SET LOCAL lock_timeout='250ms'"))
    connection.execute(text("SET LOCAL statement_timeout='2s'"))


class PostgresqlRecoveryStore:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def claim(self) -> RecoveryLease | None:
        with self._engine.begin() as connection:
            _bound(connection)
            value = connection.scalar(
                text("SELECT gmi.claim_model_recovery(:lease)"), {"lease": uuid4()}
            )
        # A lookup is possible only after confirmed commit. Parse the JSON wire
        # boundary strictly: UUID/date strings are legal JSON, not Python coercion.
        if value is None:
            return None
        return RecoveryLease.model_validate_json(json.dumps(value))

    def finish(self, lease: RecoveryLease, result: RecoveryCheck) -> bool:
        with self._engine.begin() as connection:
            _bound(connection)
            value = connection.scalar(
                text("SELECT gmi.finish_model_recovery(:lease,CAST(:result AS jsonb))"),
                {"lease": lease.lease_id, "result": result.model_dump_json()},
            )
        if type(value) is not bool:
            raise ValueError("Automatic recovery commit is unconfirmed.")
        return value

    def next_delay(self) -> float:
        with self._engine.begin() as connection:
            _bound(connection)
            value = connection.scalar(
                text(
                    "SELECT EXTRACT(epoch FROM "
                    "(gmi.next_model_recovery()-clock_timestamp()))"
                )
            )
        if value is None:
            return float(_RECONCILE_SECONDS)
        return min(float(_RECONCILE_SECONDS), max(1.0, float(value)))


class AutomaticModelRecovery:
    def __init__(
        self,
        store: RecoveryStore,
        lookup_factory: Callable[[], tuple[ResponseLookup, Callable[[], None]]],
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        followups: PostgresqlFollowupStore | None = None,
    ) -> None:
        self._followups = followups
        self._followup_first = False
        self._store, self._lookup_factory, self._clock = store, lookup_factory, clock
        self._lookup: ResponseLookup | None = None
        self._close_lookup: Callable[[], None] | None = None
        self._condition = threading.Condition()
        self._closed = False
        self._generation = 0
        self._worker = threading.Thread(target=self._run, daemon=True)
        self._worker.start()

    def changed(self) -> None:
        with self._condition:
            self._generation += 1
            self._condition.notify_all()

    def _get_lookup(self) -> ResponseLookup:
        if self._lookup is None:
            self._lookup, self._close_lookup = self._lookup_factory()
        return self._lookup

    def _try_followup(self) -> bool:
        if self._followups is None:
            return False
        lease = self._followups.claim()
        if lease is None:
            return False
        with self._condition:
            if self._closed:
                return True
        self._followups.process(lease, self._get_lookup, self._clock)
        return True

    def step(self) -> float:
        with self._condition:
            if self._closed:
                return float(_RECONCILE_SECONDS)
        # Alternate the first claim so neither class can indefinitely postpone
        # the other. Each iteration processes at most one committed lease.
        followup_first = self._followup_first
        self._followup_first = self._followups is not None and not followup_first
        if followup_first and self._try_followup():
            return self._store.next_delay()
        lease = self._store.claim()
        if lease is None:
            if not followup_first:
                self._try_followup()
        else:
            with self._condition:
                if self._closed:
                    return float(_RECONCILE_SECONDS)
            try:
                result = check_response(lease, self._get_lookup(), clock=self._clock)
            except Exception:
                result = RecoveryCheck(result="transport_unavailable")
            if not self._store.finish(lease, result):
                _LOG.warning("Automatic model recovery lease ended before completion.")
        return self._store.next_delay()

    def _run(self) -> None:
        failures = 0
        while True:
            with self._condition:
                if self._closed:
                    return
                generation = self._generation
            try:
                delay = self.step()
                if failures:
                    _LOG.info("Automatic model recovery storage recovered.")
                failures = 0
            except Exception:
                # Unknown commits consume their durable lease; never repeat a GET
                # just because local persistence or observation failed.
                delay = _FAILURE_SECONDS[min(failures, len(_FAILURE_SECONDS) - 1)]
                failures += 1
                _LOG.warning("Automatic model recovery storage outcome unknown.")
            with self._condition:
                self._condition.wait_for(
                    lambda: self._closed or self._generation != generation,
                    timeout=delay,
                )

    def close(self) -> None:
        with self._condition:
            self._closed = True
            self._condition.notify_all()
        self._worker.join(timeout=30)
        if self._worker.is_alive():
            raise RuntimeError("Automatic model recovery shutdown is incomplete.")
        if self._close_lookup is not None:
            self._close_lookup()
            self._close_lookup = None
