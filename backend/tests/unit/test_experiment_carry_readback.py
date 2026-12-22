"""Independent readback after a position, including a lost acknowledgement."""

from dataclasses import replace
from datetime import timedelta
from unittest.mock import Mock
from uuid import uuid4

import pytest
from test_experiment_carry import closed_prefix, following, ledger, setup, verify
from test_experiment_review_books import recovered_case

from game_market_intel.research_reports.quality_pair.experiment_batch import charges
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_journal import Entry
from game_market_intel.research_reports.quality_pair.experiment_risk import Check
from game_market_intel.services.experiment_carry import Suffix, quote, reconcile
from game_market_intel.services.experiment_review_books import RecoveryBooks
from game_market_intel.services.experiment_sequence import Slice, Statement
from game_market_intel.services.experiment_snapshot import Contact, Snapshot


def test_recovered_statement_demands_confirmation_and_exact_observation() -> None:
    _, prior, _, _ = recovered_case()
    books = prior.recovery_books
    assert books
    ticket, row = books.ticket, books.record
    reg, budget = books.registration, books.registration.budget
    assert budget.daily and row.issued and row.dispatched
    admit = Check(
        ticket=ticket.ticket,
        operation=None,
        reason="admit",
        checked=ticket.opens,
        policy_id="synthetic",
        ordinary=books.ordinary,
        day_receipt=books.day,
        effective=budget.daily.nano,
        owner_limit=None,
        site_limit=None,
        exposure=budget.total,
        balances=row.postings[0].prior,
    )
    reserve = admit.model_copy(
        update={
            "operation": row.operation,
            "reason": "reserve",
            "checked": row.issued,
            "exposure": charges()[11],
            "balances": row.postings[0].balances,
        }
    )
    dispatch = reserve.model_copy(update={"reason": "dispatch"})
    confirm = reserve.model_copy(update={"reason": "confirm"})
    checks = (admit, reserve, dispatch, confirm)
    # Snapshot.read has already checked the journal. This layer sees its head.
    end = Mock(spec=Entry, head=books.head)
    lane = Slice(ticket, (end,), (row,), books.head, checks)
    event = Contact(
        operation=row.operation,
        ordinal=0,
        contact=uuid4(),
        worker=uuid4(),
        generation=1,
        head=ticket.binding,
        issued=row.dispatched,
        checked=row.dispatched,
        received=row.dispatched,
        status="completed",
        fingerprint=books.recovery.observation,
    )
    snapshot = Snapshot((lane,), (event,), {row.operation: books.ordinary})
    statement = Statement(
        reg.seal, budget.key, books.day, snapshot.ordinary, (books.custody,)
    )
    assert (
        RecoveryBooks.from_snapshot(
            reg, snapshot, statement, prior.policy, books.recovery
        )
        == books
    )
    for changed in (
        replace(snapshot, slices=(replace(lane, checks=checks[:-1]),)),
        replace(snapshot, events=(event.model_copy(update={"received": None}),)),
        replace(snapshot, events=(event.model_copy(update={"status": "failed"}),)),
        replace(
            snapshot,
            events=(event.model_copy(update={"fingerprint": books.recovery.output}),),
        ),
        replace(snapshot, events=(event, event)),
    ):
        with pytest.raises(ValueError):
            RecoveryBooks.from_snapshot(
                reg, changed, statement, prior.policy, books.recovery
            )


def test_successor_positions_are_bound_to_the_new_sample_not_the_old_id() -> None:
    event, view, draft = setup()
    first, second = draft.targets
    choice, other = draft.order.selections
    moved = first.model_copy(update={"sample": uuid4()})
    changed = choice.model_copy(update={"sample": moved.sample, "target": moved.key})
    order = draft.order.model_copy(update={"selections": (changed, other)})
    daily = draft.budget.daily
    assert daily
    packet = draft.model_copy(
        update={
            "scope": order.key,
            "order": order,
            "targets": (moved, second),
            "budget": Budget.quoted(order, daily=daily),
        }
    )
    proof = quote(event, view, packet, batch=event.batch)
    packet = packet.model_copy(update={"budget": proof.budget})
    state = Suffix(packet, (), (), {}, daily.receipt)
    verify(event, view, proof, state, 3)
    third = following(state, 1, 3)
    assert third.sample == moved.sample != view.records[0].sample
    valid = ledger(state, third)
    verify(event, view, proof, valid, 4)
    for wrong in (first.sample, second.sample):
        invalid = ledger(state, third.model_copy(update={"sample": wrong}))
        with pytest.raises(ValueError):
            verify(event, view, proof, invalid, 4)


def test_old_order_and_day_cannot_swap_roles_in_a_fresh_packet() -> None:
    event, view, draft = setup()
    daily = draft.budget.daily
    old = view.registration
    assert daily and old.budget.daily
    order = draft.order.model_copy(update={"approval": old.budget.daily.receipt})
    cross = daily.model_copy(update={"receipt": old.order.approval})
    for scope, ceiling in ((order, daily), (draft.order, cross)):
        updated = draft.model_copy(
            update={
                "scope": scope.key,
                "order": scope,
                "budget": Budget.quoted(scope, daily=ceiling),
            }
        )
        updated.pack()
        with pytest.raises(ValueError, match="daily authority"):
            quote(event, view, updated, batch=event.batch)


