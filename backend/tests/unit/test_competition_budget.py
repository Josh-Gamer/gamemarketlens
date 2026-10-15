"""Finite B timing arithmetic and old-plan refusal; no wall-clock/live claims."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.competition_budget import CompetitionBudget
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.execution_wait_budget import (
    COMPLETION_SECONDS,
    OPERATION_SECONDS,
    QUEUE_WAIT_SECONDS,
)
from game_market_intel.research_reports.strategy_versions import parse_plan
from game_market_intel.services.source_budgets import SOURCE_WAIT_SECONDS
from game_market_intel.sources.igdb_game_profile import OVERALL_TIMEOUT_SECONDS

if TYPE_CHECKING:
    from test_competition_collection_run import receipt
    from test_competition_transport import plan
else:
    from tests.unit.test_competition_collection_run import receipt
    from tests.unit.test_competition_transport import plan


@pytest.mark.parametrize(
    ("profiles", "histories", "source", "phase", "strategy", "report", "deadline"),
    [
        (0, 1, 102, 132, 612, 1872, 1980),
        (1, 0, 114, 144, 624, 1884, 1980),
        (1, 1, 216, 246, 726, 1986, 2100),
        (4, 1, 558, 588, 1068, 2328, 2400),
        (6, 6, 1296, 1326, 1806, 3066, 3180),
    ],
)
def test_complete_protocol_bound_keeps_queue_cleanup_and_later_models(
    profiles: int,
    histories: int,
    source: int,
    phase: int,
    strategy: int,
    report: int,
    deadline: int,
) -> None:
    budget = CompetitionBudget(profiles, histories)
    assert budget.source_work_seconds == source
    assert budget.collection_seconds == phase
    assert budget.strategy_seconds == strategy
    assert budget.report_execution_seconds == report
    assert budget.report_deadline_seconds == deadline
    assert report > 1800
    assert deadline - report >= 60
    assert deadline < 3600


@pytest.mark.parametrize(
    ("profiles", "histories"),
    [(0, 0), (-1, 1), (7, 0), (0, 7), (1, -1), (True, 1), (1, False), (1.0, 1)],
)
def test_timing_does_not_accept_unbounded_or_coerced_counts(
    profiles: Any,
    histories: Any,
) -> None:
    with pytest.raises(ValueError):
        CompetitionBudget(profiles, histories)


def test_frozen_budget_detects_changes_to_underlying_protocol_caps() -> None:
    assert SOURCE_WAIT_SECONDS == 90
    assert OVERALL_TIMEOUT_SECONDS == 20
    assert QUEUE_WAIT_SECONDS == 330
    assert OPERATION_SECONDS == {
        "research": 270,
        "strategy": 120,
        "news": 270,
        "translation": 270,
    }
    assert COMPLETION_SECONDS == 30


def test_historical_plan_keeps_exact_serialization_and_never_becomes_v2() -> None:
    original = plan()
    read = parse_plan(original.model_dump(mode="json"))
    assert read == original and read.model_dump_json() == original.model_dump_json()
    assert original.version == "strategic-competition-plan-v1"
    assert original.deadline_seconds == 300
    value = receipt().model_dump(mode="json")
    value["plan"] = original.model_dump(mode="json")
    with pytest.raises(ValidationError, match="lifecycle"):
        CompetitionCollectionRun.model_validate_json(json.dumps(value))


@pytest.mark.parametrize(
    ("version", "deadline"),
    [
        ("strategic-competition-plan-v1", 726),
        ("strategic-competition-plan-v2", 300),
        ("strategic-competition-plan-v2", 725),
        ("strategic-competition-plan-v2", 727),
        ("strategic-competition-plan-v3", 726),
    ],
)
def test_version_and_exact_inventory_budget_cannot_be_mixed(
    version: str,
    deadline: int,
) -> None:
    value = plan().model_dump(mode="json")
    value.update(version=version, deadline_seconds=deadline)
    with pytest.raises(ValidationError):
        CompetitionPlan.model_validate_json(json.dumps(value))


def test_new_source_run_cannot_claim_the_later_model_phase_as_source_time() -> None:
    original = receipt()
    assert original.plan.version == "strategic-competition-plan-v2"
    assert original.plan.deadline_seconds == 726
    assert original.deadline_at - original.created_at == timedelta(seconds=246)
    value = original.model_dump(mode="json")
    value["deadline_at"] = (original.created_at + timedelta(seconds=247)).isoformat()
    with pytest.raises(ValidationError, match="lifecycle"):
        CompetitionCollectionRun.model_validate_json(json.dumps(value))
