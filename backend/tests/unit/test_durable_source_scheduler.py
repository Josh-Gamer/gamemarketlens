"""Offline ownership and cancellation races; SQL fairness has native acceptance."""

import asyncio
import threading
from dataclasses import replace
from uuid import UUID, uuid4

import pytest

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.identity.service import IdentityServiceError
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.services import durable_source_scheduler as durable
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import (
    SourceProvider,
    SourceWaitRejected,
    SourceWork,
)


def work() -> SourceWork:
    return SourceWork(
        uuid4(),
        uuid4(),
        "igdb",
        "search",
        asyncio.get_running_loop().time() + 120,
        24,
        operation=uuid4(),
    )


async def unused() -> int:
    raise AssertionError("Unadmitted provider was called.")


def test_binding_propagates_to_worker_and_rejects_foreign_or_closed_context() -> None:
    async def run() -> None:
        item = work()
        commands: list[str] = []
        release = asyncio.Event()

        def command(
            value: SourceWork, action: durable.TurnAction
        ) -> durable.SourceTurnResult:
            assert value == item
            commands.append(action)
            return durable.SourceTurnResult(
                "running" if action == "enter" else "closed",
                24000 if action == "enter" else None,
            )

        scheduler = durable.DurableSourceScheduler(command, BffWorkerExecutor())
        gate = SourceAcquisitionGate(scheduler=scheduler)

        async def late() -> None:
            await release.wait()
            with pytest.raises(SourceWaitRejected, match="source_turn_inactive"):
                durable.current_source_turn(item.owner)

        async with gate.provider(item):
            assert (
                await asyncio.to_thread(durable.current_source_turn, item.owner)
                == item.request
            )
            gate.require_dispatch(item.owner, "igdb", requests=(item.request,))
            invalid: tuple[tuple[UUID, SourceProvider, tuple[UUID, ...]], ...] = (
                (uuid4(), "igdb", (item.request,)),
                (item.owner, "steam", (item.request,)),
                (item.owner, "igdb", (uuid4(),)),
            )
            for owner, provider, requests in invalid:
                with pytest.raises(SourceWaitRejected):
                    gate.require_dispatch(owner, provider, requests=requests)
            child = asyncio.create_task(late())
            with pytest.raises(SourceWaitRejected, match="source_nested_acquisition"):
                await scheduler.run(work(), unused)
        release.set()
        await child
        assert durable.current_source_turn(item.owner) is None
        assert commands == ["enter", "finish"]

    asyncio.run(run())


@pytest.mark.parametrize(
    ("outcome", "error", "closed"),
    [
        ("source_queue_duplicate", SourceWaitRejected, False),
        ("source_queue_full", SourceWaitRejected, True),
        ("source_owner_queue_full", SourceWaitRejected, True),
        ("source_budget_insufficient", SourceWaitRejected, True),
        ("source_wait_expired", SourceWaitRejected, True),
        ("authentication_required", SessionAuthorizationRequired, True),
        ("invalid", JointStop, True),
    ],
)
def test_rejection_never_dispatches_or_cancels_an_existing_duplicate(
    outcome: str, error: type[Exception], closed: bool
) -> None:
    async def run() -> None:
        actions: list[str] = []

        def command(
            value: SourceWork, action: durable.TurnAction
        ) -> durable.SourceTurnResult:
            actions.append(action)
            return durable.SourceTurnResult("closed" if action == "cancel" else outcome)

        scheduler = durable.DurableSourceScheduler(
            command, InlineResearchReportExecutor()
        )
        with pytest.raises(error):
            await scheduler.run(work(), unused)
        assert actions == (["enter", "cancel"] if closed else ["enter"])

    asyncio.run(run())


def test_cancel_during_commit_drains_worker_then_releases_without_dispatch() -> None:
    async def run() -> None:
        loop = asyncio.get_running_loop()
        entered, done = asyncio.Event(), threading.Event()
        actions: list[str] = []

        def command(
            value: SourceWork, action: durable.TurnAction
        ) -> durable.SourceTurnResult:
            actions.append(action)
            if action == "enter":
                loop.call_soon_threadsafe(entered.set)
                assert done.wait(3), "Test did not release its owned worker."
                return durable.SourceTurnResult("running", 24000)
            return durable.SourceTurnResult("closed")

        scheduler = durable.DurableSourceScheduler(command, BffWorkerExecutor())
        task = asyncio.create_task(scheduler.run(work(), unused))
        await entered.wait()
        task.cancel()
        await asyncio.sleep(0)
        assert not task.done() and actions == ["enter"]
        done.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert actions == ["enter", "cancel"]

    asyncio.run(run())


