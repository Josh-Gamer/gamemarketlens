"""Service startup with synthetic receipts and clocks. No network or database."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy.exc import DBAPIError, OperationalError

from game_market_intel.api.bff_research_observation import (
    BffResearchObservation,
    PanelReplyLost,
)
from game_market_intel.api.bff_study_collection import AdvanceConnection
from game_market_intel.api.bff_study_host import Continuation, Host
from game_market_intel.authentication.business_session import (
    authorization_scope,
    current_authorization,
    install_authorization,
)
from game_market_intel.research_reports.quality_pair.experiment_panel_compact import (
    CHOICE,
)
from game_market_intel.research_reports.quality_pair.experiment_progress import (
    Action,
    Checkpoint,
)
from game_market_intel.services import experiment_panel_launch as launch
from game_market_intel.services.experiment_bridge import (
    Bridge,
    LeaseElapsed,
    ReviewElapsed,
    Worker,
)
from game_market_intel.services.experiment_control import Command, Control, View
from game_market_intel.services.experiment_panel_queue import Intent
from game_market_intel.services.experiment_panel_runtime import PanelRuntime
from game_market_intel.services.experiment_panel_worker import Result
from game_market_intel.services.experiment_successor import Successor
from game_market_intel.services.experiment_timing import monitor
from game_market_intel.storage.postgresql.evaluation_store import EvaluationStore

if TYPE_CHECKING:
    from test_experiment_panel_queue import BOUND, HEAD, NOW, _Panel
    from test_experiment_panel_runtime import (
        _elapsed,
        _grant,
        _registration,
        _with_receipt,
    )
else:
    from tests.unit.test_experiment_panel_queue import BOUND, HEAD, NOW, _Panel
    from tests.unit.test_experiment_panel_runtime import (
        _elapsed,
        _grant,
        _registration,
        _with_receipt,
    )


class _Launch:
    def __init__(self, mp: pytest.MonkeyPatch) -> None:
        job = self.job = _Panel(linked=CHOICE)
        grant = _with_receipt(
            _grant(job).model_copy(
                update=dict(version="independent-panel-v6b", execution="7" * 64)
            )
        )
        self.runtime = PanelRuntime(
            grant, job.packet, job.queue, job.clock, durable_launch=True
        )
        self.runtime._started = True
        ticket = job.worker.ticket
        self.lane = Mock()
        self.lane.study.panel = grant
        self.lane.study.bridge = job.bridge
        self.lane.study.roster.synthetic = False
        self.lane.study.roster.registration = job.packet.seal
        report = Mock(receipt="d" * 64)
        self.lane.review.order.lanes = (Mock(retained=Mock(report=report)),)
        self.part = Mock(ticket=ticket, head=BOUND, entries=(), records=())
        self.snap = Mock(events=(), slices=(Mock(head=HEAD), Mock(), self.part))
        mp.setattr(Bridge, "snapshot", Mock(return_value=self.snap))
        self.mark = Mock(kind="panel", head=HEAD, evidence=BOUND)
        self.journal = Mock(
            ticket=ticket, head=BOUND, steps=(), position=0, checkpoints=()
        )
        self.confirmed = Mock(
            ticket=ticket, head=HEAD, steps=(), position=0, checkpoints=(self.mark,)
        )
        self.vote = Mock(journal=self.journal)
        self.vote.step = Checkpoint("panel", BOUND, BOUND, b"synthetic")
        self.vote.phase.return_value = "advance"
        self.vote.confirm.return_value = self.confirmed
        self.gate = Mock(
            grant=grant,
            snapshot=self.snap,
            panel=self.vote.panel,
            observed_at=NOW,
            until=job.until,
        )
        self.state = Mock(
            vote=self.vote,
            prior=Mock(head=HEAD, report=report, decision=grant.projection),
            trace=None,
            journal=self.journal,
            snapshot=self.snap,
            panel_gate=self.gate,
        )
        self.lane.position.return_value = self.state
        self.bind = Mock(return_value=self.lane)
        self.view = View.following(self.state, grant.seal)
        self.command = Command(
            experiment="controlled-pair-v1",
            registration=grant.seal,
            action="advance",
            ticket=ticket.ticket,
            expected=self.view.cursor,
        )
        self.row: dict[str, object] = dict(job.row)
        self.row.pop("checkpoint")
        self.row.update(
            cursor=self.view.cursor, generation=0, occupied_until=NOW.isoformat()
        )
        job.scalar.return_value = self.row
        self.methods: list[str] = []
        self.claims: list[int] = []
        self.fault = ""
        self.accepted = False

        def execute(method: str, *args: object, **kwargs: object) -> object:
            self.methods.append(method)
            if method == "panel_launch":
                assert args == (
                    ticket.ticket,
                    BOUND,
                    self.view.cursor,
                    grant.history,
                    grant.deadline,
                    job.proof.admission_deadline,
                )
            elif method == "panel_pending":
                return "recovering"
            elif method == "panel_status":
                return "absent"
            elif method == "panel_launch_claim":
                assert kwargs.get("acceptance_until") is not None
                assert args[:2] == (ticket.ticket, BOUND)
                assert args[3:-1] == (self.view.cursor, grant.history, grant.deadline)
                generation = args[-1]
                assert (
                    isinstance(generation, int) and generation == self.row["generation"]
                )
                self.claims.append(generation)
                lease = job.worker.lease.model_copy(
                    update=dict(
                        head=self.part.head,
                        fence=generation + 1,
                        until=job.clock() + timedelta(seconds=60),
                    )
                )
                self.row.update(
                    generation=generation + 1, occupied_until=lease.until.isoformat()
                )
                if self.fault in ("peer", "foreign", "unrelated"):
                    # A concurrent worker committed generation one and died.
                    # The losing transaction never obtains that worker's permit.
                    original = self.fault
                    self.fault = ""
                    if original == "foreign":
                        self.row["cursor"] = "e" * 64
                    raise DBAPIError(
                        None,
                        None,
                        Mock(sqlstate="42501" if original == "unrelated" else "P0002"),
                    )
                if method != self.fault:
                    return lease.model_dump(mode="json")
            elif method == "checkpoint":
                assert args[5:8] == (BOUND, "panel", BOUND)
                cutoff = kwargs["checkpoint_until"]
                assert isinstance(cutoff, datetime) and cutoff <= job.until
                self.journal = self.confirmed
                self.vote.journal = self.state.journal = self.journal
                self.vote.step = Action("skip", HEAD, Mock())
                self.part.entries = (self.mark,)
                self.part.head = HEAD
                if self.fault != method:
                    return HEAD
            elif method == "panel_accept":
                assert not self.accepted
                assert args[5] == HEAD and args[6] == job.until
                self.accepted = True
            else:
                assert method == "authorized"
            if self.fault == method:
                self.fault = ""
                raise ConnectionError("private-simulation")
            return True

        self.write = Mock(side_effect=execute)
        mp.setattr(Bridge, "apply", self.write)
        mp.setattr(Worker, "read", Mock(return_value=self.confirmed))
        mp.setattr(launch, "verify_history", Mock())
        mp.setattr(launch, "independent", Mock())

    def intent(self) -> Intent:
        j = self.job
        item = j.queue.intent(j.engine, j.packet, j.release, j.clock)
        assert item is not None
        return item

    def submit(self) -> object:
        with authorization_scope(self.job.proof):
            return Control().follow(
                self.lane,
                self.command,
                Mock(),
                Mock(),
                review_client=Mock(),
                panel=self.runtime,
            )


def test_submit_uses_original_cursor_without_claim_or_historical_bodies(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = _Launch(monkeypatch)
    assert run.view == View.initial_panel(run.lane, run.snap)
    assert run.submit() == "recovering"
    assert run.methods == ["panel_launch"] and run.runtime._notice.is_set()
    run.lane.position.assert_not_called()
    valid = run.command
    for invalid in (
        valid.model_copy(update={"expected": "0" * 64}),
        valid.model_copy(update={"ticket": uuid4()}),
    ):
        run.command = invalid
        with pytest.raises(PermissionError):
            run.submit()
    assert run.methods == ["panel_launch"]


@pytest.mark.parametrize(
    "field,value",
    [
        ("generation", True),
        ("generation", 2),
        ("cursor", BOUND),
        ("occupied_until", (NOW + timedelta(seconds=1)).isoformat()),
        pytest.param("ticket", str(uuid4()), id="foreign-ticket"),
        ("auth", "revoked"),
        ("cursor", None),
    ],
)
def test_mismatched_or_spent_wake_cannot_claim(
    monkeypatch: pytest.MonkeyPatch, field: str, value: object
) -> None:
    run = _Launch(monkeypatch)
    run.row[field] = value
    with pytest.raises(PermissionError):
        run.intent()
    assert not run.methods


@pytest.mark.parametrize("fault", ["foreign", "unrelated"])
def test_unbound_or_denied_claim_never_qualifies_as_a_lost_race(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    run = _Launch(monkeypatch)
    run.fault = fault
    run.submit()
    with pytest.raises(PermissionError if fault == "foreign" else DBAPIError):
        launch.pickup(run.runtime, run.job.engine, run.bind, None)
    assert run.claims == [0] and "checkpoint" not in run.methods


@pytest.mark.parametrize(
    "fault",
    ["", "panel_launch", "panel_launch_claim", "checkpoint", "panel_accept", "peer"],
)
def test_listener_restores_only_confirmed_progress_after_lost_commit(
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
) -> None:
    run = _Launch(monkeypatch)
    job, runtime = run.job, run.runtime
    run.fault = fault
    sink = Mock()
    with monitor(sink):
        if fault == "panel_launch":
            with pytest.raises(ConnectionError):
                run.submit()
        else:
            assert run.submit() == "recovering"
        # Discard the submitting instance and the HTTP authorization.
        fresh = replace(runtime)
        fresh._started = True
        delays = _elapsed(job, fresh, monkeypatch)

        def read() -> object:
            sql = str(job.conn.execute.call_args.args[0])
            if "study_panel_launch_wake" in sql:
                assert not run.accepted
                return run.row
            assert "study_panel_wake" in sql
            if not run.accepted:
                return None
            return {**job.row, "occupied_until": run.row["occupied_until"]}

        job.scalar.side_effect = read
        work = Mock(return_value=Result("complete", None))
        monkeypatch.setattr(fresh, "_run", work)
        failed = Mock()
        fresh._listen(job.engine, run.bind, Mock(), None, failed)
    assert current_authorization() is None
    assert run.methods.count("panel_launch") == 1
    assert run.methods.count("panel_accept") == run.methods.count("checkpoint") == 1
    assert run.accepted and not fresh._attention.is_set()
    work.assert_called_once()
    expired = fault in ("panel_launch_claim", "checkpoint", "peer")
    assert run.claims == ([0, 1] if expired else [0])
    if expired:
        assert sum(delays) == 60
    if fault == "checkpoint":
        run.gate._books.assert_called_once()
    timeline = [sample for call in sink.call_args_list for sample in call.args[0]]
    assert "private-simulation" not in repr(timeline)
    assert run.view.cursor not in repr(timeline)
    assert {"launch_intent", "launch_books", "launch_accept"} <= {
        s[1] for s in timeline
    }
    if fault:
        assert any(s[-1] == "failed" for s in timeline)


def _service(run: _Launch, monkeypatch: pytest.MonkeyPatch) -> Host:
    job = run.job
    packet = _registration(job)
    run.runtime.packet = packet
    live = replace(job.bridge, registration=packet)
    run.lane.study.bridge = live
    lane = Mock(spec=Successor, study=run.lane.study, review=run.lane.review)
    host = Host(
        Mock(repair=None),
        job.queue.trial,
        job.unit,
        job.clock,
        Mock(),
        Mock(),
        Continuation(Mock(), Mock(return_value=lane)),
        Mock(),
        run.runtime,
    )
    monkeypatch.setattr(Host, "bind", Mock(return_value=lane.study))
    return host


@pytest.mark.parametrize("denied", [True, False])
def test_confirmed_drop_after_intent_does_not_hide_real_denial(
    monkeypatch: pytest.MonkeyPatch, denied: bool
) -> None:
    run = _Launch(monkeypatch)
    host = _service(run, monkeypatch)
    job = run.job
    proof = job.proof
    event = AdvanceConnection(lambda: bool(run.methods), job.clock)
    verify = Mock(side_effect=PermissionError() if denied else None)
    with (
        authorization_scope(proof),
        pytest.raises(PermissionError if denied else PanelReplyLost) as stopped,
    ):
        host.handle(run.command, proof.owner, proof.session, verify, event)
    assert run.methods == ["panel_launch"] and not run.accepted
    logs: list[str] = []
    BffResearchObservation(logs.append).study_failure(stopped.value)
    expected = "permission" if denied else "launch_disconnected"
    assert expected in logs[0] and run.view.cursor not in logs[0]


@pytest.mark.parametrize(
    ("fault", "expected"),
    [
        (ReviewElapsed, "review_expired"),
        (LeaseElapsed, "lease_expired"),
        (PermissionError, "permission"),
        (ValueError, "validation"),
    ],
)
def test_launch_expiry_diagnostic(fault: type[Exception], expected: str) -> None:
    import json

    logs: list[str] = []
    BffResearchObservation(logs.append).study_failure(fault("private-sentinel"))
    (record,) = logs
    assert json.loads(record)["reason"] == expected
    assert "private-sentinel" not in record


def test_live_guard_rebinding_cannot_extend_login_or_change_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = _Launch(monkeypatch)
    job = run.job
    host = _service(run, monkeypatch)
    later = replace(job.proof, idle_deadline=job.proof.deadline)
    original = job.proof

    def refresh() -> object:
        install_authorization(later)
        return run.snap

    monkeypatch.setattr(Bridge, "snapshot", Mock(side_effect=refresh))
    with authorization_scope(original):
        response = host.handle(
            run.command, original.owner, original.session, Mock(), lambda: False
        )
    assert response == {
        "status": "recovering",
        "ticket": str(job.queue.ticket),
        "cursor": run.view.cursor,
    }
    assert run.write.call_args.args[-1] == original.admission_deadline
    later = replace(original, session=uuid4())
    with authorization_scope(original), pytest.raises(PermissionError):
        host.handle(
            run.command, original.owner, original.session, Mock(), lambda: False
        )
    assert run.methods == ["panel_launch"]


@pytest.mark.parametrize("checkpoint", [False, True])
def test_lost_reply_reads_only_same_pending_task(
    monkeypatch: pytest.MonkeyPatch, checkpoint: bool
) -> None:
    run = _Launch(monkeypatch)
    job = run.job
    key = str(job.queue.ticket)
    rows: list[object] = [
        ("ticket", 0, 0, {"ticket": {"ticket": key, "binding": BOUND}}, None)
    ]
    if checkpoint:
        mark = dict(ticket=key, evidence=BOUND, head=HEAD, kind="panel")
        rows.append(("entry", 0, 1, mark, None))
    monkeypatch.setattr(EvaluationStore, "receipts", Mock(return_value=rows))
    monkeypatch.setattr(Bridge, "current", Mock())
    with authorization_scope(job.proof):
        found = run.runtime.progress(job.bridge, locate=True)
        assert found == {"lane": 0}
        pending = run.runtime.progress(job.bridge)
        assert pending and pending["status"] == "blocked"
        assert pending["panel"] == "recovering" and pending["ticket"] == key
        assert pending["contacts"] == 0
        run.runtime._attention.set()
        blocked = run.runtime.progress(job.bridge)
        assert blocked and blocked["panel"] == "reconcile"
    assert set(run.methods) <= {"panel_pending", "panel_status"}
    run.lane.position.assert_not_called()


def test_concurrent_checkpoint_never_validates_the_old_statement(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from game_market_intel.services.experiment_statement import (
        PanelMarkAppeared,
        confirm,
    )

    run = _Launch(monkeypatch)
    run.snap.slices = (run.part,)
    meta: dict[str, object] = dict(
        kind="panel", evidence=BOUND, checksum=HEAD, ticket=str(run.job.queue.ticket)
    )
    with pytest.raises(PanelMarkAppeared):
        confirm(run.job.bridge, run.snap, (("entry", 0, 1, meta, HEAD),))
    for key in meta:
        bad = {**meta, key: "different"}
        with pytest.raises(ValueError) as denied:
            confirm(run.job.bridge, run.snap, (("entry", 0, 1, bad, HEAD),))
        assert type(denied.value) is ValueError


@pytest.mark.parametrize("drift", [False, True, "competitor"])
def test_password_refresh_rechecks_original_intent(
    monkeypatch: pytest.MonkeyPatch, drift: bool | str
) -> None:
    run = _Launch(monkeypatch)
    run.row["auth"] = "verification_required"
    item = run.intent()
    run.row["auth"] = "authorized"
    if drift == "competitor":
        run.row.update(
            generation=1, occupied_until=run.job.worker.lease.until.isoformat()
        )
        launch.recover(run.runtime, run.job.engine, item, run.bind, Mock())
        assert not run.methods
        run.bind.assert_not_called()
    elif drift:
        run.row["cursor"] = HEAD
        with pytest.raises(PermissionError):
            launch.recover(run.runtime, run.job.engine, item, run.bind, Mock())
        assert run.methods == []
    else:
        review = Mock()
        launch.recover(run.runtime, run.job.engine, item, run.bind, review)
        review.assert_called_once_with(run.job.proof.owner)
        assert run.accepted


@pytest.mark.parametrize("late", ["status", "sql", "postcommit", "none"])
def test_acceptance_bounds_status_and_write_without_extending_or_shortening_session(
    monkeypatch: pytest.MonkeyPatch, late: str
) -> None:
    job = _Panel(linked=CHOICE)
    deadline = NOW + timedelta(seconds=5)
    grant = _grant(job)
    runtime = PanelRuntime(grant, job.packet, job.queue, job.clock, durable_launch=True)
    runtime._started = True
    bridge = replace(job.bridge, panel_gate=Mock(until=deadline))
    worker = replace(job.worker, bridge=bridge)
    journal = Mock(
        ticket=worker.ticket,
        head=HEAD,
        steps=(),
        position=0,
        checkpoints=(Mock(kind="panel", evidence=BOUND, head=HEAD),),
    )
    calls: list[str] = []

    def execute(_scope: object, method: str, args: tuple[object, ...]) -> object:
        calls.append(method)
        if method == "panel_status":
            if late == "status":
                job.now = deadline
            return "absent"
        assert method == "panel_accept"
        assert args[6] == job.proof.admission_deadline > deadline
        if late == "sql":
            job.now = deadline
        return True

    if late == "postcommit":

        def commit() -> None:
            if calls[-1] == "panel_accept":
                job.now = deadline

        job.committed.side_effect = commit

    monkeypatch.setattr(Bridge, "current", Mock())
    monkeypatch.setattr(EvaluationStore, "apply", Mock(side_effect=execute))
    with authorization_scope(job.proof):
        if late == "none":
            runtime.admit(worker, journal, checked_until=deadline)
        else:
            with pytest.raises(TimeoutError if late == "status" else ReviewElapsed):
                runtime.admit(worker, journal, checked_until=deadline)
    assert calls == (
        ["panel_status"] if late == "status" else ["panel_status", "panel_accept"]
    )
    assert job.committed.call_count == (2 if late in ("none", "postcommit") else 1)
    assert job.clock() < worker.lease.until < worker.ticket.deadline


@pytest.mark.parametrize("late", ["missing", "later", "before", "precommit", "none"])
def test_bounded_claim_before_sql_and_commit(
    monkeypatch: pytest.MonkeyPatch, late: str
) -> None:
    job = _Panel(linked=CHOICE)
    deadline = NOW + timedelta(seconds=5)
    bridge = replace(job.bridge, panel_gate=Mock(until=deadline))
    cutoff = deadline + timedelta(seconds=1) if late == "later" else deadline
    if late == "before":
        job.now = deadline

    def apply(*_args: object) -> bool:
        if late == "precommit":
            job.now = deadline
        return True

    call = Mock(side_effect=apply)
    monkeypatch.setattr(Bridge, "current", Mock())
    monkeypatch.setattr(EvaluationStore, "apply", call)

    def claim() -> object:
        return bridge.apply(
            "panel_launch_claim",
            job.worker.ticket.ticket,
            BOUND,
            job.proof.owner,
            HEAD,
            _grant(job).history,
            job.worker.ticket.deadline,
            1,
            acceptance_until=None if late == "missing" else cutoff,
        )

    with authorization_scope(job.proof):
        if late == "none":
            assert claim() is True
        elif late in {"missing", "later"}:
            with pytest.raises(PermissionError, match="deadline"):
                claim()
        else:
            with pytest.raises(ReviewElapsed):
                claim()
    assert call.call_count == int(late in {"none", "precommit"})
    assert job.committed.call_count == int(late == "none")


def test_only_observation_expiry_is_recoverable() -> None:
    from game_market_intel.services.experiment_panel_gate import require_observation

    end = NOW + timedelta(seconds=90)
    deadline = end + timedelta(seconds=30)
    require_observation(NOW, end - timedelta(microseconds=1), end, deadline)
    with pytest.raises(ReviewElapsed):
        require_observation(NOW, end, end, deadline)
    for at in (deadline, NOW - timedelta(microseconds=1)):
        with pytest.raises(PermissionError) as denied:
            require_observation(NOW, at, end, deadline)
        assert type(denied.value) is PermissionError


def _driver(state: str | None, *, disconnected: bool = False) -> OperationalError:
    return OperationalError(
        None, None, Mock(sqlstate=state), connection_invalidated=disconnected
    )


@pytest.mark.parametrize("stage", ["wake", "intent", "review"])
@pytest.mark.parametrize("state", ["55P03", "08006", None])
def test_startup_recovers_only_through_fresh_reads_before_claim(
    monkeypatch: pytest.MonkeyPatch, stage: str, state: str | None
) -> None:
    run = _Launch(monkeypatch)
    job, runtime = run.job, run.runtime
    assert run.submit() == "recovering"
    waits = _elapsed(job, runtime, monkeypatch)
    error = _driver(state, disconnected=state is None)
    rows: list[object] = [None, run.row]
    if stage == "wake":
        rows.insert(0, error)
    elif stage == "intent":
        rows = [None, error, *rows]
    else:
        run.gate.review.side_effect = [error, None]
        rows = [None, run.row, *rows]
    delay = 2 if stage == "wake" else 1
    until = job.worker.lease.until + timedelta(seconds=delay)
    rows.append({**job.row, "occupied_until": until.isoformat()})
    job.scalar.side_effect = rows
    work = Mock(return_value=Result("complete"))
    monkeypatch.setattr(runtime, "_run", work)
    failed = Mock()
    runtime._listen(job.engine, run.bind, Mock(), None, failed)
    failed.assert_called_once_with(error)
    assert waits == [delay] and job.scalar.call_count == len(rows)
    assert run.gate.review.call_count == (2 if stage == "review" else 1)
    assert run.claims == [0] and run.accepted and not runtime._attention.is_set()
    for method in ("panel_launch", "checkpoint", "panel_accept"):
        assert run.methods.count(method) == 1
    work.assert_called_once()
    assert current_authorization() is None


@pytest.mark.parametrize("stage", ["wake", "intent", "review"])
@pytest.mark.parametrize(
    "fault", ["lock", "binding", "revoked", "unknown", "cancel", "denied"]
)
def test_startup_stops_before_claim_on_refusal_or_exhaustion(
    monkeypatch: pytest.MonkeyPatch, stage: str, fault: str
) -> None:
    run = _Launch(monkeypatch)
    job, runtime = run.job, run.runtime
    assert run.submit() == "recovering"
    waits = _elapsed(job, runtime, monkeypatch)
    rows: list[object]
    error: Exception = {
        "lock": _driver("55P03"),
        "binding": ValueError(),
        "revoked": PermissionError(),
        "unknown": _driver(None),
        "cancel": _driver("57014"),
        "denied": _driver("42501", disconnected=True),
    }[fault]
    if stage == "review":
        run.gate.review.side_effect = error
        rows = [None, run.row]
    else:
        problem: object = error
        source = job.row if stage == "wake" else run.row
        if fault == "binding":
            problem = {**source, "ticket": str(uuid4())}
        if fault == "revoked":
            problem = {**source, "auth": "revoked"}
        rows = [problem] if stage == "wake" else [None, problem]
    attempts = 3 if fault == "lock" else 1
    # Failed launch recovery may only reconcile a committed acceptance.
    reads = rows * attempts + ([] if stage == "wake" else [None])
    job.scalar.side_effect = reads
    work, failed = Mock(), Mock()
    monkeypatch.setattr(runtime, "_run", work)
    runtime._listen(job.engine, run.bind, Mock(), None, failed)
    assert job.scalar.call_count == len(reads) and failed.call_count == attempts
    expected = [2, 4] if stage == "wake" else [1, 3]
    assert waits == (expected if attempts == 3 else [])
    assert runtime._attention.is_set() and not run.claims and not run.accepted
    assert run.methods.count("panel_launch") == 1
    assert set(run.methods) <= {"panel_launch", "panel_pending", "authorized"}
    work.assert_not_called()


def test_startup_alternating_read_failures_share_one_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = _Launch(monkeypatch)
    job, runtime = run.job, run.runtime
    waits = _elapsed(job, runtime, monkeypatch)
    job.scalar.side_effect = [ConnectionError(), None, _driver("55P03"), TimeoutError()]
    failed = Mock()
    runtime._listen(job.engine, run.bind, Mock(), None, failed)
    assert waits == [2, 3] and failed.call_count == 3
    assert runtime._attention.is_set() and not run.methods
    run.bind.assert_not_called()


def test_initial_read_backoff_must_fit_before_the_existing_deadline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = _Launch(monkeypatch)
    job, runtime = run.job, run.runtime
    job.now = runtime.grant.deadline - timedelta(seconds=2)
    waits = _elapsed(job, runtime, monkeypatch)
    job.scalar.side_effect = _driver("55P03")
    runtime._listen(job.engine, run.bind, Mock(), None, Mock())
    assert runtime._attention.is_set() and not waits
    assert job.scalar.call_count == 1 and not run.methods


@pytest.mark.parametrize("change", ["gone", "binding", "session", "idle"])
def test_waiting_for_a_lease_cannot_forget_a_confirmed_start(
    monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    run = _Launch(monkeypatch)
    job, runtime = run.job, run.runtime
    waits = _elapsed(job, runtime, monkeypatch)
    changed = {
        "gone": None,
        "binding": {**job.row, "binding": "1" * 64},
        "session": {**job.row, "session_id": str(uuid4())},
        "idle": {
            **job.row,
            "session_idle_deadline": (NOW + timedelta(minutes=16)).isoformat(),
        },
    }[change]
    job.scalar.side_effect = [job.row, changed]
    work = Mock()
    monkeypatch.setattr(runtime, "_run", work)
    runtime._listen(job.engine, run.bind, Mock(), None, Mock())
    assert waits == [60] and job.scalar.call_count == 2
    assert runtime._attention.is_set() and not run.methods
    work.assert_not_called()


def test_empty_startup_resets_only_the_transient_idle_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = _Launch(monkeypatch)
    job, runtime = run.job, run.runtime
    waits = _elapsed(job, runtime, monkeypatch)
    job.scalar.return_value = None
    transient = [ConnectionError(), TimeoutError()]
    wake = Mock(side_effect=[*transient, False, *transient, ReviewElapsed()])
    monkeypatch.setattr(launch, "pickup", wake)
    failure = Mock()
    runtime._listen(job.engine, run.bind, Mock(), None, failure)
    assert waits == [1, 3, 30, 1, 3]
    assert failure.call_count == 5 and wake.call_count == 6
    assert runtime._attention.is_set() and not run.methods


@pytest.mark.parametrize("reason", ["lease", "gate", "unauthorized", "invalid"])
def test_only_verified_internal_deadlines_qualify_for_new_readback(
    monkeypatch: pytest.MonkeyPatch, reason: str
) -> None:
    run = _Launch(monkeypatch)
    job, runtime = run.job, run.runtime
    waits = _elapsed(job, runtime, monkeypatch)
    job.scalar.return_value = None
    # A real worker with insufficient time is distinguishable from revocation.
    job.now = job.worker.lease.until
    with pytest.raises(LeaseElapsed) as expired:
        job.worker.args(HEAD)
    refusal = {
        "lease": expired.value,
        "gate": ReviewElapsed(),
        "unauthorized": PermissionError(),
        "invalid": ValueError(),
    }[reason]
    pickup = Mock(side_effect=[refusal, False])
    monkeypatch.setattr(launch, "pickup", pickup)
    original_wait = runtime._notice.wait

    def wait(seconds: float | None = None) -> bool:
        if seconds == 30:
            runtime.close()
            return True
        return original_wait(seconds)

    monkeypatch.setattr(runtime._notice, "wait", wait)
    runtime._listen(job.engine, run.bind, Mock(), None, Mock())
    retry = reason in ("gate", "lease")
    assert waits == ([1.0] if retry else [])
    assert runtime._attention.is_set() != retry
    assert pickup.call_count == (2 if retry else 1)
    assert not run.methods


def test_no_ambient_session_or_authorization_extension(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = _Launch(monkeypatch)
    item = run.intent()
    with authorization_scope(run.job.proof), pytest.raises(PermissionError):
        launch.recover(run.runtime, run.job.engine, item, run.bind, None)
    with pytest.raises(PermissionError):
        launch.recover(
            run.runtime,
            run.job.engine,
            replace(item, until=run.job.proof.deadline),
            run.bind,
            None,
        )
    assert not run.methods


@pytest.mark.parametrize("stop", ["active", "books", "cursor", "expired", "revoked"])
def test_stale_or_unconfirmed_intent_never_enters_paid_path(
    monkeypatch: pytest.MonkeyPatch, stop: str
) -> None:
    run = _Launch(monkeypatch)
    item = run.intent()
    if stop == "revoked":
        run.runtime.close()
    if stop == "cursor":
        item = replace(item, cursor=HEAD)
    if stop == "active":
        item = replace(item, occupied_until=run.job.worker.lease.until, generation=1)
    if stop == "expired":
        run.job.now = item.until
    if stop == "books":
        run.gate.review.side_effect = PermissionError()
    with pytest.raises(PermissionError):
        launch.recover(run.runtime, run.job.engine, item, run.bind, None)
    assert not run.claims and not run.accepted
