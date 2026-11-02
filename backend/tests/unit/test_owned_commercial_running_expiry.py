"""A still-running commercial phase ends through guarded durable finalization."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.sources.gamalytic_detail_source import GamalyticDetailSourceError

if TYPE_CHECKING:
    from test_gamalytic_phase_binding import Kind
    from test_owned_commercial_phase import CoordinatorProbe
else:
    from tests.unit.test_gamalytic_phase_binding import Kind
    from tests.unit.test_owned_commercial_phase import CoordinatorProbe


def live_expiry(kind: Kind, *, denied: bool = False) -> CoordinatorProbe:
    probe = CoordinatorProbe(kind)
    probe.proof = replace(probe.proof, deadline=probe.progress.execution.deadline_at)
    probe.claim = replace(probe.claim, authorization=probe.proof)
    final_request = 1 if kind == "target" else 2

    def during_http() -> None:
        if probe.requests == final_request:
            probe.now = probe.phase.preview.phase.deadline_at

    def seal(*_args: object) -> GamalyticPhaseResult:
        assert probe.active and probe.now >= probe.phase.preview.phase.deadline_at
        assert probe.lease.fence == 1  # The original live worker, not recovery.
        if probe.persisted is not None:
            return probe.persisted
        rows = tuple(probe.records[operation] for operation in probe.reservations)
        assert all(row.receipt.state == "settled" for row in rows)
        return probe.publish(
            GamalyticPhaseResult(
                version="gamalytic-phase-result-v3",
                binding=probe.phase,
                records=rows,
                completed_at=probe.now,
            )
        )

    probe.during_http = during_http
    if denied:
        probe.responses[final_request - 1] = 403
    probe.unit.gamalytic_collection.expire_phase.side_effect = seal
    return probe


@pytest.mark.parametrize("kind", ["target", "comparisons"])
def test_running_phase_expiry_seals_known_gap_and_preserves_prior_evidence(
    kind: Kind,
) -> None:
    probe = live_expiry(kind)

    async def run() -> None:
        with probe.scope():
            saved = await probe.run_owned()
            assert saved == probe.persisted
            replay = await probe.run_owned()
        expected = 1 if kind == "target" else 2
        assert saved == replay and saved.version == "gamalytic-phase-result-v3"
        assert probe.requests == len(probe.reservations) == expected
        assert len(saved.snapshots) == expected - 1
        last = saved.records[-1]
        assert last.snapshot is None and last.receipt.state == "settled"
        assert last.receipt.observation is not None
        assert last.receipt.observation.status_code == 200
        assert last.receipt.spent_usd_nano == 0
        assert (
            sum(r.receipt.dispatched_request_units for r in saved.records) == expected
        )
        assert not probe.progress.attempt.successful_report
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0
        if kind == "comparisons":
            assert (
                saved.snapshots[0]
                == probe.records[probe.phase.calls[0].operation_id].snapshot
            )
            assert probe.phase.calls[2].operation_id not in probe.reservations

    asyncio.run(run())


@pytest.mark.parametrize("kind", ["target", "comparisons"])
@pytest.mark.parametrize("stop", ["denied", "revoked", "observation_unknown"])
def test_running_phase_expiry_never_bypasses_an_independent_hard_stop(
    kind: Kind,
    stop: str,
) -> None:
    probe = live_expiry(kind, denied=stop == "denied")
    if stop == "observation_unknown":
        probe.fail_commit = "observe"
    if stop == "revoked":
        prior = probe.during_http

        def revoke() -> None:
            prior()
            if probe.now >= probe.phase.preview.phase.deadline_at:
                probe.revoked = True

        probe.during_http = revoke

    async def run() -> None:
        with (
            probe.scope(),
            pytest.raises(
                (GamalyticDetailSourceError, PermissionError, ResearchCostUncertain)
            ),
        ):
            await probe.run_owned()
        assert probe.persisted is None
        probe.unit.gamalytic_collection.expire_phase.assert_not_called()
        assert probe.requests <= (1 if kind == "target" else 2)
        assert "seal" not in probe.actions and "release" not in probe.actions
        assert not probe.progress.attempt.successful_report

    asyncio.run(run())
