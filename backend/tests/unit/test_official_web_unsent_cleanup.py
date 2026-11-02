"""Unsent source work is released once while cancellation and unknown fees stay real."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.official_web_accounting import WebReleaseReason
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
)
from game_market_intel.sources.official_web_source import OfficialWebExecutionExpired

if TYPE_CHECKING:
    from test_official_web_collection import Probe
    from test_official_web_collection_accounting import Probe as DurableProbe
else:
    from tests.unit.test_official_web_collection import Probe
    from tests.unit.test_official_web_collection_accounting import Probe as DurableProbe


class WaitingProbe(Probe):
    def __init__(self) -> None:
        super().__init__()
        self.waiting = asyncio.Event()
        self.releasing = asyncio.Event()
        self.finish_release = asyncio.Event()
        self.pause_release = False

    @asynccontextmanager
    async def turn(self, value: OfficialWebCollectionBinding) -> AsyncIterator[None]:
        assert value == self.binding
        self.events.append("queue")
        self.waiting.set()
        try:
            await asyncio.Event().wait()
            yield
        finally:
            self.events.append("leave")

    async def release(self, reason: WebReleaseReason) -> None:
        self.releasing.set()
        if self.pause_release:
            await self.finish_release.wait()
        await super().release(reason)


@pytest.mark.parametrize("repeated", [False, True])
def test_cancel_before_dispatch_releases_once_and_preserves_cancellation(
    repeated: bool,
) -> None:
    async def run() -> None:
        probe = WaitingProbe()
        probe.pause_release = repeated
        task = asyncio.create_task(probe.collect())
        await asyncio.wait_for(probe.waiting.wait(), 1)
        task.cancel()
        if repeated:
            try:
                await asyncio.wait_for(probe.releasing.wait(), 1)
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done()
            finally:
                probe.finish_release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert probe.events == ["queue", "leave", "release"]
        assert probe.journal.state == "released"
        assert probe.journal.dispatched_at is None
        assert probe.journal.held_usd_nano == probe.journal.held_credits == 0
        assert probe.journal.release_reason == "cancelled_before_dispatch"

    asyncio.run(run())


@pytest.mark.parametrize("cause", ["expired", "revoked"])
def test_unsent_expiry_or_authority_failure_still_stops_after_release(
    cause: str,
) -> None:
    probe = DurableProbe()
    with probe.scope():
        owner = probe.owner()
        if cause == "expired":
            probe.seconds = 60
        else:
            probe.revoked = True
        with pytest.raises(
            OfficialWebExecutionExpired if cause == "expired" else PermissionError
        ):
            asyncio.run(probe.run(owner))
    assert probe.journal == owner.journal
    assert probe.journal.state == "released" and probe.journal.dispatched_at is None
    assert probe.journal.held_usd_nano == probe.journal.held_credits == 0
    assert not probe.attempt.dispatched and probe.attempt.result is None
    assert probe.trace == [("release", True)] and "http" not in probe.events


def test_failed_unsent_release_does_not_claim_refund_or_retry() -> None:
    async def run() -> None:
        probe = WaitingProbe()
        probe.error_at = "release"
        task = asyncio.create_task(probe.collect())
        await asyncio.wait_for(probe.waiting.wait(), 1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError) as caught:
            await task
        assert caught.value.__cause__ is not None
        assert probe.events == ["queue", "leave", "release"]
        assert probe.journal.state == "reserved"
        assert probe.journal.held_usd_nano == 100

    asyncio.run(run())


def test_release_commit_unknown_preserves_original_reservation() -> None:
    probe = DurableProbe()
    with probe.scope():
        owner = probe.owner()
        probe.revoked = True
        probe.fail_commit = "release"
        with pytest.raises(ResearchCostUncertain):
            asyncio.run(probe.run(owner))
    assert probe.journal.state == "reserved" and probe.journal.held_usd_nano == 100
    assert probe.trace == [("release", True)] and "http" not in probe.events
