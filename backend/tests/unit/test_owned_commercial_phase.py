"""Commercial coordinator uses real parsing/collection with simulated SQL and HTTP."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING, Any
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_claim import ProductJobClaim
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_news_inputs import AutomaticNewsInput
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.services.owned_commercial_phase import OwnedCommercialPhase
from game_market_intel.services.owned_product_phase import ProductPhaseProgress
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    from test_automatic_gamalytic_comparisons import case
    from test_automatic_gamalytic_input import snapshot
    from test_automatic_gamalytic_target import inputs
    from test_gamalytic_phase_binding import Kind
    from test_owned_gamalytic_phase import PhaseProbe
else:
    from tests.unit.test_automatic_gamalytic_comparisons import case
    from tests.unit.test_automatic_gamalytic_input import snapshot
    from tests.unit.test_automatic_gamalytic_target import inputs
    from tests.unit.test_gamalytic_phase_binding import Kind
    from tests.unit.test_owned_gamalytic_phase import PhaseProbe


def news_document(source: AutomaticNewsInput) -> dict[str, object]:
    return dict(
        execution=canonical(source.execution).hex(),
        attempt=source.attempt.model_dump(mode="json"),
        original=source.original_bytes.hex(),
        target=canonical(source.target).hex(),
        run_id=str(source.run_id),
        candidate=canonical(source.candidate).hex() if source.candidate else None,
        prior_receipts=[r.model_dump(mode="json") for r in source.prior_receipts]
        if source.prior_receipts is not None
        else None,
        discovery=canonical(source.discovery).hex() if source.discovery else None,
        collection=source.collection.model_dump(mode="json")
        if source.collection
        else None,
        bundle=canonical(source.bundle).hex() if source.bundle else None,
    )


class CoordinatorProbe(PhaseProbe):
    def __init__(self, kind: Kind = "target") -> None:
        super().__init__(kind)
        self.proof = replace(self.proof, deadline=self.phase.preview.phase.deadline_at)
        target = inputs()
        if kind == "target":
            plan, attempt, checkpoint = (
                target.execution,
                target.attempt,
                target.checkpoint,
            )
            self.unit.gamalytic_collection.capture_target.return_value = (
                snapshot(target),
                canonical(plan.policy),
                self.now,
            )
        else:
            comparison = case()
            plan, attempt, checkpoint = (
                comparison.source.execution,
                comparison.source.attempt,
                comparison.checkpoint,
            )
            self.unit.strategy.capture_automatic_news_phase.return_value = (
                news_document(comparison.source),
                canonical(plan.policy),
                canonical(checkpoint),
                self.now,
            )
        self.progress = ProductPhaseProgress(plan, attempt, checkpoint)
        self.claim = ProductJobClaim(
            lease=self.lease,
            stored=target.stored,
            quote=ProductJobQuote.automatic(plan),
            authorization=self.proof,
        )
        self.persisted: GamalyticPhaseResult | None = None
        self.pending_seal: GamalyticPhaseResult | None = None
        self.unit.gamalytic_collection.read_phase_result.side_effect = self.read_seal
        self.unit.gamalytic_collection.publish_phase_result.side_effect = self.publish
        self.coordinator = OwnedCommercialPhase(
            self.factory,
            self.executor,
            self.gate,
            api_key=SecretStr("synthetic"),
            transport=httpx.MockTransport(self.handle),
            clock=lambda: self.now,
        )

    def read_seal(self, _: object) -> GamalyticPhaseResult | None:
        assert self.active and self.last == "bind"
        return self.persisted

    def publish(self, value: GamalyticPhaseResult) -> GamalyticPhaseResult:
        assert self.active and value.binding == self.phase
        self.last = "seal"
        self.actions.append(self.last)
        self.pending_seal = value
        return value

    def commit(self) -> None:
        if self.last == "seal":
            self.persisted = self.pending_seal
        super().commit()

    async def run_owned(self) -> GamalyticPhaseResult:
        return await self.coordinator.execute(
            self.claim, self.progress, cancelled=lambda: False, check=self.check
        )


@pytest.mark.parametrize("kind", ["target", "comparisons"])
@pytest.mark.parametrize("status", [200, 503, "timeout"])
def test_known_outcome_seals_and_reentry_does_not_send_again(
    kind: Kind, status: int | str
) -> None:
    probe = CoordinatorProbe(kind)
    probe.responses = [status] * len(probe.records)

    async def run() -> None:
        with probe.scope():
            result = await probe.run_owned()
            assert result == probe.persisted
            requests = probe.requests
            actions = tuple(probe.actions)
            repeated = await probe.run_owned()
        assert repeated == result and requests == len(probe.phase.calls)
        assert probe.requests == requests
        assert tuple(probe.actions) == (*actions, "bind")
        assert len(result.snapshots) == (requests if status == 200 else 0)
        assert probe.progress.attempt.result is None
        assert not probe.progress.attempt.successful_report
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("kind", ["target", "comparisons"])
@pytest.mark.parametrize("failure", ["bind", "reserve", "publish", "seal"])
def test_unknown_commit_never_advances_or_retries(kind: Kind, failure: str) -> None:
    probe = CoordinatorProbe(kind)
    probe.fail_commit = failure

    async def run() -> None:
        with probe.scope(), pytest.raises(ResearchCostUncertain):
            await probe.run_owned()
        assert probe.actions.count(failure) == 1
        expected_calls = (
            len(probe.phase.calls)
            if failure == "seal"
            else 1
            if failure == "publish"
            else 0
        )
        assert probe.requests == expected_calls
        assert (probe.persisted is not None) is (failure == "seal")
        assert probe.progress.attempt.result is None

    asyncio.run(run())


@pytest.mark.parametrize("kind", ["target", "comparisons"])
@pytest.mark.parametrize("change", ["attempt", "checkpoint", "owner", "fence"])
def test_changed_owned_input_or_worker_stops_before_collection(
    kind: Kind, change: str
) -> None:
    probe = CoordinatorProbe(kind)
    if change == "attempt":
        probe.progress = replace(
            probe.progress,
            attempt=probe.progress.attempt.dispatch(
                "extraction" if kind == "target" else "news_research", probe.now
            ),
        )
    elif change == "checkpoint":
        probe.progress = replace(
            probe.progress,
            checkpoint=probe.progress.checkpoint.model_copy(update=dict(current=None)),
        )
    elif change == "owner":
        probe.claim = replace(
            probe.claim,
            authorization=replace(probe.proof, owner=UUID(int=999)),
        )
    else:
        probe.claim = replace(
            probe.claim,
            lease=probe.lease.model_copy(update=dict(fence=2)),
        )

    async def run() -> None:
        with (
            probe.scope(),
            pytest.raises(
                (
                    ValueError,
                    PersistenceConflictError,
                    ResearchCostUnavailable,
                    SessionAuthorizationRequired,
                )
            ),
        ):
            await probe.run_owned()
        assert probe.requests == 0 and probe.actions == []

    asyncio.run(run())


def test_new_worker_reads_acknowledgement_lost_seal_without_another_send() -> None:
    probe = CoordinatorProbe()
    probe.fail_commit = "seal"

    async def run() -> None:
        with probe.scope(), pytest.raises(ResearchCostUncertain):
            await probe.run_owned()
        assert probe.persisted is not None
        old_claim = probe.claim
        calls, actions = probe.requests, tuple(probe.actions)
        probe.fail_commit = None
        probe.lease = probe.lease.model_copy(
            update=dict(worker_id=UUID(int=703), fence=probe.lease.fence + 1)
        )
        probe.claim = replace(probe.claim, lease=probe.lease)
        with probe.scope():
            assert await probe.run_owned() == probe.persisted
            probe.claim = old_claim
            with pytest.raises(SessionAuthorizationRequired):
                await probe.run_owned()
        assert probe.requests == calls
        assert tuple(probe.actions) == (*actions, "bind")

    asyncio.run(run())


def test_cancellation_after_capture_does_no_reservation_or_publication() -> None:
    probe = CoordinatorProbe()
    original = probe.unit.gamalytic_collection.capture_target.return_value

    def revoke(*_: Any) -> Any:
        probe.revoked = True
        return original

    probe.unit.gamalytic_collection.capture_target.side_effect = revoke

    async def run() -> None:
        with probe.scope(), pytest.raises(PermissionError):
            await probe.run_owned()
        assert probe.requests == 0 and probe.actions == []

    asyncio.run(run())
