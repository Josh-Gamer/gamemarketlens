"""Source ownership cannot leak or release a successor's live acquisition."""

import asyncio

import pytest

from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.services.source_acquisition import SourceAcquisitionGate


def test_source_release_before_model_does_not_release_the_next_owner() -> None:
    async def run() -> None:
        gate = SourceAcquisitionGate()
        first = await gate.acquire()
        second_task = asyncio.create_task(gate.acquire())
        await asyncio.sleep(0)
        assert not second_task.done()
        first.close()
        second = await second_task
        # The first report's final cleanup occurs while the next collects.
        first.close()
        third_task = asyncio.create_task(gate.acquire())
        await asyncio.sleep(0)
        assert not third_task.done()
        second.close()
        (await third_task).close()

    asyncio.run(run())


def test_cancelled_source_waiter_does_not_release_active_owner() -> None:
    async def run() -> None:
        gate = SourceAcquisitionGate()
        first = await gate.acquire()
        waiting = asyncio.create_task(gate.acquire())
        await asyncio.sleep(0)
        waiting.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiting
        following = asyncio.create_task(gate.acquire())
        await asyncio.sleep(0)
        assert not following.done()
        first.close()
        (await following).close()

    asyncio.run(run())


def test_identity_failure_keeps_uncertainty_and_releases_only_local_ownership() -> None:
    async def run() -> None:
        gate = SourceAcquisitionGate()

        async def unknown() -> None:
            raise JointStop("dispatch_unknown")

        with pytest.raises(JointStop) as error:
            await gate.identity(unknown)
        assert error.value.reason == "dispatch_unknown"
        (await gate.acquire()).close()

    asyncio.run(run())


def test_identity_wait_deadline_never_dispatches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        gate = SourceAcquisitionGate()
        lease = await gate.acquire()
        dispatched = False

        async def identity() -> None:
            nonlocal dispatched
            dispatched = True

        loop = asyncio.get_running_loop()
        clock = loop.time
        offset = 0.0
        with monkeypatch.context() as local:
            local.setattr(loop, "time", lambda: clock() + offset)
            waiting = asyncio.create_task(gate.identity(identity))
            try:
                # Register the real wait on the occupied lock, then advance only
                # this event loop's clock across its ten-second identity deadline.
                await asyncio.sleep(0)
                offset = 9.0
                await asyncio.sleep(0.001)
                assert not waiting.done() and not dispatched
                offset = 10.0
                done, _ = await asyncio.wait({waiting}, timeout=1)
                assert waiting in done
                with pytest.raises(JointStop) as error:
                    await waiting
                assert error.value.reason == "deadline"
                assert not dispatched
            finally:
                waiting.cancel()
                await asyncio.gather(waiting, return_exceptions=True)
                lease.close()
        (await gate.acquire()).close()

    asyncio.run(run())
