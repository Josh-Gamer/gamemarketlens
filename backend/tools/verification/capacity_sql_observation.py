"""Bounded synthetic-only SQL timing, never parameters or provider payloads."""

from __future__ import annotations

import json
import sys
import time
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from types import FrameType
from typing import Any, cast

from sqlalchemy import event
from sqlalchemy.engine import Connection, Engine


@contextmanager
def observe_sql(output: Any, *, limit: int = 50000) -> Iterator[None]:
    if type(limit) is not int or not 1 <= limit <= 50000:
        raise ValueError("SQL observation limit is invalid.")
    rows: deque[dict[str, Any]] = deque(maxlen=limit)
    dropped = 0
    started = time.perf_counter()

    def identity(connection: Connection) -> int:
        driver = connection.connection.driver_connection
        if driver is None:
            raise ValueError("SQL observation requires an active driver connection.")
        return cast(int, driver.info.backend_pid)

    def record(connection: Connection, action: str, **details: Any) -> None:
        nonlocal dropped
        if len(rows) == limit:
            dropped += 1
        rows.append(
            dict(
                second=round(time.perf_counter() - started, 6),
                at=time.monotonic(),
                pid=identity(connection),
                action=action,
                **details,
            )
        )

    def before(
        connection: Connection,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        many: bool,
    ) -> None:
        frame: FrameType | None = sys._getframe(1)
        callers: list[str] = []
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

    def returned(
        connection: Connection,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        many: bool,
    ) -> None:
        record(connection, "query_returned")

    def begun(connection: Connection) -> None:
        record(connection, "begin")

    def committed(connection: Connection) -> None:
        record(connection, "commit")

    def rolled_back(connection: Connection) -> None:
        record(connection, "rollback")

    def failed(context: Any) -> None:
        if context.connection is not None:
            record(
                context.connection,
                "error",
                sqlstate=getattr(context.original_exception, "sqlstate", None),
            )

    listeners = (
        ("before_cursor_execute", before),
        ("after_cursor_execute", returned),
        ("begin", begun),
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
        (output / "sql-timing-summary.json").write_text(
            json.dumps(dict(retained=len(rows), dropped=dropped, limit=limit)) + "\n",
            encoding="utf-8",
        )
