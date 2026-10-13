"""Source custody is independent of fee settlement and model execution leases."""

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

if TYPE_CHECKING:
    from test_competition_receipt import receipt as model_receipt
else:
    from tests.unit.test_competition_receipt import receipt as model_receipt


def receipt() -> CompetitionCollectionRun:
    original = model_receipt()
    budget = CompetitionBudget(
        len(original.plan.profiles), len(original.plan.histories)
    )
    plan_value = original.plan.model_dump(mode="json")
    plan_value.update(
        version="strategic-competition-plan-v2",
        deadline_seconds=budget.strategy_seconds,
    )
    current_plan = CompetitionPlan.model_validate_json(json.dumps(plan_value))
    return CompetitionCollectionRun(
        run_id=original.run_id,
        owner_user_id=original.owner_user_id,
        report_id=original.report_id,
        binding_sha256=original.binding_sha256,
        plan=current_plan,
        state="collecting",
        collection_receipts=original.collection_receipts,
        created_at=original.created_at,
        updated_at=original.updated_at,
        deadline_at=original.created_at + timedelta(seconds=budget.collection_seconds),
        closed_at=None,
        bundle_sha256=None,
    )


@pytest.mark.parametrize("state", ["failed", "collected", "uncertain"])
def test_closed_source_custody_retains_truth_without_model_fee_fields(
    state: str,
) -> None:
    original = receipt()
    value = original.model_dump(mode="json")
    rows = [row.advance("released") for row in original.collection_receipts]
    if state == "uncertain":
        rows[-1] = original.collection_receipts[-1].advance("dispatched")
    value.update(
        state=state,
        collection_receipts=[row.model_dump(mode="json") for row in rows],
        closed_at=original.updated_at.isoformat(),
        bundle_sha256="b" * 64 if state == "collected" else None,
    )
    result = CompetitionCollectionRun.model_validate_json(json.dumps(value))
    assert result.state == state and result.closed_at is not None
    assert (
        not {
            "slot_released",
            "synthesis_reserved",
            "review_reserved",
            "synthesis_spent",
            "review_spent",
        }
        & result.model_dump().keys()
    )
    if state == "uncertain":
        assert result.collection_receipts[-1].state == "dispatched"
        assert result.collection_receipts[-1].spent_usd_nano is None


@pytest.mark.parametrize(
    "change",
    [
        {"owner_user_id": "00000000-0000-0000-0000-000000000999"},
        {"run_id": "00000000-0000-0000-0000-000000000000"},
        {"slot_released": True},
        {"state": "failed"},
        {"bundle_sha256": "b" * 64},
        {"state": "collected", "bundle_sha256": "b" * 64},
    ],
)
def test_collection_cannot_forge_ownership_closure_or_model_release(
    change: dict[str, Any],
) -> None:
    payload = receipt().model_dump(mode="json")
    payload.update(change)
    with pytest.raises(ValidationError):
        CompetitionCollectionRun.model_validate_json(json.dumps(payload))


def test_unknown_response_cannot_be_closed_as_known_failure() -> None:
    original = receipt()
    value = original.model_dump(mode="json")
    rows = [row.advance("released") for row in original.collection_receipts]
    rows[-1] = original.collection_receipts[-1].advance("dispatched")
    value.update(
        state="failed",
        closed_at=original.updated_at.isoformat(),
        collection_receipts=[row.model_dump(mode="json") for row in rows],
    )
    with pytest.raises(ValidationError):
        CompetitionCollectionRun.model_validate_json(json.dumps(value))


def test_late_collection_cannot_publish_after_its_deadline() -> None:
    original = receipt()
    value = original.model_dump(mode="json")
    late = original.deadline_at + timedelta(seconds=1)
    value.update(
        state="collected",
        updated_at=late.isoformat(),
        closed_at=late.isoformat(),
        bundle_sha256="b" * 64,
        collection_receipts=[
            row.advance("released").model_dump(mode="json")
            for row in original.collection_receipts
        ],
    )
    with pytest.raises(ValidationError):
        CompetitionCollectionRun.model_validate_json(json.dumps(value))
