"""Replay the settled extraction handoff with anonymized input and fixed clocks."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.daily_product_usage import (
    ProductAttempt,
    ProductExecutionBinding,
)
from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.research_reports.execution_wait_budget import (
    require_product_execution_budget,
)
from game_market_intel.research_reports.joint_contract import JointResultInvalid
from game_market_intel.research_reports.joint_synthesis import (
    JointExtractionContent,
    _bound_extraction,
)
from game_market_intel.research_reports.model_execution import ModelRequestBinding
from game_market_intel.research_reports.model_queue import ModelQueueUnavailable
from game_market_intel.research_reports.root_wait_budget import RootExecutionWindow
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)

if TYPE_CHECKING:
    from test_automatic_official_web_planning import product
    from test_automatic_research_planning import compile
    from test_commercial_product_phases import checkpoint
    from test_joint_result_cost import WireModel
    from test_phase_execution_budget import authorization
    from test_root_role_wait import prepare
    from test_strategy_wait_planning import policy
else:
    from tests.unit.test_automatic_official_web_planning import product
    from tests.unit.test_automatic_research_planning import compile
    from tests.unit.test_commercial_product_phases import checkpoint
    from tests.unit.test_joint_result_cost import WireModel
    from tests.unit.test_phase_execution_budget import authorization
    from tests.unit.test_root_role_wait import prepare
    from tests.unit.test_strategy_wait_planning import policy


def test_anonymized_terminal_extraction_validates_against_its_candidate_sets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ids = tuple(f"fact-{n:012x}" for n in range(39))
    bands = {"high": ids[28:33], "low": ids[33:37]}
    omitted = {10, 14, 16, 17, 22, 31, 32, 36}
    choices = {
        band: {
            f"excerpt_{i}": {"fact_id": key, "cite_in_opinion": False}
            for i, key in enumerate(keys[:3], 1)
        }
        for band, keys in bands.items()
    }
    selected = {key: i not in omitted for i, key in enumerate(ids)}
    wire = {
        "selected_fact_ids": selected,
        "critic_selection": {**choices, "opinion": None},
    }
    shape = _bound_extraction(ids, bands)
    client, _, _, _ = prepare(monkeypatch, (1, 1))
    envelope = WireModel("none", "extraction").create(
        text={"format": {"name": "JointExtractionContent"}}
    )
    text_part = envelope["output"][0]["content"][0]
    text_part["text"] = json.dumps(wire)
    result = client._parse_settled_result(envelope, shape).output_parsed
    assert isinstance(result, JointExtractionContent)
    assert client.last_boundary == "extraction_schema_accepted"
    assert len(result.selected_fact_ids) == 31
    assert result.critic_selection.high == bands["high"][:3]
    assert result.critic_selection.low == bands["low"][:3]
    assert result.critic_selection.opinion_fact_ids == ()
    selected.pop(ids[0])
    text_part["text"] = json.dumps(wire)
    with pytest.raises(JointResultInvalid):
        client._parse_settled_result(envelope, shape)
    assert client.last_boundary == "extraction_schema_validation"


def handoff() -> tuple[
    ProductAttempt, ProductJobCheckpoint, RootExecutionWindow, datetime
]:
    candidate = policy(3, selected=True, ongoing=True).model_dump()
    candidate["root_wait"] = "root-role-wait-v1"
    plan = compile(UniformResearchPolicy.model_validate(candidate), translate=True)
    checked = checkpoint(plan, prefix=1)
    assert checked.current is not None and checked.current.phase == "research"
    phase_start = checked.current.started_at
    started = phase_start + timedelta(seconds=1, microseconds=86753)
    settled = phase_start + timedelta(seconds=482, microseconds=540232)
    operation = UUID(int=16)
    window = RootExecutionWindow(
        profile="root-role-wait-v1",
        owner_user_id=plan.owner_user_id,
        operation_id=operation,
        request_id=plan.attempt_id,
        request_sha256=plan.request_sha256,
        plan_sha256=plan.sha256,
        started_at=started,
        deadline_at=started + timedelta(seconds=1110),
    )
    extraction = ProductExecutionBinding(
        kind="research",
        request=ModelRequestBinding(
            operation_id=operation,
            stage="extraction",
            model="model",
            request_sha256="a" * 64,
        ),
    )
    value = product(plan).claim_bound(extraction, started)
    value = value.confirm_invocation(extraction, started).settle(
        "extraction", 7, settled
    )
    return value, checked, window, settled


def test_settled_extraction_does_not_need_a_second_full_operation() -> None:
    attempt, checked, window, now = handoff()
    assert checked.current is not None
    assert int((window.deadline_at - now).total_seconds()) == 628
    assert int((checked.current.deadline_at - now).total_seconds()) == 987
    proof = authorization(checked)
    # A fresh root still cannot start late.
    with pytest.raises(ModelQueueUnavailable):
        require_product_execution_budget(
            attempt, "research", now, proof, checkpoint=checked
        )
    require_product_execution_budget(
        attempt, "research", now, proof, checkpoint=checked, synthesis_window=window
    )


@pytest.mark.parametrize(
    "bad",
    [
        "owner",
        "operation",
        "request",
        "hash",
        "plan",
        "early",
        "late",
        "session",
        "phase",
        "unsettled",
        "already_claimed",
    ],
)
def test_continuation_requires_original_authority_and_remaining_time(bad: str) -> None:
    attempt, checked, window, now = handoff()
    assert checked.current is not None
    proof = authorization(checked)
    if bad in {"owner", "operation", "request"}:
        key = {
            "owner": "owner_user_id",
            "operation": "operation_id",
            "request": "request_id",
        }[bad]
        window = window.model_copy(update={key: UUID(int=99)})
    elif bad in {"hash", "plan"}:
        key = "plan_sha256" if bad == "plan" else "request_sha256"
        window = window.model_copy(update={key: "c" * 64})
    elif bad == "early":
        now = window.started_at - timedelta(microseconds=1)
    elif bad == "late":
        now = window.deadline_at - timedelta(seconds=330) + timedelta(microseconds=1)
    elif bad == "session":
        proof = replace(
            proof, idle_deadline=checked.current.deadline_at - timedelta(seconds=1)
        )
    elif bad == "phase":
        start = checked.current.deadline_at - timedelta(seconds=1139)
        window = window.model_copy(
            update=dict(started_at=start, deadline_at=start + timedelta(seconds=1110))
        )
    elif bad == "unsettled":
        item = attempt.stages[0].model_copy(
            update=dict(state="dispatched", settled_at=None, actual_units=None)
        )
        attempt = attempt.model_copy(update=dict(stages=(item, *attempt.stages[1:])))
    else:
        prior = attempt.stages[0].execution
        assert prior is not None
        attempt = attempt.claim_bound(
            ProductExecutionBinding(
                kind="research",
                request=prior.request.model_copy(update=dict(stage="synthesis")),
            ),
            now,
        )
    with pytest.raises((ModelQueueUnavailable, SessionAuthorizationRequired)):
        require_product_execution_budget(
            attempt, "research", now, proof, checkpoint=checked, synthesis_window=window
        )
