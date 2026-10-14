"""Calibrated reserves retain frozen receipts and complete request safeguards."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
    calibrated_cost_policy,
    current_cost_policy,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostPolicy,
    ResearchCostUnavailable,
)
from game_market_intel.storage.postgresql.cost_input_schema import (
    NEW_POLICY,
    NEW_TRANSLATION,
    OLD_POLICY,
    OLD_TRANSLATION,
)

if TYPE_CHECKING:
    from test_controlled_research import OWNER, START, configuration, selected
    from test_research_cost_luna import luna_response
    from test_research_cost_provider import request
else:
    from tests.unit.test_controlled_research import (
        OWNER,
        START,
        configuration,
        selected,
    )
    from tests.unit.test_research_cost_luna import luna_response
    from tests.unit.test_research_cost_provider import request


def test_frozen_policy_and_complete_chain() -> None:
    assert current_cost_policy().model_dump() == OLD_POLICY
    assert calibrated_cost_policy().model_dump() == NEW_POLICY
    old_root, new_root = current_cost_policy(), calibrated_cost_policy()
    old_en = ResearchCostPolicy.model_validate(OLD_TRANSLATION)
    new_en = ResearchCostPolicy.model_validate(NEW_TRANSLATION)
    assert old_root.reserve("extraction") + old_root.reserve("synthesis") == 532680000
    assert new_root.reserve("extraction") + new_root.reserve("synthesis") == 468680000
    assert old_en.reserve("translation") == 287076000
    assert new_en.reserve("translation") == 255076000
    old_strategy = ResearchCostPolicy.model_validate(
        {
            **OLD_POLICY,
            "version": "strategic-core-gpt6-v1",
            "extraction_output": 16384,
            "synthesis_output": 8192,
            "request_bytes": 1048576,
        }
    )
    new_strategy = ResearchCostPolicy.model_validate(
        {
            **NEW_POLICY,
            "version": "strategic-core-gpt6-v2",
            "extraction_output": 16384,
            "synthesis_output": 8192,
            "request_bytes": 1048576,
        }
    )
    assert sum(old_strategy.reserve(s) for s in old_strategy.stages) == 543432000
    assert sum(new_strategy.reserve(s) for s in new_strategy.stages) == 479432000
    assert 468680000 + 479432000 + 255076000 == 1203188000
    for stage in new_root.stages:
        assert old_root.reserve(stage) - new_root.reserve(stage) == 32000000
    # JSON round-trip keeps the old amount and never silently upgrades a receipt.
    assert (
        ResearchCostPolicy.model_validate_json(old_root.model_dump_json()).model_dump()
        == OLD_POLICY
    )


@pytest.mark.parametrize(
    "changed",
    [
        {"input_ceiling": 921999},
        {"input_ceiling": 922001},
        {"input_ceiling": 1050000},
        {"input_rate": 200},
        {"output_rate": 500},
        {"version": "r1r4-gpt6-luna-2026-09-23-v1"},
        {"version": "unapproved-v2"},
        {"bound_method": "responses-full-context-v1"},
        {"model": "gpt-5.6-luna"},
    ],
)
def test_no_heuristic_or_mixed_calibration(changed: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ResearchCostPolicy.model_validate({**NEW_POLICY, **changed})


@pytest.mark.parametrize(
    "incoming,cached,written",
    [
        (272000, 0, 272000),
        (272001, 0, 272001),
        (922000, 0, 922000),
        (922000, 922000, 0),
        (922000, 0, 0),
    ],
)
def test_actual_settlement_is_unchanged_and_bounded(
    incoming: int, cached: int, written: int
) -> None:
    old, new = current_cost_policy(), calibrated_cost_policy()
    response = luna_response(incoming, new.extraction_output, cached, written)
    actual = new.usage_cost("extraction", response)
    assert actual == old.usage_cost("extraction", response)
    assert actual is not None and actual <= new.reserve("extraction")
    if written == 922000:
        assert actual == new.reserve("extraction")


def test_full_request_bounds_and_source_authority_remain() -> None:
    old, new = current_cost_policy(), calibrated_cost_policy()
    value = request()
    value.update(
        model=new.model,
        max_output_tokens=new.extraction_output,
        reasoning={"effort": "medium", "mode": "standard"},
    )
    old.check_request("extraction", value)
    new.check_request("extraction", value)
    for changes in (
        {"truncation": "auto"},
        {"max_output_tokens": new.extraction_output + 1},
        {"input": "x" * new.request_bytes},
        {"instructions": "x" * new.request_bytes},
        {"service_tier": "priority"},
        {"tools": [{"type": "web_search"}]},
    ):
        with pytest.raises(ResearchCostUnavailable):
            new.check_request("extraction", {**value, **changes})
    gate = ControlledResearchAdmission(configuration(), lambda: START)
    execution = gate.select(OWNER, "joint_game_evidence", selected())
    gate.check(execution, OWNER, new)
    with pytest.raises(ResearchCostUnavailable):
        gate.check(execution, uuid4(), new)
    with pytest.raises(ResearchCostUnavailable):
        gate.check(execution, OWNER, new.model_copy(update={"request_bytes": 1048576}))
