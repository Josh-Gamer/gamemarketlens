"""C quote phases are frozen scope; they never bypass current session gates."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)

if TYPE_CHECKING:
    from test_automatic_news_planning import news_policy
    from test_automatic_research_planning import compile, policy
else:
    from tests.unit.test_automatic_news_planning import news_policy
    from tests.unit.test_automatic_research_planning import compile, policy


def candidate(*, translate: bool = True) -> AutomaticResearchPlan:
    return compile(
        news_policy(version="uniform-research-policy-v7"), translate=translate
    )


@pytest.mark.parametrize("translate", [False, True])
def test_c_quote_freezes_whole_news_phase_and_preserves_unused_allowance(
    translate: bool,
) -> None:
    plan = candidate(translate=translate)
    quote = ProductJobQuote.automatic(plan)
    phases = quote.phase_inventory
    assert phases is not None
    assert quote.version == "product-job-quote-v2"
    expected = [
        ("research", 630),
        ("competition_collection", 588),
        ("news", 1022),
        ("strategy", 630),
    ]
    if translate:
        expected.append(("translation", 630))
    assert [(row.phase, row.seconds) for row in phases.phases] == expected
    assert phases.protected_headroom_seconds == (102 if translate else 732)
    assert quote.execution_seconds == phases.execution_seconds == 3602
    assert quote.risk_units == plan.reserved_usd_nano
    assert len(quote.stages) == (7 if translate else 6)
    raw = quote.model_dump_json()
    assert ProductJobQuote.model_validate_json(raw) == quote
    # Properties are not stored fields; the explicit phases and headroom are.
    assert "execution_seconds" not in phases.model_dump()
    assert len(quote.model_dump()["phase_inventory"]["phases"]) == len(expected)


def test_c_quote_can_rebase_issuance_but_not_phase_wait_or_headroom() -> None:
    plan = candidate()
    quote = ProductJobQuote.automatic(plan)
    later = plan.created_at + timedelta(minutes=10)
    issued = AutomaticResearchPlan.model_validate(
        {
            **plan.model_dump(),
            "created_at": later,
            "model_plan": plan.policy.model_plan(plan.owner_user_id, later),
        }
    )
    quote.require_same_plan(ProductJobQuote.automatic(issued))
    assert quote.phase_inventory is not None
    data = quote.model_dump()
    rows = list(data["phase_inventory"]["phases"])
    rows[0] = {**rows[0], "seconds": rows[0]["seconds"] + 1}
    data["phase_inventory"] = {
        **data["phase_inventory"],
        "phases": tuple(rows),
        "protected_headroom_seconds": quote.phase_inventory.protected_headroom_seconds
        - 1,
    }
    changed = ProductJobQuote.model_validate(data)
    with pytest.raises(ValueError, match="differs from its admission quote"):
        quote.require_same_plan(changed)
    assert quote.quoted_at == plan.created_at
    assert plan.deadline_seconds == issued.deadline_seconds


@pytest.mark.parametrize("with_news", [False, True])
def test_historical_quote_serialization_is_not_silently_versioned(
    with_news: bool,
) -> None:
    plan = compile(news_policy() if with_news else policy(), translate=True)
    quote = ProductJobQuote.automatic(plan)
    data = quote.model_dump(mode="json")
    assert "version" not in data
    assert "phase_inventory" not in data
    assert ProductJobQuote.model_validate_json(quote.model_dump_json()) == quote
    with pytest.raises(ValueError, match="explicit C successor"):
        ProductJobPhaseInventory.automatic(plan)


@pytest.mark.parametrize(
    "change",
    [
        {"version": None},
        {"phase_inventory": None},
        {"execution_seconds": 3601},
        {"version": "product-job-quote-v3"},
    ],
)
def test_c_quote_rejects_incomplete_or_mismatched_phase_binding(
    change: dict[str, Any],
) -> None:
    data = ProductJobQuote.automatic(candidate()).model_dump()
    with pytest.raises(ValidationError):
        ProductJobQuote.model_validate({**data, **change})


def test_phase_translation_must_match_paid_stage_inventory() -> None:
    quote = ProductJobQuote.automatic(candidate())
    without_language = ProductJobQuote.automatic(candidate(translate=False))
    with pytest.raises(ValidationError, match="phases differ"):
        ProductJobQuote.model_validate(
            {**quote.model_dump(), "phase_inventory": without_language.phase_inventory}
        )


@pytest.mark.parametrize("mode", ["reordered", "duplicate", "headroom", "limit"])
def test_phase_structure_rejects_skipped_order_duplicate_and_exhausted_headroom(
    mode: str,
) -> None:
    value = ProductJobPhaseInventory.automatic(candidate())
    data = value.model_dump()
    rows = list(data["phases"])
    if mode == "reordered":
        rows[0], rows[1] = rows[1], rows[0]
    elif mode == "duplicate":
        rows[2] = rows[1]
    elif mode == "headroom":
        data["protected_headroom_seconds"] = 59
    else:
        rows[0] = {**rows[0], "seconds": 14_400}
    with pytest.raises(ValidationError):
        ProductJobPhaseInventory.model_validate({**data, "phases": tuple(rows)})


@pytest.mark.parametrize("translate", [False, True])
@pytest.mark.parametrize("coverage", [629, 630, 3600])
def test_successor_requires_whole_first_phase_without_shortening_product(
    translate: bool,
    coverage: int,
) -> None:
    selected = news_policy(version="uniform-research-policy-v7")
    if coverage < 630:
        with pytest.raises(SessionAuthorizationRequired):
            compile(selected, translate=translate, session_seconds=coverage)
        return
    result = compile(selected, translate=translate, session_seconds=coverage)
    original = candidate(translate=translate)
    assert result == original
    assert result.deadline_seconds == 3602
    assert result.sha256 == original.sha256
    assert result.reserved_usd_nano == original.reserved_usd_nano


@pytest.mark.parametrize("with_news", [False, True])
def test_legacy_compiler_still_requires_whole_plan_coverage(with_news: bool) -> None:
    selected = news_policy() if with_news else policy()
    baseline = compile(selected)
    with pytest.raises(SessionAuthorizationRequired):
        compile(selected, session_seconds=baseline.deadline_seconds - 1)
    assert compile(selected, session_seconds=baseline.deadline_seconds) == baseline
