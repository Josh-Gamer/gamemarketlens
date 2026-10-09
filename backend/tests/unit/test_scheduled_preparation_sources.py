"""Preparation uses real parsers with synthetic transport/storage and event delays."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Literal, cast
from uuid import UUID, uuid4

import httpx
import pytest

from game_market_intel.api.bff_native_binding import review_native_binding
from game_market_intel.api.bff_native_binding_models import NativeBindingReview
from game_market_intel.api.bff_trial_bindings import TrialBindingTransport
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.identity.service import IdentityServiceError
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import (
    SourceScheduler,
    SourceWaitRejected,
)
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission

if TYPE_CHECKING:
    import test_native_binding_review as native
    import test_neutral_trial_entry as neutral
    import test_research_trial_policy as fixtures
    from test_private_search_cancellation import (
        DiscoveryAdmission,
        PausedIdentity,
        runtime,
    )
    from test_research_trial_transport import Admission
    from test_source_scheduler import work
else:
    from tests.unit import test_native_binding_review as native
    from tests.unit import test_neutral_trial_entry as neutral
    from tests.unit import test_research_trial_policy as fixtures
    from tests.unit.test_private_search_cancellation import (
        DiscoveryAdmission,
        PausedIdentity,
        runtime,
    )
    from tests.unit.test_research_trial_transport import Admission
    from tests.unit.test_source_scheduler import work


class ClosingTransport(httpx.MockTransport):
    def __init__(self) -> None:
        super().__init__(lambda request: httpx.Response(200, json={}))
        self.closing = asyncio.Event()
        self.release = asyncio.Event()
        self.calls = 0

    async def aclose(self) -> None:
        self.calls += 1
        self.closing.set()
        await self.release.wait()
        await super().aclose()


def test_binding_cleanup_holds_its_provider_but_not_independent_work() -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        gate = SourceAcquisitionGate(scheduler=scheduler)
        admission, inner = Admission(), ClosingTransport()
        held = asyncio.Event()
        transport = TrialBindingTransport(
            cast(ResearchTrialAdmission, admission),
            uuid4(),
            "steam",
            transport=inner,
            source_gate=gate,
            source_deadline=asyncio.get_running_loop().time() + 30,
        )

        async def prepare() -> None:
            await transport.begin()
            held.set()
            await transport.close_owned()

        pending = asyncio.create_task(prepare())
        await held.wait()
        await inner.closing.wait()
        entered = asyncio.Event()

        async def following() -> None:
            async with gate.provider(work("steam")):
                entered.set()

        following_task = asyncio.create_task(following())
        await asyncio.sleep(0)
        assert scheduler.state.active == scheduler.state.waiting == 1
        async with gate.provider(work("wikidata", purpose="search")):
            assert scheduler.state.active == 2
            assert not entered.is_set()
        inner.release.set()
        await asyncio.gather(pending, following_task)
        assert entered.is_set() and inner.calls == 1
        assert [action for action, _ in admission.calls] == ["begin", "close"]
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("cancel", [True, False])
def test_waiting_binding_registers_parent_but_never_dispatches_before_admission(
    cancel: bool,
) -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        gate = SourceAcquisitionGate(scheduler=scheduler)
        held, release = asyncio.Event(), asyncio.Event()
        admission, inner = Admission(), ClosingTransport()
        inner.release.set()

        async def blocker() -> None:
            async with gate.provider(work("steam")):
                held.set()
                await release.wait()

        first = asyncio.create_task(blocker())
        await held.wait()
        transport = TrialBindingTransport(
            cast(ResearchTrialAdmission, admission),
            uuid4(),
            "steam",
            transport=inner,
            source_gate=gate,
            source_deadline=asyncio.get_running_loop().time() + (30 if cancel else 1),
        )

        async def prepare() -> None:
            await transport.begin()
            await transport.close_owned()

        pending = asyncio.create_task(prepare())
        # The parent is recorded before queueing, but no permit or HTTP starts.
        async with asyncio.timeout(2):
            while not pending.done() and scheduler.state.waiting == 0:
                await asyncio.sleep(0.001)
        if cancel:
            assert admission.calls == [("begin", {})]
            assert scheduler.state.waiting == 1
            pending.cancel()
            with pytest.raises(asyncio.CancelledError):
                await pending
        else:
            with pytest.raises(SourceWaitRejected, match="source_budget_insufficient"):
                await pending
        assert admission.calls == [("begin", {}), ("close", {"failed": False})]
        assert transport.requests == 0 and inner.calls == 1
        release.set()
        await first
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_binding_rechecks_after_permit_and_preserves_accounting_on_rejection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        gate = SourceAcquisitionGate(scheduler=scheduler)
        admission = Admission()
        sent: list[httpx.Request] = []
        original = gate.require_dispatch
        checks = 0

        def check(owner: UUID, provider: Any, *, requests: tuple[UUID, ...]) -> None:
            nonlocal checks
            original(owner, provider, requests=requests)
            checks += 1
            if checks == 2:
                raise SourceWaitRejected("source_turn_inactive")

        monkeypatch.setattr(gate, "require_dispatch", check)

        def reply(request: httpx.Request) -> httpx.Response:
            sent.append(request)
            return httpx.Response(200, json={})

        transport = TrialBindingTransport(
            cast(ResearchTrialAdmission, admission),
            uuid4(),
            "itad",
            transport=httpx.MockTransport(reply),
            source_gate=gate,
            source_deadline=asyncio.get_running_loop().time() + 30,
        )
        await transport.begin()
        try:
            with pytest.raises(SourceWaitRejected, match="source_turn_inactive"):
                await transport.handle_async_request(
                    httpx.Request(
                        "GET", "https://api.isthereanydeal.com/games/lookup/v1"
                    )
                )
        finally:
            await transport.close_owned()
        assert not sent
        assert [action for action, _ in admission.calls] == [
            "begin",
            "permit",
            "finish",
            "close",
        ]
        assert transport.requests == 1
        assert admission.calls[-1] == ("close", {"failed": True})
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("provider", ["opencritic", "itad"])
def test_actual_native_review_uses_provider_turn_and_unchanged_source_projection(
    provider: Literal["opencritic", "itad"],
) -> None:
    async def run() -> None:
        assert provider in {"opencritic", "itad"}
        service, admission, fixture, request = native.setup(provider)
        scheduler = SourceScheduler()
        service = cast(
            BffTrialResearch,
            SimpleNamespace(
                **{
                    **vars(service),
                    "source_gate": SourceAcquisitionGate(scheduler=scheduler),
                }
            ),
        )
        result = await review_native_binding(
            service,
            fixtures.OWNER,
            request,
            source_deadline=asyncio.get_running_loop().time() + 40,
        )
        assert isinstance(result, NativeBindingReview)
        assert result.record.title == "Clockwork Orchard"
        assert result.report_generated is False
        assert len(admission.scopes) == 1
        assert fixture.requests
        assert all(row[0] == provider for row in fixture.requests)
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("source", ["Steam", "Wikidata"])
def test_actual_neutral_prepare_progresses_while_other_provider_is_held(
    source: Literal["Steam", "Wikidata"],
) -> None:
    async def run() -> None:
        admission = neutral.PreparedAdmission()
        raw = PausedIdentity("token")
        raw.release.set()
        scheduler = SourceScheduler()
        gate = SourceAcquisitionGate(scheduler=scheduler)
        service = replace(
            runtime(cast(DiscoveryAdmission, admission), raw),
            resources=neutral.runtime(admission).resources,
            wikidata_identity=neutral.runtime(admission).wikidata_identity,
            source_gate=gate,
        )
        held, release = asyncio.Event(), asyncio.Event()

        async def report() -> None:
            async with gate.provider(work("igdb", purpose="report")):
                held.set()
                await release.wait()

        task = asyncio.create_task(report())
        await held.wait()
        try:
            result = await asyncio.wait_for(
                service.prepare(
                    fixtures.OWNER,
                    neutral.selection(source),
                    source_deadline=asyncio.get_running_loop().time() + 40,
                ),
                3,
            )
            assert result.bound_streams == (
                ("steam_store", "steam_reviews") if source == "Steam" else ("wikidata",)
            )
            assert result.report_generated is False and len(admission.scopes) == 1
            assert not raw.calls
            assert scheduler.state.providers == ("igdb",)
            assert not task.done()
        finally:
            release.set()
            await task
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_real_identity_lifecycle_preserves_frozen_provider_error_and_closes() -> None:
    async def run() -> None:
        admission, raw = DiscoveryAdmission(), PausedIdentity("token")
        service = replace(
            runtime(admission, raw),
            source_gate=SourceAcquisitionGate(scheduler=SourceScheduler()),
        )
        error = IdentityServiceError(
            "identity_busy", "Synthetic local congestion.", 503
        )
        with pytest.raises(IdentityServiceError) as caught:
            async with service.identity(
                fixtures.OWNER,
                source_deadline=asyncio.get_running_loop().time() + 30,
            ):
                raise error
        assert caught.value is error
        assert not raw.calls
        assert admission.calls[-1] == ("close", {"failed": False})

    asyncio.run(run())
