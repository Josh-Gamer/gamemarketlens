"""Known default-cache usage settles; unsupported lifetime retains its risk."""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Any

import pytest

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.cost_policy import (
    LUNA_MODEL,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import CostBoundOpenAIClient
from game_market_intel.research_reports.model_recovery import (
    canonical_sha256,
    reviewed_usage,
)

if TYPE_CHECKING:
    from test_research_cost_luna import OWNER, invoke_luna, luna_model, luna_response
else:
    from tests.unit.test_research_cost_luna import (
        OWNER,
        invoke_luna,
        luna_model,
        luna_response,
    )


def with_lifetime(raw: dict[str, Any], split: object) -> dict[str, Any]:
    raw["usage"]["input_tokens_details"]["cache_write_tokens_details"] = split
    return raw


@pytest.mark.parametrize("incoming", [100, 272000, 272001, 922000])
@pytest.mark.parametrize("written", [0, 30])
def test_default_lifetime_keeps_exact_existing_cost(
    incoming: int, written: int
) -> None:
    policy = calibrated_cost_policy()
    raw = luna_response(incoming=incoming, written=written)
    expected = policy.usage_cost("extraction", raw)
    assert expected is not None
    frozen = policy.model_dump_json()
    with_lifetime(raw, {"ttl_30m_tokens": written, "ttl_12h_tokens": 0})
    assert policy.usage_cost("extraction", raw) == expected
    assert expected <= policy.reserve("extraction")
    assert policy.model_dump_json() == frozen


@pytest.mark.parametrize("status", ["completed", "incomplete", "failed", "cancelled"])
@pytest.mark.parametrize("incoming", [100, 272000, 272001])
def test_recovery_projects_validated_lifetime_without_losing_raw_identity(
    status: str, incoming: int
) -> None:
    policy = calibrated_cost_policy()
    raw = luna_response(incoming=incoming, written=30)
    raw["id"] = "resp_synthetic_cache_lifetime"
    raw["status"] = status
    expected_usage = copy.deepcopy(raw["usage"])
    expected_amount = policy.usage_cost("extraction", raw)
    with_lifetime(raw, {"ttl_30m_tokens": 30, "ttl_12h_tokens": 0})
    before = copy.deepcopy(raw)
    evidence = reviewed_usage(
        policy,
        "extraction",
        raw,
        request_sha256="a" * 64,
        binding_review_sha256="b" * 64,
    )
    assert evidence.usage == expected_usage
    assert evidence.amount_usd_nano == expected_amount
    assert evidence.response_sha256 == canonical_sha256(before)
    assert evidence.request_sha256 == "a" * 64
    assert evidence.binding_review_sha256 == "b" * 64
    assert evidence.policy_sha256 == canonical_sha256(policy.model_dump(mode="json"))
    assert evidence.status == status
    assert raw == before


@pytest.mark.parametrize(
    "split",
    [
        None,
        {},
        {"ttl_30m_tokens": 30},
        {"ttl_12h_tokens": 0},
        {"ttl_30m_tokens": 29, "ttl_12h_tokens": 0},
        {"ttl_30m_tokens": 29, "ttl_12h_tokens": 1},
        {"ttl_30m_tokens": 0, "ttl_12h_tokens": 30},
        {"ttl_30m_tokens": 30, "ttl_12h_tokens": False},
        {"ttl_30m_tokens": 30.0, "ttl_12h_tokens": 0},
        {"ttl_30m_tokens": "30", "ttl_12h_tokens": 0},
        {"ttl_30m_tokens": 31, "ttl_12h_tokens": -1},
        {"ttl_30m_tokens": 30, "ttl_12h_tokens": 0, "extra": 0},
        [30, 0],
    ],
)
def test_unproven_lifetime_is_not_zero_or_discounted(split: object) -> None:
    raw = with_lifetime(luna_response(), split)
    assert calibrated_cost_policy().usage_cost("extraction", raw) is None
    before = copy.deepcopy(raw)
    with pytest.raises(ResearchCostUnavailable):
        reviewed_usage(
            calibrated_cost_policy(),
            "extraction",
            raw,
            request_sha256="a" * 64,
            binding_review_sha256="b" * 64,
        )
    assert raw == before


def test_lifetime_does_not_replace_missing_total_write_count() -> None:
    raw = with_lifetime(luna_response(), {"ttl_30m_tokens": 30, "ttl_12h_tokens": 0})
    del raw["usage"]["input_tokens_details"]["cache_write_tokens"]
    assert calibrated_cost_policy().usage_cost("extraction", raw) is None


@pytest.mark.parametrize("outcome", ["complete", "incomplete", "unapproved_lifetime"])
def test_receipt_retains_actual_cost_or_unknown_risk_without_second_dispatch(
    outcome: str,
) -> None:
    model = luna_model()
    create = model.create

    def observed(**kwargs: Any) -> dict[str, Any]:
        raw = create(**kwargs)
        with_lifetime(raw, {"ttl_30m_tokens": 30, "ttl_12h_tokens": 0})
        if outcome == "incomplete":
            raw["status"] = "incomplete"
        elif outcome == "unapproved_lifetime":
            with_lifetime(raw, {"ttl_30m_tokens": 0, "ttl_12h_tokens": 30})
        return raw

    model.create = observed  # type: ignore[method-assign]
    operation = model.costs.reserve(OWNER, LUNA_MODEL)
    bounded = CostBoundOpenAIClient(model, model.costs, operation)
    if outcome == "complete":
        assert getattr(invoke_luna(bounded), "output_parsed") is not None
    else:
        with pytest.raises(ResearchCostUncertain):
            invoke_luna(bounded)
    model.costs.close(operation)
    _, states = model.costs.operations[operation.operation_id]
    if outcome == "unapproved_lifetime":
        assert model.costs.spent == 0
        assert model.costs.held == operation.policy.reserve("extraction")
        assert states["extraction"] == "dispatched"
    else:
        assert model.costs.spent == 19850 and model.costs.held == 0
        assert states["extraction"] == "settled"
    assert states["synthesis"] == "released" and len(model.requests) == 1
