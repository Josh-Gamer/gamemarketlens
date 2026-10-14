"""Current joint selection, fee execution and parent-receipt boundaries."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

import pytest

from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
    current_cost_policy,
)
from game_market_intel.research_reports.cost_policy import (
    LUNA_MODEL,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.storage.postgresql.research_cost import ResearchCostAdmission

if TYPE_CHECKING:
    from test_controlled_research import (
        END,
        OWNER,
        SESSION,
        START,
        CommandProbe,
        configuration,
        selected,
    )
else:
    from tests.unit.test_controlled_research import (
        END,
        OWNER,
        SESSION,
        START,
        CommandProbe,
        configuration,
        selected,
    )


def test_execution_selection_policy_and_operation_cannot_cross_scope() -> None:
    config = configuration()
    gate = ControlledResearchAdmission(config, lambda: START)
    request = selected()
    first = gate.select(OWNER, "joint_game_evidence", request)
    second = gate.select(OWNER, "joint_game_evidence", request)
    for instance, owner, policy in (
        (
            ControlledResearchAdmission(config, lambda: START),
            OWNER,
            current_cost_policy(),
        ),
        (gate, UUID(int=2), current_cost_policy()),
        (gate, OWNER, current_cost_policy().model_copy(update={"version": "other"})),
        (
            gate,
            OWNER,
            current_cost_policy().model_copy(update={"synthesis_output": 8192}),
        ),
    ):
        with pytest.raises(ResearchCostUnavailable):
            instance.check(first, owner, policy)
    with pytest.raises(ResearchCostUnavailable):
        gate.check_selection(first, "wikidata", request)
    for changes in (
        {"igdb_id": 1943},
        {"research_object_revision": 2},
        {"selected_title": "Another game"},
    ):
        with pytest.raises(ResearchCostUnavailable):
            gate.check_selection(
                second, "joint_game_evidence", request.model_copy(update=changes)
            )
    probe = CommandProbe()
    base = ResearchCostAdmission(cast(Any, lambda owner: probe), controlled=gate)
    a, b = base.for_execution(first), base.for_execution(second)
    operation = a.reserve(OWNER, LUNA_MODEL)
    before = list(probe.calls)
    with pytest.raises(ResearchCostUnavailable):
        b.dispatch(operation, "extraction")
    with pytest.raises(ResearchCostUncertain):
        b.close(operation)
    assert probe.calls == before
    a.close(operation)
    gate.config = replace(config)
    with pytest.raises(ResearchCostUnavailable):
        gate.check(first, OWNER)


def test_five_parent_receipts_capacity_session_restart_and_expiry() -> None:
    now = [START]
    gate = ControlledResearchAdmission(configuration(), lambda: now[0])
    for n in range(6):
        gate.remember_parent(OWNER, SESSION, f"report-{n:012x}", str(n) * 64)
    for n in range(5):
        gate.check_parent(OWNER, SESSION, f"report-{n:012x}", str(n) * 64)
    for owner, session, report, scope in (
        (OWNER, SESSION, "report-000000000005", "5" * 64),
        (UUID(int=2), SESSION, "report-000000000000", "0" * 64),
        (OWNER, UUID(int=2), "report-000000000000", "0" * 64),
        (OWNER, SESSION, "report-000000000000", "1" * 64),
    ):
        with pytest.raises(ResearchCostUnavailable):
            gate.check_parent(owner, session, report, scope)
    restarted = ControlledResearchAdmission(gate.config, lambda: now[0])
    with pytest.raises(ResearchCostUnavailable):
        restarted.check_parent(OWNER, SESSION, "report-000000000000", "0" * 64)
    now[0] = END
    gate.remember_parent(OWNER, SESSION, "report-000000000006", "6" * 64)
    with pytest.raises(ResearchCostUnavailable):
        gate.check_parent(OWNER, SESSION, "report-000000000000", "0" * 64)
