"""Count application reads after blind confirmation, with no network or live data."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, cast
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest

from game_market_intel.research_reports.quality_pair.content import Row
from game_market_intel.research_reports.quality_pair.experiment_journal import Request
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Proposal,
)
from game_market_intel.services import experiment_panel_worker, experiment_transmission
from game_market_intel.services.experiment_bridge import Transaction, Worker
from game_market_intel.services.experiment_cited_round import Round
from game_market_intel.services.experiment_panel_gate import PanelGate
from game_market_intel.services.experiment_panel_recovery import Finding
from game_market_intel.services.experiment_panel_wire import BlindResponses
from game_market_intel.services.experiment_panel_worker import Result
from game_market_intel.services.experiment_successor import Position, Successor

if TYPE_CHECKING:
    from test_experiment_panel_queue import BOUND, NOW, _closing_frames, _Panel
else:
    from tests.unit.test_experiment_panel_queue import (
        BOUND,
        NOW,
        _closing_frames,
        _Panel,
    )


class _Probe(_Panel):
    """Fake only SQL results and time. Count logical reads, excluding SET/COMMIT."""

    def __init__(self) -> None:
        super().__init__()
        self.events: list[str] = []
        self.value = "accepted"
        self.revoked = False
        self.latency = timedelta()
        self.scalar.side_effect = self.wake
        # Exercise the continuation gate without importing any historical payload.
        packet = Mock(
            order=self.packet.order,
            trial=self.packet.trial,
            deployment=self.packet.deployment,
            scope=self.packet.scope,
            budget=self.packet.budget,
            seal=self.packet.seal,
            require_current=self.packet.require_current,
        )
        packet.continuation = Mock()
        self.bridge = replace(self.bridge, registration=packet, permit=self.terms)
        self.worker = replace(self.worker, bridge=self.bridge)
        sample, slot = self.worker.ticket.schedule(packet.order)[0]
        req = Request(nonce="c" * 64, envelope={"store": False, "background": False})
        self.proposal = Proposal(uuid4(), sample, 1, slot, "a" * 64, req)

    def terms(self) -> None:
        with self.unit(self.proof.owner) as tx:
            tx.evaluation.terms(self.queue.trial)

    def access(self, name: str) -> None:
        self.events.append(name)
        if "confirmed" in self.events:
            self.now += self.latency

    def wake(self) -> object:
        self.access("wake")
        return None if self.value == "sealed" else self.row

    @contextmanager
    def unit(self, owner: UUID) -> Iterator[Transaction]:
        with super().unit(owner) as tx:
            session = self.sessions[-1]
            commit = cast(Mock, tx.commit)
            commit.side_effect = None

            def query(sql: object, params: dict[str, object]) -> Mock:
                result = Mock()
                name = str(sql).split("gmi.study_")[1].split("(")[0]
                self.access(name)
                if name == "terms":
                    result.one.return_value = (b"policy", b"access")
                else:
                    result.scalar_one.return_value = self.reply(
                        name, tuple(params.values())[4:]
                    )
                    commit.side_effect = lambda: self.persist(name)
                return result

            session.execute.side_effect = query
            yield tx

    def reply(self, name: str, args: tuple[object, ...]) -> object:
        if name == "renew":
            return dict(
                permit=str(uuid4()),
                fence=2,
                until=self.worker.lease.until.isoformat(),
                head=args[5],
            )
        if name == "panel_status":
            return self.value
        if name == "authorized":
            return not (self.revoked and "confirmed" in self.events)
        if name == "checkpoint":
            return "4" * 64
        if name == "contact":
            return "5" * 64
        assert name == "confirm"
        self.confirmed_contact = UUID(str(args[8]))
        return dict(
            operation=str(args[6]),
            ordinal=args[7],
            contact=str(args[8]),
            head=args[5],
            request=self.proposal.checksum,
            response_id=None,
            checked=self.now.isoformat(),
            deadline=(NOW + timedelta(seconds=240)).isoformat(),
        )

    def persist(self, name: str) -> None:
        if name == "contact":
            self.value = "reconcile"
        if name == "confirm":
            self.events.append("confirmed")
        if name == "checkpoint":
            self.value = "sealed"
            self.events.append("sealed")


class _Wire(BlindResponses):
    """Stop at the actual handoff predicate. There is no client or socket."""

    def __init__(self, probe: _Probe, setup: int) -> None:
        self.probe = probe
        self.setup = setup
        self.used = False
        self._guard = None

    def create(self, operation: UUID, wire: Row, seconds: float) -> object:
        assert self._guard is not None
        assert self._task == self.probe.worker.ticket.ticket
        assert self._contact == self.probe.confirmed_contact
        assert operation == self.probe.proposal.operation
        self.probe.events.append("setup")
        self.probe.now += timedelta(microseconds=self.setup)
        self._guard()
        self.probe.events.append("handoff")
        raise TimeoutError


def _entry(p: Proposal, *, issued: bool) -> Mock:
    row = Mock(
        operation=p.operation,
        sample=p.sample,
        slot=p.slot,
        pin=p.proof,
        request=p.checksum,
        response=None,
        dispatched=NOW if issued else None,
    )
    step = Mock(state="unknown" if issued else "reserved", ledger=row)
    step.prepared.content, step.prepared.recorded = p.content, NOW
    return step


def _start(job: _Probe, *, closing: bool) -> tuple[Position, Position]:
    before, after = _closing_frames(job, Mock())
    assert before.vote is not None
    journal = cast(Mock, before.journal)
    panel = Mock(key=BOUND)
    gate = Mock(
        spec=PanelGate,
        grant=Mock(deadline=job.until),
        panel=panel,
        snapshot=before.snapshot,
    )
    until = NOW + timedelta(seconds=45)
    gate.review.return_value = NOW, until
    gate.check.return_value = until
    step = before.vote.step
    if not closing:
        p = job.proposal
        first = _entry(p, issued=False)
        journal.prefix, journal.references = (), ()
        journal.position, journal.steps = 1, (first,)
        step = Action("reserved", journal.head, p)
    vote = Round(panel, journal, step)
    return replace(before, vote=vote, gate=gate), after


@pytest.mark.parametrize(
    ("latency", "setup", "revoked", "reached", "sent"),
    [
        (0, 0, False, True, True),
        (0, 5_000_000, False, True, True),
        (0, 5_000_001, False, True, False),
        (700_000, 0, False, True, True),
        (5_000_001, 0, False, False, False),
        (0, 0, True, False, False),
    ],
)
def test_confirmation_to_wire(
    monkeypatch: pytest.MonkeyPatch,
    latency: int,
    setup: int,
    revoked: bool,
    reached: bool,
    sent: bool,
) -> None:
    job = _Probe()
    job.latency, job.revoked = timedelta(microseconds=latency), revoked
    before, _ = _start(job, closing=False)
    journal = cast(Mock, before.journal)
    issued = Mock(
        ticket=job.worker.ticket,
        position=1,
        head="5" * 64,
        prefix=(),
        references=(),
        steps=(_entry(job.proposal, issued=True),),
    )
    monkeypatch.setattr(Worker, "read", Mock(side_effect=[journal, issued]))
    monkeypatch.setattr(Successor, "position", Mock(return_value=before))
    monkeypatch.setattr(Request, "cost", Mock())
    monkeypatch.setattr(experiment_transmission, "require_dispatch", Mock())
    finding = Finding("reserved", False, 1, None, "reservation")
    monkeypatch.setattr(experiment_panel_worker, "inspect", Mock(return_value=finding))
    client = Mock(return_value=nullcontext(_Wire(job, setup)))
    result = job.queue.run(job.engine, job.lane(), client, previous=job.worker)
    assert result == Result("reconcile", finding)
    events = job.events
    assert events.count("confirm") == events.count("contact") == 1
    tail = events[events.index("confirmed") + 1 :]
    reads = tail[: tail.index("authorized") + 1]
    # One final ticket check. Keep fresh terms and wake without growing the
    # number of round trips or locking in redundant checks as a requirement.
    print("confirm_to_wire", reads, job.now - NOW, "handoff" in tail)
    assert reads[-3:] == ["terms", "wake", "authorized"]
    assert len(reads) <= 7
    assert ("setup" in tail, "handoff" in tail) == (reached, sent)
    assert job.now - NOW == timedelta(
        microseconds=len(reads) * latency + (setup if reached else 0)
    )
    assert job.queue.run(job.engine, job.lane(), client) == Result("reconcile")
    assert events.count("confirm") == events.count("contact") == 1
    client.assert_called_once()


def test_seal_stops_wake_and_reconciles_read_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    job = _Probe()
    reader = Mock(side_effect=_start(job, closing=True))
    monkeypatch.setattr(Successor, "position", reader)
    finding = Finding("answered", False, 0, 15000, "none")
    monkeypatch.setattr(experiment_panel_worker, "inspect", Mock(return_value=finding))
    client = Mock()
    result = job.queue.run(job.engine, job.lane(), client, previous=job.worker)
    assert result == Result("complete")
    assert job.queue.run(job.engine, job.lane(), client) is None
    assert job.events.count("checkpoint") == 1 and reader.call_count == 2
    tail = job.events[job.events.index("sealed") + 1 :]
    assert set(tail) == {"terms", "wake", "panel_status"}
    assert tail.count("panel_status") == 2
    client.assert_not_called()
