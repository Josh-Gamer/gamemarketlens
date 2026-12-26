"""The first two referenced positions never generate current rows or gates."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from test_experiment_carry import following, ledger
from test_experiment_prefix_decision import _case, _decision, _sources

from game_market_intel.research_reports.quality_pair.experiment_accounting import Record
from game_market_intel.research_reports.quality_pair.experiment_journal import (
    Entry,
    Journal,
    Kind,
    Ticket,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Proposal,
    compare,
)
from game_market_intel.research_reports.quality_pair.experiment_risk import (
    Check,
    reconcile,
)
from game_market_intel.services import experiment_statement
from game_market_intel.services.experiment_bridge import Bridge, Lease, Worker
from game_market_intel.services.experiment_reference_gate import Auditor, Evidence, Gate
from game_market_intel.services.experiment_sequence import Statement
from game_market_intel.services.experiment_snapshot import Contact, Frame, Snapshot
from tools.verification.experiment_journal_audit import fixture


@pytest.mark.parametrize("lane", [2, 0])
def test_next_admission_subtracts_only_prior_successor_charges(
    lane: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, _, current = _case(monkeypatch)
    reg = current.suffix.target
    budget = reg.budget
    day = budget.daily
    assert day and len(reg.targets) == 2
    rows = tuple(following(current.suffix, 1, i) for i in range(3, 24))
    if lane == 0:
        rows += tuple(following(current.suffix, 2, i) for i in range(1, 24))
    opened = reg.order.opens + timedelta(minutes=3)
    ticket = Ticket(
        ticket=uuid4(),
        opens=opened,
        deadline=opened + timedelta(minutes=5),
        binding="c" * 64,
        lane=lane,
        stopped=None,
    )
    posted = sum(row.consumed or 0 for row in rows)
    assert posted > 0
    amount = min(
        budget.total - posted,
        budget.review + (budget.research - posted if lane else 0),
    )

    def inspect(predecessors: tuple[Record, ...], cost: int) -> dict[UUID, int]:
        admission = Check(
            ticket=ticket.ticket,
            operation=None,
            reason="admit",
            checked=opened,
            policy_id="synthetic",
            ordinary=1,
            day_receipt=day.receipt,
            effective=day.nano,
            owner_limit=None,
            site_limit=None,
            exposure=cost,
            balances=((0, posted, 0, 0), (0, posted, 0, 0), (0, posted, 0)),
        )
        return reconcile(
            reg.order,
            budget,
            ticket,
            (),
            (admission,),
            previous=predecessors,
            seal=budget.key,
            day_receipt=day.receipt,
            registration=reg,
        )

    assert inspect(rows, amount) == {}
    for delta in (-1, 1):
        with pytest.raises(ValueError, match="exposure"):
            inspect(rows, amount + delta)
    for wrong in (
        rows[1:],
        (*rows, rows[-1]),
        (*current.prior.records, *rows),
        (rows[0].model_copy(update={"consumed": None}), *rows[1:]),
        (rows[0].model_copy(update={"study": uuid4()}), *rows[1:]),
    ):
        with pytest.raises(ValueError):
            inspect(wrong, amount)


def test_position_three_is_the_first_real_operation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    event, citation, current = _case(monkeypatch)
    request, answer = fixture(3)
    op = answer.remote.binding.operation_id
    current = replace(current, operation=op)
    decision = _decision((event, citation, current), uuid4())
    reg = current.suffix.target
    intent = reg.continuation
    assert intent is not None
    policy = current.prior.policy
    at = reg.order.opens
    ticket = Ticket(
        ticket=intent.ticket,
        opens=at,
        deadline=at + timedelta(hours=1),
        binding=decision.head,
        lane=1,
        stopped=None,
    )
    worker = uuid4()
    proposal = Proposal(op, reg.targets[0].sample, 3, 3, "a" * 64, request)
    paid = following(current.suffix, 1, 3)
    reservation = paid.model_copy(
        update=dict(
            operation=op,
            pin=proposal.proof,
            request=proposal.checksum,
            state=None,
            response=None,
            bill=None,
            consumed=None,
            evidence=None,
            dispatched=None,
            postings=paid.postings[:1],
        )
    )
    entries: list[Entry] = []
    head = ticket.binding
    items: tuple[tuple[Kind, int, bytes], ...] = (
        ("collection", 0, b"frozen reference"),
        ("strategy", 2, b"fresh strategy"),
        ("request", 3, proposal.content),
    )
    for i, (kind, pos, body) in enumerate(items, 1):
        checksum = sha256(body).hexdigest()
        proof = proposal.proof if kind == "request" else checksum
        prior = head
        stamp = (
            f"paired-entry-v1/{ticket.ticket}/{i}/{prior}/{kind}/{pos}/"
            f"{proof}/{checksum}/{worker}/1"
        )
        head = sha256(stamp.encode()).hexdigest()
        entries.append(
            Entry(
                ticket=ticket.ticket,
                seq=i,
                kind=kind,
                position=pos,
                prior=prior,
                evidence=proof,
                checksum=checksum,
                head=head,
                recorded=at,
                worker=worker,
                generation=1,
                content=body,
            )
        )

    def read(n: int) -> Journal:
        return Journal.read(
            reg.order,
            ticket,
            tuple(entries[:n]),
            (reservation,) if n == 3 else (),
            expected=reg.scope,
            head=entries[n - 1].head if n else ticket.binding,
            policy=policy,
            registration=reg,
        )

    assert not read(0).steps and not read(1).steps
    with pytest.raises(ValueError):
        compare(read(1), proposal, policy)
    prepare = compare(read(2), proposal, policy)
    assert isinstance(prepare, Action) and prepare.kind == "prepare"
    active = read(3)
    assert active.position == 3 and len(active.steps) == 1
    reserved = compare(active, proposal, policy)
    assert isinstance(reserved, Action) and reserved.kind == "reserved"
    for position in (1, 2):
        with pytest.raises(ValueError):
            compare(active, replace(proposal, position=position), policy)
        with pytest.raises(ValueError):
            compare(
                active,
                replace(proposal, operation=intent.operations[position - 1]),
                policy,
            )
    with pytest.raises(ValueError):
        Journal.read(
            reg.order,
            ticket,
            tuple(entries),
            (reservation,),
            expected=reg.scope,
            head=head,
            policy=policy,
        )
    for bad in (
        ticket.model_copy(update={"ticket": uuid4()}),
        ticket.model_copy(update={"lane": 2}),
    ):
        with pytest.raises(ValueError):
            bad.references(reg)

    day = reg.budget.daily
    assert day is not None
    admission = Check(
        ticket=ticket.ticket,
        operation=None,
        reason="admit",
        checked=at,
        policy_id="synthetic",
        ordinary=1,
        day_receipt=day.receipt,
        effective=day.nano,
        owner_limit=None,
        site_limit=None,
        exposure=min(reg.budget.total, reg.budget.research + reg.budget.review),
        balances=reservation.postings[0].prior,
    )
    reserve = admission.model_copy(
        update=dict(
            operation=op,
            reason="reserve",
            checked=paid.issued,
            exposure=reservation.postings[0].held_change,
            balances=reservation.postings[0].balances,
        )
    )
    meta = dict(
        scope=reg.scope,
        seal=reg.seal,
        tickets=1,
        positions=1,
        contacts=0,
        day=day.receipt,
    )
    frames: list[Frame] = [
        ("packet", -1, 0, meta, reg.pack()),
        (
            "ticket",
            1,
            0,
            dict(ticket=ticket.model_dump(mode="json"), entries=3, head=head),
            None,
        ),
        ("check", 1, 0, admission.model_dump(mode="json"), None),
    ]
    for entry in entries:
        frames.append(
            (
                "entry",
                1,
                entry.seq,
                entry.model_dump(mode="json", exclude={"content"}),
                entry.content,
            )
        )

    def snapshot(pos: int, gate: int) -> Snapshot:
        return Snapshot.read(
            reg,
            (
                *frames,
                ("record", 1, pos, reservation.model_dump(mode="json"), None),
                ("check", 1, gate, reserve.model_dump(mode="json"), None),
            ),
            policy,
            seal=reg.seal,
            budget=reg.budget.key,
            day=admission.day_receipt,
        )

    assert admission.exposure < reg.order.total_nano
    original = frames[2]
    for wrong in (reg.order.total_nano, admission.exposure - 1):
        altered = admission.model_copy(update={"exposure": wrong})
        frames[2] = ("check", 1, 0, altered.model_dump(mode="json"), None)
        with pytest.raises(ValueError, match="exposure"):
            snapshot(3, 10)
    frames[2] = original
    restored = snapshot(3, 10)
    assert restored.ordinary == {op: 1}
    assert restored.slices[0].records == (reservation,)
    assert restored.slices[0].checks == (admission, reserve)
    for row, gate in ((1, 4), (3, 4), (2, 7), (4, 13)):
        with pytest.raises(ValueError):
            snapshot(row, gate)

    auditor = Mock(spec=Auditor)
    guard = Gate(auditor, decision, decision.key)
    source = _sources(event, current, reg.targets)
    observed = Evidence(event, citation, current, source, decision)
    empty = replace(
        restored.slices[0],
        records=(),
        checks=(admission,),
        head=entries[1].head,
        entries=tuple(entries[:2]),
    )
    before = Snapshot((empty,), (), {})
    statement = Statement(reg.seal, reg.budget.key, day.receipt, {}, ())
    clock = current.prior.now
    guard.verify(
        before,
        statement,
        observed,
        "prepare",
        prepare,
        None,
        None,
        at=clock,
        synthetic=True,
    )
    for stale in (
        replace(observed, current=replace(current, operation=uuid4())),
        replace(observed, observed=decision.model_copy(update={"basis": "0" * 64})),
        replace(observed, current=replace(current, approved="0" * 64)),
    ):
        with pytest.raises(PermissionError):
            guard.verify(
                before,
                statement,
                stale,
                "prepare",
                prepare,
                None,
                None,
                at=clock,
                synthetic=True,
            )
    changed = replace(current, suffix=ledger(current.suffix, reservation))
    fresh = replace(observed, current=changed)
    receipt = replace(statement, ordinary={op: 1}, receipts=changed.suffix.custody)
    send = uuid4()
    guard.verify(
        restored, receipt, fresh, "contact", reserved, 0, send, at=clock, synthetic=True
    )
    for invalid in (
        replace(receipt, ordinary={op: 2}),
        replace(receipt, receipts=()),
        replace(receipt, registration="0" * 64),
    ):
        with pytest.raises(PermissionError):
            guard.verify(
                restored,
                invalid,
                fresh,
                "contact",
                reserved,
                0,
                send,
                at=clock,
                synthetic=True,
            )
    with pytest.raises(PermissionError):
        guard.verify(
            restored,
            receipt,
            fresh,
            "contact",
            reserved,
            1,
            send,
            at=clock,
            synthetic=True,
        )
    with pytest.raises(PermissionError):
        guard.verify(
            restored,
            receipt,
            fresh,
            "confirm",
            reserved,
            0,
            send,
            at=clock,
            synthetic=True,
        )
    with pytest.raises(PermissionError):
        guard.verify(
            restored,
            receipt,
            fresh,
            "contact",
            reserved,
            0,
            send,
            at=current.prior.until,
            synthetic=True,
        )

    assert paid.dispatched is not None
    dispatch = reservation.model_copy(update={"dispatched": paid.dispatched})
    content = op.bytes + bytes.fromhex(entries[-1].checksum)
    stamp = sha256(content).hexdigest()
    sent_head = sha256(
        (
            f"paired-entry-v1/{ticket.ticket}/4/{head}/dispatch/3/"
            f"{proposal.proof}/{stamp}/{worker}/1"
        ).encode()
    ).hexdigest()
    dispatched = entries[-1].model_copy(
        update={
            "seq": 4,
            "prior": head,
            "kind": "dispatch",
            "checksum": stamp,
            "head": sent_head,
            "content": content,
            "recorded": paid.dispatched,
        }
    )
    visit = Contact(
        operation=op,
        ordinal=0,
        contact=send,
        worker=worker,
        generation=1,
        head=sent_head,
        issued=paid.dispatched,
        checked=None,
        received=None,
        status=None,
        fingerprint=None,
    )
    issued = reserve.model_copy(
        update={"reason": "dispatch", "checked": paid.dispatched}
    )

    def sent_snapshot(confirmed: bool) -> Snapshot:
        connection = (
            visit.model_copy(update={"checked": paid.dispatched})
            if confirmed
            else visit
        )
        all_frames: list[Frame] = [
            ("packet", -1, 0, {**meta, "contacts": 1}, reg.pack()),
            (
                "ticket",
                1,
                0,
                dict(ticket=ticket.model_dump(mode="json"), entries=4, head=sent_head),
                None,
            ),
            *frames[2:],
            (
                "entry",
                1,
                4,
                dispatched.model_dump(mode="json", exclude={"content"}),
                content,
            ),
            ("record", 1, 3, dispatch.model_dump(mode="json"), None),
            ("check", 1, 10, reserve.model_dump(mode="json"), None),
            ("check", 1, 11, issued.model_dump(mode="json"), None),
            ("contact", 1, 93, connection.model_dump(mode="json"), None),
        ]
        if confirmed:
            all_frames.append(
                (
                    "check",
                    1,
                    12,
                    issued.model_copy(update={"reason": "confirm"}).model_dump(
                        mode="json"
                    ),
                    None,
                )
            )
        return Snapshot.read(
            reg,
            tuple(all_frames),
            policy,
            seal=reg.seal,
            budget=reg.budget.key,
            day=day.receipt,
        )

    sent = sent_snapshot(False)
    dispatching = Action("unknown", sent_head, proposal)
    state = replace(current, suffix=ledger(current.suffix, dispatch))
    waiting = replace(observed, current=state)
    pending = replace(receipt, receipts=state.suffix.custody)
    guard.verify(
        sent,
        pending,
        waiting,
        "confirm",
        dispatching,
        0,
        send,
        at=clock,
        synthetic=True,
    )
    with pytest.raises(PermissionError):
        guard.verify(
            sent,
            pending,
            waiting,
            "confirm",
            dispatching,
            0,
            uuid4(),
            at=clock,
            synthetic=True,
        )
    with pytest.raises(PermissionError):
        guard.verify(
            sent,
            pending,
            waiting,
            "contact",
            dispatching,
            0,
            uuid4(),
            at=clock,
            synthetic=True,
        )
    recovered = sent_snapshot(True)
    with pytest.raises(PermissionError):
        guard.verify(
            recovered,
            pending,
            waiting,
            "confirm",
            dispatching,
            0,
            send,
            at=clock,
            synthetic=True,
        )
    with pytest.raises(PermissionError):
        guard.verify(
            recovered,
            pending,
            waiting,
            "contact",
            dispatching,
            0,
            uuid4(),
            at=clock,
            synthetic=True,
        )

    # The host cannot submit a raw model command without the second statement.
    link = Mock(spec=Bridge)
    link.current.return_value = None
    link.registration = reg
    link.policy = policy
    link.reference_gate = None
    arguments = (ticket.ticket, ticket.binding, worker, 1, uuid4(), head, op, 0, send)
    with pytest.raises(PermissionError):
        Bridge.apply(link, "contact", *arguments, reviewed=reserved)
    link.reference_gate = guard
    with pytest.raises(PermissionError):
        Bridge.apply(link, "contact", *arguments)
    link.snapshot.return_value = restored
    link.clock = Mock(return_value=clock)
    monkeypatch.setattr(experiment_statement, "independent", lambda *_: receipt)
    auditor.read.return_value = fresh
    link.policy = policy.model_copy(update={"synthetic": False})
    with pytest.raises(PermissionError, match="Different contact"):
        guard.check(link, "contact", reserved, (*arguments[:6], uuid4(), 0, send))
    link.policy = policy
    # Synthetic source authority cannot be elevated by the production method.
    with pytest.raises((ValueError, PermissionError)):
        guard.check(link, "contact", reserved, arguments)
    # Never reopen the archived result with an unresolved new position.
    material = Mock()
    leased = Worker(
        link,
        ticket,
        worker,
        Lease(permit=uuid4(), fence=1, head=head, until=current.prior.until),
    )
    with pytest.raises(PermissionError, match="outstanding position"):
        guard.restore(leased, restored.slices[0].head, material)
    link.snapshot.return_value = before
    monkeypatch.setattr(experiment_statement, "independent", lambda *_: statement)
    auditor.read.return_value = observed
    with pytest.raises((PermissionError, ValueError)):
        guard.restore(leased, before.slices[0].head, material)
    link.clock.return_value = current.prior.until
    with pytest.raises(PermissionError):
        guard.restore(leased, before.slices[0].head, material)
    material.assert_not_called()


@pytest.mark.parametrize(
    "expired", ("before", "during", "committed", "sending", "valid")
)
def test_reference_audit_runs_through_commit(
    monkeypatch: pytest.MonkeyPatch,
    expired: str,
) -> None:
    from contextlib import nullcontext

    from game_market_intel.services.experiment_transmission import Reviewed

    _, _, current = _case(monkeypatch)
    link = Mock(spec=Bridge)
    link.registration = current.suffix.target
    link.approval = Mock()
    tx = Mock()
    link.factory = Mock(return_value=nullcontext(tx))
    gate = Mock(spec=Gate)
    link.reference_gate = gate
    link.panel_gate = Bridge.panel_gate
    clock = current.prior.now
    limit = clock + timedelta(seconds=2)
    gate.check.return_value = limit
    delays = ["before", "during", "committed"]
    link.clock = Mock(
        side_effect=[limit if expired == phase else clock for phase in delays]
    )
    tx.evaluation.apply.return_value = {
        "operation": str(current.operation),
        "ordinal": 0,
        "contact": str(uuid4()),
        "head": "1" * 64,
        "request": "2" * 64,
        "response_id": None,
        "checked": clock.isoformat(),
        "deadline": (limit + timedelta(minutes=1)).isoformat(),
    }

    def confirm() -> object:
        return Bridge.apply(link, "confirm", reviewed=Mock(spec=Action))

    if expired in delays:
        with pytest.raises(PermissionError):
            confirm()
        assert tx.commit.call_count == int(expired == "committed")
        assert tx.evaluation.apply.call_count == int(expired != "before")
    else:
        result = confirm()
        assert isinstance(result, Reviewed)
        assert result.audit_until == limit < result.deadline
        tx.commit.assert_called_once()
        if expired == "sending":
            with pytest.raises(PermissionError):
                result.require_live(limit)
        else:
            result.require_live(clock + timedelta(seconds=1))
    gate.check.assert_called_once()


def test_operator_rechecks_current_scope_and_requires_separate_audit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from sqlalchemy.engine import Connection

    from tools import experiment_reference_operator as ctl

    case = _case(monkeypatch)
    pin = _decision(case, uuid4())
    packet = case[2].suffix.target
    auth = ctl.Evidence(pin, pin.key, packet.trial)
    auth.check(packet)
    now = case[2].prior.now
    expiry = now + timedelta(seconds=24)
    op = Mock(spec=Connection)
    op.exec_driver_sql.return_value.scalar_one.return_value = now
    op.execute.return_value.scalar_one.return_value = True

    def once() -> None:
        ctl.endorse(op, packet, auth, pin, observed=now, audit_until=expiry)

    for wrong in (
        replace(auth, trial=uuid4()),
        replace(auth, expected=pin.model_copy(update={"owner": uuid4()})),
        replace(
            auth,
            expected=pin.model_copy(
                update={"operations": (pin.operations[1], pin.operations[0])}
            ),
        ),
    ):
        with pytest.raises(PermissionError):
            wrong.check(packet)
    for badpin in (
        pin.model_copy(update={"basis": "d" * 64}),
        pin.model_copy(update={"rights": "a" * 64}),
    ):
        with pytest.raises(PermissionError):
            ctl.endorse(op, packet, auth, badpin, observed=now, audit_until=expiry)
    op.exec_driver_sql.return_value.scalar_one.return_value = expiry
    with pytest.raises(PermissionError):
        once()
    op.execute.assert_not_called()
    op.exec_driver_sql.return_value.scalar_one.return_value = now
    once()
    op.execute.assert_called_once()
    op.commit.assert_not_called()

    reader = Mock(spec=Connection)
    reader.exec_driver_sql.return_value.scalar_one.return_value = "off"
    actor = "b" * 64
    with pytest.raises(PermissionError):
        ctl.inspect_receipt(reader, auth, actor=actor)
    reader.execute.assert_not_called()
    reader.exec_driver_sql.return_value.scalar_one.return_value = "on"
    row = reader.execute.return_value
    row.scalar_one_or_none.return_value = pin.basis
    row.one_or_none.return_value = None
    assert not ctl.inspect_receipt(reader, auth, actor=actor)
    good = (
        pin.ticket,
        pin.origin,
        *pin.operations,
        pin.request,
        pin.basis,
        pin.rights,
        pin.carry,
        actor,
        pin.expires,
        pin.head,
        True,
        True,
    )
    row.one_or_none.return_value = good
    assert ctl.inspect_receipt(reader, auth, actor=actor)
    wrong_head = pin.model_copy(update={"head": "f" * 64})
    assert wrong_head.key != pin.key
    with pytest.raises(PermissionError, match="Conflicting"):
        ctl.inspect_receipt(
            reader,
            replace(auth, expected=wrong_head, approval=wrong_head.key),
            actor=actor,
        )
    for n in range(len(good)):
        row.one_or_none.return_value = good[:n] + (None,) + good[n + 1 :]
        with pytest.raises(PermissionError):
            ctl.inspect_receipt(reader, auth, actor=actor)
    reader.commit.assert_not_called()


def test_original_reader_uses_live_rights_and_exact_receipt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from game_market_intel.services import experiment_reference_gate as refs
    from game_market_intel.services.experiment_paid import Material, Recovered
    from game_market_intel.services.experiment_transfer import Window

    case = _case(monkeypatch)
    event, citation, current = case
    decision = _decision(case, uuid4())
    guard = Gate(Mock(spec=Auditor), decision, decision.key)
    observed = Evidence(
        event,
        citation,
        current,
        _sources(event, current, current.suffix.target.targets),
        decision,
    )
    at = current.prior.now
    source = Mock(spec=Window)
    source.rights = citation.original
    source.terms = citation.archived
    source.ticket = Mock(spec=Ticket)
    source.ticket.ticket = decision.origin
    packet = Material(source, (), ("a" * 64, "b" * 64, "c" * 64))
    read = Mock(return_value=packet)
    restored = Mock(spec=Recovered)
    restored.prefix = current.prefix
    reconstruct = Mock(return_value=restored)
    monkeypatch.setattr(refs, "_recover", reconstruct)
    for bad in (
        replace(observed, observed=decision.model_copy(update={"head": "0" * 64})),
        replace(observed, current=replace(current, approved="0" * 64)),
    ):
        with pytest.raises(PermissionError):
            guard._recover_paid(bad, read, lambda: at, synthetic=True)
    with pytest.raises(PermissionError):
        guard._recover_paid(observed, read, lambda: current.prior.until, synthetic=True)
    read.assert_not_called()
    source.ticket.ticket = uuid4()
    with pytest.raises(PermissionError):
        guard._recover_paid(observed, read, lambda: at, synthetic=True)
    reconstruct.assert_not_called()
    source.ticket.ticket = decision.origin
    read.reset_mock()
    assert guard._recover_paid(observed, read, lambda: at, synthetic=True) is restored
    read.assert_called_once_with(decision)
    reconstruct.assert_called_once_with(event, current.prior, packet, synthetic=True)
    for stop in (current.prior.until, at - timedelta(seconds=1)):
        with pytest.raises(PermissionError):
            guard._recover_paid(
                observed, read, Mock(side_effect=[at, stop]), synthetic=True
            )
    restored.prefix = current.prefix.model_copy(update={"generated": at})
    with pytest.raises(PermissionError):
        guard._recover_paid(observed, read, lambda: at, synthetic=True)


def test_recover_answer_keeps_original_request_and_response() -> None:
    from game_market_intel.research_reports.quality_pair.experiment_journal import Step
    from game_market_intel.services.experiment_paid import _settled

    for slot in (1, 2):
        request, reply = fixture(slot)
        book = Mock()
        book.slot = slot
        book.operation = reply.remote.binding.operation_id
        book.state = "answered"
        step = Step(book, Mock(spec=Entry), request, None, reply, None)
        result = _settled(step)
        assert result.request_hash == reply.remote.binding.request_sha256
        assert result.response_id == reply.remote.response_id
        assert result.value == reply.value
        for wrong in (replace(step, reply=None), replace(step, request=fixture(3)[0])):
            with pytest.raises(ValueError):
                _settled(wrong)
        book.operation = uuid4()
        with pytest.raises(ValueError):
            _settled(step)


@pytest.mark.parametrize("mapped", (False, True))
def test_first_transport_closes_without_collecting_the_second(mapped: bool) -> None:
    from test_experiment_directory import NOW
    from test_experiment_native_capacity import LEDGER, proposal, report

    from game_market_intel.services import experiment_native_capacity as cap

    budget, live = proposal(mapped=mapped)
    one, two = tuple(report(budget, s.plan, i) for i, s in enumerate(live))
    waiting = (live[0], replace(live[1], generated=None))
    first = cap.before_strategy(
        budget,
        waiting,
        (one,),
        lane=1,
        approved=budget.key,
        ledger=LEDGER,
        at=NOW,
    )
    assert first == cap.Requests(store=1, reviews=4, itad=1)
    with pytest.raises(ValueError):
        cap.reconcile(
            budget, waiting, (one,), approved=budget.key, ledger=LEDGER, at=NOW
        )
    for snapshot, reports, lane, at in (
        (waiting, (two,), 1, NOW),
        (waiting, (one,), 2, NOW),
        (live, (one,), 1, NOW),
        (waiting, (one,), 1, live[0].plan.closes),
        (waiting, (replace(one, receipt="0" * 64),), 1, NOW),
    ):
        with pytest.raises((ValueError, PermissionError)):
            cap.before_strategy(
                budget,
                snapshot,
                reports,
                lane=lane,
                approved=budget.key,
                ledger=LEDGER,
                at=at,
            )
    both = cap.before_strategy(
        budget, live, (one, two), lane=2, approved=budget.key, ledger=LEDGER, at=NOW
    )
    assert both == cap.Requests(store=3, reviews=12, itad=5 - int(mapped))
    assert both == cap.reconcile(
        budget, live, (one, two), approved=budget.key, ledger=LEDGER, at=NOW
    )


def test_citation_keeps_the_collection_in_its_original_study(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from test_experiment_fresh import records
    from test_experiment_stream import independent

    from game_market_intel.research_reports.quality_pair.experiment_admission import (
        Destination,
    )

    _, _, current = _case(monkeypatch)
    old, new = current.prior.registration, current.suffix.target
    template, _ = records(independent())
    data = template.model_copy(
        update={
            "owner": old.order.owner,
            "study": old.order.rules.study,
            "sample": old.targets[0].sample,
            "generated": old.order.opens,
        }
    )
    raw = data.model_dump_json().encode()
    address = Destination(old, new, data.key, new.seal)
    arguments = (data, new.scope, new.order.closes)
    assert address.identity(*arguments) == (
        new.order.rules.study,
        new.targets[0].sample,
    )
    assert data.model_dump_json().encode() == raw
    for bad in (
        replace(address, collection="0" * 64),
        replace(address, binding=old.seal),
        replace(address, successor=old),
        replace(address, original=new),
    ):
        with pytest.raises(ValueError):
            bad.identity(*arguments)
    for change in (
        {"study": new.order.rules.study},
        {"sample": new.targets[0].sample},
        {"generated": new.order.opens},
        {"owner": uuid4()},
    ):
        other = data.model_copy(update=change)
        with pytest.raises(ValueError):
            replace(address, collection=other.key).identity(
                other, new.scope, new.order.closes
            )
