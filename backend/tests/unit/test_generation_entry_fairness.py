"""Account-fair report entry; no provider, database or wall-clock waiting."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import AbstractContextManager
from threading import Barrier
from typing import cast
from uuid import UUID

import pytest

from game_market_intel.api.bff_research_admission import (
    BffResearchAdmission,
    ResearchAdmissionRejected,
)

OWNER = UUID(int=1)
OTHER = UUID(int=2)


@pytest.mark.parametrize("scheduled", [False, True])
def test_failed_starts_cannot_exhaust_other_accounts_global_window(
    scheduled: bool,
) -> None:
    now = [100.0]
    gate = BffResearchAdmission(lambda: now[0], scheduled=scheduled)
    for _ in range(3):
        with pytest.raises(ValueError), gate.admit("generation", owner=OWNER):
            raise ValueError("synthetic downstream refusal")
    for _ in range(30):
        with pytest.raises(ResearchAdmissionRejected) as refused:
            with gate.admit("generation", owner=OWNER):
                pytest.fail("account burst must stop before shared debit")
        assert refused.value.reason == "research_entry_account_rate_limited"
    assert len(gate._buckets["generation"]) == 3
    assert not gate._generation_owners
    for index in range(2, 9):
        with gate.admit("generation", owner=UUID(int=index)):
            pass
    with pytest.raises(ResearchAdmissionRejected) as shared:
        with gate.admit("generation", owner=UUID(int=99)):
            pytest.fail("the global ten-start boundary must remain")
    assert shared.value.reason == "research_rate_limited"
    assert len(gate._generation_recent) == 10
    now[0] = 159.999
    with pytest.raises(ResearchAdmissionRejected) as early:
        with gate.admit("generation", owner=OWNER):
            pytest.fail("not yet sixty seconds")
    assert early.value.reason == "research_entry_account_rate_limited"
    now[0] = 160.0
    with gate.admit("generation", owner=OWNER):
        pass
    assert list(gate._generation_recent) == [(160.0, OWNER)]
    assert list(gate._buckets["generation"]) == [160.0]


def test_active_owner_survives_rate_expiry_but_does_not_block_other_owner() -> None:
    now = [1.0]
    gate = BffResearchAdmission(lambda: now[0], scheduled=True)
    with gate.admit("generation", owner=OWNER):
        now[0] = 120.0
        for _ in range(20):
            with pytest.raises(ResearchAdmissionRejected) as busy:
                with gate.admit("generation", owner=OWNER):
                    pytest.fail("a long report retains its own entry")
            assert busy.value.status == 409
            assert busy.value.reason == "research_entry_account_busy"
        with gate.admit("generation", owner=OTHER):
            assert gate._active["generation"] == 2
        with gate.admit("search"), gate.admit("control"):
            assert len(gate._buckets["generation"]) == 1
    assert not gate._generation_owners
    with gate.admit("generation", owner=OWNER):
        pass


def test_async_cancellation_releases_owner_without_refunding_accepted_start() -> None:
    async def run() -> None:
        gate = BffResearchAdmission(lambda: 1.0, scheduled=True)
        entered = asyncio.Event()

        async def operation() -> None:
            async with gate.admit_request("generation", OWNER):
                entered.set()
                await asyncio.Event().wait()

        task = asyncio.create_task(operation())
        await entered.wait()
        async with gate.admit_request("generation", OTHER):
            assert gate._active["generation"] == 2
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert gate._active["generation"] == 0
        assert not gate._generation_owners
        assert len(gate._buckets["generation"]) == 2
        async with gate.admit_request("generation", OWNER):
            pass

    asyncio.run(run())


def test_simultaneous_same_owner_cannot_win_multiple_leases() -> None:
    gate = BffResearchAdmission(lambda: 1.0, scheduled=True)
    barrier = Barrier(8)

    def enter(_: int) -> AbstractContextManager[None] | None:
        barrier.wait(timeout=5)
        lease = gate.admit("generation", owner=OWNER)
        try:
            lease.__enter__()
        except ResearchAdmissionRejected as error:
            assert error.reason == "research_entry_account_busy"
            return None
        return lease

    with ThreadPoolExecutor(max_workers=8) as workers:
        results = list(workers.map(enter, range(8)))
    leases = [item for item in results if item is not None]
    try:
        assert len(leases) == 1
        assert gate._active["generation"] == 1
        assert len(gate._buckets["generation"]) == 1
    finally:
        for lease in leases:
            lease.__exit__(None, None, None)
    assert not gate._generation_owners


@pytest.mark.parametrize("owner", [None, "account", 1, True])
def test_missing_or_untrusted_owner_cannot_bypass_fairness(owner: object) -> None:
    gate = BffResearchAdmission(lambda: 1.0, scheduled=True)
    with pytest.raises(ResearchAdmissionRejected) as refused:
        with gate.admit("generation", owner=cast(UUID, owner)):
            pytest.fail("generation requires the authenticated internal UUID")
    assert refused.value.status == 503
    assert not gate._buckets["generation"] and not gate._generation_recent
    with gate.admit("generation", owner=OWNER):
        pass


def test_release_is_once_only_and_lease_cannot_be_reused() -> None:
    gate = BffResearchAdmission(lambda: 1.0, scheduled=True)
    lease = gate.admit("generation", owner=OWNER)
    with lease:
        pass
    lease.__exit__(None, None, None)
    with pytest.raises(ResearchAdmissionRejected):
        with lease:
            pytest.fail("one-shot lease")
    assert gate._active["generation"] == 0
    assert not gate._generation_owners
    assert len(gate._buckets["generation"]) == 1
