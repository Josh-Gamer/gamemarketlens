"""Synthetic transaction boundaries, no browser, database or provider."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from sqlalchemy.orm import Session

from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.services import experiment_review
from game_market_intel.services.experiment_bridge import Approval, Bridge, Transaction
from game_market_intel.services.experiment_sequence import Admission, Statement
from game_market_intel.services.experiment_timing import Sample, monitor
from game_market_intel.services.experiment_transmission import ContactWindow
from game_market_intel.storage.postgresql.evaluation_store import EvaluationStore, Scope
from tools.verification.experiment_admission_probe import registration

NOW = datetime(2026, 11, 14, 12, tzinfo=UTC)


def packet() -> Registration:
    data = registration(NOW)
    pinned = data.order.rules.model_copy(
        update={"review_protocol": experiment_review.protocol()}
    )
    order = data.order.model_copy(update={"rules": pinned})
    budget = Budget.quoted(order, daily=data.budget.daily)
    return data.model_copy(
        update={"order": order, "scope": order.key, "budget": budget}
    )


def service() -> tuple[Bridge, list[Mock], list[Mock]]:
    reg = packet()
    order = reg.order
    daily = reg.budget.daily
    assert daily
    scope = Scope(order.owner, order.rules.study, reg.seal, reg.deployment)
    auth = Approval(
        scope,
        reg.trial,
        order.key,
        reg.budget.key,
        daily.receipt,
        order.rules,
        ("1" * 64, "2" * 64, "3" * 64),
    )
    sessions: list[Mock] = []
    transactions: list[Mock] = []

    @contextmanager
    def factory(owner: UUID) -> Iterator[Transaction]:
        assert owner == scope.owner
        session = Mock(spec=Session)
        sessions.append(session)
        tx = Mock(spec=Transaction)
        tx.evaluation = EvaluationStore(session, owner, lambda: None)
        transactions.append(tx)
        if len(sessions) == 1:
            session.execute.return_value.scalar_one.return_value = True
        else:
            meta = dict(
                scope=order.key,
                seal=reg.seal,
                day=daily.receipt,
                tickets=0,
                positions=0,
                contacts=0,
            )
            session.execute.return_value = [("packet", -1, 0, meta, reg.pack())]
        yield tx

    return (
        Bridge(
            factory,
            reg,
            auth,
            calibrated_cost_policy(synthetic=True),
            lambda: reg.deployment,
            lambda: None,
            lambda: NOW,
        ),
        sessions,
        transactions,
    )


def test_authenticated_write_and_fresh_read_are_separate() -> None:
    wire, sessions, transactions = service()
    auth = wire.approval
    wire.register()
    snap, state = wire.restore(
        Statement(auth.scope.seal, auth.budget, auth.day, {}, ())
    )
    assert not snap.slices and not snap.events
    assert state.next_step == Admission(1)
    assert len(sessions) == len(transactions) == 2
    transactions[0].commit.assert_called_once_with()
    transactions[1].commit.assert_not_called()
    for session, name in zip(sessions, ("register", "snapshot"), strict=True):
        args = session.execute.call_args.args
        assert str(args[0]).startswith(f"SELECT * FROM gmi.study_{name}(")
        assert auth.scope.seal not in str(args[0])
        assert args[1]["a0"] == auth.scope.owner
        assert args[1]["a2"] == auth.scope.seal
        assert args[1]["a3"] == auth.scope.release
    assert sessions[0].execute.call_args.args[1]["a4"] == wire.registration.pack()


def test_late_receipts_keep_identity_and_cannot_dispatch() -> None:
    wire, sessions, transactions = service()
    auth = wire.approval

    def revoked() -> None:
        raise PermissionError("revoked")

    late = replace(wire, clock=lambda: wire.registration.order.closes)
    for call in (late.register, late.snapshot):
        with pytest.raises(ValueError):
            call()
    args = (uuid4(), "a" * 64, uuid4(), "b" * 64, uuid4(), {"status": "failed"})
    with pytest.raises(PermissionError):
        replace(late, authorize=revoked).apply("seen", *args)
    for altered in (
        replace(auth, day=None),
        replace(auth, budget="0" * 64),
        replace(auth, order="0" * 64),
        replace(auth, reviewers=("1" * 64,) * 3),
        replace(auth, reviewers=("1" * 64, "2" * 64, "malformed")),
        replace(auth, scope=replace(auth.scope, owner=uuid4())),
        replace(auth, scope=replace(auth.scope, study=uuid4())),
        replace(auth, scope=replace(auth.scope, seal="0" * 64)),
        replace(auth, trial=uuid4()),
    ):
        with pytest.raises(ValueError):
            replace(late, approval=altered).apply("seen", *args)
        with pytest.raises(ValueError):
            replace(wire, approval=altered).register()
    with pytest.raises(ValueError):
        replace(late, release=lambda: "d" * 40).apply("seen", *args)
    assert sessions == transactions == []
    assert late.apply("seen", *args) is True
    assert len(sessions) == 1
    transactions[0].commit.assert_called_once_with()


def test_no_retry_of_indeterminate_transaction() -> None:
    wire, sessions, transactions = service()

    @contextmanager
    def uncertain(owner: UUID) -> Iterator[Transaction]:
        with wire.factory(owner) as tx:
            transactions[-1].commit.side_effect = TimeoutError
            yield tx

    with pytest.raises(TimeoutError):
        replace(wire, factory=uncertain).register()
    assert len(sessions) == 1
    sessions[0].execute.assert_called_once()
    transactions[0].commit.assert_called_once_with()


def test_contact_reserves_time_before_irreversible_marker() -> None:
    end = NOW + timedelta(minutes=1)
    audit = NOW + timedelta(seconds=30)
    poll = NOW - timedelta(seconds=237)
    window = ContactWindow(NOW, audit, end, end, None)
    window.require(NOW + timedelta(seconds=14), audit)
    replace(window, dispatched=NOW - timedelta(seconds=236)).require(NOW, audit)
    short = NOW + timedelta(seconds=3)
    for changed in (
        replace(window, dispatched=poll),
        replace(window, observed_until=short),
        replace(window, lease=short),
        replace(window, deadline=NOW + timedelta(seconds=33)),
        replace(window, started=short),
    ):
        with pytest.raises(PermissionError):
            changed.require(NOW, audit)
    with pytest.raises(PermissionError):
        window.require(NOW + timedelta(seconds=15), audit)
    with pytest.raises(PermissionError):
        window.require(NOW, short)


@pytest.mark.parametrize("consumed", ["before", "within", "neither"])
def test_contact_delay_rolls_back_without_replay(
    monkeypatch: pytest.MonkeyPatch, consumed: str
) -> None:
    b, sessions, txs = service()
    gate = Mock()
    audit = NOW + timedelta(seconds=30)
    gate.check.return_value = audit
    end = NOW + timedelta(minutes=1)
    window = ContactWindow(NOW, audit, end, end, None)
    clock = [NOW]
    reg = b.registration.model_copy(update={"continuation": Mock()})
    b = replace(b, registration=reg, reference_gate=gate, clock=lambda: clock[0])
    monkeypatch.setattr(Bridge, "current", Mock())

    def execute(*args: object) -> str:
        if consumed == "within":
            clock[0] += timedelta(seconds=15)
        return "a" * 64

    write = Mock(side_effect=execute)
    monkeypatch.setattr(EvaluationStore, "apply", write)
    with pytest.raises(PermissionError, match="timing"):
        b.apply("contact", reviewed=Mock())
    assert not sessions
    if consumed == "neither":
        assert b.apply("contact", reviewed=Mock(), contact=window) == "a" * 64
        txs[0].commit.assert_called_once()
    else:
        if consumed == "before":
            clock[0] += timedelta(seconds=15)
        with pytest.raises(PermissionError, match="Insufficient"):
            b.apply("contact", reviewed=Mock(), contact=window)
        txs[0].commit.assert_not_called()
    assert len(txs) == 1 and write.call_count == int(consumed != "before")


@pytest.mark.parametrize("timeout", [False, True])
def test_isolated_claim_timing(monkeypatch: pytest.MonkeyPatch, timeout: bool) -> None:
    wire, sessions, txs = service()
    ticket = Ticket(
        ticket=uuid4(),
        binding="c" * 64,
        lane=1,
        opens=NOW,
        deadline=NOW + timedelta(minutes=5),
        stopped=None,
    )
    lease = {
        "permit": str(uuid4()),
        "fence": 3,
        "until": (NOW + timedelta(seconds=60)).isoformat(),
        "head": "a" * 64,
    }
    write = Mock(return_value=lease, side_effect=TimeoutError if timeout else None)
    monkeypatch.setattr(EvaluationStore, "apply", write)
    rows: list[tuple[Sample, ...]] = []
    with monitor(rows.append):
        if timeout:
            with pytest.raises(TimeoutError):
                wire.claim(ticket, "a" * 64)
            txs[0].commit.assert_not_called()
        else:
            assert wire.claim(ticket, "a" * 64).lease.fence == 3
            txs[0].commit.assert_called_once()
    assert len(sessions) == len(rows) == write.call_count == 1
    phases = {name: status for slot, name, _, status in rows[0]}
    expected = "timeout" if timeout else "ok"
    assert phases["claim_sql"] == phases["claim_turn"] == expected
    assert ("claim_commit" in phases) is not timeout
    assert "model_sql" not in phases
    assert str(ticket.ticket) not in repr(rows)


def test_claim_plan_scope_and_no_replay() -> None:
    wire, sessions, _ = service()
    scope = wire.approval.scope
    with wire.factory(scope.owner) as tx:
        target = (uuid4(), "a" * 64)
        with pytest.raises(ValueError):
            tx.evaluation.apply(scope, "claim", target)
        sessions[0].execute.assert_not_called()
        tx.evaluation.apply(scope, "claim", (*target, uuid4()))
        setup, claim = sessions[0].execute.call_args_list
        sql = str(setup.args[0])
        assert sql.count(",true)") == 3
        assert "'join_collapse_limit','4'" in sql
        assert "'from_collapse_limit','4'" in sql
        assert "'jit','off'" in sql and "timeout" not in sql
        assert str(claim.args[0]).startswith("SELECT * FROM gmi.study_claim(")
        sessions[0].execute.reset_mock()
        tx.evaluation.apply(scope, "authorized", target)
        sessions[0].execute.assert_called_once()


def test_owner_and_operation_strict_before_query() -> None:
    wire, sessions, _ = service()
    with wire.factory(wire.approval.scope.owner) as tx:
        with pytest.raises(ValueError):
            tx.evaluation.frames(replace(wire.approval.scope, owner=uuid4()))
        with pytest.raises(ValueError):
            tx.evaluation.apply(wire.approval.scope, "contact", ())
    sessions[0].execute.assert_not_called()