def test_waiting_releases_worker_and_does_not_reserve_independent_capacity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(durable, "POLL_SECONDS", 0.005)

    async def run() -> None:
        first = work()
        second = replace(work(), provider="wikidata", service_seconds=16)
        release = False
        queued = asyncio.Event()
        actions: list[tuple[str, str]] = []

        def command(
            value: SourceWork, action: durable.TurnAction
        ) -> durable.SourceTurnResult:
            actions.append((value.provider, action))
            if action in {"finish", "cancel"}:
                return durable.SourceTurnResult("closed")
            if value == first and not release:
                queued.set()
                return durable.SourceTurnResult("waiting")
            return durable.SourceTurnResult(
                "running", int(value.service_seconds * 1000)
            )

        scheduler = durable.DurableSourceScheduler(
            command, InlineResearchReportExecutor()
        )

        async def value() -> int:
            return 7

        pending = asyncio.create_task(scheduler.run(first, value))
        await queued.wait()
        assert await scheduler.run(second, value) == 7
        assert not pending.done()
        release = True
        assert await pending == 7
        assert actions.index(("wikidata", "finish")) < actions.index(("igdb", "finish"))
        assert actions.count(("igdb", "enter")) == 1

    asyncio.run(run())


def test_expired_callback_cannot_return_success_and_cleanup_is_owned() -> None:
    async def run() -> None:
        actions: list[str] = []
        cleanup_done = False

        def command(
            value: SourceWork, action: durable.TurnAction
        ) -> durable.SourceTurnResult:
            actions.append(action)
            if action == "cancel":
                assert cleanup_done
            return durable.SourceTurnResult(
                "running" if action == "enter" else "closed",
                100 if action == "enter" else None,
            )

        scheduler = durable.DurableSourceScheduler(
            command, InlineResearchReportExecutor()
        )

        async def late() -> int:
            nonlocal cleanup_done
            try:
                await asyncio.sleep(1)
            except asyncio.CancelledError:
                await asyncio.sleep(0)
                cleanup_done = True
                return 1
            raise AssertionError("Synthetic deadline did not fire.")

        with pytest.raises(TimeoutError):
            await scheduler.run(replace(work(), service_seconds=0.1), late)
        assert cleanup_done and actions == ["enter", "cancel"]

    asyncio.run(run())


def test_frozen_error_survives_release_failure_and_no_scope_is_left() -> None:
    async def run() -> None:
        item = work()
        original = IdentityServiceError(
            "identity_cleanup_uncertain", "Synthetic cleanup", 503
        )

        def command(
            value: SourceWork, action: durable.TurnAction
        ) -> durable.SourceTurnResult:
            if action == "cancel":
                raise RuntimeError("Synthetic storage close failure.")
            return durable.SourceTurnResult("running", 24000)

        scheduler = durable.DurableSourceScheduler(
            command, InlineResearchReportExecutor()
        )

        async def fail() -> int:
            raise original

        with pytest.raises(IdentityServiceError) as caught:
            await scheduler.run(item, fail)
        assert caught.value is original
        assert durable.current_source_turn(item.owner) is None

    asyncio.run(run())


@pytest.mark.parametrize("remaining", [None, 0, -1, 24001, True])
def test_invalid_lease_never_reaches_provider(remaining: int | None) -> None:
    async def run() -> None:
        actions: list[str] = []

        def command(
            value: SourceWork, action: durable.TurnAction
        ) -> durable.SourceTurnResult:
            actions.append(action)
            return (
                durable.SourceTurnResult("closed")
                if action == "cancel"
                else durable.SourceTurnResult("running", remaining)
            )

        scheduler = durable.DurableSourceScheduler(
            command, InlineResearchReportExecutor()
        )
        with pytest.raises(JointStop):
            await scheduler.run(work(), unused)
        assert actions == ["enter", "cancel"]

    asyncio.run(run())
