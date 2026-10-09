"""Report HTTP cannot outlive or borrow its exact source turn; no live I/O."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Literal
from uuid import UUID, uuid4, uuid5

import httpx
import pytest

from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.services.joint_execution import JointExecution
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import (
    SourceProvider,
    SourceScheduler,
    SourceWaitRejected,
    SourceWork,
)
from game_market_intel.sources.joint_transport import JointSourceTransport
from game_market_intel.storage.postgresql.joint_sources import JointRun

if TYPE_CHECKING:
    import test_joint_game_evidence as base
else:
    from tests.unit import test_joint_game_evidence as base


@pytest.mark.parametrize("mismatch", ["owner", "provider", "request", "late", "permit"])
def test_report_dispatch_rejects_wrong_or_expired_turn_without_refunding_permit(
    mismatch: Literal["owner", "provider", "request", "late", "permit"],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        gate = SourceAcquisitionGate(scheduler=scheduler)
        selected = base.scope(("steam_store",))
        admission = base.SyntheticAdmission(selected)
        sent: list[httpx.Request] = []

        def respond(request: httpx.Request) -> httpx.Response:
            sent.append(request)
            return httpx.Response(200, content=b"synthetic")

        transport = JointSourceTransport(
            admission,
            JointRun(base.OWNER, base.RUN, base.MANIFEST, selected.sha256),
            base.GRANT,
            "steam_store",
            selected,
            asyncio.Lock(),
            execution=JointExecution(
                base.NOW + timedelta(seconds=240), lambda: base.NOW
            ),
            source_gate=gate,
            transport=httpx.MockTransport(respond),
            clock=lambda: base.NOW,
        )
        work = SourceWork(
            base.OWNER,
            uuid5(base.RUN, "steam_store"),
            "steam",
            "report",
            asyncio.get_running_loop().time() + 60,
            14,
        )
        if mismatch == "owner":
            work = replace(work, owner=uuid4())
        elif mismatch == "provider":
            work = replace(work, provider="itad")
        elif mismatch == "request":
            work = replace(work, request=uuid4())
        if mismatch == "permit":
            original, checks = gate.require_dispatch, 0

            def check(
                owner: UUID,
                provider: SourceProvider,
                *,
                requests: tuple[UUID, ...] | None = None,
            ) -> None:
                nonlocal checks
                original(owner, provider, requests=requests)
                checks += 1
                if checks == 2:
                    raise SourceWaitRejected("source_turn_inactive")

            monkeypatch.setattr(gate, "require_dispatch", check)
        ready, resume = asyncio.Event(), asyncio.Event()

        async def dispatch() -> None:
            ready.set()
            await resume.wait()
            with pytest.raises(JointStop) as caught:
                await transport.handle_async_request(
                    httpx.Request("GET", "https://store.steampowered.com/app/123456/")
                )
            assert caught.value.reason == "internal_contract"

        try:
            async with gate.provider(work):
                task = asyncio.create_task(dispatch())
                await ready.wait()
                if mismatch != "late":
                    resume.set()
                    await task
            if mismatch == "late":
                # The child inherited the context, but the owner has exited.
                resume.set()
                await task
            assert not sent
            assert transport.receipt.failure is not None
            assert transport.receipt.responses == 0
            if mismatch == "permit":
                assert admission.occupations == ["store"]
                assert admission.actions == ["finish"]
                assert transport.receipt.attempts == transport.receipt.dispatches == 1
            else:
                assert not admission.occupations and not admission.actions
                assert transport.receipt.attempts == transport.receipt.dispatches == 0
            assert scheduler.state.active == scheduler.state.waiting == 0
        finally:
            resume.set()
            await transport.close_owned()

    asyncio.run(run())
