"""Bounded synthetic-only SQL timing, never parameters or provider payloads."""

from __future__ import annotations

import json
import sys
import time
from collections import deque
from contextlib import contextmanager

from sqlalchemy import event
from sqlalchemy.engine import Engine


@contextmanager
def observe_sql(output):
    rows = deque(maxlen=50000)
    started = time.perf_counter()

    def identity(connection):
        return connection.connection.driver_connection.info.backend_pid

    def record(connection, action, **details):
        rows.append(
            dict(
                second=round(time.perf_counter() - started, 6),
                pid=identity(connection),
                action=action,
                **details,
            )
        )

    def before(connection, cursor, statement, parameters, context, many):
        frame, callers = sys._getframe(1), []
        while frame is not None and len(callers) < 4:
            filename = frame.f_code.co_filename.replace("\\", "/")
            if "/game_market_intel/" in filename:
                callers.append(f"{filename.rsplit('/', 1)[-1]}:{frame.f_code.co_name}")
            frame = frame.f_back
        record(
            connection,
            "query",
            sql=" ".join(statement.split())[:160],
            callers=callers,
        )

    def committed(connection):
        record(connection, "commit")

    def rolled_back(connection):
        record(connection, "rollback")

    def failed(context):
        if context.connection is not None:
            record(
                context.connection,
                "error",
                sqlstate=getattr(context.original_exception, "sqlstate", None),
            )

    listeners = (
        ("before_cursor_execute", before),
        ("commit", committed),
        ("rollback", rolled_back),
        ("handle_error", failed),
    )
    for name, callback in listeners:
        event.listen(Engine, name, callback)
    try:
        yield
    finally:
        for name, callback in listeners:
            event.remove(Engine, name, callback)
        (output / "sql-timing.json").write_text(
            json.dumps(list(rows), indent=2) + "\n",
            encoding="utf-8",
        )
