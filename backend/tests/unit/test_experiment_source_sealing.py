"""SC151 source handoff through the real claim, receipt and journal readers.

The driver and provider are offline doubles. Advance one clock for both sides
of the handoff. A scheduled proposal is neither an approval nor a checkpoint.
"""

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest
import test_experiment_lookup_operator as lookup
import test_experiment_pair_operator as prior
from sqlalchemy import Connection
from test_experiment_fresh import records
from test_experiment_input import replies
from test_experiment_observer_retry import _expired, _observer
from test_experiment_progress import POLICY, Storage
from test_experiment_source_timing import _reader
from test_experiment_stream import independent

from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.quality_pair import experiment_progress as prog
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    LOOKUP_LEASE_SECONDS,
    TURNS,
    turn,
)
from game_market_intel.research_reports.quality_pair.experiment_native_steps import (
    HISTORY,
)
from game_market_intel.services import experiment_linked_worker
from game_market_intel.services.experiment_bridge import Lease, Worker
from game_market_intel.services.experiment_fresh_run import Run
from game_market_intel.services.experiment_fresh_sources import Sources
from game_market_intel.services.experiment_sequence import Slice
from game_market_intel.services.experiment_snapshot import Snapshot
from game_market_intel.services.experiment_source_review import (
    Phase,
    Proposal,
    Witness,
    submit,
)
from game_market_intel.storage.postgresql import observer_retry_catalog
from game_market_intel.storage.postgresql.source_lease_catalog import CONTRACT
from tools import experiment_review_window as window
from tools.database_diagnostics import Role, Trace
from tools.experiment_reference_claim import Claim, Observation, Unconfirmed
from tools.experiment_source_probe import SourceProbe, fence_lease_seconds
from tools.experiment_source_review import Review
from tools.experiment_source_timing import (
    SourceInvitation,
    SourceObserver,
    SourceTiming,
)
from tools.experiment_transfer import retry_inventory

pair = prior.pair


def _root_history(store: Storage) -> None:
    """Two synthetic settled predecessors for the comparison checkpoint."""
    data, strategy = records(independent())
    store.append("collection", 0, data.key.encode("ascii"), data.key)
    for answer in replies()[:2]:
        step = prog.replay(
            store.recover(),
            store.order.selections[1].sample,
            data.root(expected=data.key, deadline=strategy.at + timedelta(minutes=10)),
            POLICY,
            1,
            2,
            [],
        )
        assert isinstance(step, prog.Action)
        store.record(step, answer.response_id, answer.value)


