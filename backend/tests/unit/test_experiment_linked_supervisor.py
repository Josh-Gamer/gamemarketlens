"""Bound supervision with synthetic database, sources and approvals only."""

import asyncio
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from unittest.mock import AsyncMock, Mock
from uuid import uuid4, uuid5

import pytest
from test_experiment_prefix_decision import _case, _decision
from test_experiment_progress import Storage

from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    SettledDraft,
)
from game_market_intel.research_reports.quality_pair.experiment_journal import Journal
from game_market_intel.research_reports.quality_pair.experiment_preparation import (
    retained_marks,
)
from game_market_intel.research_reports.quality_pair.experiment_sources import Trace
from game_market_intel.services import experiment_linked_supervisor as host
from game_market_intel.services import experiment_linked_worker as linked
from game_market_intel.services.experiment_bridge import Bridge, Lease, Worker
from game_market_intel.services.experiment_confirmation import Confirmations
from game_market_intel.services.experiment_control import Command, Control, View
from game_market_intel.services.experiment_deployment import Study
from game_market_intel.services.experiment_native import REQUIRED
from game_market_intel.services.experiment_origin import Origin
from game_market_intel.services.experiment_reference_gate import Gate
from game_market_intel.services.experiment_sequence import Slice
from game_market_intel.services.experiment_snapshot import Snapshot


async def inline[T](call: Callable[[], T]) -> T:
    return call()


def setup_host(monkeypatch: pytest.MonkeyPatch) -> tuple[host.FirstLane, Storage, Mock]:
    case = _case(monkeypatch)
    pin = _decision(case, uuid4())
    _, _, current = case
    reg = current.suffix.target
    store = Storage(reg.order, 1, pin.head, registration=reg)
    store.ticket = store.ticket.model_copy(
        update={
            "ticket": pin.ticket,
            "deadline": reg.order.opens + timedelta(hours=1),
        }
    )
    policy = Mock(synthetic=False)
    clock = Mock(return_value=current.prior.now)
    base = Bridge(Mock(), reg, Mock(), policy, Mock(), Mock(), clock, Mock())
    study = Study(base, Mock(registration=reg.seal, synthetic=False), Mock(), "a" * 64)
    custody = Mock(spec=host.Channel)
    resource = Mock(
        transport_factory=None,
        synthetic=False,
        igdb_credentials=None,
        configured_streams=REQUIRED,
        itad_key="fixture",
    )

    def read(b: Bridge) -> Snapshot:
        return Snapshot(
            (Slice(store.ticket, tuple(store.entries), (), store.tip, ()),), (), {}
        )

    def claim(b: Bridge, ticket: object, head: str) -> Worker:
        assert ticket == store.ticket and head == store.tip
        return Worker(
            b,
            store.ticket,
            store.agent,
            Lease(permit=uuid4(), fence=1, until=current.prior.until, head=head),
        )

    def renew(worker: Worker, head: str) -> Worker:
        return replace(
            worker,
            lease=worker.lease.model_copy(
                update={
                    "permit": uuid4(),
                    "fence": worker.lease.fence + 1,
                    "head": head,
                }
            ),
        )

    def cite(worker: Worker, head: str, kind: str) -> str:
        assert worker.lease.head == head == store.tip
        if kind == "collection":
            store.append("collection", 0, b"first", "c" * 64)
        else:
            assert kind == "strategy"
            store.append("strategy", 2, b"second", "d" * 64)
        return store.tip

    monkeypatch.setattr(Confirmations, "active", Mock())
    monkeypatch.setattr(host, "independent", Mock())
    monkeypatch.setattr(linked, "independent", Mock())
    monkeypatch.setattr(Bridge, "snapshot", read)
    monkeypatch.setattr(Bridge, "apply", Mock(return_value=[]))
    monkeypatch.setattr(Bridge, "claim", claim)
    monkeypatch.setattr(Worker, "renew", renew)
    monkeypatch.setattr(Worker, "cite", cite)
    monkeypatch.setattr(
        Worker, "native_receipts", Mock(return_value=current.prior.trace)
    )
    lane = host.FirstLane(
        study,
        Gate(Mock(), pin, pin.key),
        custody,
        Mock(),
        Mock(run=inline),
        resource,
        Mock(),
    )
    return lane, store, custody


