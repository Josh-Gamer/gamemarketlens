"""Bound supervision with synthetic database, sources and approvals only."""

import asyncio
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from test_experiment_prefix_decision import _case, _decision
from test_experiment_progress import Storage

from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.services import experiment_linked_supervisor as host
from game_market_intel.services import experiment_linked_worker as linked
from game_market_intel.services.experiment_bridge import Bridge, Lease, Worker
from game_market_intel.services.experiment_confirmation import Confirmations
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
    custody.submit.assert_called_once_with(lane.gate.expected, store.tip, result)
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
