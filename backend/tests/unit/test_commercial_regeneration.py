"""Same-scope children keep their own untouched commercial request custody."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from game_market_intel.product_job_commands import (
    QueuedReportParent,
    ReportJobCommand,
    StoredProductCommand,
)

if TYPE_CHECKING:
    from test_automatic_gamalytic_target import inputs
else:
    from tests.unit.test_automatic_gamalytic_target import inputs


@pytest.mark.parametrize("translate", [False, True])
def test_regeneration_prepares_own_commercial_phase(translate: bool) -> None:
    initial = inputs(translate=translate)
    command = initial.stored.command
    assert isinstance(command, ReportJobCommand)
    stored = StoredProductCommand(
        command=ReportJobCommand.model_validate(
            {
                **command.model_dump(),
                "parent": QueuedReportParent(
                    report_id="report-aaaaaaaaaaaa", original_sha256="b" * 64
                ),
            }
        )
    )
    child = replace(initial, stored=stored)
    target = child.bind()
    assert target.command_sha256 == stored.sha256 != initial.stored.sha256
    assert target.execution_sha256 == child.execution.sha256
    assert target.collection is not None
    assert target.collection.context == child.context
    assert target.phase == child.checkpoint.current
    assert child.attempt.original is None
    assert all(stage.state == "planned" for stage in child.attempt.stages)
    # A preview is not parent ownership or dispatch permission: SQL independently
    # rechecks the saved parent and exact command before reserving a source call.
