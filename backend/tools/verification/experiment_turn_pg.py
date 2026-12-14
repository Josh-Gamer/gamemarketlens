"""PostgreSQL grant register for the attested, disconnected R6 fixture only.

Never provision a live role, accept a URL or install a production schema here.
Controller writes and crash injection belong to the separate test harness.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Connection, Engine, text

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

    def read(self, application: str) -> Snapshot:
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
