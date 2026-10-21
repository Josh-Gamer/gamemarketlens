"""Automatic source budget receipts and exact repository acknowledgements."""

from __future__ import annotations

import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock, patch
from uuid import UUID

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from game_market_intel.research_reports.automatic_collection_run import (
    AutomaticCollectionRun,
    parse_collection_run,
)
from game_market_intel.research_reports.automatic_strategy_inputs import prepare_target
from game_market_intel.research_reports.collection_receipt import CollectionReceipt
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.storage.postgresql.automatic_collection import register_target
from game_market_intel.storage.postgresql.automatic_collection_install import (
    command_body,
    registration_body,
    saved_read_body,
)
from game_market_intel.storage.postgresql.competition_collection_registration import (
    REGISTER,
)
from game_market_intel.storage.postgresql.competition_collection_store import COMMAND
from game_market_intel.storage.postgresql.competition_product_deadline import (
    registration_body as product_registration,
)
from game_market_intel.storage.postgresql.competition_saved_read import READ
from tools.verification.strategy_fixtures import originals

if TYPE_CHECKING:
    from test_automatic_research_planning import compile, policy, target
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_research_planning import compile, policy, target
    from tests.unit.test_strategy_core import NOW


def receipt() -> AutomaticCollectionRun:
    execution = compile(policy())
    initial = target(execution)
    assert initial.plan
    return AutomaticCollectionRun(
        run_id=UUID(int=10),
        owner_user_id=execution.owner_user_id,
        report_id=initial.original_report_id,
        binding_sha256=initial.sha256,
        plan=initial.plan,
        state="collecting",
        collection_receipts=tuple(
            CollectionReceipt(call=call) for call in initial.plan.calls
        ),
        created_at=NOW,
        updated_at=NOW,
        deadline_at=NOW + timedelta(seconds=execution.budget.collection_seconds),
        closed_at=None,
        bundle_sha256=None,
        automatic_budget=execution.budget,
    )


def test_frozen_budget_does_not_relax_legacy_deadlines() -> None:
    current = receipt()
    assert len(current.plan.profiles) == 1
    assert current.automatic_budget.profiles == 4
    assert parse_collection_run(current.model_dump_json()) == current
    legacy = current.model_dump(mode="json", exclude={"automatic_budget"})
    with pytest.raises(ValidationError):
        parse_collection_run(json.dumps(legacy))
    legacy["deadline_at"] = (NOW + timedelta(seconds=246)).isoformat()
    fixed = parse_collection_run(json.dumps(legacy))
    assert type(fixed) is CompetitionCollectionRun
    assert "automatic_budget" not in fixed.model_dump()


@pytest.mark.parametrize(
    "change",
    [
        {"deadline_at": NOW + timedelta(seconds=589)},
        {"automatic_budget": None},
        {"automatic_budget": {"profiles": 0}},
        {"collection_receipts": ()},
    ],
)
def test_malformed_or_extended_automatic_receipts_fail(change: dict[str, Any]) -> None:
    value = receipt().model_dump()
    value.update(change)
    with pytest.raises(ValidationError):
        AutomaticCollectionRun.model_validate(value)


def test_repository_validates_acknowledgement_without_committing() -> None:
    execution = compile(policy())
    initial = target(execution)
    session = Mock(spec=Session)
    with patch(
        "game_market_intel.storage.postgresql.automatic_collection.risk_command",
        return_value=receipt().model_dump(mode="json"),
    ) as call:
        actual = register_target(
            session, prepare_target(execution, initial, originals(NOW)[0]), UUID(int=10)
        )
    assert actual == receipt()
    session.commit.assert_not_called()
    parameters = call.call_args.args[2]
    assert parameters["owner"] == execution.owner_user_id
    assert json.loads(parameters["binding"]) == initial.model_dump(mode="json")
    assert all(row["state"] == "reserved" for row in json.loads(parameters["receipts"]))


@pytest.mark.parametrize(
    "field,value", [("run_id", str(UUID(int=11))), ("binding_sha256", "b" * 64)]
)
def test_repository_rejects_different_acknowledgement(field: str, value: str) -> None:
    execution = compile(policy())
    changed = receipt().model_dump(mode="json")
    changed[field] = value
    with (
        patch(
            "game_market_intel.storage.postgresql.automatic_collection.risk_command",
            return_value=changed,
        ),
        pytest.raises(ResearchCostUnavailable),
    ):
        register_target(
            Mock(spec=Session),
            prepare_target(execution, target(execution), originals(NOW)[0]),
            UUID(int=10),
        )


def test_acknowledgement_budget_hash_must_match_execution() -> None:
    execution = compile(policy())
    changed = receipt().model_dump(mode="json")
    changed["automatic_budget"]["plan_sha256"] = "b" * 64
    with (
        patch(
            "game_market_intel.storage.postgresql.automatic_collection.risk_command",
            return_value=changed,
        ),
        pytest.raises(ResearchCostUnavailable),
    ):
        register_target(
            Mock(spec=Session),
            prepare_target(execution, target(execution), originals(NOW)[0]),
            UUID(int=10),
        )


def test_candidate_definitions_require_exact_predecessors() -> None:
    assert "gmi.validate_automatic_product_state(parent.state)" in registration_body(
        product_registration(REGISTER)
    )
    assert "automatic_budget" in command_body(COMMAND)
    assert "automatic_budget" in saved_read_body(READ)
    with pytest.raises(ValueError):
        registration_body(REGISTER)
    with pytest.raises(ValueError):
        command_body(command_body(COMMAND))
