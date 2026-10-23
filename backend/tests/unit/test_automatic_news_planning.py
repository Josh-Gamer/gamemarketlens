"""Combined C planning/accounting is offline preparation, not runtime adoption."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_usage import (
    DailyUsage,
    DailyWindow,
    ProductAttempt,
    ProductExecutionBinding,
    VerifiedProductResult,
)
from game_market_intel.research_reports.automatic_product_budget import (
    AutomaticProductBudget,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import CostStage
from game_market_intel.research_reports.cost_provider import MODEL_OPERATION_SECONDS
from game_market_intel.research_reports.execution_wait_budget import (
    COMPLETION_SECONDS,
    QUEUE_WAIT_SECONDS,
    remaining_execution_seconds,
    require_product_execution_budget,
)
from game_market_intel.research_reports.model_execution import (
    ExecutionKind,
    ModelRequestBinding,
)
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable
from game_market_intel.research_reports.news_product_review import (
    NewsProductBudgetReview,
)
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.services.source_budgets import SOURCE_WAIT_SECONDS
from game_market_intel.sources.steam_news_source import NEWS_SECONDS

if TYPE_CHECKING:
    from test_automatic_research_planning import compile, context, policy
    from test_continuing_research_policy import compile_at, continuing
    from test_news_product_review import review
    from test_strategy_core import NOW
    from test_strategy_provider import plan as strategic
else:
    from tests.unit.test_automatic_research_planning import compile, context, policy
    from tests.unit.test_continuing_research_policy import compile_at, continuing
    from tests.unit.test_news_product_review import review
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_provider import plan as strategic


def news_policy(*, ongoing: bool = False, **changes: Any) -> UniformResearchPolicy:
    data = (continuing() if ongoing else policy()).model_dump()
    data.update(
        version="uniform-research-policy-v4",
        news={
            "permission": {
                **data["profile_permission"],
                "model_metrics": False,
                "authorization_reference": "synthetic-news-text-use",
            },
            "cost": strategic().cost,
            "source_charge": "explicitly-included-no-incremental-charge",
            "feed_names": ("synthetic-news-feed",),
            "maximum_subjects": 4,
            "maximum_items": 20,
            "lookback_days": 30,
        },
    )
    data.update(changes)
    return UniformResearchPolicy.model_validate(data)


def attempt(plan: AutomaticResearchPlan) -> ProductAttempt:
    return ProductAttempt(
        owner_user_id=plan.owner_user_id,
        attempt_id=plan.attempt_id,
        request_sha256=plan.request_sha256,
        policy_version="synthetic-daily-v1",
        kind="report",
        window=DailyWindow.containing(plan.created_at),
        created_at=plan.created_at,
        execution_budget=plan.budget,
        stages=plan.stages,
    )


def usage(value: ProductAttempt) -> DailyUsage:
    return DailyUsage.from_attempts(value.owner_user_id, value.window, (value,))


def root_finished(value: ProductAttempt) -> ProductAttempt:
    for stage in ("extraction", "synthesis"):
        assert stage == "extraction" or stage == "synthesis"
        value = value.dispatch(stage, NOW).settle(stage, 1, NOW)
    return value.bind_original("report-000000000001", "b" * 64, NOW)


def binding(
    kind: ExecutionKind = "news",
    stage: CostStage = "extraction",
    operation: int = 900,
) -> ProductExecutionBinding:
    return ProductExecutionBinding(
        kind=kind,
        request=ModelRequestBinding(
            operation_id=UUID(int=operation),
            stage=stage,
            model="synthetic-model",
            request_sha256="c" * 64,
        ),
    )


@pytest.mark.parametrize("owner,game", [(1, 0), (2, 1), (3, 0), (100000, 1)])
@pytest.mark.parametrize("translate,calls", [(False, 6), (True, 7)])
def test_one_eligible_account_rule_derives_exact_combined_inventory(
    owner: int, game: int, translate: bool, calls: int
) -> None:
    value = compile(news_policy(), owner=owner, game=game, translate=translate)
    base = compile(policy(), owner=owner, game=game, translate=translate)
    assert value.version == "automatic-research-plan-v2"
    assert value.owner_user_id == UUID(int=owner)
    assert value.selected_object_sha256 == base.selected_object_sha256
    assert value.model_calls == calls
    assert value.reserved_usd_nano == base.reserved_usd_nano + 34816
    assert value.deadline_seconds == 3422
    assert value.policy.maximum_source_calls == 21
    assert base.policy.maximum_source_calls == 17
    assert value.budget.news_subjects == 4  # Part of the same source inventory.
    assert value.budget.plan_sha256 == value.sha256
    assert AutomaticResearchPlan.model_validate_json(value.model_dump_json()) == value
    current = attempt(value)
    assert current.expires_at == value.deadline_at
    assert usage(current).reserved_attempts == 1
    assert usage(current).held_units == value.reserved_usd_nano


@pytest.mark.parametrize("version", [4, 7])
def test_success_charges_all_internal_stages_as_one_product_attempt(
    version: int,
) -> None:
    plan = compile(
        news_policy(version=f"uniform-research-policy-v{version}"), translate=True
    )
    value = root_finished(attempt(plan))
    for stage in value.stages[2:]:
        value = value.dispatch(stage.stage, NOW).settle(stage.stage, 1, NOW)
    result = VerifiedProductResult(
        owner_user_id=value.owner_user_id,
        attempt_id=value.attempt_id,
        report_id="report-000000000001",
        content_sha256="b" * 64,
        verified_at=NOW,
    )
    value = value.complete(result, NOW)
    assert (usage(value).paid_attempts, usage(value).successful_reports) == (1, 1)
    assert (usage(value).held_units, usage(value).spent_units) == (0, 7)
    assert value.complete(result, NOW) == value
    with pytest.raises(ValueError):
        DailyUsage.from_attempts(UUID(int=2), value.window, (value,))


@pytest.mark.parametrize("version", [4, 7])
def test_claim_loss_holds_only_ambiguous_news_and_never_reopens_publication(
    version: int,
) -> None:
    value = root_finished(
        attempt(compile(news_policy(version=f"uniform-research-policy-v{version}")))
    )
    claimed = value.claim_bound(binding(), NOW)
    closed = claimed.fail_after_fencing(NOW + timedelta(seconds=1))
    assert [s.state for s in closed.stages] == [
        "settled",
        "settled",
        "unconfirmed",
        "cancelled",
        "cancelled",
        "cancelled",
    ]
    assert usage(closed).held_units == value.stages[2].reserved_units
    assert usage(closed).paid_attempts == 1
    assert usage(closed).successful_reports == 0
    assert closed.fail_after_fencing(NOW + timedelta(seconds=2)) == closed
    observed = closed.confirm_invocation(binding(), NOW + timedelta(seconds=2))
    settled = observed.reconcile("news_research", 2, NOW + timedelta(seconds=3))
    assert settled.closed_at == closed.closed_at
    assert settled.result is None
    assert (usage(settled).paid_attempts, usage(settled).spent_units) == (1, 4)
    assert settled.held_units == 0
    tomorrow = DailyUsage.from_attempts(
        value.owner_user_id, DailyWindow.containing(NOW + timedelta(days=1)), (closed,)
    )
    assert (tomorrow.paid_attempts, tomorrow.held_units) == (0, 0)
    assert closed.held_units > 0  # Original-day unresolved risk remains.
    with pytest.raises(ValueError):
        settled.claim_bound(binding(stage="synthesis"), NOW + timedelta(seconds=4))


def test_news_operation_does_not_substitute_strategy_or_change_mid_stage() -> None:
    value = root_finished(attempt(compile(news_policy())))
    with pytest.raises(ValueError):
        value.claim_bound(binding(kind="strategy"), NOW)
    claimed = value.claim_bound(binding(), NOW)
    with pytest.raises(ValueError):
        claimed.settle_bound("strategy", UUID(int=900), "extraction", 1, NOW)
    settled = claimed.settle_bound("news", UUID(int=900), "extraction", 1, NOW)
    assert settled.confirm_invocation(binding(), NOW) == settled
    with pytest.raises(ValueError, match="substitute"):
        settled.claim_bound(binding(stage="synthesis", operation=901), NOW)
    finished = settled.claim_bound(binding(stage="synthesis"), NOW).settle_bound(
        "news", UUID(int=900), "synthesis", 1, NOW
    )
    assert usage(finished).paid_attempts == 1
    with pytest.raises(ValueError):
        binding(stage="translation")


@pytest.mark.parametrize("ongoing", [False, True])
def test_source_and_session_must_cover_whole_combined_horizon(ongoing: bool) -> None:
    current = news_policy(ongoing=ongoing)
    plan = compile(current, session_seconds=3422)
    before = plan.model_dump_json()
    with pytest.raises(SessionAuthorizationRequired):
        compile(current, session_seconds=3421)
    data = current.model_dump()
    data["news"]["permission"]["expires_at"] = NOW + timedelta(seconds=3421)
    with pytest.raises(ValueError):
        compile(UniformResearchPolicy.model_validate(data))
    plan.require_bound(context(), current, NOW + timedelta(seconds=3421))
    with pytest.raises(ValueError):
        plan.require_bound(context(), current, plan.deadline_at)
    assert plan.model_dump_json() == before


def test_continuing_policy_has_no_internal_cutoff_and_preserves_external_expiry() -> (
    None
):
    current = news_policy(ongoing=True)
    later = NOW + timedelta(days=3650)
    plan = compile_at(current, later, owner=100000, game=1)
    assert current.expires_at is None
    assert current.news and current.news.permission.expires_at is None
    assert plan.deadline_at == later + timedelta(seconds=3422)
    data = current.model_dump()
    data["news"]["permission"]["expires_at"] = NOW + timedelta(hours=2)
    finite_source = UniformResearchPolicy.model_validate(data)
    compile(finite_source)
    with pytest.raises(ValueError):
        compile_at(finite_source, later)
    finite = news_policy(audience="acceptance", acceptance_owners=(UUID(int=1),))
    compile(finite)
    with pytest.raises(ValueError):
        compile(finite, owner=2)
    with pytest.raises(ValidationError):
        news_policy(
            ongoing=True, audience="acceptance", acceptance_owners=(UUID(int=1),)
        )


@pytest.mark.parametrize(
    "case",
    [
        "legacy",
        "no-news",
        "metrics",
        "no-text",
        "mixed-cost",
        "translation",
        "feeds",
        "subjects",
        "items",
        "unbounded-finite",
    ],
)
def test_version_and_purpose_mismatch_is_rejected(case: str) -> None:
    data = news_policy().model_dump()
    if case == "legacy":
        data["version"] = "uniform-research-policy-v1"
    elif case == "no-news":
        data["news"] = None
    elif case == "metrics":
        data["news"]["permission"]["model_metrics"] = True
    elif case == "no-text":
        data["news"]["permission"]["model_text"] = False
    elif case == "mixed-cost":
        data["news"]["permission"]["synthetic"] = False
    elif case == "translation":
        data["news"]["cost"]["translation_output"] = 128
    elif case == "feeds":
        data["news"]["feed_names"] = ("same", "same")
    elif case == "subjects":
        data["news"]["maximum_subjects"] = 5
    elif case == "items":
        data["news"]["maximum_items"] = 3
    else:
        data["news"]["permission"]["expires_at"] = None
    with pytest.raises(ValidationError):
        UniformResearchPolicy.model_validate(data)


@pytest.mark.parametrize(
    "case", ["old-plan", "old-budget", "missing-budget", "old-stages"]
)
def test_news_stages_require_exact_successor_plan_and_budget(case: str) -> None:
    plan = compile(news_policy())
    if case == "old-plan":
        with pytest.raises(ValidationError):
            AutomaticResearchPlan.model_validate(
                {**plan.model_dump(), "version": "automatic-research-plan-v1"}
            )
        return
    data = attempt(plan).model_dump()
    if case == "old-budget":
        data["execution_budget"] = compile(policy()).budget
    elif case == "missing-budget":
        data["execution_budget"] = None
    else:
        data["stages"] = compile(policy()).stages
    with pytest.raises(ValidationError):
        ProductAttempt.model_validate(data)


def test_news_budget_cannot_be_attached_to_a_legacy_version() -> None:
    data = compile(policy()).budget.model_dump()
    with pytest.raises(ValidationError):
        AutomaticProductBudget.model_validate({**data, "news_subjects": 4})
    with pytest.raises(ValidationError):
        AutomaticProductBudget.model_validate(
            {**data, "version": "automatic-product-v2"}
        )
    with pytest.raises(ValidationError):
        AutomaticProductBudget.model_validate(
            {**data, "version": "automatic-product-v2", "news_subjects": 5}
        )


def test_legacy_json_and_deadline_do_not_gain_news_fields() -> None:
    for current in (policy(), continuing()):
        plan = compile(current)
        assert "news" not in current.model_dump()
        assert "news_subjects" not in plan.budget.model_dump()
        assert plan.version == "automatic-research-plan-v1"
        assert plan.deadline_seconds == 2400
        assert plan.model_calls == 4


@pytest.mark.parametrize(
    "kind,seconds",
    [("research", 2040), ("news", 1410), ("strategy", 780), ("translation", 300)],
)
def test_news_queue_reserves_later_work_without_extending_session(
    kind: ExecutionKind, seconds: int
) -> None:
    value = attempt(compile(news_policy(), translate=True))
    assert remaining_execution_seconds(value, kind) == seconds
    proof = BusinessSessionAuthorization(
        value.owner_user_id, UUID(int=99), b"s" * 32, value.expires_at
    )
    boundary = value.expires_at - timedelta(seconds=seconds)
    require_product_execution_budget(value, kind, boundary, proof)
    with pytest.raises(ModelQueueUnavailable):
        require_product_execution_budget(
            value, kind, boundary + timedelta(microseconds=1), proof
        )


def test_candidate_budget_agrees_with_source_queue_and_model_owners() -> None:
    value = compile(news_policy(), translate=True)
    expected = 4 * (SOURCE_WAIT_SECONDS + NEWS_SECONDS) + QUEUE_WAIT_SECONDS
    expected += MODEL_OPERATION_SECONDS + COMPLETION_SECONDS
    assert value.budget.news_seconds == expected == 1022
    earlier_review = review()
    assert earlier_review.required_product_seconds == value.deadline_seconds
    assert earlier_review.reservation_usd_nano == value.reserved_usd_nano
    with pytest.raises(ValidationError):
        NewsProductBudgetReview.model_validate(
            {**earlier_review.model_dump(), "base": value}
        )