def test_separate_control_and_no_replay(monkeypatch: pytest.MonkeyPatch) -> None:
    lane, store, custody = setup_host(monkeypatch)
    control = Control()
    seal = lane.gate.expected.seal
    read = Command(experiment="controlled-pair-v1", registration=seal, action="read")
    before = control.linked(lane, read)
    assert isinstance(before, View) and before.phase == "advance"
    assert lane.worker is None
    with pytest.raises(PermissionError, match="continuation readback"):
        lane.study.read()
    with pytest.raises(PermissionError, match="original supervisor"):
        lane.study.resume(
            ticket=store.ticket.ticket,
            executor=lane.executor,
            resources=lane.resources,
            client=lane.client,
        )
    cmd = Command(
        experiment="controlled-pair-v1",
        registration=seal,
        action="advance",
        ticket=store.ticket.ticket,
        expected=before.cursor,
    )
    assert control.linked(lane, cmd) == "recorded"
    after = control.linked(replace(lane), read)
    assert isinstance(after, View) and after.cursor != before.cursor
    fail = Mock(side_effect=AssertionError)
    monkeypatch.setattr(Worker, "renew", fail)
    with pytest.raises(PermissionError, match="Stale"):
        control.linked(replace(lane), cmd)
    with pytest.raises(PermissionError, match="Different continuation ticket"):
        control.linked(replace(lane), cmd.model_copy(update={"ticket": uuid4()}))
    fail.assert_not_called()
    custody.plan.assert_not_called()
    assert len(store.entries) == 1 and not store.rows


@pytest.mark.parametrize("result", [None, 429, 200])
def test_independent_source_change_invalidates_previous_command(
    monkeypatch: pytest.MonkeyPatch, result: int | None
) -> None:
    lane, store, custody = setup_host(monkeypatch)
    control = Control()
    seal = lane.gate.expected.seal
    assert asyncio.run(lane.step()) == "recorded"
    read = Command(experiment="controlled-pair-v1", registration=seal, action="read")
    before = control.linked(replace(lane), read)
    assert isinstance(before, View) and before.phase == "advance"
    link = lane.study.bridge.registration.continuation
    assert link
    event = dict(
        slot=link.paths[0][0],
        permit=str(uuid4()),
        issued=store.ticket.opens.isoformat(),
        scope="b" * 64,
        observed=store.ticket.opens.isoformat() if result else None,
        status=result,
        received=10 if result else None,
        cost_nano=0 if result else None,
        complete=result == 200,
    )
    original_claim = Bridge.claim
    monkeypatch.setattr(Bridge, "apply", source := Mock(return_value=[event]))
    fail = Mock(side_effect=AssertionError)
    monkeypatch.setattr(Bridge, "claim", fail)
    after = control.linked(replace(lane), read)
    source.assert_called_with("source_trace", store.ticket.ticket, store.ticket.binding)
    assert isinstance(after, View) and after.cursor != before.cursor
    assert after.phase == ("advance" if result == 200 else "blocked")
    assert after.head == before.head and after.contacts == before.contacts
    stale = Command(
        experiment="controlled-pair-v1",
        registration=seal,
        action="advance",
        ticket=store.ticket.ticket,
        expected=before.cursor,
    )
    with pytest.raises(PermissionError, match="Stale"):
        control.linked(replace(lane), stale)
    fail.assert_not_called()
    custody.plan.assert_not_called()

    if result != 200:
        with pytest.raises(PermissionError, match="Unconfirmed"):
            asyncio.run(replace(lane).step())
        fail.assert_not_called()
    else:
        monkeypatch.setattr(Bridge, "claim", original_claim)
        source.side_effect = [[], [event]]
        with pytest.raises(PermissionError, match="changed during claim"):
            control.linked(replace(lane), stale)
        custody.plan.assert_not_called()


