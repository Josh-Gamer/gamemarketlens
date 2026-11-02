"""Saved reading must bind the entire frozen budget, not only its plan hash."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Literal

import pytest

from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)

if TYPE_CHECKING:
    from test_commercial_read_snapshot import capture, read
else:
    from tests.unit.test_commercial_read_snapshot import capture, read


@pytest.mark.parametrize("channel", ["web", "pdf"])
@pytest.mark.parametrize("field", ["policy_revision", "profiles"])
def test_same_plan_hash_cannot_hide_a_changed_saved_budget(
    monkeypatch: pytest.MonkeyPatch,
    channel: Literal["web", "pdf"],
    field: str,
) -> None:
    raw, stored = capture(monkeypatch)
    budget = stored.attempt.execution_budget
    assert isinstance(budget, AutomaticProductBudget)
    data = budget.model_dump()
    data[field] += 1
    changed = type(budget).model_validate(data)
    assert changed.plan_sha256 == budget.plan_sha256
    attempt = type(stored.attempt).model_validate(
        {**stored.attempt.model_dump(), "execution_budget": changed}
    )
    with pytest.raises(ValueError, match="owned original"):
        read(raw, replace(stored, attempt=attempt), channel)
