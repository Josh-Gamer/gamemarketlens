"""Assessed budget views never infer actual money or hide missing custody fields."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.administration_web_accounting import WebAccountingItem

if TYPE_CHECKING:
    from test_administration_web_accounting import item
else:
    from tests.unit.test_administration_web_accounting import item


def assessed(status: str = "budget_assessed", reserve: int = 100) -> dict[str, Any]:
    row = item(
        "posting_pending"
        if status == "posting_pending"
        else "posted"
        if status == "posted"
        else "unknown"
    ).model_dump(mode="json")
    row.update(
        money_status=status,
        reserved_usd_nano=reserve,
        held_usd_nano=0,
        assessed_usd_nano=0 if status == "posted" else reserve,
        original_assessed_usd_nano=reserve,
        budget_assessed_at=row["created_at"],
        actual_credits="0.75",
        held_credits="0",
    )
    return row


@pytest.mark.parametrize("status", ["budget_assessed", "posting_pending", "posted"])
@pytest.mark.parametrize("reserve", [0, 100])
def test_zero_assessment_is_not_absent_and_late_actual_preserves_audit(
    status: str, reserve: int
) -> None:
    result = WebAccountingItem.model_validate_json(
        json.dumps(assessed(status, reserve))
    )
    assert result.original_assessed_usd_nano == reserve
    assert result.budget_assessed_at is not None
    assert result.held_usd_nano == 0
    assert result.assessed_usd_nano == (0 if status == "posted" else reserve)
    assert result.actual_usd_nano == (0 if status == "posted" else None)


@pytest.mark.parametrize(
    "altered",
    [
        {"assessed_usd_nano": 0},
        {"original_assessed_usd_nano": 99},
        {"original_assessed_usd_nano": None},
        {"budget_assessed_at": None},
        {"budget_assessed_at": "2000-01-01T00:00:00Z"},
        {"budget_assessed_at": "2026-11-02T00:00:00"},
        {"held_usd_nano": 100},
        {"actual_usd_nano": 0},
        {"actual_credits": None, "held_credits": "1"},
        {"actual_credits": "1.01"},
        {"state": "returned"},
        {"state": "released"},
        {"money_status": "unknown"},
        {"money_status": "posting_pending"},
    ],
)
def test_assessment_contradictions_are_refused(altered: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        WebAccountingItem.model_validate_json(json.dumps({**assessed(), **altered}))


def test_posted_actual_does_not_keep_assessed_consumption() -> None:
    with pytest.raises(ValidationError):
        WebAccountingItem.model_validate_json(
            json.dumps({**assessed("posted"), "assessed_usd_nano": 100})
        )
    with pytest.raises(ValidationError):
        WebAccountingItem.model_validate_json(
            json.dumps(
                {**item().model_dump(mode="json"), "money_status": "budget_assessed"}
            )
        )