@pytest.mark.parametrize("catalog", [CONTRACT, observer_retry_catalog.CONTRACT])
@pytest.mark.parametrize(
    "setup,phase,fault",
    [
        # Rehearse the original handoff and the new observer continuation.
        (22.0, "collection", ""),
        (24.826, "collection", ""),
        (22.0, "strategy", ""),
        (24.826, "strategy", "lost"),
        (24.826, "strategy", "short"),
        (24.826, "strategy", "revoked"),
    ],
)
def test_authorized_source_to_seal(
    pair: prior.Example,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    catalog: str,
    setup: float,
    phase: Phase,
    fault: str,
) -> None:
    books = pair.study[1].sealed_books
    assert books
    previous = pair.previous()
    last = lookup._interruption(pair, tuple(uuid4() for _ in range(6)))
    audit = _reader(11)
    audit.exec_driver_sql.return_value.scalar_one.return_value = "on"
    audit.execute.side_effect = [prior._row(previous), prior._row(last)]
    retry, permits = retry_inventory(
        audit, books.registration, pair.study[3].target, digest("independent decision")
    )
    packet, authority = lookup._successor(pair, retry)
    closed: tuple[tuple[object, ...], ...] = ()
    if catalog == observer_retry_catalog.CONTRACT:
        eight = tuple(uuid4() for _ in range(8))
        retry = _observer(
            retry, (*permits, *eight), packet.seal, packet.targets[1].sample
        )
        closed = (_expired(packet, authority, retry, eight),)
        packet, authority = lookup._successor(
            pair, retry, lookup_approval=authority.approval
        )
    chain, pin = authority.transfer, authority.expected
    link = packet.continuation
    assert chain and link and link.lookup_retry == retry
    store = Storage(packet.order, 2, digest("second lane"), registration=packet)
    limit = min(packet.order.closes, packet.order.opens + timedelta(minutes=9))
    store.ticket = store.ticket.model_copy(update={"deadline": limit})
    strategy = phase == "strategy"
    if strategy:
        _root_history(store)
    journal = store.recover()
    probe = SourceProbe(
        packet,
        authority,
        store.ticket,
        phase,
        journal.head,
        int(strategy),
        digest("previous") if strategy else None,
        store.now,
        lookup_lease=True,
        catalog=catalog,
    )
    count = 2 if strategy else 0
    cap = fence_lease_seconds(probe=probe, lane=2, count=count, catalog=catalog)
    assert cap == LOOKUP_LEASE_SECONDS == 180
    assert fence_lease_seconds(probe=None, lane=2, count=3, catalog=catalog) == 60
    with pytest.raises(PermissionError, match="catalog"):
        replace(probe, catalog=None, lookup_lease=False)
    with pytest.raises(PermissionError, match="catalog"):
        other = CONTRACT if retry.observer else observer_retry_catalog.CONTRACT
        replace(probe, catalog=other)
    with pytest.raises(PermissionError, match="lookup_lease"):
        replace(probe, lookup_lease=False)
    for lane, index in ((1, count), (2, 2 - count), (2, 3)):
        with pytest.raises(PermissionError):
            fence_lease_seconds(probe=probe, lane=lane, count=index, catalog=catalog)
    with pytest.raises(PermissionError, match="probe"):
        fence_lease_seconds(probe=None, lane=2, count=count, catalog=catalog)
    route = link.paths[1]
    slots = [i for i in route if (i >= HISTORY) == strategy]
    docs = [i for i, _, _ in TURNS if i in slots]
    _, final = turn(route, docs[-1], lookup_retry=True)
    assert final == (44 if strategy else 38)
    origin = store.now
    elapsed = setup
    plan: list[SourceTiming] = []
    dispatched: list[int] = []
    signed: list[datetime] = []
    start = setup + 21
    # Replay slow setup plus the measured root prefix or BOTH rival turns.
    prefix_time = sum(turn(route, i)[1] for i in docs[:-1]) if strategy else 9
    ready = start + prefix_time + final + 5

    def at(seconds: float) -> datetime:
        return origin + timedelta(seconds=seconds)

    def now() -> datetime:
        return at(elapsed)

    def advance(seconds: float) -> None:
        nonlocal elapsed
        elapsed += seconds

    def signal(invite: SourceInvitation) -> None:
        assert not plan and invite.signalled_at == setup
        plan.append(invite.claim(probe.scope))
        assert at(setup + 5) < plan[0].trigger_before
        with pytest.raises(PermissionError):
            invite.claim(probe.scope)

    def relay() -> window.PollReader:
        began = setup + plan[0].relay_delay
        advance(max(0, began + setup - elapsed))
        return window.PollReader(second, began, at(began + 100), second.begin)

    @contextmanager
    def fresh() -> Iterator[window.FreshReader]:
        delay = plan[0].fresh_delay
        began = min(elapsed, setup + delay) if delay is not None else elapsed
        advance(max(0, began + setup - elapsed))
        if strategy:
            yield final_read, at(began + 100), began
        else:
            yield final_read, at(began + 100)

    monkeypatch.setattr(window, "monotonic", lambda: elapsed)
    monkeypatch.setattr(window, "sleep", advance)
    first, second, final_read = _reader(12), _reader(13), _reader(14)
    lease = Lease(
        permit=uuid4(),
        fence=probe.generation + len(docs),
        until=at(
            ready + 35
            if fault == "short"
            else start + prefix_time + LOOKUP_LEASE_SECONDS
        ),
        head=probe.head,
    )
    bridge = Mock(
        registration=packet, permit=Mock(), policy=POLICY, custody=None, clock=now
    )
    bridge.reference_gate = Mock(expected=pin, approval=pin.key)
    worker = Worker(bridge, store.ticket, store.agent, lease)
    worker_key = sha256(worker.agent.bytes).hexdigest()
    inventory = digest(docs)
    offer = Proposal(
        prior=probe.head,
        checked=at(ready - 5),
        scope=probe.scope,
        receipt=digest(slots),
        review=digest("independent source contract"),
        proof=digest([inventory, probe.head]),
    )
    pending: list[Witness] = []
    source = Mock(journal=journal, previous=(pin.head,), until=lease.until)
    source.evidence.observed = pin
    source.approved.side_effect = lambda w, kind: Sources.approved(source, w, kind)
    bridge.source_trace.return_value.receipts = [Mock(issued=at(start))]
    lane = Mock(registration=packet)
    source.target.return_value = (lane, Mock())
    mark = prog.Checkpoint(phase, probe.head, offer.proof, offer.proof.encode("ascii"))
    lane.root.return_value = lane.decide.return_value = mark

    def apply(method: str, *args: object, **kwargs: object) -> object:
        assert args[:6] == worker.args(probe.head) and args[6] == phase
        if method == "propose_sources":
            assert args[7:] == (pin.rights, *offer.values()) and not pending
            pending.append(
                Witness(
                    **offer.model_dump(),
                    inventory=inventory,
                    proposed=at(ready),
                    approved=None,
                )
            )
            return True
        if method == "source_review":
            assert args[7:] == (pin.rights,)
            ack = signed[0] if signed else None
            seen = pending[0].model_copy(update={"approved": ack})
            return seen.model_dump(mode="json")
        assert method == "checkpoint" and kwargs == dict(origin=worker, fresh=source)
        assert len(signed) == 1 and store.tip == probe.head
        step, cutoff = Sources.propose(source, worker, store.tip, phase)
        store.now = now()
        store.mark(step)
        assert store.now < cutoff
        return store.tip

    bridge.apply.side_effect = apply

    def eligible(reader: Connection) -> None:
        if reader is final_read:
            advance(2)
        elif reader is second:
            advance(0.319)

    def observe(reader: Connection, fields: dict[str, object]) -> Mock:
        assert fields["positions"] == count and fields["phase"] == phase
        # The final comparison falls within the separately timed signing work.
        if reader is not final_read or final_read.execute.call_count == 1:
            advance(4.815 if reader is final_read else 4.4)
        assert plan
        if elapsed >= start and not dispatched:
            for slot in docs:
                end, _ = turn(route, slot, lookup_retry=True)
                dispatched.extend(range(slot, end + 1))
        if elapsed >= ready and not pending:
            assert dispatched == slots
            assert submit(worker, pin, phase, offer).approved is None
        row = (
            lease.fence,
            worker_key,
            lease.until,
            *offer.values(),
            inventory,
            at(ready),
            at(start),
            dispatched,
            docs,
            now(),
        )
        return prior._row(row if pending else None)

    first.execute.side_effect = lambda _, fields: observe(first, fields)
    second.execute.side_effect = lambda _, fields: observe(second, fields)
    final_read.execute.side_effect = lambda _, fields: observe(final_read, fields)

    actor = digest("operator")
    reader_ids: list[int] = []
    op = _reader(21)

    def identify(db: Mock, pid: int, reader: bool) -> None:
        sql = db.exec_driver_sql.return_value
        sql.one.return_value = (
            pid,
            now(),
            True,
            digest("owner") if reader else actor,
            "on" if reader else "off",
            "repeatable read" if reader else "read committed",
            True,
            True,
        )
        sql.scalar_one.return_value = "on" if reader else now()

    def settle(review: Review) -> None:
        assert chain

        @contextmanager
        def owner() -> Iterator[Connection]:
            if reader_ids:
                advance(6.815)
            pid = 30 + len(reader_ids)
            reader_ids.append(pid)
            db = _reader(pid)
            identify(db, pid, True)
            prefix = (
                pin.ticket,
                chain.previous,
                chain.history,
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
            ack = (
                (review.request, actor, True, True, True)
                if signed
                else (None, None, None, None, True)
            )
            rows = (
                chain.history,
                prefix,
                previous,
                *closed,
                last,
                (True,),
                pin.basis,
                (*offer.values(), inventory, inventory, *ack),
            )
            db.execute.side_effect = [prior._row(value) for value in rows]
            yield db

        def commit() -> None:
            assert not signed
            query, fields = op.execute.call_args.args
            assert "study_endorse_sources" in str(query)
            assert fields == review.parameters(packet)
            signed.append(now())
            if fault == "lost":
                raise ConnectionError("lost confirmation")

        @contextmanager
        def operator() -> Iterator[Connection]:
            advance(37.705)
            identify(op, 21, False)
            op.execute.return_value.scalar_one_or_none.return_value = True
            op.commit.side_effect = commit
            yield op

        def current() -> None:
            if fault == "revoked" and op.execute.called:
                raise PermissionError("withdrawn before commit")

        claim = Claim(packet, authority, actor, tmp_path, review)
        grant = Observation(
            pin, now(), review.until, review.key, chain, chain.sealed_inventory
        )
        receipt = asyncio.run(
            claim.settle(
                owner=owner,
                operator=operator,
                review=lambda: grant,
                current=current,
                trace=Trace(Role.OPERATOR, 15),
            )
        )
        assert receipt.result == ("reconciled" if fault == "lost" else "committed")
        assert receipt.approval == review.key and receipt.verified == now()
        assert reader_ids == [30, 31] and len(signed) == 1

    def review_sources() -> None:
        observer = SourceObserver(
            0,
            0.319,
            probe.scope,
            signal,
            lookup_retry=True,
            lookup_lease=True,
            strategy=strategy,
        )
        for changed, reason in (
            (replace(observer, lookup_lease=False), "lookup_lease"),
            (replace(observer, lookup_retry=False), "lookup_retry"),
            (replace(observer, scope=digest("other scope")), "scope"),
            (replace(observer, strategy=not strategy), "strategy"),
        ):
            with pytest.raises(PermissionError, match=reason):
                probe.preflight(changed, catalog=catalog)
        with pytest.raises(PermissionError, match="catalog"):
            probe.preflight(observer, catalog=other)

        @contextmanager
        def handoff(check: SourceProbe | None) -> Iterator[Connection]:
            with window.source_review(
                first,
                observer=observer,
                deadline=limit,
                authorized_until=at(100),
                current=bridge.current,
                resume=first.begin,
                eligible=eligible,
                clock=lambda _: now(),
                observe=probe.observe,
                fresh=fresh,
                relay=relay,
                lease_check=check,
            ) as channel:
                yield channel

        with pytest.raises(PermissionError, match="preflight"), handoff(None):
            pytest.fail("Missing lease policy reached independent verification.")
        checked = probe.preflight(observer, catalog=catalog)
        with monkeypatch.context() as drift:
            drift.setattr("tools.experiment_source_timing.LOOKUP_LEASE_SECONDS", 120)
            with pytest.raises(PermissionError, match="issuer"), handoff(checked):
                pytest.fail("Old fence reached the source trigger.")
        assert not plan and not dispatched and not pending
        first.execute.assert_not_called()

        with handoff(probe.preflight(observer, catalog=catalog)) as verified:
            assert verified is final_read
            # Before the cold or parked reader, both original turns retain
            # more than 120s. The actual remaining lease shrinks throughout.
            assert 120 < (lease.until - at(ready)).total_seconds() <= cap
            assert 35 < (lease.until - now()).total_seconds() <= cap
            review = Review(
                authority,
                store.ticket,
                phase,
                uuid4(),
                offer,
                inventory,
                at(start),
                now(),
                min(lease.until, at(start + 180), now() + timedelta(seconds=60)),
            )
            probe.match(verified, review, lease.fence, worker_key, lease.until)
            settle(review)

    prior_ticket = store.ticket.model_copy(
        update={"lane": 1, "ticket": pin.ticket, "stopped": store.ticket.opens}
    )
    inherited = Slice(prior_ticket, (), (), pin.head, ())

    def snapshot() -> Snapshot:
        part = Slice(
            store.ticket, tuple(store.entries), tuple(store.rows), store.tip, ()
        )
        return Snapshot((inherited, part), (), {})

    def check_snapshot(db: object, saved: Snapshot) -> None:
        assert db is bridge and saved == snapshot()
        assert saved.slices[-1].head == store.recover().head

    monkeypatch.setattr(experiment_linked_worker, "independent", check_snapshot)
    bridge.snapshot.side_effect = snapshot
    resources = Mock(synthetic=True, transport_factory=Mock(), igdb_credentials=None)
    run = Run(source, worker, snapshot(), Mock(), resources, Mock())
    if fault in ("short", "revoked"):
        with pytest.raises(TimeoutError if fault == "short" else Unconfirmed):
            review_sources()
        op.commit.assert_not_called()
        assert op.execute.call_count == int(fault == "revoked")
        assert not signed and pending and run._seal(phase, pending[0]) == "wait"
        assert store.recover() == journal
        return

    review_sources()
    op.execute.assert_called_once()
    op.commit.assert_called_once()
    assert dispatched == slots and len(pending) == 1
    assert run._seal(phase, pending[0]) == "wait"
    # Storage.mark itself accounts for the last 20 ms of the seal.
    advance(setup + 17 - 0.020)
    witness = Sources.approved(source, worker, phase)
    assert witness.approved == signed[0]
    assert run._seal(phase, witness) == "recorded"
    saved = store.recover()
    assert saved.steps == journal.steps
    assert saved.checkpoints == (*journal.checkpoints, store.entries[-1])
    assert signed[0] < saved.checkpoints[-1].recorded < at(start + 180)
    bridge.snapshot.assert_called_once()
