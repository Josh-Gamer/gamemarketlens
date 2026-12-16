"""Shared controls for rollback-only task PostgreSQL and isolated latency drills."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from time import sleep
from uuid import UUID

from sqlalchemy import event
from sqlalchemy.engine import Connection, Engine

from tools.database_diagnostics import Stage, capture
from tools.verification import postgresql_foundation as pg
from tools.verification.offline_isolation import attest_offline_cli_guards
from tools.verification.product_queue_linux_boundary import namespace_suffix


def _target(migration: Engine) -> tuple[str, str]:
    if not __debug__:
        raise RuntimeError("Assertions are required.")
    database = migration.url.database or ""
    login = "gmi_g16k_migration_" + database.removeprefix("gmi_g16w_")
    if (
        migration.url.host != "127.0.0.1"
        or not pg.is_task_database_name(database)
        or migration.url.username != login
    ):
        raise ValueError("A restricted local task migration login is required.")
    return database, login


@contextmanager
def rollback_only(migration: Engine) -> Iterator[Connection]:
    """Keep the caller's fixed revision checks inside one verified transaction."""
    with capture(Stage.SETUP):
        database, login = _target(migration)
    with capture(Stage.CONNECT):
        connection = migration.connect()
    with connection:
        with capture(Stage.SETUP):
            transaction = connection.begin()
        with transaction:
            try:
                with capture(Stage.IDENTITY):
                    identity = connection.exec_driver_sql(
                        "SELECT current_database(), session_user, current_user"
                    ).one()
                    if tuple(identity) != (database, login, login):
                        raise ValueError("Unexpected task database or role.")
                yield connection
            finally:
                with capture(Stage.ROLLBACK):
                    transaction.rollback()


@dataclass
class CursorCount:
    completed: int = 0


@contextmanager
def delayed_cursors(
    connection: Connection, task: UUID, *, milliseconds: int
) -> Iterator[CursorCount]:
    """Attach only to a fresh, isolated R6 writer before Trace.watch.

    The caller owns the original transaction limits, stage captures, rollback
    and separate readback. Count completed cursor calls, never network packets.
    """
    with capture(Stage.SETUP):
        database, login = _target(connection.engine)
        if type(milliseconds) is not int or not 0 <= milliseconds < 70_000:
            raise ValueError("Delay must fit the 70-second rehearsal transaction.")
        suffix = namespace_suffix("gmi-r6-" + task.hex[:12], task)
        if database != "gmi_g16w_" + suffix or connection.in_transaction():
            raise ValueError("Expected a fresh task connection.")
        attest_offline_cli_guards()
        driver = connection.connection.driver_connection
        if driver is None:
            raise ValueError("Task connection is not active.")
        info = driver.info
        if (info.hostaddr, info.dbname, info.user) != ("127.0.0.1", database, login):
            raise ValueError("Unexpected task endpoint or role.")
        count = CursorCount()

        def delay(*_: object) -> None:
            count.completed += 1
            if milliseconds:
                sleep(milliseconds / 1000)

        event.listen(connection, "after_cursor_execute", delay)
    try:
        yield count
    finally:
        with capture(Stage.SETUP):
            event.remove(connection, "after_cursor_execute", delay)
