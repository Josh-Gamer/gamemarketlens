"""Synthetic R2–R4 registration, session and transaction boundaries. No connections."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, Mock
from uuid import UUID, uuid4

import pytest
from sqlalchemy.orm import Session

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
    current_authorization,
    install_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    checking_session,
)
from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.research_reports.controlled_research import (
    calibrated_cost_policy,
)
from game_market_intel.research_reports.quality_pair.experiment_budget import Budget
from game_market_intel.research_reports.quality_pair.experiment_journal import Ticket
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
    CITATION,
    COMBINED,
    ORDERED,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Checkpoint,
)
from game_market_intel.services import experiment_panel_worker
from game_market_intel.services.experiment_bridge import (
    Approval,
    Bridge,
    Lease,
    Transaction,
    Worker,
)
from game_market_intel.services.experiment_deployment import Study
from game_market_intel.services.experiment_panel_queue import Queue
from game_market_intel.services.experiment_panel_recovery import Finding
from game_market_intel.services.experiment_panel_worker import Result
from game_market_intel.services.experiment_review import protocol
from game_market_intel.services.experiment_successor import Position, Successor
from game_market_intel.storage.postgresql.evaluation_store import EvaluationStore, Scope
from tools.verification.experiment_admission_probe import registration

NOW = datetime(2026, 12, 26, 2, tzinfo=UTC)
HEAD = "f" * 64
BOUND = "b" * 64
PROTOCOLS = (protocol(linked=True), COMBINED, ORDERED, CITATION, CHOICE)


class _Panel:
    def __init__(self, *, linked: str = PROTOCOLS[0]) -> None:
        original = registration(NOW)
        rules = original.order.rules.model_copy(update={"review_protocol": linked})
        order = original.order.model_copy(update={"rules": rules})
        budget = Budget.quoted(order, daily=None)
        self.packet = original.model_copy(
            update={"order": order, "scope": order.key, "budget": budget}
        )
        self.release = original.deployment
        scope = Scope(order.owner, rules.study, self.packet.seal, self.release)
        self.queue = Queue(
            scope,
            original.trial,
            uuid4(),
            "8" * 64,
            linked,
            order.approval,
            NOW + timedelta(hours=1),
        )
        self.proof = BusinessSessionAuthorization(
            order.owner,
            uuid4(),
            b"s" * 32,
            NOW + timedelta(hours=2),
            V3,
            NOW + timedelta(minutes=15),
        )
        self.until = NOW + timedelta(minutes=10)
        self.now = NOW
        self.sessions: list[Mock] = []
        self.committed = Mock()
        self.value: object = True
        self.bridge = Bridge(
            self.unit,
            self.packet,
            Approval(
                scope,
                original.trial,
                order.key,
                budget.key,
                None,
                rules,
                ("1" * 64, "2" * 64, "3" * 64),
            ),
            calibrated_cost_policy(),
            lambda: self.release,
            lambda: None,
            self.clock,
            permit=lambda: None,
        )
        self.worker = Worker(
            self.bridge,
            Ticket(
                ticket=self.queue.ticket,
                binding=BOUND,
                lane=0,
                opens=NOW - timedelta(seconds=10),
                deadline=self.until,
                stopped=None,
            ),
            uuid4(),
            Lease(
                permit=uuid4(), fence=1, until=NOW + timedelta(seconds=60), head=HEAD
            ),
        )
        self.row = {
            "owner": str(scope.owner),
            "study": str(scope.study),
            "release": scope.release,
            "seal": scope.seal,
            "ticket": str(self.queue.ticket),
            "history_pin": self.queue.history,
            "protocol_hash": linked,
            "approval": order.approval,
            "binding": BOUND,
            "checkpoint": HEAD,
            "accepted": NOW.isoformat(),
            "until": self.until.isoformat(),
            "session_id": str(self.proof.session),
            "session_policy": V3,
            "credential_digest": self.proof.credential_digest.hex(),
            "session_deadline": self.proof.deadline.isoformat(),
            "session_idle_deadline": self.proof.admission_deadline.isoformat(),
            "occupied_until": self.worker.lease.until.isoformat(),
            "auth": "authorized",
            "registered_deadline": self.queue.deadline.isoformat(),
            "ticket_deadline": self.worker.ticket.deadline.isoformat(),
        }
        self.engine = MagicMock()
        self.tx = self.engine.begin.return_value
        self.conn = self.tx.__enter__.return_value
        self.scalar = self.conn.execute.return_value.scalar_one
        self.scalar.return_value = self.row

    @contextmanager
    def unit(self, owner: UUID) -> Iterator[Transaction]:
        assert owner == self.proof.owner
        session = Mock(spec=Session)
        self.sessions.append(session)
        session.execute.return_value.scalar_one.return_value = self.value
        tx = Mock(spec=Transaction)
        tx.evaluation = EvaluationStore(session, owner, lambda: None)
        tx.commit = self.committed
        yield tx

    def clock(self) -> datetime:
        return self.now

    def lane(self) -> Successor:
        study = Study(self.bridge, Mock(), Mock(), "c" * 64)
        return Successor(study, Mock(), Mock(), Mock())


@pytest.fixture(params=PROTOCOLS, ids=["R2", "R3", "R4", "R5", "R6"])
def job(request: pytest.FixtureRequest) -> _Panel:
    return _Panel(linked=request.param)


def test_commit_loss_and_original_idle_fence(job: _Panel) -> None:
    q = job.queue
    job.committed.side_effect = ConnectionError
    with authorization_scope(job.proof):
        with pytest.raises(ConnectionError):
            q.accept(job.worker, HEAD)
        job.committed.side_effect = None
        job.value = "accepted"
        assert q.status(job.bridge, BOUND, HEAD) == "accepted"
    write, read = job.sessions
    assert job.committed.call_count == 2
    scope = (q.scope.owner, q.scope.study, q.scope.seal, q.scope.release)
    for session, name, fields in [
        (write, "panel_accept", (*job.worker.args(HEAD), job.proof.admission_deadline)),
        (read, "panel_status", (q.ticket, BOUND, HEAD)),
    ]:
        session.execute.assert_called_once()
        query, arguments = session.execute.call_args.args
        assert str(query).startswith(f"SELECT * FROM gmi.study_{name}(")
        assert tuple(arguments.values()) == (*scope, *fields, q.history, q.deadline)
        assert job.proof.credential_digest not in arguments.values()


def test_one_start_and_only_readbacks(job: _Panel) -> None:
    with authorization_scope(job.proof):
        job.queue.accept(job.worker, HEAD)
        for state in ("accepted", "reconcile", "inactive", "sealed", "absent"):
            job.value = state
            assert job.queue.status(job.bridge, BOUND, HEAD) == state
    queries = [str(s.execute.call_args.args[0]) for s in job.sessions]
    assert sum("study_panel_accept(" in q for q in queries) == 1
    assert sum("study_panel_status(" in q for q in queries) == 5


def test_no_implicit_start_or_retry(job: _Panel) -> None:
    q, worker = job.queue, job.worker
    with pytest.raises(PermissionError):
        q.accept(worker, HEAD)
    with authorization_scope(replace(job.proof, owner=uuid4())):
        with pytest.raises(PermissionError):
            q.accept(worker, HEAD)
    with authorization_scope(job.proof):
        for bad in (
            replace(q, protocol=protocol()),
            *(replace(q, protocol=p) for p in PROTOCOLS if p != q.protocol),
            replace(q, approval="a" * 64),
            replace(q, trial=uuid4()),
            replace(q, ticket=uuid4()),
            replace(q, scope=replace(q.scope, seal="e" * 64)),
            replace(q, scope=replace(q.scope, release="a" * 40)),
            replace(q, history="0" * 64),
        ):
            with pytest.raises(PermissionError):
                bad.accept(worker, HEAD)
        for ticket in (
            worker.ticket.model_copy(update={"lane": 2}),
            worker.ticket.model_copy(update={"stopped": NOW}),
        ):
            with pytest.raises(PermissionError):
                q.accept(replace(worker, ticket=ticket), HEAD)
        job.now = worker.lease.until
        with pytest.raises(PermissionError):
            q.accept(worker, HEAD)
        assert not job.sessions
        job.now = NOW
        job.value = 1
        with pytest.raises(PermissionError):
            q.accept(worker, HEAD)
        with pytest.raises(PermissionError):
            q.status(job.bridge, BOUND, HEAD)
        assert len(job.sessions) == 2


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("owner", str(UUID(int=23))),
        ("study", str(UUID(int=23))),
        ("release", "0" * 40),
        ("seal", "0" * 64),
        ("ticket", str(UUID(int=23))),
        ("history_pin", "1" * 64),
        ("protocol_hash", "1" * 64),
        ("approval", "1" * 64),
        ("binding", HEAD),
        ("checkpoint", "x" * 64),
        ("accepted", (NOW + timedelta(seconds=1)).isoformat()),
        ("until", (NOW + timedelta(minutes=16)).isoformat()),
        ("session_id", str(UUID(int=0))),
        ("session_policy", "wrong"),
        ("ticket_deadline", (NOW + timedelta(minutes=11)).isoformat()),
        ("registered_deadline", (NOW + timedelta(hours=2)).isoformat()),
        ("credential_digest", "g" * 64),
        ("session_deadline", NOW.replace(tzinfo=None).isoformat()),
        ("session_idle_deadline", NOW.isoformat()),
        ("occupied_until", NOW.isoformat()),
        ("auth", "revoked"),
        ("extra", "unexpected"),
    ],
)
def test_reject_foreign_or_invalid_receipt(job: _Panel, field: str, value: str) -> None:
    job.row[field] = value
    with pytest.raises(PermissionError) as error:
        job.queue.wake(job.engine, job.packet, job.release, job.clock)
    assert job.proof.credential_digest.hex() not in str(error.value)
    job.scalar.assert_called_once()


def test_recheck_requires_original_session_and_fresh_authority(job: _Panel) -> None:
    args = job.engine, job.packet, job.release, job.clock
    job.row["auth"] = "verification_required"
    pickup = job.queue.wake(*args)
    assert pickup and pickup.verification_required
    assert pickup.start.proof == job.proof and pickup.start.until == job.until
    assert pickup.start.proof.idle_deadline == job.proof.idle_deadline
    assert job.proof.credential_digest.hex() not in repr(pickup)
    query, params = job.conn.execute.call_args.args
    assert "gmi.study_panel_wake(" in str(query)
    assert tuple(params.values()) == (
        job.proof.owner,
        job.queue.scope.study,
        job.packet.seal,
        job.release,
    )
    with authorization_scope(job.proof):
        with pytest.raises(PermissionError):
            job.queue.active(*args, pickup)
    job.row["auth"] = "authorized"
    for other in (
        replace(job.proof, session=uuid4()),
        replace(job.proof, credential_digest=b"q" * 32),
        replace(job.proof, idle_deadline=job.until - timedelta(seconds=1)),
    ):
        with authorization_scope(other), pytest.raises(PermissionError):
            job.queue.active(*args, pickup)
    with authorization_scope(replace(job.proof, idle_deadline=job.until)):
        # The service may legitimately rotate a lease, never change the start.
        job.row["occupied_until"] = (NOW + timedelta(minutes=2)).isoformat()
        assert job.queue.active(*args, pickup) == pickup.start
        for key, changed in (
            ("session_idle_deadline", (NOW + timedelta(minutes=16)).isoformat()),
            ("credential_digest", "a" * 64),
            ("session_id", str(UUID(int=23))),
            ("checkpoint", "a" * 64),
            ("binding", "a" * 64),
            ("until", (NOW + timedelta(minutes=9)).isoformat()),
        ):
            job.scalar.return_value = {**job.row, key: changed}
            with pytest.raises(PermissionError):
                job.queue.active(*args, pickup)
        job.scalar.return_value = None
        with pytest.raises(PermissionError):
            job.queue.active(*args, pickup)
    assert not job.sessions


def _closing_frames(job: _Panel, execute: Mock) -> tuple[Position, Position]:
    """Synthetic final checkpoint. The queue and driver execute their real checks."""
    prior = tuple(Mock(ticket=Mock(lane=i, stopped=NOW)) for i in (1, 2))
    steps = tuple(Mock(state="done") for _ in range(36))
    steps[0].prepared.recorded = NOW
    records = tuple(step.ledger for step in steps)
    first = Mock(kind="panel", head=HEAD, evidence=BOUND, recorded=NOW)
    closing = Checkpoint("review", "2" * 64, "3" * 64, b"synthetic")
    mark = Mock(
        kind="review",
        prior=closing.head,
        head="4" * 64,
        evidence=closing.proof,
        content=closing.payload,
    )
    entries = (first, Mock(head=closing.head))

    def frame(done: bool) -> Position:
        ticket = job.worker.ticket
        if done:
            ticket = ticket.model_copy(update={"stopped": job.now})
        head = mark.head if done else closing.head
        last = Mock(
            ticket=ticket,
            head=head,
            entries=(*entries, mark) if done else entries,
            records=records,
            checks=(),
        )
        journal = Mock(
            ticket=ticket,
            steps=steps,
            checkpoints=(first, mark) if done else (first,),
            head=head,
            position=36,
        )
        vote = Mock(
            panel=Mock(key=BOUND),
            journal=journal,
            step=Mock() if done else closing,
            execute=execute,
        )
        vote.phase.return_value = "complete" if done else "advance"
        snap = Mock(slices=(*prior, last), events=())
        return Position(snap, Mock(), journal=journal, gate=Mock(), vote=vote)

    return frame(False), frame(True)


@pytest.mark.parametrize("restart", [False, True])
@pytest.mark.parametrize("lost", [False, True])
def test_committed_seal_no_longer_requires_wake(
    job: _Panel, monkeypatch: pytest.MonkeyPatch, restart: bool, lost: bool
) -> None:
    job.value = "accepted"
    if restart:
        job.now = job.worker.lease.until
        job.row["auth"] = "verification_required"

    def refresh(owner: UUID) -> None:
        assert owner == job.proof.owner and checking_session() is not None
        job.row["auth"] = "authorized"

    def seal(*args: object) -> tuple[str, Worker]:
        held = args[3]
        if restart:
            assert held is None
        else:
            assert isinstance(held, Worker) and held.lease == job.worker.lease
        job.value = "sealed"
        job.scalar.return_value = None
        if lost:
            raise ConnectionError
        return "closed", job.worker

    client, execute = Mock(), Mock(side_effect=seal)
    reader = Mock(side_effect=_closing_frames(job, execute))
    monkeypatch.setattr(Successor, "position", reader)
    # Accounting replay of the 36 settled rows has its own independent tests.
    finding = Finding("answered", False, 0, 15000, "none")
    monkeypatch.setattr(experiment_panel_worker, "inspect", Mock(return_value=finding))
    result = job.queue.run(
        job.engine,
        job.lane(),
        client,
        previous=None if restart else job.worker,
        revalidate=refresh,
    )
    assert result == Result("complete")
    execute.assert_called_once()
    assert reader.call_count == 2
    assert job.scalar.call_count == 2 + int(restart)
    assert len(job.sessions) == 3
    for session in job.sessions:
        query, args = session.execute.call_args.args
        assert "gmi.study_panel_status(" in str(query)
        assert tuple(args.values())[4:7] == (job.queue.ticket, BOUND, HEAD)
    assert current_authorization() is None and checking_session() is None
    assert job.queue.run(job.engine, job.lane(), client) is None
    assert reader.call_count == 2 and len(job.sessions) == 3
    client.assert_not_called()


@pytest.mark.parametrize(
    "reason",
    ["missing", "unconfirmed", "revoked", "expired", "session", "idle", "ticket"],
)
def test_refresh_cannot_replace_or_extend_admission(job: _Panel, reason: str) -> None:
    job.row["auth"] = "verification_required"
    client = Mock()
    job.now = job.worker.lease.until
    job.value = "accepted"

    def refresh(owner: UUID) -> None:
        proof = job.proof
        assert owner == proof.owner
        assert checking_session() == (owner, proof.session, proof.credential_digest)
        current = current_authorization()
        assert current is not None and current == proof
        assert current.admission_deadline == job.until
        if reason != "unconfirmed":
            job.row["auth"] = "authorized"
        if reason == "revoked":
            job.scalar.return_value = None
        elif reason == "expired":
            job.now = job.until
        elif reason == "session":
            install_authorization(replace(proof, session=uuid4()))
        elif reason == "idle":
            install_authorization(proof)  # Later idle deadline, same identity.
        elif reason == "ticket":
            job.row["binding"] = "d" * 64

    verify = None if reason == "missing" else refresh
    with pytest.raises(PermissionError):
        job.queue.run(job.engine, job.lane(), client, revalidate=verify)
    assert current_authorization() is None and checking_session() is None
    assert not job.sessions
    client.assert_not_called()


@pytest.mark.parametrize(
    "observed", ["authorized", "verification_required", "revoked", "foreign", "expired"]
)
def test_midturn_verification_requires_fresh_same_pickup(
    job: _Panel, monkeypatch: pytest.MonkeyPatch, observed: str
) -> None:
    job.value = "accepted"
    client = Mock()
    initial = dict(job.row)
    second = {**initial, "auth": "verification_required"}
    if observed == "foreign":
        second["checkpoint"] = "8" * 64
    job.scalar.side_effect = [
        initial,
        second,
        {**initial, "auth": observed} if observed != "revoked" else None,
    ]
    calls = []

    def refresh(owner: UUID) -> None:
        assert owner == job.proof.owner
        proof = job.proof
        assert checking_session() == (owner, proof.session, proof.credential_digest)
        calls.append(owner)
        if observed == "expired":
            job.now = job.until

    def run(*args: object, **kwargs: object) -> Result:
        active = args[2]
        assert callable(active)
        assert active() == args[1]
        return Result("blocked")

    monkeypatch.setattr("game_market_intel.services.experiment_panel_queue.resume", run)
    if observed == "authorized":
        assert job.queue.run(
            job.engine, job.lane(), client, previous=job.worker, revalidate=refresh
        ) == Result("blocked")
    else:
        with pytest.raises(PermissionError):
            job.queue.run(
                job.engine, job.lane(), client, previous=job.worker, revalidate=refresh
            )
    assert len(calls) == int(observed != "foreign")
    assert job.scalar.call_count == (2 if observed in ("foreign", "expired") else 3)
    assert checking_session() is None and current_authorization() is None
    client.assert_not_called()


def test_no_browser_scope_foreign_worker_or_implicit_resume(job: _Panel) -> None:
    queue, lane, client = job.queue, job.lane(), Mock()
    with authorization_scope(job.proof), pytest.raises(PermissionError):
        queue.run(job.engine, lane, client)
    other = replace(job.worker, bridge=replace(job.bridge, reference_gate=Mock()))
    with pytest.raises(PermissionError):
        queue.run(job.engine, lane, client, previous=other)
    job.scalar.assert_not_called()
    job.scalar.return_value = None
    assert queue.run(job.engine, lane, client) is None
    job.scalar.return_value = job.row
    job.row["binding"] = "d" * 64
    with pytest.raises(PermissionError):
        queue.run(job.engine, lane, client, previous=job.worker)
    assert not job.sessions
    client.assert_not_called()


@pytest.mark.parametrize(
    ("state", "expected"),
    [("accepted", "blocked"), ("inactive", "blocked"), ("reconcile", "reconcile")],
)
def test_no_takeover_or_replay(
    job: _Panel, monkeypatch: pytest.MonkeyPatch, state: str, expected: str
) -> None:
    job.value = state
    if state != "accepted":
        job.now = job.worker.lease.until
    client, reader = Mock(), Mock()
    monkeypatch.setattr(Successor, "position", reader)
    outcome = job.queue.run(job.engine, job.lane(), client)
    assert outcome and outcome.status == expected
    assert len(job.sessions) == 1
    reader.assert_not_called()
    client.assert_not_called()
    assert current_authorization() is None


def test_wake_has_no_usable_result_after_expiry_or_lost_commit(job: _Panel) -> None:
    args = job.engine, job.packet, job.release, job.clock
    job.tx.__exit__.side_effect = ConnectionError
    with pytest.raises(ConnectionError):
        job.queue.wake(*args)
    job.scalar.assert_called_once()

    def expire(*_: object) -> None:
        job.now = job.until

    job.tx.__exit__.side_effect = expire
    with pytest.raises(PermissionError):
        job.queue.wake(*args)
    assert job.scalar.call_count == 2
