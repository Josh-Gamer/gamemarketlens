"""Short transaction ownership and mock HTTP; SQL/ACL proof remains separate."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import timedelta
from threading import Event
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock, Mock
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.password_revalidation_scope import completing_only
from game_market_intel.product_job_execution import product_job_execution_scope
from game_market_intel.product_jobs import ProductJobLease
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.gamalytic_allowance import (
    GamalyticAllowanceReservation,
)
from game_market_intel.research_reports.gamalytic_collection_record import (
    GamalyticCollectionRecord,
)
from game_market_intel.services.gamalytic_collection import collect_gamalytic_detail
from game_market_intel.services.gamalytic_collection_accounting import (
    DurableGamalyticCollection,
    reserve_gamalytic_collection,
)
from game_market_intel.services.gamalytic_source_turns import GamalyticSourceTurns
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
    ResearchReportSyncExecutor,
)
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceScheduler
from game_market_intel.storage.postgresql.gamalytic_collection import _advance

if TYPE_CHECKING:
    from test_automatic_gamalytic_reserve import record
    from test_gamalytic_phase_binding import Kind, phase
else:
    from tests.unit.test_automatic_gamalytic_reserve import record
    from tests.unit.test_gamalytic_phase_binding import Kind, phase


class Probe:
    """Atomic in-memory UoW for application cancellation/commit boundaries."""

    def __init__(self, kind: Kind = "target", state: str = "reserved") -> None:
        self.phase = phase(kind)
        self.saved = record(self.phase, state)
        self.pending = self.saved
        call = self.saved.binding
        self.now = call.created_at + timedelta(seconds=2)
        self.proof = BusinessSessionAuthorization(
            call.owner_user_id, UUID(int=701), bytes(32), call.deadline_at
        )
        self.lease = ProductJobLease(
            owner_user_id=call.owner_user_id,
            request_id=call.attempt_id,
            request_sha256=call.request_sha256,
            worker_id=UUID(int=702),
            fence=1,
            claimed_at=self.now,
            expires_at=self.now + timedelta(seconds=30),
        )
        self.unit = MagicMock()
        self.unit.__enter__.side_effect = self.enter
        self.unit.__exit__.side_effect = self.leave
        self.unit.commit.side_effect = self.commit
        self.unit.gamalytic_collection.reserve.side_effect = self.reserve
        self.unit.gamalytic_collection.command.side_effect = self.command
        self.factory = Mock(return_value=self.unit)
        self.executor: ResearchReportSyncExecutor = InlineResearchReportExecutor()
        self.scheduler = SourceScheduler()
        self.gate = SourceAcquisitionGate(scheduler=self.scheduler)
        self.active = False
        self.revoked = False
        self.actions: list[str] = []
        self.requests = 0
        self.last = ""
        self.fail_commit: str | None = None
        self.fail_command: str | None = None
        self.status = 200
        self.transport_error = False
        self.during_http: Callable[[], None] = lambda: None

    def scope(self) -> Any:
        return product_job_execution_scope(self.lease, self.proof, now=self.now)

    def check(self) -> None:
        if self.revoked:
            raise PermissionError("Synthetic revoked authority")

    def enter(self) -> Any:
        assert not self.active
        self.active = True
        self.pending = self.saved
        return self.unit

    def leave(self, *_args: Any) -> bool:
        self.active = False
        return False

    def commit(self) -> None:
        assert self.active
        self.saved = self.pending
        if self.fail_commit == self.last:
            raise RuntimeError("Synthetic lost commit acknowledgement")

    def reserve(self, value: Any, operation: UUID) -> GamalyticCollectionRecord:
        assert self.active and not completing_only()
        assert value == self.phase and operation == self.saved.binding.operation_id
        self.last = "reserve"
        self.actions.append(self.last)
        return self.pending

    def command(
        self, prior: GamalyticCollectionRecord, action: Any, **options: Any
    ) -> GamalyticCollectionRecord:
        assert self.active and prior == self.pending
        assert completing_only() == (action not in {"dispatch", "publish"})
        self.last = action
        self.actions.append(action)
        if self.fail_command == action:
            raise RuntimeError("Synthetic transaction refusal")
        receipt = _advance(
            prior,
            action,
            self.now,
            options["observation"],
            options["snapshot"],
            options["reason"],
        )
        quota = prior.allowance
        if action in {"dispatch", "observe", "transport_failed", "release"}:
            quota = GamalyticAllowanceReservation.model_validate(
                {
                    **quota.model_dump(),
                    "state": "dispatched"
                    if action == "dispatch"
                    else "released"
                    if action == "release"
                    else "finished",
                    "revision": quota.revision + 1,
                    "updated_at": self.now,
                    "dispatched_at": self.now
                    if action == "dispatch"
                    else quota.dispatched_at,
                    "closed_at": None if action == "dispatch" else self.now,
                }
            )
        self.pending = GamalyticCollectionRecord(
            binding=prior.binding,
            revision=prior.revision + 1,
            receipt=receipt,
            allowance=quota,
            snapshot=options["snapshot"],
        )
        return self.pending

    async def start(self) -> DurableGamalyticCollection:
        return await reserve_gamalytic_collection(
            self.factory,
            self.executor,
            self.phase,
            self.saved.binding.operation_id,
            check=self.check,
        )

    def handle(self, request: httpx.Request) -> httpx.Response:
        assert not self.active
        assert self.saved.receipt.state == "dispatched"
        assert self.scheduler.state.providers == ("gamalytic",)
        self.requests += 1
        self.during_http()
        if self.transport_error:
            raise httpx.ConnectError("Synthetic transport ended without headers")
        return httpx.Response(
            self.status,
            json={
                "steamId": str(self.saved.binding.request.steam_app_id),
                "name": "Synthetic commercial result",
                "itemType": "game",
                "owners": 12,
            },
        )

    async def collect(self, accounting: DurableGamalyticCollection) -> Any:
        return await collect_gamalytic_detail(
            accounting,
            turns=GamalyticSourceTurns(
                self.gate, accounting.binding, clock=lambda: self.now
            ),
            api_key=SecretStr("synthetic"),
            transport=httpx.MockTransport(self.handle),
            utc_clock=lambda: self.now,
        )


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_committed_projection_and_no_transaction_over_provider_io(kind: Kind) -> None:
    probe = Probe(kind)

    async def run() -> None:
        with probe.scope():
            accounting = await probe.start()
            result = await probe.collect(accounting)
            assert result == accounting.journal.snapshot == probe.saved.snapshot
            assert result is not None
        assert probe.actions == ["reserve", "dispatch", "observe", "publish"]
        assert probe.requests == 1 and not probe.active
        assert probe.saved.receipt.state == "settled"
        assert probe.saved.allowance.state == "finished"
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("point", ["reserve", "dispatch", "observe", "publish"])
def test_unknown_commit_never_authorizes_retry_or_release(point: str) -> None:
    probe = Probe()
    probe.fail_commit = point

    async def run() -> None:
        accounting = None
        with probe.scope():
            with pytest.raises(ResearchCostUncertain):
                accounting = await probe.start()
                await probe.collect(accounting)
            if accounting:
                with pytest.raises(ResearchCostUncertain):
                    await accounting.release("source_wait_expired")
                with pytest.raises(ResearchCostUncertain):
                    await probe.collect(accounting)
        assert probe.requests == (0 if point in {"reserve", "dispatch"} else 1)
        assert "release" not in probe.actions
        assert not probe.active and probe.scheduler.state.active == 0

    asyncio.run(run())


@pytest.mark.parametrize("point", ["dispatch", "observe", "publish"])
def test_known_command_failure_rolls_back_without_clearing_earlier_receipt(
    point: str,
) -> None:
    probe = Probe()
    probe.fail_command = point

    async def run() -> None:
        with probe.scope():
            accounting = await probe.start()
            with pytest.raises(RuntimeError, match="transaction refusal"):
                await probe.collect(accounting)
        assert accounting.journal == probe.saved
        assert (
            probe.saved.receipt.state
            == {"dispatch": "reserved", "observe": "dispatched", "publish": "returned"}[
                point
            ]
        )
        assert "release" not in probe.actions and not probe.active

    asyncio.run(run())


@pytest.mark.parametrize("state", ["denied", "dispatched"])
def test_reconstructed_denial_or_unknown_is_not_new_call_authority(state: str) -> None:
    probe = Probe(state=state)

    async def run() -> None:
        with probe.scope():
            accounting = await probe.start()
            assert accounting.journal == probe.saved
            with pytest.raises(ResearchCostUnavailable):
                await probe.collect(accounting)
        assert probe.actions == ["reserve"] and probe.requests == 0

    asyncio.run(run())


@pytest.mark.parametrize("status", [404, 429, 503])
def test_ordinary_source_failure_preserves_known_consumed_quota(status: int) -> None:
    probe = Probe()
    probe.status = status

    async def run() -> None:
        with probe.scope():
            accounting = await probe.start()
            assert await probe.collect(accounting) is None
        assert probe.saved == accounting.journal
        assert probe.saved.receipt.state == "settled"
        assert probe.saved.receipt.observation is not None
        assert probe.saved.allowance.state == "finished"
        assert probe.actions == ["reserve", "dispatch", "observe", "fail"]

    asyncio.run(run())


def test_revocation_preserves_response_and_blocks_new_work() -> None:
    probe = Probe()
    probe.status = 503
    probe.during_http = lambda: setattr(probe, "revoked", True)

    async def run() -> None:
        with probe.scope():
            accounting = await probe.start()
            # Revocation remains a hard stop even with an ordinary HTTP status.
            # The finally-path still records known headers on the original call.
            with pytest.raises(PermissionError):
                await probe.collect(accounting)
            assert accounting.receipt.state == "returned"
            assert accounting.receipt.observation is not None
            assert accounting.receipt.observation.status_code == 503
            with pytest.raises(PermissionError):
                await accounting.dispatch()
            await accounting.fail("gamalytic_upstream")
        assert probe.actions == ["reserve", "dispatch", "observe", "fail"]
        assert probe.saved.allowance.state == "finished" and not probe.active

    asyncio.run(run())


def test_ended_transport_preserves_unknown_provider_acceptance() -> None:
    probe = Probe()
    probe.transport_error = True

    async def run() -> None:
        with probe.scope():
            accounting = await probe.start()
            assert await probe.collect(accounting) is None
        outcome = probe.saved.receipt.outcome
        assert outcome is not None
        assert outcome.model_dump()["provider_acceptance"] == "unknown"
        assert probe.saved.allowance.state == "finished"
        assert probe.actions == ["reserve", "dispatch", "transport_failed"]

    asyncio.run(run())


def test_missing_or_changed_worker_cannot_dispatch() -> None:
    probe = Probe()
    with pytest.raises(SessionAuthorizationRequired):
        asyncio.run(probe.start())
    probe.factory.assert_not_called()

    async def run() -> None:
        with probe.scope():
            accounting = await probe.start()
        probe.lease = ProductJobLease.model_validate(
            {**probe.lease.model_dump(), "fence": 2}
        )
        with probe.scope(), pytest.raises(SessionAuthorizationRequired):
            await accounting.dispatch()
        assert probe.actions == ["reserve"]

    asyncio.run(run())


def test_repeated_cancel_drains_commit_without_starting_http() -> None:
    probe = Probe()
    probe.executor = BffWorkerExecutor()
    entered, release = Event(), Event()
    original = probe.commit

    def commit() -> None:
        if probe.last == "dispatch":
            entered.set()
            assert release.wait(3), "Synthetic commit release did not arrive"
        original()

    probe.unit.commit.side_effect = commit

    async def run() -> None:
        with probe.scope():
            accounting = await probe.start()
            task = asyncio.create_task(probe.collect(accounting))
            try:
                async with asyncio.timeout(3):
                    while not entered.is_set():
                        await asyncio.sleep(0.005)
                task.cancel()
                await asyncio.sleep(0)
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done()
            finally:
                release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert probe.saved == accounting.journal
        assert probe.saved.receipt.state == "dispatched"
        assert probe.saved.receipt.spent_usd_nano is None
        assert probe.actions == ["reserve", "dispatch"] and probe.requests == 0
        assert not probe.active and probe.scheduler.state.active == 0

    asyncio.run(run())
