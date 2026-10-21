"""Queue holds preserve fee risk without counting waiting as invocation."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.daily_product_usage import (
    DailyUsage,
    DailyWindow,
    ProductAttempt,
)
from game_market_intel.product_job_commands import (
    ReportJobCommand,
    StoredProductCommand,
)
from game_market_intel.product_job_quotes import (
    PendingProductHold,
    ProductJobQuote,
    usage_with_pending,
)
from game_market_intel.product_policy import AccountProductPolicy
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
    compile_research_plan,
)
from game_market_intel.research_reports.competition_product_budget import (
    CompetitionProductBudget,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext

if TYPE_CHECKING:
    from test_automatic_research_planning import compile, policy
    from test_daily_product_usage import LIMITS, OWNER, attempt, usage
    from test_joint_game_evidence import manifest, proof, scope
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_research_planning import compile, policy
    from tests.unit.test_daily_product_usage import LIMITS, OWNER, attempt, usage
    from tests.unit.test_joint_game_evidence import manifest, proof, scope
    from tests.unit.test_strategy_core import NOW


def test_dispatch_recompiles_time_but_cannot_change_quote_or_source_deadlines() -> None:
    candidate = compile(policy(), translate=True)
    quote = ProductJobQuote.automatic(candidate)
    later = candidate.created_at + timedelta(minutes=20)
    execution = AutomaticResearchPlan.model_validate(
        {
            **candidate.model_dump(),
            "created_at": later,
            "model_plan": candidate.policy.model_plan(candidate.owner_user_id, later),
        }
    )
    quote.require_same_plan(ProductJobQuote.automatic(execution))
    assert execution.created_at == later
    assert execution.deadline_at - execution.created_at == (
        candidate.deadline_at - candidate.created_at
    )
    assert execution.policy == candidate.policy
    assert execution.policy.expires_at == NOW + timedelta(hours=2)
    assert quote.quoted_at == NOW
    assert quote.risk_units == candidate.reserved_usd_nano
    # The old candidate has not been mutated or lengthened.
    assert candidate.created_at == NOW
    assert execution.sha256 != candidate.sha256


@pytest.mark.parametrize(
    "change",
    [
        {"owner_user_id": UUID(int=3)},
        {"request_id": UUID(int=4)},
        {"request_sha256": "b" * 64},
        {"selected_object_sha256": "c" * 64},
        {"policy_revision": 2},
        {"policy_sha256": "d" * 64},
        {"execution_seconds": 3600},
        {"quoted_at": NOW - timedelta(seconds=1)},
    ],
)
def test_new_plan_cannot_silently_change_accepted_binding(
    change: dict[str, object],
) -> None:
    quote = ProductJobQuote.automatic(compile(policy()))
    changed = ProductJobQuote.model_validate({**quote.model_dump(), **change})
    with pytest.raises(ValueError, match="differs from its admission quote"):
        quote.require_same_plan(changed)


def pending(kind: str = "report", *, seed: int = 88) -> PendingProductHold:
    return PendingProductHold.model_validate(
        {
            "owner_user_id": OWNER,
            "request_id": UUID(int=seed),
            "window": attempt().window,
            "kind": kind,
            "risk_units": 300,
        }
    )


def test_waiting_reserves_quota_without_counting_paid_attempt_or_success() -> None:
    actual = usage()
    held = usage_with_pending(actual, (pending(), pending("translation", seed=89)))
    assert held.reserved_reports == 1
    assert held.reserved_attempts == 2
    assert held.held_units == 600
    assert held.paid_attempts == held.successful_reports == held.spent_units == 0
    assert actual == usage()
    # Confirmed cancellation removes only the queue hold.
    assert usage_with_pending(actual, ()) == actual


def test_unresolved_fee_survives_queue_release() -> None:
    prior = attempt().dispatch("extraction", attempt().created_at)
    prior = prior.fail_after_fencing(prior.created_at + timedelta(seconds=1))
    actual = usage(prior)
    combined = usage_with_pending(actual, (pending(),))
    assert combined.paid_attempts == actual.paid_attempts == 1
    assert combined.spent_units == actual.spent_units
    assert combined.held_units == actual.held_units + 300
    assert usage_with_pending(actual, ()) == actual
    assert actual.held_units > 0


def test_pending_holds_use_existing_ordinary_and_designated_policy_rules() -> None:
    actual = usage()
    holds = tuple(pending(seed=100 + index) for index in range(3))
    combined = usage_with_pending(actual, holds)
    ordinary = AccountProductPolicy(OWNER, False)
    designated = AccountProductPolicy(OWNER, True)
    assert actual.refusal(ordinary, LIMITS, attempt(seed=9)) is None
    assert combined.refusal(ordinary, LIMITS, attempt(seed=9)) == "daily_risk"
    assert combined.refusal(designated, LIMITS, attempt(seed=9)) is None
    assert combined.paid_attempts == 0


def test_midnight_requires_new_day_admission_without_moving_old_usage() -> None:
    hold = pending()
    next_window = DailyWindow.containing(hold.window.resets_at)
    next_usage = DailyUsage.from_attempts(OWNER, next_window, ())
    assert usage_with_pending(next_usage, (hold,)) == next_usage
    assert hold.window != next_window
    assert usage_with_pending(usage(), (hold,)).held_units == 300


@pytest.mark.parametrize("foreign", [False, True])
def test_pending_accounting_rejects_duplicate_or_foreign_owner(foreign: bool) -> None:
    hold = pending()
    others = (
        (hold.model_copy(update={"owner_user_id": UUID(int=999)}),)
        if foreign
        else (hold, hold)
    )
    with pytest.raises(ValueError, match="foreign or duplicate"):
        usage_with_pending(usage(), holds=others)


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("changed", ["subject", "language", "expired"])
def test_queued_command_matches_selected_identity_and_language(
    changed: str, language: str
) -> None:
    stored = StoredProductCommand(
        command=ReportJobCommand(
            identity=manifest(scope(("igdb", "steam_store"))).model_copy(
                update=dict(verified_at=NOW, expires_at=NOW + timedelta(hours=1))
            ),
            report_language=None,
        )
    )
    assert isinstance(stored.command, ReportJobCommand)
    session = BusinessSessionAuthorization(
        proof().owner, UUID(int=77), b"a" * 32, NOW + timedelta(hours=2)
    )
    base_plan = compile(policy())
    bound = compile_research_plan(
        base_plan.policy,
        ProductExecutionContext(proof().owner, UUID(int=42), "b" * 64),
        stored.command.identity.scope.research_object,
        base_plan.root_cost,
        translation_cost=None,
        authorization=session,
        now=NOW,
    )
    quote = ProductJobQuote.automatic(bound)
    now = bound.created_at
    quote.require_command(stored, now)
    if changed == "expired":
        with pytest.raises(RuntimeError):
            quote.require_command(stored, stored.command.identity.expires_at)
        return
    altered = quote.model_copy(update={"selected_object_sha256": "f" * 64})
    if changed == "language":
        altered = quote
        stored = StoredProductCommand(
            command=stored.command.model_copy(update={"report_language": language})
        )
    with pytest.raises(ValueError, match="subject or language"):
        altered.require_command(stored, now)


def test_collection_quote_keeps_exact_catalog_inventory_and_deadline() -> None:
    budget = CompetitionProductBudget(authority_revision=4, profiles=4, histories=1)
    stages = compile(policy()).stages[2:4]
    candidate = ProductAttempt.model_validate(
        attempt(kind="strategy").model_dump()
        | dict(stages=stages, execution_budget=budget)
    )
    quote = ProductJobQuote.extension(candidate)
    assert quote.collection_budget == budget
    assert quote.execution_seconds == budget.lease_seconds("strategy")
    for change in (
        dict(collection_budget=None),
        dict(execution_seconds=quote.execution_seconds + 1),
        dict(collection_budget=budget.model_copy(update={"profiles": 3})),
    ):
        with pytest.raises(ValueError):
            ProductJobQuote.model_validate(quote.model_dump() | change)
