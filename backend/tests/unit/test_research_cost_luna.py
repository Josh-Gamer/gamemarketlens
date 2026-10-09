"""Luna contract regressions with synthetic inputs and no SDK construction."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING, Any, Literal
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.cost_policy import (
    LUNA_CONTEXT,
    LUNA_LONG_RATES,
    LUNA_MAX_INPUT,
    LUNA_MAX_OUTPUT,
    LUNA_MODEL,
    LUNA_PRICING,
    LUNA_SHORT_RATES,
    CostStage,
    ResearchCostPolicy,
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.cost_provider import CostBoundOpenAIClient
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAISelectedIgdbProfileFactExtractionContent as Schema,
)
from game_market_intel.research_reports.synthesis import ReportFactSelectionPlan
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    ResearchCostOperation,
)

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import SyntheticModel
    from test_research_cost_policy import response, synthetic_policy
    from test_research_cost_provider import request
else:
    from tests.unit.test_bff_direct_research_runtime import SyntheticModel
    from tests.unit.test_research_cost_policy import response, synthetic_policy
    from tests.unit.test_research_cost_provider import request

OWNER = UUID(int=9876)


def luna_policy(**changes: Any) -> ResearchCostPolicy:
    """Published prices plus fictional task limits; no activation defaults."""
    values = synthetic_policy().model_dump()
    values.update(
        version="task-luna-v1",
        model=LUNA_MODEL,
        synthetic=False,
        settlement=LUNA_PRICING,
        input_ceiling=LUNA_CONTEXT,
        input_rate=250,
        cached_input_rate=20,
        output_rate=750,
        extraction_output=4096,
        synthesis_output=8192,
    )
    values.update(changes)
    return ResearchCostPolicy.model_validate(values)


def luna_response(
    incoming: int = 100,
    outgoing: int = 20,
    cached: int = 10,
    written: int = 30,
    reasoning: int = 12,
) -> dict[str, Any]:
    raw = response()
    raw["model"] = LUNA_MODEL
    raw["usage"] = {
        "input_tokens": incoming,
        "output_tokens": outgoing,
        "total_tokens": incoming + outgoing,
        "input_tokens_details": {
            "cached_tokens": cached,
            "cache_write_tokens": written,
        },
        "output_tokens_details": {"reasoning_tokens": reasoning},
    }
    return raw


def luna_model() -> SyntheticModel:
    model = SyntheticModel()
    model.costs.policy = luna_policy()
    model.costs.limit = 100_000_000_000
    create = model.create

    def observed(**kwargs: Any) -> dict[str, Any]:
        raw = create(**kwargs)
        raw["usage"] = luna_response()["usage"]
        return raw

    model.create = observed  # type: ignore[method-assign]
    return model


def invoke_luna(
    client: CostBoundOpenAIClient, stage: CostStage = "extraction"
) -> object:
    return client.parse(
        model=LUNA_MODEL,
        instructions="synthetic task only",
        input='header\n{"sources":[],"primary_candidates":[{"fact_id":"fact-0123456789ab"}]}\nfooter',
        text_format=Schema if stage == "extraction" else ReportFactSelectionPlan,
        store=False,
    )


def test_luna_real_policy_and_exact_price_conversion() -> None:
    policy = luna_policy()
    policy.check_execution()
    assert not policy.synthetic
    assert policy.model == "gpt-6-luna"
    assert LUNA_CONTEXT == 1_050_000
    assert LUNA_MAX_INPUT == 922_000 and LUNA_MAX_OUTPUT == 128_000
    for dollars, nano in zip(
        ("0.10", "0.01", "0.125", "0.50", "0.20", "0.02", "0.25", "0.75"),
        (*LUNA_SHORT_RATES, *LUNA_LONG_RATES),
        strict=True,
    ):
        assert Decimal(dollars) * 1_000_000_000 / 1_000_000 == nano
    assert policy.reserve("extraction") == 262_500_000 + 4096 * 750
    assert policy.reserve("synthesis") == 262_500_000 + 8192 * 750
    assert policy.usage_cost("extraction", luna_response()) == 19_850


@pytest.mark.parametrize(
    "changes",
    [
        {"model": "gpt-4.1-mini"},
        {"model": "gpt-4.1-mini-2025-04-14"},
        {"model": "gpt-5.6-sol"},
        {"model": "gpt-5.6-terra"},
        {"model": "gpt-6-astra"},
        {"model": "gpt-5.6-luna-2026-09-14"},
        {"settlement": None},
        {"settlement": "future"},
        {"input_ceiling": 1_047_576},
        {"input_rate": 400},
        {"output_rate": 1200},
        {"cached_input_rate": 40},
        {"extraction_output": 128_000},
    ],
)
def test_no_other_real_model_or_unsafe_reserve(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        luna_policy(**changes)


@pytest.mark.parametrize("stage", ["extraction", "synthesis"])
@pytest.mark.parametrize("incoming", [0, 100, 271_999, 272_000, 272_001, 922_000])
@pytest.mark.parametrize("category", ["ordinary", "read", "write", "mixed"])
def test_whole_context_pricing_and_reservation_bound(
    stage: CostStage, incoming: int, category: str
) -> None:
    policy = luna_policy()
    outgoing = policy.output_limit(stage)
    cached = (
        incoming if category == "read" else incoming // 3 if category == "mixed" else 0
    )
    written = (
        incoming if category == "write" else incoming // 3 if category == "mixed" else 0
    )
    raw = luna_response(incoming, outgoing, cached, written, outgoing)
    rates = (200, 20, 250, 750) if incoming > 272_000 else (100, 10, 125, 500)
    expected = (
        (incoming - cached - written) * rates[0]
        + cached * rates[1]
        + written * rates[2]
        + outgoing * rates[3]
    )
    assert policy.usage_cost(stage, raw) == expected
    assert expected <= policy.reserve(stage)


@pytest.mark.parametrize(
    "field",
    [
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "cached_tokens",
        "cache_write_tokens",
        "reasoning_tokens",
    ],
)
@pytest.mark.parametrize("value", [None, True, False, -1, 1.0, "1"])
def test_all_counts_require_actual_nonnegative_integers(
    field: str, value: object
) -> None:
    raw = luna_response()
    target = raw["usage"]
    if field in ("cached_tokens", "cache_write_tokens"):
        target = target["input_tokens_details"]
    elif field == "reasoning_tokens":
        target = target["output_tokens_details"]
    target[field] = value
    assert luna_policy().usage_cost("extraction", raw) is None


@pytest.mark.parametrize(
    "mutation",
    [
        "total",
        "input_limit",
        "output_limit",
        "reasoning_limit",
        "cache_sum",
        "missing_write",
        "missing_details",
        "new_input",
        "new_output",
        "new_usage",
        "wrong_model",
        "wrong_tier",
    ],
)
def test_contradictory_missing_and_unknown_usage(mutation: str) -> None:
    raw = luna_response()
    usage = raw["usage"]
    if mutation == "total":
        usage["total_tokens"] += 1
    elif mutation == "input_limit":
        usage["input_tokens"] = 922_001
        usage["total_tokens"] = 922_021
    elif mutation == "output_limit":
        usage["output_tokens"] = 4097
        usage["total_tokens"] = 4197
    elif mutation == "reasoning_limit":
        usage["output_tokens_details"]["reasoning_tokens"] = 21
    elif mutation == "cache_sum":
        usage["input_tokens_details"] = {"cached_tokens": 70, "cache_write_tokens": 31}
    elif mutation == "missing_write":
        del usage["input_tokens_details"]["cache_write_tokens"]
    elif mutation == "missing_details":
        usage["output_tokens_details"] = None
    elif mutation == "new_input":
        usage["input_tokens_details"]["new_billing"] = 0
    elif mutation == "new_output":
        usage["output_tokens_details"]["new_billing"] = 0
    elif mutation == "new_usage":
        usage["new_billing"] = 0
    elif mutation == "wrong_model":
        raw["model"] = "gpt-6-luna-unknown"
    else:
        raw["service_tier"] = "flex"
    assert luna_policy().usage_cost("extraction", raw) is None


def test_two_stage_requests_and_settlement_before_parsing() -> None:
    model = luna_model()
    operation = model.costs.reserve(OWNER, LUNA_MODEL)
    bounded = CostBoundOpenAIClient(model, model.costs, operation)
    assert invoke_luna(bounded) is not None
    assert invoke_luna(bounded, "synthesis") is not None
    assert model.costs.spent == 39_700
    assert [item["max_output_tokens"] for item in model.requests] == [4096, 8192]
    for item in model.requests:
        assert item["model"] == LUNA_MODEL
        assert item["reasoning"] == {"effort": "medium", "mode": "standard"}
        assert item["text"]["format"]["strict"] is True
        assert item["store"] is True
        assert item["stream"] is False and item["background"] is True
        assert item["tools"] == [] and item["tool_choice"] == "none"
    model.costs.close(operation)
    assert model.costs.held == 0


@pytest.mark.parametrize(
    "reasoning",
    [
        None,
        {},
        {"effort": "none", "mode": "standard"},
        {"effort": "medium", "mode": "pro"},
        {"effort": "medium", "mode": "standard", "extra": 1},
    ],
)
def test_reasoning_allowlist_is_exact(reasoning: object) -> None:
    value = request()
    value.update(model=LUNA_MODEL, max_output_tokens=4096, reasoning=reasoning)
    with pytest.raises(ResearchCostUnavailable):
        luna_policy().check_request("extraction", value)


def test_old_receipt_roundtrip_settlement_and_close_survive_execution_ban() -> None:
    policy = synthetic_policy(
        model="gpt-4.1-mini-2025-04-14", synthetic=False, input_ceiling=1_047_576
    )
    frozen = policy.model_dump(mode="json")
    assert "settlement" not in frozen
    assert ResearchCostPolicy.model_validate(frozen).model_dump(mode="json") == frozen
    raw = response()
    raw["model"] = policy.model
    assert policy.usage_cost("extraction", raw) == 420
    calls: list[str] = []

    class Uow:
        research_cost: Any

        def __init__(self) -> None:
            self.research_cost = self
            self.daily_products = self

        def lock_execution(self, *, required: bool) -> None:
            assert not required

        def __enter__(self) -> Uow:
            return self

        def __exit__(self, *args: Any) -> Literal[False]:
            return False

        def commit(self) -> None:
            pass

        def policy(self) -> ResearchCostPolicy:
            return policy

        def command(
            self, operation: object, action: str, **kwargs: Any
        ) -> dict[str, str]:
            calls.append(action)
            return {"outcome": {"settle": "settled", "close": "closed"}[action]}

    from typing import cast

    admission = ResearchCostAdmission(cast(Any, lambda owner: Uow()))
    operation = ResearchCostOperation(uuid4(), OWNER, policy)
    with pytest.raises(ResearchCostUnavailable):
        admission.reserve(OWNER, policy.model)
    with pytest.raises(ResearchCostUnavailable):
        admission.dispatch(operation, "extraction")
    with pytest.raises(ResearchCostUnavailable):
        CostBoundOpenAIClient(luna_model(), admission, operation)
    admission.settle(operation, "extraction", 420)
    admission.close(operation)
    assert calls == ["settle", "close"]


@pytest.mark.parametrize(
    "fault", ["incomplete", "refusal", "invalid_json", "invalid_schema"]
)
def test_unsuccessful_report_retains_confirmed_luna_cost(fault: str) -> None:
    model = luna_model()
    create = model.create

    def faulty(**kwargs: Any) -> dict[str, Any]:
        raw = create(**kwargs)
        if fault == "incomplete":
            raw["status"] = "incomplete"
        elif fault == "refusal":
            raw["output"][0]["content"] = [{"type": "refusal", "refusal": "synthetic"}]
        else:
            raw["output"][0]["content"][0]["text"] = (
                "{" if fault == "invalid_json" else "{}"
            )
        return raw

    model.create = faulty  # type: ignore[method-assign]
    operation = model.costs.reserve(OWNER, LUNA_MODEL)
    bounded = CostBoundOpenAIClient(model, model.costs, operation)
    if fault == "refusal":
        parsed = invoke_luna(bounded)
        assert getattr(parsed, "output_parsed") is None
    else:
        with pytest.raises(ResearchCostUncertain):
            invoke_luna(bounded)
    model.costs.close(operation)
    assert model.costs.spent == 19_850 and model.costs.held == 0
    assert len(model.requests) == 1
