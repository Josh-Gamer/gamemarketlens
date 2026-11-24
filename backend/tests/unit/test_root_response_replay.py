"""A replacement worker reads an existing response under the original role clock."""

from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import Mock
from uuid import UUID

import pytest

from game_market_intel.daily_product_usage import (
    DailyWindow,
    ProductAttempt,
    ProductExecutionBinding,
)
from game_market_intel.research_reports.automatic_model_recovery import (
    RecoveryCheck,
    RecoveryLease,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.cost_provider import ModelResponseWaitExpired
from game_market_intel.research_reports.model_execution import (
    ModelRequestBinding,
    bound_observation,
)
from game_market_intel.research_reports.root_provider import RootCostClient
from game_market_intel.research_reports.root_response_replay import RootResponseReplay
from game_market_intel.research_reports.root_wait_budget import (
    ROOT_OPERATION_SECONDS,
    RootExecutionWindow,
)

if TYPE_CHECKING:
    from test_automatic_model_recovery import Lookup, response
    from test_joint_result_cost import invoke
    from test_official_web_commercial_routing import web_target
    from test_root_role_wait import Delayed, Ledger, prepare
else:
    from tests.unit.test_automatic_model_recovery import Lookup, response
    from tests.unit.test_joint_result_cost import invoke
    from tests.unit.test_official_web_commercial_routing import web_target
    from tests.unit.test_root_role_wait import Delayed, Ledger, prepare


def evidence() -> tuple[
    RootExecutionWindow, RecoveryLease, dict[str, Any], ProductAttempt
]:
    fixture = web_target()
    attempt = fixture.attempt
    policy = fixture.execution.root_cost
    operation = UUID(int=190)
    start = attempt.created_at
    window = RootExecutionWindow(
        profile="root-role-wait-v1",
        owner_user_id=attempt.owner_user_id,
        request_id=attempt.attempt_id,
        request_sha256=attempt.request_sha256,
        plan_sha256=fixture.execution.sha256,
        operation_id=operation,
        started_at=start,
        deadline_at=start + timedelta(seconds=ROOT_OPERATION_SECONDS),
    )
    binding = ModelRequestBinding(
        operation_id=operation,
        stage="extraction",
        model=policy.model,
        request_sha256="a" * 64,
    )
    lease = RecoveryLease(
        lease_id=UUID(int=191),
        kind="research",
        binding=binding,
        policy=policy,
        response_id="resp_stored_extraction",
        attempt=1,
        deadline=window.deadline_at + timedelta(hours=1),
        expires_at=window.deadline_at,
    )
    raw = response()
    raw.update(
        id=lease.response_id,
        model=binding.model,
        metadata={
            "gml_operation_id": str(operation),
            "gml_stage": binding.stage,
            "gml_request_sha256": binding.request_sha256,
        },
    )
    claim = ProductExecutionBinding(kind="research", request=binding)
    sent = attempt.claim_bound(claim, start).confirm_invocation(claim, start)
    return window, lease, raw, sent


@pytest.mark.parametrize("stop", ["completed", "headroom", "lease", "revoked"])
def test_funded_replay_checks_each_get_and_preserves_synthesis_time(
    stop: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    window, lease, raw, sent = evidence()
    stamp = window.deadline_at - timedelta(seconds=332)
    amount = lease.policy.usage_cost("extraction", raw)
    assert amount is not None
    settled = sent.settle("extraction", amount, stamp)
    settle = Mock(return_value=settled)
    lookup = Mock()
    lookup.retrieve.side_effect = [dict(raw, status="queued"), raw]

    def advance(seconds: float) -> None:
        nonlocal stamp
        stamp += timedelta(seconds=seconds)

    # A renewed lease permits a second GET only before both deadlines.
    if stop != "headroom":
        stamp -= timedelta(seconds=8)
    monkeypatch.setattr(
        "game_market_intel.research_reports.root_response_replay.time.sleep", advance
    )
    if stop == "revoked":
        lease_check = Mock(side_effect=[lease.expires_at, ResearchCostUnavailable()])
    elif stop == "lease":
        lease_check = Mock(side_effect=[lease.expires_at, stamp])
    else:
        lease_check = Mock(return_value=lease.expires_at)
    replay = RootResponseReplay(
        window, (lease,), lookup, lambda: sent, settle, lease_check
    )
    if stop == "completed":
        assert (
            replay.read(
                lease.binding, lease.policy, clock=lambda: stamp, check=lambda: None
            )
            is raw
        )
        settle.assert_called_once()
        assert lookup.retrieve.call_count == 2
    else:
        with pytest.raises(ResearchCostUnavailable):
            replay.read(
                lease.binding, lease.policy, clock=lambda: stamp, check=lambda: None
            )
        settle.assert_not_called()
        assert lookup.retrieve.call_count == 1
    assert {call.args[0] for call in lookup.retrieve.call_args_list} == {
        lease.response_id
    }


def test_replay_reads_one_response_and_reuses_exact_settlement() -> None:
    window, lease, raw, sent = evidence()
    stamp = window.deadline_at - timedelta(seconds=85)
    amount = lease.policy.usage_cost("extraction", raw)
    assert amount is not None
    settled = sent.settle("extraction", amount, stamp)
    reconcile = Mock(return_value=settled)
    reader = Lookup(raw)
    replay = RootResponseReplay(window, (lease,), reader, lambda: sent, reconcile)
    assert (
        replay.read(
            lease.binding, lease.policy, clock=lambda: stamp, check=lambda: None
        )
        is raw
    )
    assert [c[0] for c in reader.calls] == [lease.response_id]
    reconcile.assert_called_once()
    assert (
        reconcile.call_args.args[1].evidence.amount_usd_nano
        == settled.stages[0].actual_units
    )
    assert not settled.successful_report and settled.original is None


@pytest.mark.parametrize("original_status", ["queued", "in_progress", "completed"])
def test_replacement_accepts_progress_but_rejects_changed_terminal_content(
    original_status: str,
) -> None:
    window, lease, raw, sent = evidence()
    stamp = window.deadline_at - timedelta(seconds=85)
    original = bound_observation(lease.binding, dict(raw, status=original_status))
    assert original is not None
    changed = dict(raw, output=[{"type": "message", "content": []}])
    lookup = Lookup(changed)
    amount = lease.policy.usage_cost("extraction", changed)
    assert amount is not None
    reconcile = Mock(return_value=sent.settle("extraction", amount, stamp))
    replay = RootResponseReplay(window, (lease,), lookup, lambda: sent, reconcile)
    if original.terminal:
        with pytest.raises(ResearchCostUnavailable):
            replay.read(
                lease.binding,
                lease.policy,
                clock=lambda: stamp,
                check=lambda: None,
                observed=original,
            )
        reconcile.assert_not_called()
    else:
        assert (
            replay.read(
                lease.binding,
                lease.policy,
                clock=lambda: stamp,
                check=lambda: None,
                observed=original,
            )
            is changed
        )
        reconcile.assert_called_once()
    assert len(lookup.calls) == 1


def test_committed_receipt_reopens_without_another_posting() -> None:
    window, lease, raw, sent = evidence()
    stamp = window.deadline_at - timedelta(seconds=85)
    amount = lease.policy.usage_cost("extraction", raw)
    assert amount is not None
    saved = sent.settle("extraction", amount, stamp)
    ledger = Mock(return_value=saved)
    post = Mock(side_effect=AssertionError("A verified charge was already posted."))
    lookup = Lookup(raw)
    replay = RootResponseReplay(window, (lease,), lookup, ledger, post)
    assert (
        replay.read(
            lease.binding, lease.policy, clock=lambda: stamp, check=lambda: None
        )
        == raw
    )
    assert ledger.call_count == 2
    post.assert_not_called()


@pytest.mark.parametrize("field", ["owner_user_id", "plan_sha256", "request_sha256"])
def test_unrelated_journal_cannot_start_a_lookup(field: str) -> None:
    window, lease, raw, sent = evidence()
    value = UUID(int=1234) if field == "owner_user_id" else "d" * 64
    changed = window.model_copy(update={field: value})
    lookup, post = Lookup(raw), Mock()
    replay = RootResponseReplay(changed, (lease,), lookup, lambda: sent, post)
    with pytest.raises(ResearchCostUnavailable):
        replay.read(
            lease.binding,
            lease.policy,
            clock=lambda: sent.created_at,
            check=lambda: None,
        )
    assert not lookup.calls
    post.assert_not_called()


def matching_attempt(window: RootExecutionWindow) -> ProductAttempt:
    template = web_target().attempt
    assert template.execution_budget is not None
    return ProductAttempt.model_validate(
        {
            **template.model_dump(),
            "owner_user_id": window.owner_user_id,
            "request_sha256": window.request_sha256,
            "attempt_id": window.request_id,
            "created_at": window.started_at,
            "window": DailyWindow.containing(window.started_at),
            "execution_budget": {
                **template.execution_budget.model_dump(),
                "plan_sha256": window.plan_sha256,
            },
        }
    )


def resume_parser(
    first: RootCostClient,
    wire: Delayed,
    ledger: Ledger,
    clock: list[float],
    remaining: int,
) -> tuple[RootCostClient, RootResponseReplay, Lookup]:
    window, operation = first.window, first._operation
    request = wire.requests[0]
    binding = ModelRequestBinding(
        operation_id=operation.operation_id,
        stage="extraction",
        model=request["model"],
        request_sha256=request["metadata"]["gml_request_sha256"],
    )
    lease = RecoveryLease(
        lease_id=UUID(int=193),
        kind="research",
        binding=binding,
        policy=ledger.policy,
        response_id=wire.completed["id"],
        attempt=1,
        expires_at=window.deadline_at,
        deadline=window.deadline_at,
    )
    start = window.started_at
    journal = matching_attempt(window)
    registered = ProductExecutionBinding(kind="research", request=binding)
    journal = journal.claim_bound(registered, start)
    journal = journal.confirm_invocation(registered, start)
    clock[0] = ROOT_OPERATION_SECONDS - remaining
    stamp = start + timedelta(seconds=clock[0])
    lookup = Lookup(wire.retrieve(lease.response_id))

    def settle(original: RecoveryLease, receipt: RecoveryCheck) -> ProductAttempt:
        nonlocal journal
        assert original == lease and receipt.evidence is not None
        units = receipt.evidence.amount_usd_nano
        ledger.settle(operation, "extraction", units)
        journal = journal.settle("extraction", units, stamp)
        return journal

    replacement = RootCostClient(wire, ledger, operation)
    replay = RootResponseReplay(window, (lease,), lookup, lambda: journal, settle)
    replacement.bind_execution(window, lambda: None, replay=replay)
    return replacement, replay, lookup


@pytest.mark.parametrize("remaining", [85, 350])
def test_root_parser_reopens_same_response_with_remaining_time(
    monkeypatch: pytest.MonkeyPatch, remaining: int
) -> None:
    first, wire, ledger, clock = prepare(monkeypatch, (604, 2))
    with pytest.raises(ModelResponseWaitExpired):
        invoke(first, "extraction")
    assert len(wire.requests) == 1 and ledger.spent == 0
    replacement, replay, lookup = resume_parser(first, wire, ledger, clock, remaining)
    assert invoke(replacement, "extraction") is not None
    assert len(wire.requests) == 1 and len(lookup.calls) == 1 and ledger.spent == 420
    if remaining == 85:
        with pytest.raises(ResearchCostUnavailable):
            invoke(replacement, "synthesis")
        assert len(wire.requests) == 1 and ledger.spent == 420
    else:
        assert invoke(replacement, "synthesis") is not None
        assert len(wire.requests) == 2 and ledger.spent == 840
    assert replay.read_attempt().stages[0].actual_units == 420
    assert not replay.read_attempt().successful_report


def test_both_dispatched_responses_can_finish_inside_the_original_deadline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first, wire, ledger, clock = prepare(monkeypatch, (2, 390))
    invoke(first, "extraction")
    extraction = wire.completed
    with pytest.raises(ModelResponseWaitExpired):
        invoke(first, "synthesis")
    assert ledger.spent == 420 and len(wire.requests) == 2
    window = first.window
    clock[0] = ROOT_OPERATION_SECONDS - 85
    stamp = window.started_at + timedelta(seconds=clock[0])
    journal = matching_attempt(window)
    leases = []
    responses = (extraction, wire.retrieve(wire.completed["id"]))
    for index, (request, raw) in enumerate(zip(wire.requests, responses, strict=True)):
        meta = request["metadata"]
        binding = ModelRequestBinding(
            operation_id=window.operation_id,
            stage=meta["gml_stage"],
            model=request["model"],
            request_sha256=meta["gml_request_sha256"],
        )
        charge = ProductExecutionBinding(kind="research", request=binding)
        journal = journal.claim_bound(charge, window.started_at)
        journal = journal.confirm_invocation(charge, window.started_at)
        if binding.stage == "extraction":
            journal = journal.settle("extraction", 420, window.started_at)
        leases.append(
            RecoveryLease(
                lease_id=UUID(int=301 + index),
                kind="research",
                binding=binding,
                policy=ledger.policy,
                response_id=raw["id"],
                attempt=1,
                expires_at=window.deadline_at,
                deadline=window.deadline_at,
            )
        )
    originals = {raw["id"]: raw for raw in responses}
    lookup = Mock()
    lookup.retrieve.side_effect = lambda response_id, *_: originals[response_id]

    def settle(lease: RecoveryLease, receipt: RecoveryCheck) -> ProductAttempt:
        nonlocal journal
        assert lease.binding.stage == "synthesis" and receipt.evidence is not None
        amount = receipt.evidence.amount_usd_nano
        ledger.settle(first._operation, "synthesis", amount)
        journal = journal.settle("synthesis", amount, stamp)
        return journal

    replacement = RootCostClient(wire, ledger, first._operation)
    replacement.bind_execution(
        window,
        lambda: None,
        replay=RootResponseReplay(
            window, tuple(leases), lookup, lambda: journal, settle
        ),
    )
    assert invoke(replacement, "extraction") is not None
    assert invoke(replacement, "synthesis") is not None
    assert len(wire.requests) == 2 and ledger.spent == 840 and ledger.held == 0
    assert [call.args[0] for call in lookup.retrieve.call_args_list] == list(originals)
    assert [stage.actual_units for stage in journal.stages[:2]] == [420, 420]


@pytest.mark.parametrize(
    "fault",
    [
        "hash",
        "pending",
        "wrong_response",
        "no_usage",
        "unsettled",
        "expired",
        "lost_after_read",
        "different_account",
    ],
)
def test_replay_rejects_unusable_result_without_dispatch(fault: str) -> None:
    window, lease, raw, sent = evidence()
    stamp = window.deadline_at - timedelta(seconds=85)
    binding = lease.binding
    if fault == "hash":
        binding = binding.model_copy(update={"request_sha256": "b" * 64})
    if fault == "pending":
        raw["status"] = "queued"
    if fault == "wrong_response":
        raw["id"] = "resp_other"
    if fault == "no_usage":
        raw["usage"] = None
    if fault == "expired":
        stamp = window.deadline_at
    settled = (
        sent
        if fault == "unsettled"
        else sent.settle("extraction", 430, sent.created_at)
    )
    if fault == "different_account":
        settled = settled.model_copy(update={"owner_user_id": UUID(int=1234)})
    reconcile = Mock(return_value=settled)
    reader = Lookup(raw)
    check = Mock(
        side_effect=[None, ResearchCostUnavailable()]
        if fault == "lost_after_read"
        else None
    )
    with pytest.raises(ResearchCostUnavailable):
        RootResponseReplay(window, (lease,), reader, lambda: sent, reconcile).read(
            binding, lease.policy, clock=lambda: stamp, check=check
        )
    assert len(reader.calls) == (0 if fault in {"expired", "hash"} else 1)
    assert reconcile.call_count == (
        1 if fault in {"unsettled", "different_account"} else 0
    )
