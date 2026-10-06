"""Cost failures remain distinct and safe at the protected HTTP boundary."""

import json
from typing import Literal

import pytest

from game_market_intel.api.bff_direct_research_http import _service_failure
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable


@pytest.mark.parametrize(
    "reason,status,code,expected",
    [
        ("unavailable", 503, "research_cost_unavailable", "could not verify"),
        ("busy", 409, "research_execution_busy", "Wait for it to finish"),
        ("recovery_required", 409, "research_cost_recovery_required", "must reconcile"),
        ("disabled", 503, "research_execution_paused", "execution is paused"),
    ],
)
def test_precise_failure_at_http_boundary(
    reason: Literal["unavailable", "busy", "recovery_required", "disabled"],
    status: int,
    code: str,
    expected: str,
) -> None:
    response = _service_failure(ResearchCostUnavailable(reason), operation="available")
    assert response.status_code == status
    envelope = json.loads(bytes(response.body))
    assert envelope["data"] is None and envelope["warnings"] == []
    assert len(envelope["errors"]) == 1
    assert envelope["errors"][0]["code"] == code
    assert expected in envelope["errors"][0]["message"]
    assert "No new model request" not in envelope["errors"][0]["message"]
