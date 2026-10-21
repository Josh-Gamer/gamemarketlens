"""Request-bound timing for synthetic capacity runs; never provider payloads.

This observer changes no scheduling, authorization, retry or timeout behavior.
SQL timing overlaps queue/source spans and must not be added to them as if disjoint.
"""

from __future__ import annotations

import asyncio
import sys
import time
from collections import defaultdict
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Lock
from typing import Any
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import event
from sqlalchemy.engine import Engine

from game_market_intel.api import bff_report_history_http
from game_market_intel.services.competition_accounting import (
    CompetitionCollectionAccounting,
)
from game_market_intel.services.durable_source_scheduler import DurableSourceScheduler
from game_market_intel.source_scheduling import SOURCE_TURN
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from game_market_intel.storage.postgresql.report_history_repositories import (
    PostgresqlAutomaticReportRepository,
)
from tools.verification.capacity_pdf_observation import observe_pdf

_SCOPE: ContextVar[dict[str, str] | None] = ContextVar(
    "offline_capacity_request", default=None
)


def failure_chain(error: BaseException | None) -> list[dict[str, Any]]:
    """Keep bounded code locations only, never messages, arguments or locals."""
    chain: list[dict[str, Any]] = []
    seen: set[int] = set()
    while error is not None and id(error) not in seen and len(chain) < 4:
        seen.add(id(error))
        frames = []
        trace = error.__traceback__
        while trace is not None:
            module = trace.tb_frame.f_globals.get("__name__", "")
            if module.startswith("game_market_intel."):
                frames.append(
                    dict(
                        module=module,
                        function=trace.tb_frame.f_code.co_name,
                        line=trace.tb_lineno,
                    )
                )
            trace = trace.tb_next
        chain.append(dict(error_type=type(error).__name__, frames=frames[-8:]))
        error = error.__cause__ or error.__context__
    return chain


