"""Observation must preserve behavior, scope and complete failure timing."""

import asyncio
from types import SimpleNamespace
from typing import Any, cast
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError

from game_market_intel.services.competition_accounting import (
    CompetitionCollectionAccounting,
)
from game_market_intel.services.durable_source_scheduler import DurableSourceScheduler
from game_market_intel.storage.postgresql.model_queue import PostgresqlModelQueue
from tools.verification.product_queue_capacity_observation import (
    CapacityObserver,
    failure_chain,
)


def test_capacity_observer_preserves_results_failures_and_thread_scope(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rows: list[dict[str, Any]] = []
    owner, request = uuid4(), uuid4()
    context = SimpleNamespace(owner_user_id=owner, attempt_id=request)
    calls: list[tuple[Any, ...]] = []

    def acquire(
        self: Any, supplied_owner: Any, kind: str, operation: Any, **kwargs: Any
    ) -> Any:
        calls.append((supplied_owner, kind, operation, kwargs))
        if kind == "translation":
            raise RuntimeError("synthetic failure")
        return "unchanged-result"

    monkeypatch.setattr(PostgresqlModelQueue, "acquire", acquire)
    observer = CapacityObserver(
        lambda event, **fields: rows.append(dict(event=event, **fields))
    )

    async def run() -> None:
        with observer.installed(), observer.scope(context):
            queue = cast(Any, PostgresqlModelQueue)(None)
            result = await asyncio.to_thread(queue.acquire, owner, "research", uuid4())
            assert result == "unchanged-result"
            with pytest.raises(RuntimeError, match="synthetic failure"):
                await asyncio.to_thread(queue.acquire, owner, "translation", uuid4())
            with pytest.raises(AssertionError):
                observer.begin("model_wait", owner=str(uuid4()))
            await asyncio.sleep(0.12)

    asyncio.run(run())
    begins = [row for row in rows if row["event"] == "capacity_begin"]
    ends = [row for row in rows if row["event"] == "capacity_end"]
    assert len(calls) == len(begins) == len(ends) == 2
    assert {row["request_id"] for row in begins + ends} == {str(request)}
    assert [row["outcome"] for row in ends] == ["ready", "failed"]
    assert all(row["ended"] >= row["started"] for row in ends)
    assert {row["span_id"] for row in begins} == {row["span_id"] for row in ends}
    assert rows[-1]["dropped"] == 0 and rows[-1]["loop_lag_seconds"]
    assert rows[-1]["spans"] == len(ends)
    assert cast(Any, PostgresqlModelQueue.acquire) is acquire


def test_capacity_sql_summary_never_retains_sql_or_bound_values() -> None:
    rows: list[dict[str, Any]] = []
    observer = CapacityObserver(
        lambda event, **fields: rows.append(dict(event=event, **fields))
    )
    request = uuid4()
    engine = create_engine("sqlite://")

    async def run() -> None:
        with (
            observer.installed(),
            observer.scope(SimpleNamespace(owner_user_id=uuid4(), attempt_id=request)),
        ):
            with engine.connect() as c:
                assert (
                    c.exec_driver_sql("SELECT ?", ("do-not-log",)).scalar()
                    == "do-not-log"
                )
                with pytest.raises(OperationalError):
                    c.exec_driver_sql("SELECT nonexistent_column")

    try:
        asyncio.run(run())
    finally:
        engine.dispose()
    summary = rows[-1]["sql"][str(request)]
    assert summary["count"] == 2 and summary["seconds"] >= summary["maximum"] >= 0
    assert "do-not-log" not in repr(rows) and "nonexistent_column" not in repr(rows)


def test_capacity_source_wait_and_release_preserve_async_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rows: list[dict[str, Any]] = []
    result = object()

    async def claim(self: Any, work: Any) -> Any:
        return result

    async def release(self: Any, work: Any, action: Any, **kwargs: Any) -> None:
        raise TimeoutError("synthetic release")

    monkeypatch.setattr(DurableSourceScheduler, "_claim", claim)
    monkeypatch.setattr(DurableSourceScheduler, "_release", release)
    observer = CapacityObserver(
        lambda event, **fields: rows.append(dict(event=event, **fields))
    )
    work = SimpleNamespace(
        owner=uuid4(),
        provider="igdb",
        purpose="identity",
        request=uuid4(),
        operation=uuid4(),
    )

    async def run() -> None:
        with observer.installed():
            scheduler = cast(Any, DurableSourceScheduler)(None, None)
            assert await scheduler._claim(work) is result
            with pytest.raises(TimeoutError, match="synthetic release"):
                await scheduler._release(work, "finish", preserve_error=False)

    asyncio.run(run())
    ends = [row for row in rows if row["event"] == "capacity_end"]
    assert [row["outcome"] for row in ends] == ["running", "failed"]
    assert all(row["provider"] == "igdb" for row in ends)
    assert DurableSourceScheduler._claim is claim


def test_source_transition_observer_preserves_cancellation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rows: list[dict[str, Any]] = []
    failure = asyncio.CancelledError("never retain fixture input")

    async def transition(*args: Any, **kwargs: Any) -> None:
        raise failure

    monkeypatch.setattr(CompetitionCollectionAccounting, "transition", transition)
    observer = CapacityObserver(
        lambda event, **fields: rows.append(dict(event=event, **fields))
    )

    async def run() -> None:
        with observer.installed():
            with pytest.raises(asyncio.CancelledError) as caught:
                await CompetitionCollectionAccounting.transition(
                    cast(Any, object()),
                    cast(Any, SimpleNamespace(call_id="igdb-100-token")),
                    "dispatched",
                )
            assert caught.value is failure

    asyncio.run(run())
    assert rows[0]["event"] == "capacity_source_transition_failure"
    assert rows[0]["state"] == "dispatched"
    assert rows[0]["chain"][0]["error_type"] == "CancelledError"
    assert "fixture input" not in repr(rows)
    assert CompetitionCollectionAccounting.transition is transition


def test_failure_chain_retains_cause_not_messages_and_bounds_cycles() -> None:
    inner = TimeoutError("private fixture input must not be logged")
    middle = asyncio.CancelledError("different private input")
    outer = RuntimeError("outer private input")
    middle.__cause__ = inner
    outer.__context__ = middle
    inner.__context__ = outer
    rows = failure_chain(outer)
    assert [row["error_type"] for row in rows] == [
        "RuntimeError",
        "CancelledError",
        "TimeoutError",
    ]
    assert all(set(row) == {"error_type", "frames"} for row in rows)
    assert "private" not in repr(rows)
    prior: BaseException = inner
    for _ in range(8):
        error = RuntimeError("bounded")
        error.__cause__ = prior
        prior = error
    assert len(failure_chain(prior)) == 4
    assert failure_chain(None) == []
