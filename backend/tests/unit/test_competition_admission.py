"""Fixed-time admission boundaries; no SQL, source, model or session renewal."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
)
from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.research_reports.competition_admission import (
    competition_collection_window,
)
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable
from game_market_intel.storage.postgresql.strategy import PostgresqlStrategyRepository

if TYPE_CHECKING:
    from test_competition_accounting import Transactions
    from test_competition_collection_run import receipt
    from test_strategy_core import NOW
else:
    from tests.unit.test_competition_accounting import Transactions
    from tests.unit.test_competition_collection_run import receipt
    from tests.unit.test_strategy_core import NOW


def proof() -> BusinessSessionAuthorization:
    return BusinessSessionAuthorization(
        receipt().owner_user_id,
        UUID(int=908),
        b"x" * 32,
        NOW + timedelta(hours=4),
        V3,
        NOW + timedelta(hours=1),
    )


@pytest.mark.parametrize(("translation", "required"), [(False, 726), (True, 1356)])
def test_source_window_reserves_close_model_queue_and_required_translation(
    translation: bool,
    required: int,
) -> None:
    authorization = proof()
    window = competition_collection_window(
        receipt().plan,
        now=NOW,
        authorization=authorization,
        product_deadline=NOW + timedelta(seconds=required),
        translation_required=translation,
    )
    assert window.source_deadline_at == NOW + timedelta(seconds=216)
    assert window.collection_deadline_at == NOW + timedelta(seconds=246)
    assert window.required_product_deadline_at == NOW + timedelta(seconds=required)
    assert authorization == proof()


@pytest.mark.parametrize("translation", [False, True])
def test_not_enough_product_tail_refuses_before_any_collection(
    translation: bool,
) -> None:
    required = 1356 if translation else 726
    with pytest.raises(ModelQueueUnavailable, match="admission"):
        competition_collection_window(
            receipt().plan,
            now=NOW,
            authorization=proof(),
            product_deadline=NOW + timedelta(seconds=required - 1),
            translation_required=translation,
        )


@pytest.mark.parametrize(
    "fault", ["missing", "owner", "idle", "absolute", "missing_idle"]
)
def test_idle_absolute_and_owner_boundaries_cannot_be_extended(fault: str) -> None:
    original = proof()
    authorization: BusinessSessionAuthorization | None = original
    if fault == "missing":
        authorization = None
    elif fault == "owner":
        authorization = replace(original, owner=UUID(int=919))
    elif fault == "idle":
        authorization = replace(original, idle_deadline=NOW + timedelta(seconds=1355))
    elif fault == "absolute":
        authorization = replace(
            original,
            deadline=NOW + timedelta(seconds=1355),
            idle_deadline=NOW + timedelta(seconds=1355),
        )
    else:
        authorization = replace(original, idle_deadline=None)
    with pytest.raises(SessionAuthorizationRequired):
        competition_collection_window(
            receipt().plan,
            now=NOW,
            authorization=authorization,
            product_deadline=NOW + timedelta(hours=1),
            translation_required=True,
        )


@pytest.mark.parametrize("grant", ["profile", "history", "model"])
def test_permission_expiring_after_collection_but_before_models_refuses(
    grant: str,
) -> None:
    value = receipt().plan.model_dump(mode="json")
    expires = (NOW + timedelta(seconds=500)).isoformat()
    if grant == "profile":
        value["profiles"][0]["expires_at"] = expires
    elif grant == "history":
        value["histories"][0]["use"]["expires_at"] = expires
    else:
        value["model_plan"]["source_grants"][0]["expires_at"] = expires
    plan = CompetitionPlan.model_validate_json(json.dumps(value))
    with pytest.raises(ValueError, match="authority"):
        competition_collection_window(
            plan,
            now=NOW,
            authorization=proof(),
            product_deadline=NOW + timedelta(hours=1),
            translation_required=False,
        )


def test_time_spent_before_admission_is_not_replaced_by_a_fresh_product_lease() -> None:
    deadline = NOW + timedelta(seconds=726)
    with pytest.raises(ModelQueueUnavailable):
        competition_collection_window(
            receipt().plan,
            now=NOW + timedelta(seconds=1),
            authorization=proof(),
            product_deadline=deadline,
            translation_required=False,
        )
    assert deadline == NOW + timedelta(seconds=726)


def test_historical_plan_cannot_enter_source_accounting_or_sql() -> None:
    db = Transactions()
    value = db.current.plan.model_dump(mode="json")
    value.update(version="strategic-competition-plan-v1", deadline_seconds=300)
    old_plan = CompetitionPlan.model_validate_json(json.dumps(value))
    db.current = db.current.model_copy(update={"plan": old_plan})
    with pytest.raises(ResearchCostUnavailable):
        db.adapter()
    assert db.actions == []
    session = Mock()
    repository = PostgresqlStrategyRepository(session, db.current.owner_user_id, Mock())
    with pytest.raises(ResearchCostUnavailable):
        repository.collection_command(
            db.current.report_id,
            db.current.run_id,
            "inspect",
            binding=db.current.binding_sha256,
            plan=old_plan,
        )
    session.execute.assert_not_called()
