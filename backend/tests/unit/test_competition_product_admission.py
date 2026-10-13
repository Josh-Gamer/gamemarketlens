"""Server-selected B admission, stable replay and unchanged A/translation paths."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Literal
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from game_market_intel.daily_product_usage import ProductAttempt
from game_market_intel.research_reports.competition_budget import CompetitionBudget
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.competition_product_authority import (
    CompetitionProductAuthority,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.services.owned_product_request import ProductStart
from game_market_intel.storage.persistence_errors import PersistenceConflictError

if TYPE_CHECKING:
    from test_competition_transport import plan
    from test_owned_product_request import setup
    from test_report_collection_snapshot import original
    from test_strategy_core import NOW
    from test_strategy_provider import OWNER
else:
    from tests.unit.test_competition_transport import plan
    from tests.unit.test_owned_product_request import setup
    from tests.unit.test_report_collection_snapshot import original
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_provider import OWNER


def authority() -> CompetitionProductAuthority:
    value = plan().model_dump()
    # The legacy transport fixture grants only a short source window. A new
    # product must explicitly authorize its full lifetime, not inherit that
    # fixture's insufficient deadline.
    value["model_plan"]["expires_at"] = NOW + timedelta(hours=2)
    for grant in value["model_plan"]["source_grants"]:
        grant["expires_at"] = NOW + timedelta(hours=2)
    for use in (*value["profiles"], *(row["use"] for row in value["histories"])):
        use["expires_at"] = NOW + timedelta(hours=2)
        use["retention_until"] = NOW + timedelta(days=1)
    value.update(
        version="strategic-competition-plan-v2",
        deadline_seconds=CompetitionBudget(1, 1).strategy_seconds,
    )
    return CompetitionProductAuthority(
        revision=4, plan=CompetitionPlan.model_validate(value)
    )


def bind_original(unit: MagicMock) -> None:
    snapshot = original(OWNER)
    unit.automatic_reports.read_active_snapshot.return_value = snapshot

    def bind(*_args: object) -> ProductAttempt:
        reserved = unit.daily_products.reserve.call_args
        attempt: ProductAttempt = unit.daily_products.reserve.side_effect(
            *reserved.args, **reserved.kwargs
        ).attempt
        detail = snapshot.validate()
        return attempt.bind_original(detail.report.report_id, detail.json_sha256, NOW)

    unit.daily_products.bind_original.side_effect = bind


@pytest.mark.parametrize("language", [None, "en", "zh-CN", "zh-TW"])
def test_report_freezes_source_revision_before_commit(
    language: ReportLanguage | None,
) -> None:
    service, unit, context = setup(competition_enabled=True)
    selected = authority()
    unit.strategy.plan.return_value = selected.plan.model_plan
    unit.strategy.competition_plan.return_value = selected
    start = service.begin(context, language=language, strategy_enabled=True)
    assert start.competition_authority == selected and not start.replayed
    assert start.attempt.execution_budget == selected.budget
    assert start.attempt.expires_at == NOW + timedelta(minutes=35)
    assert start.attempt.stages[2].cost_policy == selected.plan.model_plan.cost
    assert start.attempt.stages[3].cost_policy == selected.plan.model_plan.cost
    assert tuple(s.stage for s in start.attempt.stages) == (
        "extraction",
        "synthesis",
        "strategic_synthesis",
        "strategic_review",
        *(("language",) if language is not None else ()),
    )
    calls = [str(call[0]) for call in unit.mock_calls]
    assert calls.index("daily_products.read") < calls.index("strategy.competition_plan")
    assert calls.index("strategy.competition_plan") < calls.index(
        "daily_products.reserve"
    )
    assert calls.index("daily_products.reserve") < calls.index("commit")
    unit.commit.assert_called_once()


@pytest.mark.parametrize("extension", [False, True])
def test_replay_keeps_original_budget_without_current_grants(extension: bool) -> None:
    service, unit, context = setup(competition_enabled=True)
    selected = authority()
    unit.strategy.plan.return_value = selected.plan.model_plan
    unit.strategy.competition_plan.return_value = selected
    bind_original(unit)
    report = original(OWNER).validate().report.report_id

    def begin() -> ProductStart:
        return (
            service.begin_extension(context, report, "strategy")
            if extension
            else service.begin(context, language=None, strategy_enabled=True)
        )

    first = begin()
    unit.reset_mock()
    unit.daily_products.read.return_value = first.attempt
    unit.strategy.competition_plan.side_effect = RuntimeError("Catalog was revoked.")
    replay = begin()
    assert replay.replayed and replay.attempt == first.attempt
    assert replay.competition_authority is None and replay.strategy_plan is None
    assert replay.attempt.execution_budget == selected.budget
    unit.strategy.competition_plan.assert_not_called()
    unit.strategy.plan.assert_not_called()
    unit.daily_products.reserve.assert_not_called()
    unit.commit.assert_not_called()


def test_strategy_extension_binds_budget_and_original_without_new_root() -> None:
    service, unit, context = setup(competition_enabled=True)
    selected = authority()
    unit.strategy.plan.return_value = selected.plan.model_plan
    unit.strategy.competition_plan.return_value = selected
    bind_original(unit)
    report = original(OWNER).validate().report.report_id
    start = service.begin_extension(context, report, "strategy")
    assert start.competition_authority == selected
    assert start.attempt.execution_budget == selected.budget
    assert start.attempt.expires_at == NOW + timedelta(minutes=14)
    assert start.attempt.original is not None
    assert start.attempt.original.report_id == report
    assert tuple(s.stage for s in start.attempt.stages) == (
        "strategic_synthesis",
        "strategic_review",
    )
    unit.research_cost.policy.assert_not_called()
    unit.commit.assert_called_once()


@pytest.mark.parametrize("condition", ["disabled", "no_strategy", "absent"])
def test_a_does_not_acquire_implicit_competition_authority(condition: str) -> None:
    service, unit, context = setup(competition_enabled=condition != "disabled")
    unit.strategy.competition_plan.return_value = None
    start = service.begin(
        context, language=None, strategy_enabled=condition != "no_strategy"
    )
    assert start.competition_authority is None
    assert start.attempt.execution_budget is None
    assert start.attempt.expires_at == NOW + timedelta(minutes=30)
    if condition != "absent":
        unit.strategy.competition_plan.assert_not_called()


def test_translation_keeps_its_deadline_without_source_authority() -> None:
    service, unit, context = setup(competition_enabled=True)
    unit.strategy.competition_plan.side_effect = RuntimeError("Not applicable")
    bind_original(unit)
    report = original(OWNER).validate().report.report_id
    start = service.begin_extension(context, report, "translation")
    assert start.competition_authority is None and start.strategy_plan is None
    assert start.attempt.execution_budget is None
    assert start.attempt.expires_at == NOW + timedelta(minutes=30)
    unit.strategy.plan.assert_not_called()
    unit.strategy.competition_plan.assert_not_called()


@pytest.mark.parametrize("failure", ["catalog", "reserve", "commit"])
def test_failure_never_returns_dispatch_authority(failure: str) -> None:
    service, unit, context = setup(competition_enabled=True)
    selected = authority()
    unit.strategy.plan.return_value = selected.plan.model_plan
    unit.strategy.competition_plan.return_value = selected
    if failure == "catalog":
        unit.strategy.competition_plan.side_effect = PersistenceConflictError()
    elif failure == "reserve":
        unit.daily_products.reserve.side_effect = PersistenceConflictError()
    else:
        unit.commit.side_effect = PersistenceConflictError()
    with pytest.raises(PersistenceConflictError):
        service.begin(context, language="en", strategy_enabled=True)
    if failure == "catalog":
        unit.daily_products.reserve.assert_not_called()
    if failure != "commit":
        unit.commit.assert_not_called()


@pytest.mark.parametrize("kind", ["report", "strategy"])
def test_authority_requires_full_future_use_and_exact_current_model_plan(
    kind: Literal["report", "strategy"],
) -> None:
    selected = authority()
    selected.require_current(OWNER, NOW, kind, selected.plan.model_plan)
    with pytest.raises(ValueError):
        selected.require_current(uuid4(), NOW, kind, selected.plan.model_plan)
    changed = selected.plan.model_plan.model_copy(
        update={"authorization_reference": "other"}
    )
    with pytest.raises(ValueError, match="differs"):
        selected.require_current(OWNER, NOW, kind, changed)
    deadline = min(
        selected.plan.model_plan.expires_at,
        *(row.expires_at for row in selected.plan.model_plan.source_grants),
        *(row.expires_at for row in selected.plan.profiles),
        *(row.use.expires_at for row in selected.plan.histories),
    )
    start = deadline - timedelta(seconds=selected.budget.lease_seconds(kind))
    with pytest.raises(ValueError, match="expires before"):
        selected.require_current(OWNER, start, kind, selected.plan.model_plan)


def test_historical_plan_is_parseable_but_cannot_authorize_new_budget() -> None:
    historical = CompetitionProductAuthority(revision=1, plan=plan())
    with pytest.raises(ValueError, match="differs"):
        historical.require_current(OWNER, NOW, "report", historical.plan.model_plan)