@pytest.mark.parametrize("bound", [False, True])
def test_independent_readback_can_outlast_execution_only(bound: bool) -> None:
    event, view, proof, suffix = closed_prefix()
    closes = suffix.target.order.closes
    late = replace(view, now=closes, until=closes + timedelta(minutes=1))
    row = following(suffix, 1, 3)
    pending = row.model_copy(
        update=dict(
            state=None,
            response=row.response if bound else None,
            evidence=None,
            bill=None,
            consumed=None,
            postings=row.postings[:1],
        )
    )
    current = ledger(suffix, pending)
    balance = reconcile(
        event, late, current, batch=event.batch, reviewed=proof.key, head=current.head
    )
    assert balance.state == ("bound" if bound else "unknown")
    assert balance.held == charges()[2] and balance.additional == 0
    with pytest.raises(ValueError):
        quote(event, late, suffix.target, batch=event.batch)
    with pytest.raises(ValueError):
        verify(event, late, proof, suffix, 3)
    with pytest.raises(ValueError):
        verify(event, view, proof, current, 4)
    for expired, state in (
        (replace(late, now=late.until), current),
        (late, ledger(suffix, pending.model_copy(update={"dispatched": closes}))),
    ):
        with pytest.raises(ValueError):
            reconcile(
                event,
                expired,
                state,
                batch=event.batch,
                reviewed=proof.key,
                head=state.head,
            )


def test_failed_tail_is_neither_a_complete_run_nor_a_new_permit() -> None:
    event, view, proof, suffix = closed_prefix()
    row = following(suffix, 1, 3)
    reserve, settle = row.postings
    release = settle.model_copy(
        update={"reason": "release", "spent_change": 0, "balances": reserve.prior}
    )
    for last in (
        row.model_copy(update={"state": "invalid"}),
        row.model_copy(
            update=dict(
                state="released",
                consumed=0,
                dispatched=None,
                response=None,
                evidence=row.pin,
                bill=None,
                postings=(reserve, release),
            )
        ),
    ):
        current = ledger(suffix, last)
        result = reconcile(
            event,
            view,
            current,
            batch=event.batch,
            reviewed=proof.key,
            head=current.head,
        )
        assert result.state == last.state and not result.held
        assert result.additional == last.consumed and result.answered == 2
        with pytest.raises(ValueError):
            verify(event, view, proof, current, 4)


def test_read_all_completed_positions_including_last_blind_panel() -> None:
    event, view, proof, suffix = closed_prefix()
    rows = [following(suffix, 1, i) for i in range(3, 24)]
    rows.extend(following(suffix, 2, i) for i in range(1, 24))
    rows.extend(following(suffix, 0, i) for i in range(1, 37))
    seen = set()
    for n in (0, 1, 21, 44, 62, 79, 80):
        current = ledger(suffix, *rows[:n])
        receipt = reconcile(
            event,
            view,
            current,
            batch=event.batch,
            reviewed=proof.key,
            head=current.head,
        )
        assert receipt.state == ("complete" if n == 80 else "open")
        assert receipt.original == sum(r.consumed or 0 for r in view.records)
        assert receipt.additional == sum(r.consumed or 0 for r in rows[:n])
        assert receipt.held == 0
        assert receipt.answered + receipt.skipped == n + 2
        assert receipt.skipped == sum(r.state == "skipped" for r in rows[:n])
        assert receipt.receipt not in seen
        seen.add(receipt.receipt)


@pytest.mark.parametrize("dispatched", [False, True])
def test_unconfirmed_suffix_retains_the_hold_and_blocks_next(dispatched: bool) -> None:
    event, view, proof, suffix = closed_prefix()
    row = following(suffix, 1, 3)
    pending = row.model_copy(
        update=dict(
            state=None,
            response=None,
            evidence=None,
            bill=None,
            consumed=None,
            dispatched=row.dispatched if dispatched else None,
            postings=row.postings[:1],
        )
    )
    current = ledger(suffix, pending)
    balance = reconcile(
        event, view, current, batch=event.batch, reviewed=proof.key, head=current.head
    )
    assert balance.state == ("unknown" if dispatched else "reserved")
    assert balance.held == charges()[2] and balance.additional == 0
    assert balance.original == event.closure.posted
    assert balance.answered == 2 and not balance.skipped
    with pytest.raises(ValueError):
        verify(event, view, proof, current, 4)
    for changed in (
        ledger(suffix, pending, following(suffix, 1, 4)),
        ledger(suffix, pending.model_copy(update={"operation": proof.operations[1]})),
        replace(current, day=view.day),
    ):
        with pytest.raises(ValueError):
            reconcile(
                event,
                view,
                changed,
                batch=event.batch,
                reviewed=proof.key,
                head=changed.head,
            )
    with pytest.raises(PermissionError):
        reconcile(
            event,
            view,
            ledger(suffix, row),
            batch=event.batch,
            reviewed=proof.key,
            head=current.head,
        )
