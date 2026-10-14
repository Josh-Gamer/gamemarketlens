"""Original-only automatic evidence and acknowledgement boundaries."""

from __future__ import annotations

import hashlib
import json
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock, patch
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.automatic_strategy_inputs import (
    prepare_original,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.storage.postgresql.automatic_original import register_original
from tools.verification.strategy_fixtures import originals, request_for

if TYPE_CHECKING:
    from test_automatic_research_planning import compile, policy, target
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_research_planning import compile, policy, target
    from tests.unit.test_strategy_core import NOW


def selected_policy(**changes: Any) -> UniformResearchPolicy:
    return policy(
        profile_permission=None,
        history_permission=None,
        maximum_comparisons=0,
        source_charge=None,
        **changes,
    )


@pytest.mark.parametrize("game", [0, 2])
@pytest.mark.parametrize("owner", [1, 2, 900])
def test_eligible_owners_keep_one_or_multiple_substantive_sources(
    game: int, owner: int
) -> None:
    raw = originals(NOW)[game]
    execution = compile(selected_policy(), game=game, owner=owner)
    initial = target(execution, raw)
    result = prepare_original(
        execution, initial, request_for((raw,), NOW), raw, now=NOW
    )
    assert initial.plan is None
    assert len(result.bundle.scope.subjects) == 1
    assert any(row.model_allowed for row in result.bundle.evidence)
    assert len(result.original.report.source_records) == (2 if game == 0 else 1)
    assert "no fresh collection" in result.bundle.limitations[0]


def test_missing_auxiliary_binding_keeps_the_valid_original() -> None:
    shared = policy(profile_permission=None, maximum_comparisons=0)
    execution = compile(shared, game=2)
    raw = originals(NOW)[2]
    initial = target(execution, raw)
    prepared = prepare_original(
        execution, initial, request_for((raw,), NOW), raw, now=NOW
    )
    assert shared.history_permission is not None
    assert initial.plan is None
    assert initial.limitations == (
        "No independently bound target price-history product.",
    )
    assert initial.limitations[0] in prepared.bundle.limitations
    assert any(row.model_allowed for row in prepared.bundle.evidence)


def test_available_auxiliary_collection_cannot_be_silently_skipped() -> None:
    execution = compile(policy())
    raw = originals(NOW)[0]
    initial = target(execution)
    with pytest.raises(ValueError, match="frozen plan"):
        prepare_original(execution, initial, request_for((raw,), NOW), raw, now=NOW)


@pytest.mark.parametrize(
    "change",
    [
        {"history_days": 366},
        {"as_of": NOW - timedelta(seconds=1)},
        {"as_of": NOW + timedelta(seconds=1)},
    ],
)
def test_request_window_must_match(change: dict[str, Any]) -> None:
    execution = compile(selected_policy())
    raw = originals(NOW)[0]
    request = request_for((raw,), NOW).model_copy(update=change)
    with pytest.raises(ValueError):
        prepare_original(execution, target(execution), request, raw, now=NOW)


def test_no_eligible_evidence_refuses_before_registration_or_dispatch() -> None:
    base = selected_policy()
    grants = tuple(
        g.model_copy(update=dict(model_text=False, model_metrics=False))
        for g in base.source_grants
    )
    execution = compile(selected_policy(source_grants=grants))
    raw = originals(NOW)[0]
    with pytest.raises(ValueError, match="substantive evidence"):
        prepare_original(
            execution, target(execution), request_for((raw,), NOW), raw, now=NOW
        )


def test_identity_without_valid_original_facts_is_not_an_input() -> None:
    execution = compile(selected_policy())
    value = json.loads(originals(NOW)[0])
    value["report"]["structured_facts"] = []
    raw = json.dumps(value).encode()
    initial = target(execution).model_copy(
        update={"original_sha256": hashlib.sha256(raw).hexdigest()}
    )
    with pytest.raises(ValueError):
        prepare_original(execution, initial, request_for((raw,), NOW), raw, now=NOW)


@pytest.mark.parametrize("reply", ["correct", None, "b" * 64, {"outcome": "absent"}])
def test_register_checks_exact_acknowledgement_and_never_commits(reply: Any) -> None:
    execution = compile(selected_policy())
    raw = originals(NOW)[0]
    prepared = prepare_original(
        execution, target(execution), request_for((raw,), NOW), raw, now=NOW
    )
    session = Mock(spec=Session)
    answer = prepared.target.sha256 if reply == "correct" else reply
    with patch(
        "game_market_intel.storage.postgresql.automatic_original.risk_command",
        return_value=answer,
    ) as command:
        if reply == "correct":
            assert register_original(session, prepared, UUID(int=30)) == answer
        else:
            with pytest.raises(ResearchCostUnavailable):
                register_original(session, prepared, UUID(int=30))
    session.commit.assert_not_called()
    arguments = command.call_args.args[2]
    assert arguments["attempt"] == execution.attempt_id
    assert json.loads(arguments["bundle"]) == prepared.bundle.model_dump(mode="json")
