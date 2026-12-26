"""Synthetic commit boundaries for two successive independent panel ballots."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import (
    Check,
    reconcile,
)
from game_market_intel.services.experiment_bridge import Bridge, Lease, Worker
from game_market_intel.services.experiment_deployment import Study
from game_market_intel.services.experiment_panel import _recover, advance
from game_market_intel.services.experiment_panel_recovery import inspect
from game_market_intel.services.experiment_panel_worker import Start, drive, resume
from game_market_intel.services.experiment_sequence import Slice
from game_market_intel.services.experiment_snapshot import Contact, Snapshot
from game_market_intel.services.experiment_successor import Position, Successor
from game_market_intel.services.experiment_supervisor import Status

if TYPE_CHECKING:
    from test_experiment_cited_panel import _round, roster
    from test_experiment_native import ballot
    from test_experiment_progress import POLICY, Storage
else:
    from tests.unit.test_experiment_cited_panel import _round, roster
    from tests.unit.test_experiment_native import ballot
    from tests.unit.test_experiment_progress import POLICY, Storage


def steps(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Snapshot, Journal]]:
    panel = roster(monkeypatch)
    reg, at = panel.registration, panel.opened
    store = Storage(panel.batch, 0, panel.key, registration=reg)
    store.ticket = store.ticket.model_copy(update={"opens": at})
    store.now = at
    start = advance(panel, store.recover(), POLICY)
    assert isinstance(start, Checkpoint)
    store.mark(start)
    ready, base = _round(panel, store)
    for pos in (1, 2):
        journal = store.recover()
        action = ready.step if pos == 1 else advance(panel, journal, POLICY)
        assert isinstance(action, Action) and action.proposal.request
        ask = panel.advance(
            _recover(journal, panel)[0],
            expected=panel.key,
            at=at,
            nonce=action.proposal.request.nonce,
        ).next_vote
        assert ask and ask.key == action.proposal.proof
        answer = ballot(ask.packet.body, disagree=pos == 2)
        rid = f"resp_synthetic_panel_{pos}"
        seal = ask.packet.seal(
            panel.cases[0].plan,
            answer,
            expected=ask.packet.key,
            context=digest(["private-context-v1", rid]),
        ).key
        store.record(action, rid, answer.model_dump(mode="json"), seal, panel)

    # Keep the two stopped research headers fixed. Only lane zero advances.
    ticket = store.ticket
    prior = store.rows[0].postings[0].prior
    allowance = reg.budget.total + sum(prior[2])
    admit = Check(
        ticket=ticket.ticket,
        operation=None,
        reason="admit",
        checked=at,
        policy_id="synthetic",
        ordinary=allowance,
        day_receipt=None,
        effective=allowance,
        owner_limit=None,
        site_limit=None,
        exposure=reg.budget.review,
        balances=prior,
    )
    checks = [admit]
    events: list[Contact] = []
    cut = Storage(panel.batch, 0, panel.key, registration=reg)
    cut.ticket = ticket

    def read(size: int) -> tuple[Snapshot, Journal]:
        cut.entries = store.entries[:size]
        cut.tip = cut.entries[-1].head
        lane = Slice(
            ticket, tuple(cut.entries), tuple(cut.rows), cut.tip, tuple(checks)
        )
        ordinary = reconcile(
            reg.order,
            reg.budget,
            ticket,
            lane.records,
            lane.checks,
            seal=reg.budget.key,
            day_receipt=None,
        )
        snap = Snapshot((*base.slices[:2], lane), tuple(events), ordinary)
        return snap, cut.recover()

    result = [read(1)]
    for step in store.recover().steps:
        row = step.ledger
        assert row.issued and row.dispatched and step.sent and step.reply
        hold = row.postings[0]
        reserve = admit.model_copy(
            update=dict(
                operation=row.operation,
                reason="reserve",
                checked=row.issued,
                exposure=hold.held_change,
                balances=hold.balances,
            )
        )
        checks.append(reserve)
        cut.rows.append(
            row.model_copy(
                update=dict(
                    dispatched=None,
                    response=None,
                    state=None,
                    consumed=None,
                    bill=None,
                    evidence=None,
                    postings=(hold,),
                )
            )
        )
        result.append(read(step.prepared.seq))
        cut.rows[-1] = row
        for reason in ("dispatch", "confirm"):
            checks.append(
                reserve.model_copy(update=dict(reason=reason, checked=row.dispatched))
            )
        events.append(
            Contact(
                operation=row.operation,
                ordinal=0,
                contact=uuid4(),
                worker=store.agent,
                generation=1,
                head=step.sent.head,
                issued=row.dispatched,
                checked=row.dispatched,
                received=step.completed,
                status=step.reply.remote.status,
                fingerprint=step.reply.remote.response_sha256,
            )
        )
        result.append(read(step.sent.seq + 1))
    return result


@pytest.fixture(scope="module")
def panel_steps() -> list[tuple[Snapshot, Journal]]:
    with pytest.MonkeyPatch.context() as patch:
        return steps(patch)


def test_two_ballot_prefixes(panel_steps: list[tuple[Snapshot, Journal]]) -> None:
    first, second = panel_steps[-1][1].steps
    at = panel_steps[0][1].ticket.opens + timedelta(seconds=1)
    for index, step in enumerate((first, second)):
        states = panel_steps[2 * index : 2 * index + 3]
        for (snap, journal), expected in zip(
            states, ("absent", "reserved", "answered"), strict=True
        ):
            outcome = inspect(
                snap, journal, step.ledger.operation, POLICY, at=at, withdrawn=False
            )
            assert not outcome.closed and outcome.stage == expected


def _start(journal: Journal) -> Start:
    ticket = journal.ticket
    return Start(
        BusinessSessionAuthorization(uuid4(), uuid4(), bytes(32), ticket.deadline),
        "a" * 40,
        digest("enrollment"),
        ticket.ticket,
        journal.checkpoints[0].head,
        journal.checkpoints[0].recorded,
        ticket.deadline,
    )


def _snapshot(pair: tuple[Snapshot, Journal], *, blocked: bool = False) -> Position:
    snap, j = pair
    vote = Mock(journal=j)
    vote.phase.return_value = "blocked" if blocked else "advance"
    return Position(snap, Mock(), journal=j, gate=Mock(), vote=vote)


@pytest.mark.parametrize("restart", [0, 1, 2, 3, 4])
def test_no_client_between_two_paid_steps(
    panel_steps: list[tuple[Snapshot, Journal]], restart: int
) -> None:
    start = _start(panel_steps[0][1])
    now = start.accepted + timedelta(seconds=1)
    writes = []
    reads = []

    def worker(offset: int, stop: int) -> None:
        # Only durable frames survive replacement. No browser callback exists.
        index = offset

        def read() -> Position:
            reads.append(index)
            return _snapshot(panel_steps[index], blocked=index == stop)

        def execute(frame: Position) -> Status:
            nonlocal index
            assert index < stop and frame.journal == panel_steps[index][1]
            index += 1
            writes.append(index)
            if index == 2:
                return "unknown"  # Post-commit loss. Require fresh accounting.
            return "answered" if index == 4 else "recorded"

        outcome = drive(start, POLICY, lambda: now, lambda: None, read, execute)
        assert outcome.status == "blocked"
        if stop == 4:
            assert outcome.finding and outcome.finding.stage == "answered"

    with ThreadPoolExecutor(max_workers=1) as service:
        service.submit(worker, 0, restart).result()
    with ThreadPoolExecutor(max_workers=1) as replacement:
        replacement.submit(worker, restart, 4).result()
    assert reads == [*range(restart + 1), *range(restart, 5)]
    assert writes == [1, 2, 3, 4]
    one, two = panel_steps[-1][1].steps
    assert one.ledger.operation != two.ledger.operation
    assert sum(s.ledger.reconcile(POLICY)[1] for s in (one, two)) == 30000


@pytest.mark.parametrize("offset", [0, 1, 2, 3])
def test_unchanged_head_never_reissues(
    panel_steps: list[tuple[Snapshot, Journal]], offset: int
) -> None:
    start = _start(panel_steps[0][1])
    state = _snapshot(panel_steps[offset])
    execute = Mock(return_value="unknown")
    now = start.accepted + timedelta(seconds=1)
    result = drive(start, POLICY, lambda: now, lambda: None, lambda: state, execute)
    assert result.status == "reconcile"
    execute.assert_called_once_with(state)


def test_revocation_expiry_and_foreign_start(
    panel_steps: list[tuple[Snapshot, Journal]],
) -> None:
    start = _start(panel_steps[0][1])
    read = Mock(return_value=_snapshot(panel_steps[1]))
    action = Mock()
    for bad in (
        replace(start, ticket=uuid4()),
        replace(start, checkpoint=digest("other")),
        replace(start, accepted=panel_steps[0][1].ticket.opens),
        replace(start, until=start.accepted),
        replace(start, until=start.until + timedelta(seconds=1)),
    ):
        with pytest.raises(PermissionError):
            drive(bad, POLICY, lambda: start.accepted, lambda: None, read, action)
    revoke = Mock(side_effect=[None, PermissionError()])
    with pytest.raises(PermissionError):
        now = start.accepted + timedelta(seconds=1)
        drive(start, POLICY, lambda: now, revoke, read, action)
    action.assert_not_called()


def test_late_acceptance_does_not_adopt_existing_paid_prefix(
    panel_steps: list[tuple[Snapshot, Journal]],
) -> None:
    state = _snapshot(panel_steps[2])
    journal = panel_steps[2][1]
    late = journal.steps[0].prepared.recorded + timedelta(microseconds=1)
    start = replace(_start(journal), accepted=late)
    action = Mock()
    with pytest.raises(PermissionError):
        drive(start, POLICY, lambda: late, lambda: None, lambda: state, action)
    action.assert_not_called()


@pytest.mark.parametrize("mode", ["held", "occupied", "expired", "foreign", "revoked"])
def test_service_resume_fences_owner_and_original_lease(
    panel_steps: list[tuple[Snapshot, Journal]],
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
) -> None:
    snap, journal = panel_steps[0]
    start = _start(journal)
    now = start.accepted + timedelta(seconds=2)
    reg = Mock(seal=start.registration, deployment=start.release)
    reg.order.owner = start.proof.owner
    bridge = Bridge(
        Mock(),
        reg,
        Mock(),
        Mock(synthetic=False),
        lambda: start.release,
        Mock(),
        lambda: now,
        permit=Mock(),
    )
    lane = Successor(
        Study(bridge, Mock(), Mock(), digest("inner")), Mock(), Mock(), Mock()
    )
    expiry = now + timedelta(seconds=-1 if mode == "expired" else 15)
    lease = Lease(permit=uuid4(), fence=1, until=expiry, head=journal.head)
    worker = Worker(bridge, journal.ticket, uuid4(), lease)
    frame = _snapshot((snap, journal))
    execute = Mock(return_value=("wait", worker))
    assert frame.vote is not None
    monkeypatch.setattr(frame.vote, "execute", execute)
    monkeypatch.setattr(Successor, "position", lambda self: frame)
    monkeypatch.setattr(Bridge, "snapshot", Mock(side_effect=PermissionError()))
    fresh = Mock(return_value=start)
    if mode == "revoked":
        fresh.side_effect = PermissionError()
    with authorization_scope(start.proof):
        if mode == "foreign":
            with pytest.raises(PermissionError):
                resume(lane, start, fresh, Mock(), previous=worker)
            execute.assert_not_called()
            return
        outcome = resume(
            lane,
            start,
            fresh,
            Mock(),
            previous=worker if mode == "held" else None,
            occupied_until=expiry,
        )
    if mode in ("revoked", "occupied"):
        execute.assert_not_called()
        assert outcome.status == ("reconcile" if mode == "revoked" else "blocked")
    else:
        execute.assert_called_once()
        held = execute.call_args.args[3]
        assert (held.lease == lease) if mode == "held" else (held is None)
        assert outcome.status == "blocked"
