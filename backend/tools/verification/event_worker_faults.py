"""Bounded native SC47 fault injection; local synthetic data only.

These probes identify an injected blocker, not the unknown historical blocker.
No timeouts, retries, production controls or provider calls are changed.
"""

from __future__ import annotations

import asyncio
import json
from contextlib import ExitStack, asynccontextmanager, contextmanager
from threading import Event, Thread
from unittest.mock import patch

from sqlalchemy import text

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.services.official_web_source_turns import OfficialWebSourceTurns
from game_market_intel.sources.official_web_request import OfficialWebSearch
from game_market_intel.storage.postgresql.news_projection import (
    PostgresqlNewsProjectionRepository,
)

CASES = ("registration-cancel", "publication-lock")


class EventWorkerFault:
    def __init__(self, name, admin, output):
        assert name in CASES
        self.name, self.admin, self.output = name, admin, output
        self.extract_ready = Event()
        self.injected = 0
        self.records = []
        self.registrations = 0

    def record(self, **value):
        self.records.append(value)
        (self.output / "fault-timeline.json").write_text(
            json.dumps(self.records, indent=2, default=str) + "\n", encoding="utf-8"
        )

    @contextmanager
    def installed(self):
        original_run = BffWorkerExecutor.run
        original_turn = OfficialWebSourceTurns.turn
        original_publish = PostgresqlNewsProjectionRepository.publish
        probe = self

        async def run(executor, operation):
            result = await original_run(executor, operation)
            if operation.__qualname__.endswith(
                "register_official_web_collection.<locals>.register"
            ):
                probe.registrations += 1
                if probe.registrations == 2:
                    probe.injected += 1
                    probe.record(
                        point="after-acknowledged-extract-registration",
                        state=result.journal.state,
                        dispatched=result.journal.dispatched_at is not None,
                    )
                    task = asyncio.current_task()
                    assert task is not None
                    task.cancel()
                    await asyncio.sleep(0)
                    raise AssertionError("Injected cancellation was not delivered.")
            return result

        @asynccontextmanager
        async def waiting():
            probe.extract_ready.set()
            probe.record(point="extract-turn-entered-before-dispatch")
            await asyncio.Event().wait()
            raise AssertionError("The fault wait must be cancelled.")
            yield

        def turn(scheduler, binding):
            if not isinstance(binding.request, OfficialWebSearch):
                return waiting()
            return original_turn(scheduler, binding)

        def publish(repository, expected, index, snapshot):
            if probe.injected:
                return original_publish(repository, expected, index, snapshot)
            assert probe.extract_ready.wait(10), "Extraction never reached its turn."
            probe.injected += 1
            stopped = Event()
            samples, errors = [], []
            with probe.admin.connect() as blocker:
                transaction = blocker.begin()
                blocker.execute(text("SET LOCAL lock_timeout='1s'"))
                blocker.execute(text("SET LOCAL statement_timeout='5s'"))
                blocker_pid = blocker.scalar(text("SELECT pg_backend_pid()"))
                blocker.execute(
                    text("SELECT user_id FROM gmi.users WHERE user_id=:o FOR UPDATE"),
                    dict(o=expected.owner_user_id),
                ).one()

                def monitor():
                    try:
                        with probe.admin.connect().execution_options(
                            isolation_level="AUTOCOMMIT"
                        ) as observer:
                            while not stopped.wait(0.05):
                                rows = observer.execute(
                                    text(
                                        "SELECT pid,wait_event_type,wait_event,"
                                        "pg_blocking_pids(pid) FROM pg_stat_activity "
                                        "WHERE :p=ANY(pg_blocking_pids(pid))"
                                    ),
                                    dict(p=blocker_pid),
                                ).all()
                                samples.extend([list(row) for row in rows])
                    except Exception as error:
                        errors.append(type(error).__name__)

                observer = Thread(target=monitor, daemon=True)
                observer.start()
                code = None
                try:
                    return original_publish(repository, expected, index, snapshot)
                except Exception as error:
                    code = getattr(getattr(error, "orig", None), "sqlstate", None)
                    raise
                finally:
                    transaction.rollback()
                    stopped.set()
                    observer.join(3)
                    probe.record(
                        point="injected-user-row-blocker",
                        blocker_pid=blocker_pid,
                        sqlstate=code,
                        samples=samples,
                        observer_errors=errors,
                        observer_stopped=not observer.is_alive(),
                        blocker_rolled_back=True,
                    )

        with ExitStack() as stack:
            if self.name == "registration-cancel":
                stack.enter_context(patch.object(BffWorkerExecutor, "run", run))
            else:
                stack.enter_context(patch.object(OfficialWebSourceTurns, "turn", turn))
                stack.enter_context(
                    patch.object(PostgresqlNewsProjectionRepository, "publish", publish)
                )
            yield self

    def expected_failure(self, error):
        if self.injected != 1:
            return False
        if self.name == "registration-cancel":
            return type(error) is asyncio.CancelledError
        return getattr(getattr(error, "orig", None), "sqlstate", None) == "55P03"

    def require_injection(self):
        assert self.injected == 1
        if self.name == "publication-lock":
            record = self.records[-1]
            assert record["sqlstate"] == "55P03"
            assert record["samples"], "No independent blocker observation."
            assert not record["observer_errors"]
            assert record["observer_stopped"] and record["blocker_rolled_back"]
