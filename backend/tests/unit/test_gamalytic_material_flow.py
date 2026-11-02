"""Collect, persist and reopen commercial material without a second dispatch."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.gamalytic_presentation import (
    CommercialChannel,
    present_gamalytic_phase,
)

if TYPE_CHECKING:
    from test_gamalytic_presentation import saved, view
    from test_owned_gamalytic_phase import PhaseProbe
else:
    from tests.unit.test_gamalytic_presentation import saved, view
    from tests.unit.test_owned_gamalytic_phase import PhaseProbe


@pytest.mark.parametrize(
    "responses,available",
    [
        ((200, 200, 200), (0, 1, 2)),
        ((200, "timeout", 200), (0, 2)),
        ((503, 200, 503), (1,)),
        ((503, "timeout", 503), ()),
    ],
)
def test_collected_journals_reopen_in_each_channel_without_extra_requests(
    responses: tuple[int | str, ...], available: tuple[int, ...]
) -> None:
    probe = PhaseProbe()
    probe.responses = list(responses)

    async def run() -> None:
        with probe.scope():
            result = await probe.run()
        # This is serialized journal recovery, not the future SQL checkpoint seal.
        encoded = result.model_dump_json()
        reopened = GamalyticPhaseResult.model_validate_json(encoded)
        journals = {k: v.model_dump_json() for k, v in probe.records.items()}
        reservations, actions = tuple(probe.reservations), tuple(probe.actions)
        channels: tuple[CommercialChannel, ...] = ("web", "pdf", "model")
        ids: list[tuple[str, ...]] = []
        for channel in channels:
            material = present_gamalytic_phase(
                reopened,
                owner_user_id=reopened.binding.owner_user_id,
                channel=channel,
                now=reopened.completed_at + timedelta(seconds=1),
                check=lambda: None,
            )
            assert (
                tuple(
                    i
                    for i, row in enumerate(material.subjects)
                    if row.state == "available"
                )
                == available
            )
            assert len(material.subjects) == 3
            assert all(
                len(row.metrics) == 1 and row.metrics[0].unit == "owners"
                for i, row in enumerate(material.subjects)
                if i in available
            )
            assert all(
                row.state == "failed" and row.reason and not row.metrics
                for i, row in enumerate(material.subjects)
                if i not in available
            )
            ids.append(
                tuple(m.evidence_id for row in material.subjects for m in row.metrics)
            )
        assert ids[0] == ids[1] == ids[2]
        assert probe.requests == 3
        assert reservations == tuple(probe.reservations)
        assert actions == tuple(probe.actions)
        assert journals == {k: v.model_dump_json() for k, v in probe.records.items()}
        assert encoded == result.model_dump_json()
        assert probe.scheduler.state.active == probe.scheduler.state.waiting == 0
        assert "complete_success" not in material.model_dump()

    asyncio.run(run())


def test_changed_saved_value_has_distinct_evidence_without_rewriting_prior() -> None:
    before = saved(fields={"owners": 12})
    after = saved(fields={"owners": 13})
    original = before.model_dump_json()
    first, second = view(before).subjects[0], view(after).subjects[0]
    assert first.source and second.source
    assert first.source.source_id == second.source.source_id
    assert first.source.snapshot_sha256 != second.source.snapshot_sha256
    assert first.metrics[0].evidence_id != second.metrics[0].evidence_id
    assert first.metrics[0].estimate.value == 12
    assert second.metrics[0].estimate.value == 13
    assert before.model_dump_json() == original


@pytest.mark.parametrize("revoke_on", [2, 3, 5])
def test_access_revocation_during_projection_does_not_return_partial_private_output(
    revoke_on: int,
) -> None:
    value = saved("comparisons")
    calls = 0

    def check() -> None:
        nonlocal calls
        calls += 1
        if calls == revoke_on:
            raise PermissionError("Synthetic access revoked")

    with pytest.raises(PermissionError, match="revoked"):
        present_gamalytic_phase(
            value,
            owner_user_id=value.binding.owner_user_id,
            channel="web",
            now=value.completed_at,
            check=check,
        )
    assert calls == revoke_on
