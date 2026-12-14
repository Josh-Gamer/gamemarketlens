"""PostgreSQL grant register for the attested, disconnected R6 fixture only.

Never provision a live role, accept a URL or install a production schema here.
Controller writes and crash injection belong to the separate test harness.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import ExitStack, asynccontextmanager
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.pool import NullPool

from game_market_intel.api.bff_http_common import await_owned
from game_market_intel.services.experiment_authentication import (
    Event,
    Journal,
    is_request,
)
from game_market_intel.services.experiment_turn import Control, Snapshot
from tools.verification.product_queue_linux_boundary import namespace_suffix


@dataclass(frozen=True, repr=False)
class IsolatedRegister:
    admin: Engine
    task: UUID

    def _check(self, conn: Connection) -> None:
        suffix = namespace_suffix("gmi-r6-" + self.task.hex[:12], self.task)
        user = "gmi_g16w_admin_" + suffix
        database = "gmi_g16w_" + suffix
        url = self.admin.url
        if (
            url.host != "127.0.0.1"
            or url.port != 5432
            or url.username != user
            or url.database != database
            or conn.exec_driver_sql(
                "SELECT current_user, current_database(), "
                "inet_server_addr() = '127.0.0.1'::inet, inet_server_port()"
            ).one()
            != (user, database, True, 5432)
        ):
            raise PermissionError("Expected an isolated task namespace.")

    def install(self) -> None:
        with self.admin.begin() as c:
            self._check(c)
            c.exec_driver_sql("CREATE SCHEMA grant_fixture")
            c.exec_driver_sql(
                """CREATE TABLE grant_fixture.live (
                application text PRIMARY KEY, policy text NOT NULL,
                head text NOT NULL)"""
            )
            c.exec_driver_sql(
                """CREATE TABLE grant_fixture.fact (
                application text REFERENCES grant_fixture.live,
                ordinal int NOT NULL, receipt text NOT NULL, event text NOT NULL,
                PRIMARY KEY(application, ordinal), UNIQUE(application, receipt))"""
            )
            c.exec_driver_sql(
                """CREATE FUNCTION grant_fixture.guard_turn() RETURNS trigger
                LANGUAGE plpgsql AS $$
                BEGIN
                    IF TG_OP='UPDATE' AND NEW.application<>OLD.application THEN
                        RAISE EXCEPTION 'Application replacement denied.';
                    END IF;
                    IF NOT pg_try_advisory_xact_lock(hashtextextended(
                        CASE WHEN TG_OP='DELETE' THEN OLD.application
                        ELSE NEW.application END, 0)) THEN
                        RAISE EXCEPTION 'Grant handoff in progress.';
                    END IF;
                    IF TG_OP='DELETE' THEN RETURN OLD; END IF;
                    RETURN NEW;
                END $$"""
            )
            for relation in ("live", "fact"):
                c.exec_driver_sql(
                    "CREATE TRIGGER fence BEFORE INSERT OR UPDATE OR DELETE "
                    f"ON grant_fixture.{relation} FOR EACH ROW "
                    "EXECUTE FUNCTION grant_fixture.guard_turn()"
                )

    @staticmethod
    def _load(c: Connection, app: str, *, locked: bool) -> Snapshot:
        suffix = " FOR UPDATE" if locked else ""
        row = c.execute(
            text(
                "SELECT policy, head FROM grant_fixture.live "
                "WHERE application=:app" + suffix
            ),
            {"app": app},
        ).one()
        events = c.execute(
            text(
                "SELECT ordinal,receipt,event FROM grant_fixture.fact "
                "WHERE application=:app ORDER BY ordinal"
            ),
            {"app": app},
        ).all()
        history = []
        for i, row_event in enumerate(events):
            event = Event.model_validate_json(row_event.event)
            if (i, event.receipt) != (row_event.ordinal, row_event.receipt):
                raise ValueError("Invalid event index.")
            history.append(event)
        at = c.exec_driver_sql("SELECT clock_timestamp()").scalar_one()
        state = Snapshot(
            control=Control.model_validate_json(row.policy),
            journal=Journal(application=app, events=tuple(history)),
            at=at,
        )
        if state.key != row.head:
            raise ValueError("Control or history changed.")
        return state

    @asynccontextmanager
    async def handoff(self, application: str) -> AsyncIterator[Snapshot]:
        """Synthetic sender only. A dedicated session owns the fence.

        Never pool this connection. Cancellation drains acquisition and
        close. A lost session releases the lock but cannot retract a durable
        send marker. No open transaction spans the simulated transport.
        """
        stack = ExitStack()

        def acquire() -> Snapshot:
            if self.admin.url.host != "127.0.0.1" or self.admin.url.port != 5432:
                raise PermissionError("Expected the isolated fixture.")
            engine = create_engine(
                self.admin.url,
                poolclass=NullPool,
                hide_parameters=True,
                connect_args={"connect_timeout": 3},
            )
            stack.callback(engine.dispose)
            c = stack.enter_context(engine.connect())
            c.exec_driver_sql("SET LOCAL statement_timeout = '2s'")
            c.exec_driver_sql("SET LOCAL lock_timeout = '1s'")
            self._check(c)
            acquired = c.scalar(
                text("SELECT pg_try_advisory_lock(hashtextextended(:app, 0))"),
                {"app": application},
            )
            if acquired is not True:
                raise PermissionError("Another sender owns this application.")
            live = self._load(c, application, locked=False)
            c.commit()
            return live

        try:
            yield await await_owned(lambda: asyncio.to_thread(acquire))
        finally:
            await await_owned(
                lambda: asyncio.to_thread(stack.close), check_cancelled=False
            )

    def read(self, application: str) -> Snapshot:
        """Read through a separate transaction before the egress handoff."""
        with self.admin.connect() as c:
            c.exec_driver_sql(
                "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
            )
            self._check(c)
            return self._load(c, application, locked=False)

    def commit(
        self, application: str, decide: Callable[[Snapshot], Snapshot]
    ) -> Snapshot:
        with self.admin.begin() as c:
            self._check(c)
            c.exec_driver_sql("SET LOCAL lock_timeout = '1500ms'")
            before = self._load(c, application, locked=True)
            after = decide(before)
            facts = before.journal.events
            if (
                after.journal.application != application
                or after.journal.events[:-1] != facts
                or len(after.journal.events) != len(facts) + 1
                or after.control
                != before.control.model_copy(
                    update={
                        "revision": before.control.revision + 1,
                        "remaining": before.control.remaining
                        - int(is_request(after.journal.events[-1].phase)),
                    }
                )
                or after.at != before.at
                or after.journal.events[-1].at != before.at
            ):
                raise PermissionError("Only one new event is allowed.")
            event = after.journal.events[-1]
            c.execute(
                text(
                    "INSERT INTO grant_fixture.fact VALUES "
                    "(:app,:ordinal,:receipt,:event)"
                ),
                dict(
                    app=application,
                    ordinal=len(facts),
                    receipt=event.receipt,
                    event=event.model_dump_json(),
                ),
            )
            updated = c.execute(
                text(
                    "UPDATE grant_fixture.live SET policy=:policy, head=:head "
                    "WHERE application=:app AND head=:expected"
                ),
                dict(
                    app=application,
                    policy=after.control.model_dump_json(),
                    head=after.key,
                    expected=before.key,
                ),
            )
            if updated.rowcount != 1:
                raise PermissionError("Application head moved.")
        return after
