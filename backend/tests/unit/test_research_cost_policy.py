"""Synthetic prices and usage; no OpenAI client, network, or account input."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.cost_policy import ResearchCostPolicy


def synthetic_policy(**changes: Any) -> ResearchCostPolicy:
    values = {
        "version": "synthetic-g18m-v1",
        "model": "synthetic-model",
        "currency": "USD",
        "unit": "usd_nano",
        "synthetic": True,
        "bound_method": "responses-full-context-v1",
        "input_ceiling": 4096,
        "extraction_output": 256,
        "synthesis_output": 512,
        "request_bytes": 1_048_576,
        "input_rate": 3,
        "cached_input_rate": 1,
        "output_rate": 7,
        "service_tier": "default",
        "source_policy": "existing-free-sources-v1",
    }
    values.update(changes)
    return ResearchCostPolicy.model_validate(values)


def response() -> dict[str, Any]:
    return {
        "model": "synthetic-model",
        "service_tier": "default",
        "status": "completed",
        "usage": {
            "input_tokens": 100,
            "output_tokens": 20,
            "total_tokens": 120,
            "input_tokens_details": {"cached_tokens": 10},
            "output_tokens_details": {"reasoning_tokens": 0},
        },
    }


@pytest.mark.parametrize(
    "changes",
    [
        {"model": "unknown-model"},
        {"model": "gpt-4.1-mini"},
        {"synthetic": False},
        {"currency": "EUR"},
        {"unit": "dollars"},
        {"input_ceiling": 100},
        {"input_ceiling": True},
        {"extraction_output": 0},
        {"synthesis_output": 513},
        {"input_rate": 0},
        {"input_rate": 0.25},
        {"cached_input_rate": 4},
        {"output_rate": -1},
        {"service_tier": "auto"},
        {"source_policy": "paid-source"},
        {"untrusted_owner": "owner"},
    ],
)
def test_invalid_policy_fails_closed(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        synthetic_policy(**changes)


def test_exact_integer_reservation_and_usage() -> None:
    policy = synthetic_policy()
    assert policy.reserve("extraction") == 4096 * 3 + 256 * 7
    assert policy.reserve("synthesis") == 4096 * 3 + 512 * 7
    assert policy.usage_cost("extraction", response()) == 90 * 3 + 10 + 20 * 7


@pytest.mark.parametrize("value", [None, True, -1, 1.5, "100", 4097])
def test_untrusted_input_usage_retains_reservation(value: object) -> None:
    raw = response()
    raw["usage"]["input_tokens"] = value
    assert synthetic_policy().usage_cost("extraction", raw) is None


@pytest.mark.parametrize(
    "field,value",
    [("model", "other"), ("service_tier", "priority"), ("usage", None)],
)
def test_wrong_response_binding_is_unknown(field: str, value: object) -> None:
    raw = response()
    raw[field] = value
    assert synthetic_policy().usage_cost("extraction", raw) is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("total_tokens", 121),
        ("output_tokens", 257),
        ("input_tokens_details", {"cached_tokens": 101}),
        ("input_tokens_details", {"cached_tokens": 10, "cache_write_tokens": 1}),
        ("input_tokens_details", {"cached_tokens": 10, "new_category": 1}),
        ("output_tokens_details", {"reasoning_tokens": 1}),
    ],
)
def test_inconsistent_or_uncovered_usage_is_unknown(field: str, value: object) -> None:
    raw = response()
    raw["usage"][field] = value
    assert synthetic_policy().usage_cost("extraction", raw) is None
