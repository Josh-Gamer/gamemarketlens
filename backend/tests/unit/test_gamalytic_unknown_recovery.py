"""Uncertain included-source recovery keeps journals and independent evidence."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUncertain
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.gamalytic_presentation import (
    present_gamalytic_phase,
)
from game_market_intel.services.owned_gamalytic_phase import (
    collect_owned_gamalytic_phase,
)

if TYPE_CHECKING:
    from test_owned_gamalytic_phase import PhaseProbe
else:
    from tests.unit.test_owned_gamalytic_phase import PhaseProbe


async def interrupted(probe: PhaseProbe, *, during_send: bool) -> None:
    if during_send:

        def stop() -> None:
            raise asyncio.CancelledError()

        probe.during_http = stop
        with probe.scope(), pytest.raises(asyncio.CancelledError):
            await probe.run()
    else:
        probe.fail_commit = "dispatch"
        with probe.scope(), pytest.raises(ResearchCostUncertain):
            await probe.run()
    probe.fail_commit = None
    probe.during_http = lambda: None


def takeover(probe: PhaseProbe) -> None:
    probe.now += timedelta(seconds=1)
    probe.lease = probe.lease.model_copy(update={"fence": 2, "claimed_at": probe.now})


async def recover(probe: PhaseProbe, *, cutoff_shift: int = 0) -> GamalyticPhaseResult:
    with probe.scope():
        return await collect_owned_gamalytic_phase(
            probe.factory,
            probe.executor,
            probe.phase,
            probe.gate,
            api_key=SecretStr("synthetic"),
            check=probe.check,
            transport=httpx.MockTransport(probe.handle),
            clock=lambda: probe.now,
            recovered_before=probe.lease.claimed_at + timedelta(seconds=cutoff_shift),
        )


@pytest.mark.parametrize("kind", ["target", "comparisons"])
@pytest.mark.parametrize("during_send", [False, True])
def test_recovery_omits_unknown_without_replaying_or_settling(
    kind: Any, during_send: bool
) -> None:
    probe = PhaseProbe(kind)

    async def run() -> None:
        await interrupted(probe, during_send=during_send)
        first = probe.phase.calls[0].operation_id
        original = probe.records[first]
        assert original.receipt.state == "dispatched"
        assert original.receipt.spent_usd_nano is None
        takeover(probe)
        result = await recover(probe)
        assert result.version == "gamalytic-phase-result-v2"
        assert result.records[0] == original == probe.records[first]
        assert original.allowance.state == "dispatched"
        assert original.receipt.unavailable_request_units == 1
        assert len(result.snapshots) == len(probe.phase.calls) - 1
        assert probe.requests == len(probe.phase.calls) - 1 + during_send
        assert "release" not in probe.actions
        assert (
            GamalyticPhaseResult.model_validate_json(result.model_dump_json()) == result
        )
        for channel in ("web", "pdf", "model"):
            view = present_gamalytic_phase(
                result,
                owner_user_id=probe.phase.owner_user_id,
                channel=channel,
                now=probe.now,
                check=probe.check,
            )
            gap = view.subjects[0]
            assert gap.state == "not_collected"
            assert gap.reason == "collection_result_unknown"
            assert gap.source is None and gap.description is None and not gap.metrics
            assert "spent_usd_nano" not in view.model_dump_json()
        requests = probe.requests
        assert await recover(probe) == result
        assert probe.requests == requests

    asyncio.run(run())


@pytest.mark.parametrize("problem", ["same-fence", "same-claim-time", "future-cutoff"])
def test_current_execution_cannot_omit_its_own_uncertain_call(problem: str) -> None:
    probe = PhaseProbe()

    async def run() -> None:
        await interrupted(probe, during_send=True)
        original = dict(probe.records)
        if problem != "same-fence":
            takeover(probe)
        if problem == "same-claim-time":
            probe.lease = probe.lease.model_copy(
                update={
                    "claimed_at": original[
                        probe.phase.calls[0].operation_id
                    ].receipt.updated_at
                }
            )
        error = (
            ResearchCostUncertain
            if problem == "same-claim-time"
            else SessionAuthorizationRequired
        )
        with pytest.raises(error):
            await recover(probe, cutoff_shift=int(problem == "future-cutoff"))
        assert probe.records == original and probe.requests == 1
        assert "release" not in probe.actions

    asyncio.run(run())


def test_returned_permission_rejection_is_not_an_unknown_omission() -> None:
    probe = PhaseProbe()
    probe.responses = [403, 200, 200]

    async def run() -> None:
        from game_market_intel.sources.gamalytic_detail_source import (
            GamalyticDetailSourceError,
        )

        with probe.scope(), pytest.raises(GamalyticDetailSourceError):
            await probe.run()
        original = dict(probe.records)
        takeover(probe)
        with pytest.raises(ResearchCostUncertain):
            await recover(probe)
        assert probe.records == original and probe.requests == 1

    asyncio.run(run())


@pytest.mark.parametrize(
    "change", ["old-version", "unfinished", "foreign-call", "late"]
)
def test_unknown_result_still_requires_exact_inventory_and_clock(change: str) -> None:
    probe = PhaseProbe("target")

    async def run() -> None:
        await interrupted(probe, during_send=True)
        takeover(probe)
        result = await recover(probe)
        changed = result.model_dump()
        if change == "old-version":
            changed["version"] = "gamalytic-phase-result-v1"
        elif change == "unfinished":
            changed["records"][0]["receipt"]["state"] = "reserved"
        elif change == "foreign-call":
            changed["records"][0]["binding"]["attempt_id"] = (
                "00000000-0000-0000-0000-000000000999"
            )
        else:
            changed["completed_at"] = probe.phase.preview.phase.deadline_at
        with pytest.raises(ValueError):
            GamalyticPhaseResult.model_validate(changed)

    asyncio.run(run())