def test_restart_uses_only_active_lease_on_current_bridge(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lane, store, custody = setup_host(monkeypatch)
    control = Control()
    seal = lane.gate.expected.seal
    read = Command(experiment="controlled-pair-v1", registration=seal, action="read")
    scope = lane.study.bridge.approval.scope
    assert isinstance(scope, Mock)
    scope.seal = seal
    with pytest.raises(PermissionError, match="Foreign"):
        control.execute(lane.study, read, resources=lane.resources, client=lane.client)

    def advance(fresh: host.FirstLane) -> object:
        view = control.linked(fresh, read)
        assert isinstance(view, View)
        return control.linked(
            fresh,
            Command(
                experiment="controlled-pair-v1",
                action="advance",
                registration=seal,
                ticket=store.ticket.ticket,
                expected=view.cursor,
            ),
        )

    assert advance(lane) == "recorded"
    assert lane.worker
    state = Mock(journal=store.recover(), until=store.ticket.deadline)
    state.evidence.current.prior.now = lane.study.bridge.clock()
    monkeypatch.setattr(Origin, "read", Mock(return_value=state))
    custody.plan.return_value = "pending"
    claim = Mock(side_effect=AssertionError)
    monkeypatch.setattr(Bridge, "claim", claim)
    fresh = replace(lane)
    assert advance(fresh) == "wait"
    assert fresh.worker and fresh.worker.bridge is not lane.worker.bridge
    assert fresh.worker.lease.fence == lane.worker.lease.fence + 1
    claim.assert_not_called()
    clock = lane.study.bridge.clock
    assert isinstance(clock, Mock)
    clock.return_value = fresh.worker.lease.until
    claim.side_effect = PermissionError("Recover lease")
    with pytest.raises(PermissionError, match="Recover lease"):
        advance(replace(lane))
    claim.assert_called_once()
    assert not store.rows and len(store.entries) == 1

    # Discard local lease state. Only the durable journal and a new grant
    # allow a successor to cite the next position.
    control = Control()
    successor = replace(lane)
    grant = fresh.worker.lease.model_copy(
        update={
            "permit": uuid4(),
            "fence": fresh.worker.lease.fence + 1,
            "until": clock.return_value + timedelta(seconds=5),
            "head": store.tip,
        }
    )

    def new_claim(bridge: Bridge, ticket: object, head: str) -> Worker:
        assert ticket == store.ticket and head == store.tip
        return Worker(bridge, store.ticket, uuid4(), grant)

    monkeypatch.setattr(Bridge, "claim", new_claim)
    custody.plan.return_value = "approved"
    assert advance(successor) == "recorded"
    assert successor.worker and successor.worker.lease == grant
    assert len(store.entries) == 2 and not store.rows


def test_withdrawal_during_claim_prevents_first_mark(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lane, store, custody = setup_host(monkeypatch)
    active = Mock(side_effect=[None, PermissionError("withdrawn")])
    monkeypatch.setattr(Confirmations, "active", active)
    with pytest.raises(PermissionError, match="withdrawn"):
        asyncio.run(lane.step())
    assert lane.worker is not None and active.call_count == 2
    assert not store.entries and not store.rows
    custody.plan.assert_not_called()
    with pytest.raises(ValueError, match="stopped"):
        asyncio.run(lane.step())


def test_linked_cursor_is_checked_before_lease_and_again_before_action(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lane, store, custody = setup_host(monkeypatch)
    seal = lane.gate.expected.seal
    cursor = View.linked(*lane.position(), seal)
    assert cursor.phase == "advance" and cursor.contacts == 0
    cmd = Command(
        experiment="controlled-pair-v1",
        registration=seal,
        action="advance",
        ticket=store.ticket.ticket,
        expected=cursor.cursor,
    )
    checks = []

    def verify(snapshot: Snapshot, journal: Journal, sources: Trace) -> None:
        checks.append(journal.head)
        View.linked(snapshot, journal, sources, seal).require(cmd)

    assert asyncio.run(lane.step(verify=verify)) == "recorded"
    assert checks == [cursor.head, cursor.head]
    assert len(store.entries) == 1 and not store.rows
    restart = replace(lane)
    fail = Mock(side_effect=AssertionError)
    monkeypatch.setattr(Bridge, "claim", fail)
    with pytest.raises(PermissionError, match="Stale"):
        asyncio.run(restart.step(verify=verify))
    fail.assert_not_called()
    custody.plan.assert_not_called()
    assert restart.worker is None
    assert len(store.entries) == 1 and not store.rows


def test_retained_inventory_lease_waits_without_opening_bodies(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    initial, store, custody = setup_host(monkeypatch)
    study = initial.study
    reg = study.bridge.registration
    link = reg.continuation
    assert link is not None
    old = uuid4()
    draft = SettledDraft(
        version="settled-draft-v1",
        previous=old,
        seal="1" * 64,
        head="2" * 64,
        operation=uuid5(old, "control-v1/3"),
        ledger="3" * 64,
        response_hash="4" * 64,
        root="5" * 64,
        strategy_proof="6" * 64,
        trace="7" * 64,
        completed=reg.order.opens - timedelta(hours=2),
        consumed=1000,
    )
    link = link.model_copy(update={"draft": draft, "acquisition_seconds": 180})
    reg = reg.model_copy(update={"continuation": link})
    store.registration = reg
    root, second = retained_marks(reg, store.ticket.binding)
    store.append("collection", 0, root.encode(), root)
    store.append("strategy", 2, second.encode(), second)
    pin = initial.gate.expected.model_copy(update={"seal": reg.seal})
    scope = study.bridge.approval.scope
    assert isinstance(scope, Mock)
    scope.seal = reg.seal
    lane = replace(
        initial,
        gate=replace(initial.gate, expected=pin, approval=pin.key),
        study=replace(
            study,
            bridge=replace(study.bridge, registration=reg),
            roster=Mock(registration=reg.seal, synthetic=False),
        ),
    )
    advance = Mock(return_value="recorded")
    monkeypatch.setattr(host, "advance", advance)
    control = Control()
    read = Command(
        experiment="controlled-pair-v1", registration=reg.seal, action="read"
    )

    def fetch(name: str, *args: object) -> object:
        return None if name == "attested" else []

    monkeypatch.setattr(Bridge, "apply", Mock(side_effect=fetch))
    before = control.linked(lane, read)
    assert isinstance(before, View) and before.phase == "inventory"
    assert before.review == "prepare"
    cmd = Command(
        experiment="controlled-pair-v1",
        registration=reg.seal,
        action="inventory",
        ticket=store.ticket.ticket,
        expected=before.cursor,
    )
    assert control.linked(lane, cmd) == "wait"
    assert lane.worker and lane.worker.lease.head == store.tip
    assert not store.rows and len(store.entries) == 2
    assert not custody.mock_calls
    pending = control.linked(replace(lane), read)
    assert isinstance(pending, View) and pending.review == "waiting"
    assert pending.cursor == before.cursor
    observed = Mock(side_effect=TimeoutError)
    monkeypatch.setattr(Confirmations, "observed", observed)
    with pytest.raises(TimeoutError):
        control.linked(replace(lane), cmd)
    signed = (b"independent", "f" * 64)
    observed.side_effect = None
    observed.return_value = None
    renew = Mock(wraps=Worker.renew)
    with monkeypatch.context() as guard:
        guard.setattr(Worker, "renew", renew)
        with pytest.raises(PermissionError, match="already held"):
            control.linked(replace(lane), cmd)
        renew.assert_not_called()
    observed.side_effect = [None, signed]
    with pytest.raises(PermissionError, match="changed during claim"):
        Control().linked(replace(lane), cmd)
    observed.side_effect = None
    observed.return_value = signed
    with pytest.raises(PermissionError, match="Stale"):
        control.linked(replace(lane), cmd)
    advance.assert_not_called()
    after = control.linked(replace(lane), read)
    assert isinstance(after, View) and before.cursor != after.cursor
    assert after.review is None
    updated = cmd.model_copy(update={"expected": after.cursor})
    assert control.linked(replace(lane), updated) == "recorded"
    advance.assert_called_once()


def test_linked_host_stages_then_waits_for_independent_review(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lane, store, custody = setup_host(monkeypatch)
    assert asyncio.run(lane.step()) == "recorded"
    custody.plan.assert_not_called()
    state = Mock(journal=store.recover(), until=store.ticket.deadline)
    assert lane.worker is not None
    state.evidence.current.prior.now = lane.worker.bridge.clock()
    state.until = store.ticket.deadline
    custody.current.return_value = True
    monkeypatch.setattr(Origin, "read", Mock(return_value=state))
    result = Mock()
    assert lane.worker is not None
    result.report.trace = lane.worker.native_receipts()
    collect = AsyncMock(return_value=result)
    monkeypatch.setattr(host, "collect", collect)
    plan = host.Plan(Mock(), Mock(), Mock(), (Mock(),))
    custody.plan.side_effect = [plan, "pending", "approved"]
    assert asyncio.run(lane.step()) == "wait"
    assert len(store.entries) == 1
    custody.submit.assert_called_once_with(lane.worker, state, result)
    assert lane.worker.lease.head == store.tip
    restarted = replace(lane)
    assert restarted.worker is None
    assert asyncio.run(restarted.step()) == "wait"
    assert asyncio.run(restarted.step()) == "recorded"
    collect.assert_awaited_once()
    assert store.recover().position == 2 and len(store.entries) == 2
    advance = Mock(return_value="unknown")
    monkeypatch.setattr(host, "advance", advance)
    assert asyncio.run(restarted.step()) == "unknown"
    with pytest.raises(ValueError, match="stopped"):
        asyncio.run(restarted.step())
    advance.assert_called_once_with(
        restarted.worker, restarted.inventory, restarted.client
    )
    assert not store.rows


def test_denied_or_ambiguous_admission_never_starts_collection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    lane, store, custody = setup_host(monkeypatch)
    with pytest.raises(PermissionError):
        replace(lane, gate=replace(lane.gate, approval="b" * 64))
    with pytest.raises(PermissionError):
        fake = lane.gate.expected.model_copy(update={"ticket": uuid4()})
        replace(lane, gate=replace(lane.gate, expected=fake, approval=fake.key))
    with pytest.raises(PermissionError):
        replace(
            lane,
            resources=Mock(
                synthetic=False, igdb_credentials=object(), transport_factory=None
            ),
        )
    assert asyncio.run(lane.step()) == "recorded"
    state = Mock(journal=store.recover())
    assert lane.worker is not None
    state.evidence.current.prior.now = lane.worker.bridge.clock()
    state.until = store.ticket.deadline
    custody.current.return_value = True
    monkeypatch.setattr(Origin, "read", Mock(return_value=state))
    collect = AsyncMock()
    monkeypatch.setattr(host, "collect", collect)
    custody.plan.side_effect = TimeoutError
    with pytest.raises(TimeoutError):
        asyncio.run(lane.step())
    with pytest.raises(ValueError, match="stopped"):
        asyncio.run(lane.step())
    store.ticket = store.ticket.model_copy(update={"stopped": store.now})
    with pytest.raises(PermissionError, match="closed"):
        asyncio.run(replace(lane).step())
    custody.submit.assert_not_called()
    collect.assert_not_awaited()


@pytest.mark.parametrize("fault", ["withdraw", "late", "replacement"])
def test_readback_cannot_authorize_new_custody(
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
) -> None:
    lane, store, custody = setup_host(monkeypatch)
    assert asyncio.run(lane.step()) == "recorded"
    assert lane.worker is not None
    state = Mock(journal=store.recover(), until=store.ticket.deadline)
    state.evidence.current.prior.now = lane.worker.bridge.clock()
    monkeypatch.setattr(Origin, "read", Mock(return_value=state))
    result = Mock()
    result.report.trace = lane.worker.native_receipts()
    monkeypatch.setattr(host, "collect", AsyncMock(return_value=result))
    custody.plan.return_value = host.Plan(Mock(), Mock(), Mock(), (Mock(),))
    custody.current.return_value = True

    def flip() -> object:
        if fault == "withdraw":
            monkeypatch.setattr(
                Confirmations, "active", Mock(side_effect=PermissionError)
            )
        elif fault == "late":
            state.until = store.ticket.opens
        else:
            custody.current.return_value = False
        return result.report.trace

    monkeypatch.setattr(Worker, "native_receipts", Mock(side_effect=flip))
    with pytest.raises((PermissionError, JointStop)):
        asyncio.run(lane.step())
    custody.submit.assert_not_called()
