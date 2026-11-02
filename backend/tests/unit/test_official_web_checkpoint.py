"""Checkpoint binding conserves source risk and prior-version history."""

from collections.abc import Callable
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.product_job_phase import ProductJobPhaseInventory
from game_market_intel.product_job_quotes import ProductJobQuote
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.storage.postgresql import (
    commercial_product_definitions as commercial,
)
from game_market_intel.storage.postgresql import news_product_definitions as news
from game_market_intel.storage.postgresql import official_web_checkpoint_rules as web
from game_market_intel.storage.postgresql import product_job_phase_schema as schema
from game_market_intel.storage.postgresql import product_job_phase_start as start
from tools.verification.official_web_admission_postgresql import current_policy, sample

if TYPE_CHECKING:
    from test_automatic_official_web_planning import product
else:
    from tests.unit.test_automatic_official_web_planning import product

VALIDATE = commercial.TRANSFORMS[schema.VALIDATE_SIGNATURE](
    news.TRANSFORMS[schema.VALIDATE_SIGNATURE](schema.VALIDATE)
)
INITIALIZE = commercial.TRANSFORMS[start.SIGNATURE](start.INITIALIZE)
PREDECESSORS = (
    (schema.VALIDATE_SIGNATURE, web.validation, VALIDATE),
    (start.SIGNATURE, web.initialize, INITIALIZE),
)


def checkpoint(plan: AutomaticResearchPlan) -> ProductJobCheckpoint:
    quote = ProductJobQuote.automatic(plan)
    inventory = ProductJobPhaseInventory.automatic(plan)
    first = inventory.phases[0]
    return ProductJobCheckpoint.model_validate(
        dict(
            version={
                "automatic-research-plan-v5": "product-job-checkpoint-v1",
                "automatic-research-plan-v6": "product-job-checkpoint-v2",
                "automatic-research-plan-v7": "product-job-checkpoint-v3",
            }[plan.version],
            owner_user_id=plan.owner_user_id,
            request_id=plan.attempt_id,
            request_sha256=plan.request_sha256,
            quote_sha256=quote.sha256,
            plan_sha256=plan.sha256,
            execution_started_at=plan.created_at,
            execution_deadline=plan.deadline_at,
            inventory=inventory,
            completed=(),
            current=dict(
                phase=first.phase,
                started_at=plan.created_at,
                deadline_at=plan.created_at + timedelta(seconds=first.seconds),
            ),
        )
    )


@pytest.mark.parametrize("version", [7, 8, 9])
@pytest.mark.parametrize("translated", [False, True])
def test_initial_checkpoint_preserves_exact_plan_and_unresolved_source_risk(
    version: int, translated: bool
) -> None:
    policy = current_policy(comparisons=3, ongoing=True, included=True, version=version)
    plan, _, _ = sample(policy, translated=translated)
    attempt = product(plan)
    saved = checkpoint(plan)
    before = attempt.model_dump_json()
    saved.require_bound(
        ProductExecutionContext(
            plan.owner_user_id, plan.attempt_id, plan.request_sha256
        ),
        ProductJobQuote.automatic(plan),
        plan,
        attempt,
    )
    assert ProductJobCheckpoint.model_validate_json(saved.model_dump_json()) == saved
    assert attempt.model_dump_json() == before
    assert not saved.completed and attempt.result is None
    assert len(attempt.source_charges) == (2 if version == 9 else 0)
    assert all(row.receipt is None for row in attempt.source_charges)


@pytest.mark.parametrize(
    "change",
    [
        "version",
        "inventory",
        "deadline",
        "clock",
        "quote",
        "plan",
        "request",
        "source_risk",
    ],
)
def test_web_checkpoint_rejects_version_downgrade_or_changed_binding(
    change: str,
) -> None:
    plan, _, _ = sample(
        current_policy(comparisons=3, ongoing=True, included=False), translated=True
    )
    attempt = product(plan)
    data: dict[str, Any] = checkpoint(plan).model_dump()
    if change == "version":
        data["version"] = "product-job-checkpoint-v2"
    elif change == "inventory":
        data["inventory"]["version"] = "product-phase-inventory-v2"
    elif change == "deadline":
        data["execution_deadline"] += timedelta(seconds=1)
    elif change == "clock":
        data["current"]["started_at"] += timedelta(seconds=1)
        data["current"]["deadline_at"] += timedelta(seconds=1)
    elif change in {"quote", "plan", "request"}:
        data[f"{change}_sha256"] = "f" * 64
    else:
        budget = plan.budget.model_copy(update=dict(source_reservations=()))
        attempt = attempt.model_copy(update=dict(execution_budget=budget))
    with pytest.raises((ValueError, ValidationError)):
        value = ProductJobCheckpoint.model_validate(data)
        value.require_bound(
            ProductExecutionContext(
                plan.owner_user_id, plan.attempt_id, plan.request_sha256
            ),
            ProductJobQuote.automatic(plan),
            plan,
            attempt,
        )


@pytest.mark.parametrize(
    "signature,transform,previous", PREDECESSORS, ids=["validate", "initialize"]
)
def test_sql_successor_requires_exact_predecessor(
    signature: str, transform: Callable[[str], str], previous: str
) -> None:
    updated = transform(previous)
    assert signature and "product-job-checkpoint-v3" in updated
    with pytest.raises(ValueError):
        transform(updated)
    with pytest.raises(ValueError):
        transform("SELECT true")


def test_checkpoint_keeps_all_existing_saved_reference_checks() -> None:
    value = web.validation(VALIDATE)
    for owner in (
        "gmi.product_job_collection_reference",
        "gmi.product_job_news_reference",
        "gmi.product_job_strategy_reference",
        "gmi.product_job_translation_reference",
        "gmi.product_job_commercial_reference",
        "gmi.validate_official_web_product_sources",
        "Product checkpoint frozen fee inventory differs.",
        "Product checkpoint original bytes unavailable.",
    ):
        assert owner in value


def test_initialization_cannot_follow_registered_or_dispatched_source_work() -> None:
    value = web.initialize(INITIALIZE)
    replay, first = value.split("Checkpoint must precede web source work.", 1)
    assert "gmi.validate_product_job_checkpoint" in replay
    assert "gmi.official_web_collection_records" in replay
    assert "gmi.daily_product_operations" in first
    assert "gmi.require_product_job_lease(job,true)" in value
