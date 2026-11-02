"""Expired registered phases close locally, preserving execution and fee guards."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.storage.persistence_errors import PersistenceConflictError
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    from test_gamalytic_collection_repository import Writer, repository
    from test_gamalytic_phase_binding import Kind
    from test_owned_commercial_phase import CoordinatorProbe
else:
    from tests.unit.test_gamalytic_collection_repository import Writer, repository
    from tests.unit.test_gamalytic_phase_binding import Kind
    from tests.unit.test_owned_commercial_phase import CoordinatorProbe


def expired(kind: Kind = "target") -> CoordinatorProbe:
    probe = CoordinatorProbe(kind)
    probe.now = probe.phase.preview.phase.deadline_at
    probe.proof = replace(probe.proof, deadline=probe.progress.execution.deadline_at)
    probe.lease = probe.lease.model_copy(
        update=dict(claimed_at=probe.now, expires_at=probe.now + timedelta(seconds=30))
    )
    probe.claim = replace(probe.claim, lease=probe.lease, authorization=probe.proof)
    value = GamalyticPhaseResult(
        version="gamalytic-phase-result-v3",
        binding=probe.phase,
        records=(),
        completed_at=probe.now,
    )
    probe.unit.gamalytic_collection.expire_phase.side_effect = lambda *_: probe.publish(
        value
    )
    return probe


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_expiry_seals_without_capture_credentials_or_supplier_dispatch(
    kind: Kind,
) -> None:
    probe = expired(kind)

    async def run() -> None:
        with probe.scope():
            saved = await probe.run_owned()
        assert saved == probe.persisted
        assert saved.version == "gamalytic-phase-result-v3"
        assert not saved.records
        assert probe.requests == 0 and probe.actions == ["seal"]
        assert not probe.reservations
        probe.unit.gamalytic_collection.capture_target.assert_not_called()
        probe.unit.strategy.capture_automatic_news_phase.assert_not_called()
        probe.unit.gamalytic_collection.reserve.assert_not_called()
        assert not probe.progress.attempt.successful_report
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_expiry_acknowledgement_loss_is_uncertain_and_never_retried(kind: Kind) -> None:
    probe = expired(kind)
    probe.fail_commit = "seal"

    async def run() -> None:
        with probe.scope(), pytest.raises(ResearchCostUncertain):
            await probe.run_owned()
        assert probe.persisted is not None
        assert probe.actions == ["seal"] and probe.requests == 0
        probe.unit.gamalytic_collection.expire_phase.assert_called_once()

    asyncio.run(run())


@pytest.mark.parametrize("stop", ["cancel", "revoked", "session", "product"])
def test_expiry_keeps_independent_hard_stops_before_any_transaction(stop: str) -> None:
    probe = expired()
    if stop == "session":
        probe.proof = replace(probe.proof, deadline=probe.now + timedelta(seconds=1))
        probe.claim = replace(probe.claim, authorization=probe.proof)

    async def run() -> None:
        with probe.scope():
            if stop == "revoked":
                probe.revoked = True
            if stop == "session":
                probe.now += timedelta(seconds=1)
            if stop == "product":
                probe.now = probe.progress.execution.deadline_at
            with pytest.raises(
                (PermissionError, SessionAuthorizationRequired, ResearchCostUnavailable)
            ):
                await probe.coordinator.execute(
                    probe.claim,
                    probe.progress,
                    cancelled=lambda: stop == "cancel",
                    check=probe.check,
                )
        assert probe.requests == 0 and probe.actions == []
        probe.factory.assert_not_called()

    asyncio.run(run())


def test_expiry_rejects_different_saved_phase_without_commit() -> None:
    probe = expired()
    foreign = expired("comparisons")
    value = GamalyticPhaseResult(
        version="gamalytic-phase-result-v3",
        binding=foreign.phase,
        records=(),
        completed_at=foreign.now,
    )
    probe.unit.gamalytic_collection.expire_phase.side_effect = None
    probe.unit.gamalytic_collection.expire_phase.return_value = value

    async def run() -> None:
        with probe.scope(), pytest.raises(PersistenceConflictError):
            await probe.run_owned()
        probe.unit.commit.assert_not_called()
        assert probe.requests == 0

    asyncio.run(run())


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_repository_expiry_accepts_exact_owned_bytes_only(kind: Kind) -> None:
    probe = expired(kind)
    value = GamalyticPhaseResult(
        version="gamalytic-phase-result-v3",
        binding=probe.phase,
        records=(),
        completed_at=probe.now,
    )
    writer = Writer(memoryview(canonical(value)))
    plan, phase = probe.progress.execution, probe.phase.preview.phase
    assert repository(writer, plan.owner_user_id).expire_phase(plan, phase) == value
    assert writer.calls[-1] == (
        "SELECT gmi.expire_automatic_gamalytic_phase("
        ":owner,:attempt,:execution,:phase)",
        dict(
            owner=plan.owner_user_id,
            attempt=plan.attempt_id,
            execution=plan.sha256,
            phase=phase.phase,
        ),
    )


@pytest.mark.parametrize("bad", ["empty", "noncanonical", "phase", "plan"])
def test_repository_expiry_refuses_malformed_or_misbound_result(bad: str) -> None:
    probe = expired()
    plan, phase = probe.progress.execution, probe.phase.preview.phase
    value = GamalyticPhaseResult(
        version="gamalytic-phase-result-v3",
        binding=probe.phase,
        records=(),
        completed_at=probe.now,
    )
    raw: object = canonical(value)
    if bad == "empty":
        raw = b""
    elif bad == "noncanonical":
        raw = canonical(value) + b" "
    elif bad == "phase":
        phase = phase.model_copy(
            update=dict(deadline_at=phase.deadline_at + timedelta(seconds=1))
        )
    else:
        plan = plan.model_copy(update=dict(request_sha256="f" * 64))
    with pytest.raises(ResearchCostUnavailable):
        repository(Writer(raw), plan.owner_user_id).expire_phase(plan, phase)
