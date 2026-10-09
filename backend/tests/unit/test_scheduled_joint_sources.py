"""Real report collectors share local provider turns; all I/O is synthetic.

The durable admission double deliberately permits overlap. This does not prove
the SC22 database accepts scheduling; its replacement is a separate SQL gate.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.joint_contract import STREAMS, Stream
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.joint_game_evidence import (
    JointCollectorResources,
    JointGameEvidenceService,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceScheduler, SourceWork
from game_market_intel.storage.postgresql.joint_sources import JointRun
from tools.verification.itad_fixtures import KEY as ITAD_KEY
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.opencritic_fixtures import KEY as CRITIC_KEY

if TYPE_CHECKING:
    import test_joint_game_evidence as base
    import test_private_source_failures as private
else:
    from tests.unit import test_joint_game_evidence as base
    from tests.unit import test_private_source_failures as private


class Admission(private.Admission):
    def __init__(self, owner: UUID) -> None:
        super().__init__()
        self.owner = owner

    def permit(
        self,
        run: JointRun,
        grant: UUID,
        stream: Stream,
        key: str,
        maximum_bytes: int,
    ) -> tuple[UUID, int]:
        assert run.owner == self.owner and grant == base.GRANT and maximum_bytes > 0
        identity = stream + ":" + key
        assert identity not in self.occupations
        self.occupations.append(identity)
        return uuid4(), 30 - len(self.occupations)


class SlowSteam:
    def __init__(
        self, scheduler: SourceScheduler, stream: Stream = "steam_store"
    ) -> None:
        self.scheduler = scheduler
        self.stream = stream
        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self.blocked = False
        self.peak = 0

    def transport(
        self, fixture: JointFixtures, stream: Stream
    ) -> httpx.AsyncBaseTransport:
        inner = fixture.transport(stream)

        async def wire(request: httpx.Request) -> httpx.Response:
            state = self.scheduler.state
            assert 0 < state.active <= 2
            assert len(set(state.providers)) == state.active
            assert ("steam" if stream.startswith("steam_") else stream) in (
                state.providers
            )
            self.peak = max(self.peak, state.active)
            if stream == self.stream and not self.blocked:
                self.blocked = True
                self.started.set()
                await self.release.wait()
            return await inner.handle_async_request(request)

        return httpx.MockTransport(wire)


def resources(fixture: JointFixtures, delay: SlowSteam) -> JointCollectorResources:
    return JointCollectorResources(
        STREAMS,
        igdb_credentials=lambda: IdentityCredentials(
            "synthetic-client", "synthetic-secret"
        ),
        critic_key=lambda: SecretStr(CRITIC_KEY),
        itad_key=lambda: SecretStr(ITAD_KEY),
        synthetic=True,
        transport_factory=lambda stream: delay.transport(fixture, stream),
    )


async def generate(
    owner: UUID,
    fixture: JointFixtures,
    delay: SlowSteam,
    gate: SourceAcquisitionGate,
) -> tuple[JointReportExport, Admission, base.Model]:
    admission = Admission(owner)
    model = base.Model()
    service = JointGameEvidenceService(
        admission,
        resources(fixture, delay),
        clock=lambda: base.NOW,
        auxiliary_conflicts=True,
        source_gate=gate,
    )
    with authorization_scope(replace(base.proof(), owner=owner)):
        result = await service.generate(
            JointRun(owner, uuid4(), base.MANIFEST, admission.scope.sha256),
            base.manifest(admission.scope),
            dict.fromkeys(
                ("igdb", "wikidata", "steam", "itad", "opencritic"), base.GRANT
            ),
            model,
            "synthetic-model",
        )
    assert isinstance(result, JointReportExport)
    assert JointReportExport.model_validate_json(result.model_dump_json()) == result
    assert admission.actions[-1] == "close"
    assert len(model.calls) == 2
    return result, admission, model


@pytest.mark.parametrize("slow_stream", STREAMS)
@pytest.mark.parametrize("failure_status", [None, 429, 503])
def test_two_reports_and_interaction_progress_around_each_slow_source(
    failure_status: int | None,
    slow_stream: Stream,
) -> None:
    async def scenario() -> None:
        scheduler = SourceScheduler()
        gate = SourceAcquisitionGate(scheduler=scheduler)
        delay = SlowSteam(scheduler, slow_stream)
        slow_provider = "steam" if slow_stream.startswith("steam_") else slow_stream
        first_fixture, second_fixture = JointFixtures(), JointFixtures()
        if failure_status is not None:
            first_fixture.failures[slow_stream] = failure_status
        first = asyncio.create_task(generate(UUID(int=901), first_fixture, delay, gate))
        second: asyncio.Task[tuple[JointReportExport, Admission, base.Model]] | None = (
            None
        )
        try:
            await asyncio.wait_for(delay.started.wait(), 2)
            second = asyncio.create_task(
                generate(UUID(int=902), second_fixture, delay, gate)
            )
            # A third owner gets an independent provider before the slow source
            # completes, through the same gate as both six-stream report paths.
            async with gate.provider(
                SourceWork(
                    UUID(int=903),
                    uuid4(),
                    "itad" if slow_provider == "wikidata" else "wikidata",
                    "search",
                    asyncio.get_running_loop().time() + 5,
                    1,
                )
            ):
                assert slow_provider in scheduler.state.providers
                assert scheduler.state.active == 2
            assert not first.done()
            # Once released, both reports must finish; no owner is abandoned.
            delay.release.set()
            results = await asyncio.wait_for(asyncio.gather(first, second), 5)
        finally:
            delay.release.set()
            remaining = [task for task in (first, second) if task is not None]
            for task in remaining:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*remaining, return_exceptions=True)
        assert scheduler.state.active == scheduler.state.waiting == 0
        assert delay.peak == 2
        for index, (result, admission, _) in enumerate(results):
            expected = (
                {slow_stream} if index == 0 and failure_status is not None else set()
            )
            assert set(admission.excluded) == expected
            assert {item.stream for item in result.report.source_records} == (
                set(STREAMS) - expected
            )
        assert all(fixture.requests for fixture in (first_fixture, second_fixture))

    asyncio.run(scenario())


def test_report_cancellation_drains_local_turns_without_retry() -> None:
    async def scenario() -> None:
        scheduler = SourceScheduler()
        gate = SourceAcquisitionGate(scheduler=scheduler)
        delay = SlowSteam(scheduler)
        fixture = JointFixtures()
        report = asyncio.create_task(generate(UUID(int=904), fixture, delay, gate))
        await asyncio.wait_for(delay.started.wait(), 2)
        report.cancel()
        with pytest.raises(asyncio.CancelledError):
            await report
        count = len(fixture.requests)
        await asyncio.sleep(0)
        assert len(fixture.requests) == count
        assert scheduler.state.active == scheduler.state.waiting == 0
        async with gate.provider(
            SourceWork(
                UUID(int=905),
                uuid4(),
                "steam",
                "prepare",
                asyncio.get_running_loop().time() + 5,
                1,
            )
        ):
            assert scheduler.state.providers == ("steam",)

    asyncio.run(scenario())