class CapacityObserver:
    def __init__(self, emit: Callable[..., None]) -> None:
        self.emit = emit
        self.lock = Lock()
        self.sql: defaultdict[str, dict[str, float]] = defaultdict(
            lambda: dict(count=0, seconds=0.0, maximum=0.0)
        )
        self.lag: list[float] = []
        self.timer: asyncio.TimerHandle | None = None
        self.loop: asyncio.AbstractEventLoop | None = None
        self.spans = 0

    @contextmanager
    def scope(self, context: Any) -> Iterator[None]:
        assert _SCOPE.get() is None
        token = _SCOPE.set(
            dict(owner=str(context.owner_user_id), request_id=str(context.attempt_id))
        )
        if self.loop is None:
            self.loop = asyncio.get_running_loop()
            self._schedule_tick()
        try:
            yield
        finally:
            _SCOPE.reset(token)

    def _schedule_tick(self) -> None:
        loop = self.loop
        assert loop is not None
        target = loop.time() + 0.1

        def tick() -> None:
            assert len(self.lag) < 12000, "Capacity loop observer exceeded its bound."
            self.lag.append(max(0.0, loop.time() - target))
            self._schedule_tick()

        self.timer = loop.call_at(target, tick)

    def begin(self, kind: str, **fields: Any) -> dict[str, Any]:
        record: dict[str, Any] = dict(_SCOPE.get() or {})
        if "owner" in record and "owner" in fields:
            assert record["owner"] == fields["owner"]
        with self.lock:
            assert self.spans < 20000, "Capacity span limit exceeded."
            self.spans += 1
        record.update(fields)
        record.update(span_id=str(uuid4()), kind=kind)
        record["started"] = time.perf_counter()
        self.emit("capacity_begin", **record)
        return record

    def end(self, record: dict[str, Any], outcome: str) -> None:
        self.emit(
            "capacity_end",
            **record,
            ended=time.perf_counter(),
            outcome=outcome,
        )

    async def source_call[T](
        self, stream: str, operation: Callable[[], Awaitable[T]]
    ) -> T:
        dispatch = SOURCE_TURN.get()
        fields = dict(stream=stream)
        if dispatch is not None:
            work = dispatch.work
            fields.update(
                owner=str(work.owner),
                provider=work.provider,
                purpose=work.purpose,
                turn=str(work.request),
                operation=str(work.operation),
            )
        span = self.begin("source_call", **fields)
        outcome = "failed"
        try:
            result = await operation()
            outcome = "returned"
            return result
        finally:
            self.end(span, outcome)

    def _sql_begin(
        self,
        connection: Any,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        many: bool,
    ) -> None:
        scope = _SCOPE.get()
        if scope is not None:
            # A query label is unnecessary: no SQL text or parameters are retained.
            context._gml_capacity_query = (scope["request_id"], time.perf_counter())

    def _sql_end(
        self,
        connection: Any,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        many: bool,
    ) -> None:
        self._sql_finish(context)

    def _sql_error(self, context: Any) -> None:
        if context.execution_context is not None:
            self._sql_finish(context.execution_context)

    def _sql_finish(self, context: Any) -> None:
        record = getattr(context, "_gml_capacity_query", None)
        if record is None:
            return
        del context._gml_capacity_query
        request, started = record
        elapsed = time.perf_counter() - started
        with self.lock:
            assert request in self.sql or len(self.sql) < 100
            summary = self.sql[request]
            summary["count"] += 1
            summary["seconds"] += elapsed
            summary["maximum"] = max(summary["maximum"], elapsed)

    @contextmanager
    def installed(self) -> Iterator[None]:
        # Transparent fixture wrappers retain even unexpected mock return values.
        transition: Callable[..., Any] = CompetitionCollectionAccounting.transition
        acquire: Callable[..., Any] = PostgresqlModelQueue.acquire
        claim: Callable[..., Any] = DurableSourceScheduler._claim
        release: Callable[..., Any] = DurableSourceScheduler._release
        report_error: Callable[..., Any] = bff_report_history_http.safe_report_error
        observer = self

        def timed_publication(
            kind: str, operation: Callable[..., Any]
        ) -> Callable[..., Any]:
            def measured(*args: Any, **kwargs: Any) -> Any:
                span = observer.begin(kind)
                outcome = "failed"
                try:
                    result = operation(*args, **kwargs)
                    outcome = "returned"
                    return result
                finally:
                    observer.end(span, outcome)

            return measured

        def observed_report_error(status: int, code: Any, **kwargs: Any) -> Any:
            if code == "pdf_unavailable":
                # Inspect only the exception active in the existing catch block.
                # No messages, arguments, locals, SQL or document bytes are logged.
                error = sys.exception()
                chain = failure_chain(error)
                observer.emit("capacity_pdf_failure", status=status, chain=chain)
            return report_error(status, code, **kwargs)

        def model_wait(
            queue: Any, owner: Any, kind: Any, operation: Any, **kwargs: Any
        ) -> Any:
            span = observer.begin(
                "model_wait",
                owner=str(owner),
                operation=str(operation),
                operation_kind=kind,
            )
            outcome = "failed"
            try:
                result = acquire(queue, owner, kind, operation, **kwargs)
                outcome = "ready"
                return result
            finally:
                observer.end(span, outcome)

        async def source_transition(
            accounting: Any, call: Any, state: Any, *args: Any, **kwargs: Any
        ) -> Any:
            try:
                return await transition(accounting, call, state, *args, **kwargs)
            except BaseException as error:
                observer.emit(
                    "capacity_source_transition_failure",
                    **dict(_SCOPE.get() or {}),
                    state=state,
                    call_id=call.call_id,
                    chain=failure_chain(error),
                )
                raise

        async def source_wait(scheduler: Any, work: Any) -> Any:
            span = observer.begin(
                "source_wait",
                owner=str(work.owner),
                provider=work.provider,
                purpose=work.purpose,
                turn=str(work.request),
                operation=str(work.operation),
            )
            outcome = "failed"
            try:
                result = await claim(scheduler, work)
                outcome = "running"
                return result
            finally:
                observer.end(span, outcome)

        async def source_release(
            scheduler: Any, work: Any, action: Any, **kwargs: Any
        ) -> Any:
            span = observer.begin(
                "source_release",
                owner=str(work.owner),
                provider=work.provider,
                purpose=work.purpose,
                turn=str(work.request),
                action=action,
            )
            outcome = "failed"
            try:
                result = await release(scheduler, work, action, **kwargs)
                outcome = "returned"
                return result
            finally:
                observer.end(span, outcome)

        listeners = (
            ("before_cursor_execute", self._sql_begin),
            ("after_cursor_execute", self._sql_end),
            ("handle_error", self._sql_error),
        )
        for name, callback in listeners:
            event.listen(Engine, name, callback)
        try:
            with (
                observe_pdf(self.emit),
                patch.object(
                    CompetitionCollectionAccounting, "transition", source_transition
                ),
                patch.object(PostgresqlModelQueue, "acquire", model_wait),
                patch.object(
                    PostgresqlAutomaticReportRepository,
                    "stage_publication",
                    timed_publication(
                        "publication",
                        PostgresqlAutomaticReportRepository.stage_publication,
                    ),
                ),
                patch.object(
                    PostgresqlAutomaticReportRepository,
                    "_detail",
                    timed_publication(
                        "saved_validation", PostgresqlAutomaticReportRepository._detail
                    ),
                ),
                patch.object(DurableSourceScheduler, "_claim", source_wait),
                patch.object(DurableSourceScheduler, "_release", source_release),
                patch.object(
                    bff_report_history_http, "safe_report_error", observed_report_error
                ),
            ):
                yield
        finally:
            for name, callback in listeners:
                event.remove(Engine, name, callback)
            if self.timer is not None:
                self.timer.cancel()
            self.emit(
                "capacity_summary",
                sql=dict(self.sql),
                loop_lag_seconds=self.lag,
                spans=self.spans,
                dropped=0,
            )
