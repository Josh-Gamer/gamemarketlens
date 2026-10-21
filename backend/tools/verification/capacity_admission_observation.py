"""Offline request/SQL/password timings without bodies, IDs or credential values."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from threading import Lock
from time import monotonic
from traceback import extract_tb
from typing import Any
from unittest.mock import patch

from sqlalchemy import event
from sqlalchemy.engine import Connection, Engine, ExceptionContext
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from game_market_intel.authentication import current_session
from game_market_intel.storage.postgresql import pre_auth_resolver, unit_of_work
from game_market_intel.storage.postgresql.password_revalidation_gateway import (
    PasswordRevalidationGateway,
)

request_sequence: ContextVar[int | None] = ContextVar(
    "offline_request_sequence", default=None
)
_FUNCTION = re.compile(r"^\s*SELECT\s+gmi\.([a-z_]+)\(", re.IGNORECASE)


def label(statement: str) -> str:
    function = _FUNCTION.match(statement)
    if function is not None:
        return "function:" + function[1]
    if "pg_class" in statement:
        return "catalog"
    return "query"


@contextmanager
def observe_admission(
    sink: Callable[[list[dict[str, object]], int], None],
    path: str,
    *,
    limit: int = 8192,
) -> Iterator[Callable[[ASGIApp], ASGIApp]]:
    if type(limit) is not int or not 1 <= limit <= 32768:
        raise ValueError("Admission timing limit is invalid.")
    rows: list[dict[str, object]] = []
    lock = Lock()
    sequence = 0
    dropped = 0
    epoch = monotonic()

    def record(kind: str, request: int, **details: object) -> None:
        nonlocal dropped
        with lock:
            if len(rows) < limit:
                rows.append(
                    dict(kind=kind, request=request, at=monotonic() - epoch, **details)
                )
            else:
                dropped += 1

    def observe_call(call: Any, operation: str) -> Any:
        def observed(*args: Any, **kwargs: Any) -> Any:
            request = request_sequence.get()
            if request is None:
                return call(*args, **kwargs)
            began = monotonic()
            details: dict[str, object] = {"outcome": "returned"}
            try:
                return call(*args, **kwargs)
            except BaseException as error:
                details = {
                    "outcome": "raised",
                    "error_type": type(error).__name__,
                    # Code locations only: never messages, arguments or locals.
                    "sites": [
                        f"{frame.name}:{frame.lineno}"
                        for frame in extract_tb(error.__traceback__)[-6:]
                    ],
                }
                raise
            finally:
                record(
                    "authentication",
                    request,
                    operation=operation,
                    seconds=monotonic() - began,
                    **details,
                )

        return observed

    def before(
        connection: Connection,
        cursor: object,
        statement: str,
        parameters: object,
        context: Any,
        many: bool,
    ) -> None:
        request = request_sequence.get()
        if request is not None:
            context._gml_admission_observation = (
                request,
                monotonic(),
                label(statement),
            )

    def finished(context: Any, outcome: str) -> None:
        observed = getattr(context, "_gml_admission_observation", None)
        if observed is not None:
            del context._gml_admission_observation
            request, began, operation = observed
            record(
                "sql",
                request,
                operation=operation,
                seconds=monotonic() - began,
                outcome=outcome,
            )

    def after(
        connection: Connection,
        cursor: object,
        statement: str,
        parameters: object,
        context: Any,
        many: bool,
    ) -> None:
        finished(context, "returned")

    def failed(context: ExceptionContext) -> None:
        finished(context.execution_context, "raised")

    original_connect = Engine.connect
    connection_created: ContextVar[bool | None] = ContextVar(
        "offline_connection_created", default=None
    )

    def connected(_connection: object, _record: object) -> None:
        if connection_created.get() is not None:
            connection_created.set(True)

    def acquire(engine: Engine) -> Connection:
        request = request_sequence.get()
        if request is None:
            return original_connect(engine)
        began = monotonic()
        token = connection_created.set(False)
        outcome = "returned"
        try:
            return original_connect(engine)
        except BaseException:
            outcome = "raised"
            raise
        finally:
            created = connection_created.get()
            connection_created.reset(token)
            record(
                "connection_acquire",
                request,
                seconds=monotonic() - began,
                new_connection=created,
                outcome=outcome,
            )

    original_password = PasswordRevalidationGateway._command

    async def password_command(
        self: PasswordRevalidationGateway, sql: str, values: tuple[object, ...]
    ) -> object:
        request = request_sequence.get()
        began = monotonic()
        outcome = "returned"
        try:
            return await original_password(self, sql, values)
        except BaseException:
            outcome = "raised"
            raise
        finally:
            if request is not None:
                record(
                    "password_command",
                    request,
                    operation=label(sql),
                    seconds=monotonic() - began,
                    outcome=outcome,
                )

    def wrap(app: ASGIApp) -> ASGIApp:
        async def observed(scope: Scope, receive: Receive, send: Send) -> None:
            nonlocal sequence
            if (
                scope["type"] != "http"
                or scope.get("method") != "POST"
                or scope.get("path") != path
            ):
                await app(scope, receive, send)
                return
            sequence += 1
            request = sequence
            token = request_sequence.set(request)
            began = monotonic()
            received = False
            status: int | None = None
            outcome = "returned"
            record("entered", request)

            async def observed_receive() -> Message:
                nonlocal received
                message = await receive()
                if message["type"] == "http.request" and not received:
                    received = True
                    record("body_available", request)
                elif message["type"] == "http.disconnect":
                    record("disconnected", request)
                return message

            async def observed_send(message: Message) -> None:
                nonlocal status
                if message["type"] == "http.response.start":
                    status = message["status"]
                    record("response_started", request, status=status)
                await send(message)

            try:
                await app(scope, observed_receive, observed_send)
            except BaseException:
                outcome = "raised"
                raise
            finally:
                record(
                    "ended",
                    request,
                    seconds=monotonic() - began,
                    status=status,
                    outcome=outcome,
                )
                request_sequence.reset(token)

        return observed

    listeners = (
        ("connect", connected),
        ("before_cursor_execute", before),
        ("after_cursor_execute", after),
        ("handle_error", failed),
    )
    for name, callback in listeners:
        event.listen(Engine, name, callback)
    try:
        with (
            ExitStack() as authentication,
            patch.object(PasswordRevalidationGateway, "_command", password_command),
            patch.object(Engine, "connect", acquire),
        ):
            for owner, name, operation in (
                (current_session, "_validate_projection", "validate_projection"),
                (
                    pre_auth_resolver.PostgresqlPreAuthResolver,
                    "resolve_application_session",
                    "resolve_session",
                ),
                (
                    unit_of_work.PostgresqlPreAuthPersistenceUnitOfWork,
                    "__exit__",
                    "pre_auth_cleanup",
                ),
                (
                    unit_of_work.PostgresqlAuthPersistenceUnitOfWork,
                    "__enter__",
                    "auth_transaction_enter",
                ),
            ):
                authentication.enter_context(
                    patch.object(
                        owner, name, observe_call(getattr(owner, name), operation)
                    )
                )
            yield wrap
    finally:
        for name, callback in listeners:
            event.remove(Engine, name, callback)
        sink(rows, dropped)
