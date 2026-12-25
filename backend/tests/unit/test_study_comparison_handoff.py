"""Synthetic SC153 receipts through the real command adapter and worker handoff."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from threading import Event
from time import monotonic
from unittest.mock import AsyncMock, MagicMock, Mock
from uuid import UUID, uuid4

import pytest
from starlette.requests import Request

from game_market_intel.api import bff_quality_study as http
from game_market_intel.api import bff_study_collection as collection
from game_market_intel.api import bff_study_host as adapter
from game_market_intel.api.bff_study_collection import (
    ComparisonRequest,
    Pickup,
    Recovery,
    wake,
)
from game_market_intel.api.bff_study_host import Continuation, Host, _study_checks
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
    current_authorization,
)
from game_market_intel.authentication.password_revalidation_scope import (
    check_deadline,
    checking_session,
)
from game_market_intel.authentication.research_session_policy import V3
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.research_reports.quality_pair.experiment_native_layout import (
    contacts,
)
from game_market_intel.services.experiment_control import Command, Control, View
from game_market_intel.services.experiment_fresh_run import Run
from game_market_intel.services.experiment_source_review import Witness
from game_market_intel.services.experiment_steps import Steps
from game_market_intel.services.experiment_successor import Successor
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
)

_NOW = datetime(2026, 12, 1, tzinfo=UTC)
_SEAL = "e" * 64
_HEAD = "d" * 64


def _proof() -> BusinessSessionAuthorization:
    return BusinessSessionAuthorization(
        uuid4(), uuid4(), b"s" * 32, _NOW + timedelta(minutes=4)
    )


def _host(lane: Mock, clock: Callable[[], datetime]) -> Host:
    return Host(
        Mock(repair=None),
        uuid4(),
        Mock(),
        clock,
        Mock(),
        Mock(),
        Continuation(Mock(), Mock(return_value=lane)),
    )


def _wake_row(
    proof: BusinessSessionAuthorization, ticket: UUID, until: datetime
) -> dict[str, str]:
    return {
        "ticket": str(ticket),
        "cursor": _HEAD,
        "session_id": str(proof.session),
        "session_policy": proof.policy_version,
        "credential_digest": proof.credential_digest.hex(),
        "session_deadline": proof.deadline.isoformat(),
        "session_idle_deadline": proof.admission_deadline.isoformat(),
        "trigger_before": until.isoformat(),
        "auth": "verification_required",
    }


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("auth", "revoked"),
        ("cursor", "x" * 64),
        ("credential_digest", "a" * 63),
        ("ticket", str(UUID(int=0))),
        ("session_id", "bad"),
        ("session_policy", "other"),
        ("session_deadline", _NOW.replace(tzinfo=None).isoformat()),
        ("session_idle_deadline", (_NOW + timedelta(minutes=5)).isoformat()),
        ("trigger_before", (_NOW + timedelta(seconds=61)).isoformat()),
        ("extra", "unexpected"),
    ],
)
def test_wake_rejects_invalid_proof_or_late_trigger(field: str, value: str) -> None:
    proof = replace(
        _proof(), policy_version=V3, idle_deadline=_NOW + timedelta(minutes=1)
    )
    row = _wake_row(proof, uuid4(), proof.admission_deadline)
    row[field] = value
    engine = MagicMock()
    conn = engine.begin.return_value.__enter__.return_value
    conn.scalar.return_value = row
    with pytest.raises(PermissionError):
        wake(engine, proof.owner, uuid4(), _SEAL, "a" * 40)
    conn.scalar.assert_called_once()


@pytest.mark.parametrize("outcome", ["empty", "stop", "busy", "lost_commit"])
def test_no_pickup_after_stop_contention_or_unknown_commit(
    monkeypatch: pytest.MonkeyPatch, outcome: str
) -> None:
    proof = _proof()
    engine = MagicMock()
    tx = engine.begin.return_value
    conn = tx.__enter__.return_value
    observed = Mock()
    monkeypatch.setattr(collection, "_OBSERVATION", observed)
    pickup = Pickup()
    pickup.poll = lambda: wake(engine, proof.owner, uuid4(), _SEAL, "a" * 40)

    def commit(*args: object) -> None:
        if outcome == "lost_commit":
            raise ConnectionError
        if outcome == "stop":
            pickup.stop.set()

    tx.__exit__.side_effect = commit
    conn.scalar.return_value = (
        None if outcome == "empty" else _wake_row(proof, uuid4(), proof.deadline)
    )
    consume = Mock()
    pickup.listen(lambda: outcome == "busy", consume)
    consume.assert_not_called()
    assert tx.__exit__.call_count == conn.scalar.call_count == int(outcome != "busy")
    assert observed.study_failure.call_count == int(outcome == "lost_commit")
    if outcome == "lost_commit":
        assert isinstance(observed.study_failure.call_args.args[0], ConnectionError)


@pytest.mark.parametrize(
    "outcome",
    [
        "authorized",
        "reverified",
        "revoked",
        "missing",
        "late",
        "idle_expired",
        "stopped",
        "different_owner",
    ],
)
def test_startup_revalidates_only_original_session_after_wake_commit(
    monkeypatch: pytest.MonkeyPatch, outcome: str
) -> None:
    proof = replace(
        _proof(), policy_version=V3, idle_deadline=_NOW + timedelta(minutes=2)
    )
    now = _NOW
    host = _host(Mock(), lambda: now)
    ticket, study = uuid4(), uuid4()
    packet = Mock(trial=host.trial, deployment=host.config.release, seal=_SEAL)
    packet.order.owner = proof.owner
    packet.order.rules.study = study
    monkeypatch.setattr(Registration, "model_validate_json", Mock(return_value=packet))
    until = _NOW + timedelta(seconds=30)
    if outcome == "idle_expired":
        until = now = proof.admission_deadline
    row = _wake_row(proof, ticket, until)
    if outcome == "authorized":
        row["auth"] = "authorized"
    engine = MagicMock()
    tx = engine.begin.return_value
    conn = tx.__enter__.return_value
    conn.scalar.side_effect = [{"waiting": True}, row]
    observed = Mock()
    monkeypatch.setattr(collection, "_OBSERVATION", observed)
    # No transaction may survive the wait or the session verification.
    wait = Mock(side_effect=lambda delay: tx.__exit__.assert_called_once())
    monkeypatch.setattr(host._pickup.stop, "wait", wait)

    def commit(*args: object) -> None:
        if outcome == "different_owner":
            packet.order.owner = uuid4()

    tx.__exit__.side_effect = commit

    def original() -> None:
        assert tx.__exit__.call_count == 2
        active = current_authorization()
        assert active is not None and active == proof
        assert active.idle_deadline == proof.idle_deadline

    def revalidate(owner: UUID) -> None:
        nonlocal now
        original()
        assert owner == proof.owner
        assert checking_session() == (owner, proof.session, proof.credential_digest)
        assert 0 < check_deadline(60) - monotonic() <= (until - now).total_seconds()
        if outcome == "revoked":
            raise SessionAuthorizationRequired()
        if outcome == "late":
            now = until
        if outcome == "stopped":
            host._pickup.stop.set()

    def handle(
        command: Command,
        owner: UUID,
        session: UUID,
        authorize: Callable[[], None],
        cancelled: Callable[[], bool],
        *,
        pickup_until: datetime,
    ) -> None:
        original()
        assert checking_session() is None
        assert (owner, session) == (proof.owner, proof.session)
        assert command.action == "resume" and command.registration == _SEAL
        assert (command.ticket, command.expected) == (ticket, _HEAD)
        assert pickup_until == until and not cancelled()
        authorize()

    check = Mock(side_effect=revalidate)
    takeover = Mock(side_effect=handle)
    monkeypatch.setattr(Host, "handle", takeover)
    caller = _proof()
    try:
        with authorization_scope(caller):
            host.activate(engine, None if outcome == "missing" else check)
            host._comparisons.submit(lambda: None).result(timeout=5)
            assert current_authorization() is caller
    finally:
        host.close()
    wait.assert_called_once_with(1.0)
    assert conn.scalar.call_count == 2
    assert conn.scalar.call_args.args[1] == dict(
        o=proof.owner, s=study, p=_SEAL, r=host.config.release
    )
    assert check.call_count == int(
        outcome in ("reverified", "revoked", "late", "stopped")
    )
    accepted = outcome in ("authorized", "reverified")
    assert takeover.call_count == int(accepted)
    assert observed.study_failure.call_count == int(not accepted)
    if not accepted:
        error = observed.study_failure.call_args.args[0]
        assert isinstance(
            error,
            SessionAuthorizationRequired if outcome == "revoked" else PermissionError,
        )


@pytest.mark.parametrize(
    "outcome", ["acquired", "expired_waiting", "expired_reading", "unknown", "taken"]
)
def test_restart_waits_for_read_and_rechecks_before_one_claim(
    monkeypatch: pytest.MonkeyPatch, outcome: str
) -> None:
    now = _NOW
    deadline = now + timedelta(seconds=5)
    control = Control()
    lane = Mock(spec=Successor)
    lane.study = Mock()
    bridge = lane.study.bridge
    bridge.registration.seal = _SEAL
    bridge.clock.side_effect = lambda: now
    ticket = uuid4()
    lane.plan = Mock(ticket=ticket)
    state = Mock(vote=None)
    state.journal.ticket.lane = 2
    state.journal.ticket.ticket = ticket
    state.journal.checkpoints = (Mock(),)
    state.journal.position = 2
    view = View("advance", 2, ticket, "b" * 64, _HEAD, 0)
    monkeypatch.setattr(Control, "_fresh_view", Mock(return_value=view))
    bridge.apply.return_value = "resumable"
    cursor = control._comparison_view(lane.study, view).cursor
    read = Command(experiment="controlled-pair-v1", action="read", registration=_SEAL)
    take = Command(
        experiment="controlled-pair-v1",
        action="resume",
        registration=_SEAL,
        ticket=ticket,
        expected=cursor,
    )
    started, release, waiting = Event(), Event(), Event()
    gate = control._gate
    observed = Mock(wraps=gate)

    def acquire(*, timeout: float) -> bool:
        if timeout > 0:
            waiting.set()
        return gate.acquire(timeout=timeout)

    def position() -> Mock:
        nonlocal now
        if not started.is_set():
            started.set()
            assert release.wait(5)
        elif outcome == "expired_reading":
            now = deadline
        elif outcome == "unknown":
            bridge.apply.return_value = "unknown"
        elif outcome == "taken":
            bridge.apply.return_value = "running"
        return state

    observed.acquire.side_effect = acquire
    monkeypatch.setattr(control, "_gate", observed)
    lane.position.side_effect = position
    handoff = Mock()
    with ThreadPoolExecutor(max_workers=2) as pool:
        page = pool.submit(control.follow, lane, read, Mock(), Mock())
        try:
            assert started.wait(5)
            pickup = pool.submit(
                control.follow,
                lane,
                take,
                Mock(),
                Mock(),
                handoff=handoff,
                pickup_until=deadline,
            )
            assert waiting.wait(5)
            assert gate.locked() and not lane.claim.called
            if outcome == "expired_waiting":
                now = deadline
        finally:
            release.set()
        result = page.result(timeout=5)
        assert isinstance(result, View) and result.collection == "resumable"
        if outcome != "acquired":
            with pytest.raises(PermissionError):
                pickup.result(timeout=5)
            lane.claim.assert_not_called()
            handoff.assert_not_called()
            assert not gate.locked() and not control.collecting()
            return
        assert pickup.result(timeout=5) == "accepted"
    assert control.collecting() and gate.locked()
    # Reads remain available while the single detached worker owns the gate.
    progress = control.follow(lane, read, Mock(), Mock())
    assert isinstance(progress, View) and progress.collection == "running"
    with pytest.raises(PermissionError):
        control.follow(lane, take, Mock(), Mock(), handoff=handoff, pickup_until=now)
    assert lane.position.call_count == 2
    lane.claim.assert_called_once()
    assert lane.claim.call_args.kwargs == {"resume": cursor}
    handoff.assert_called_once()
    assert handoff.call_args.args[:2] == (lane.claim.return_value, cursor)
    handoff.call_args.args[2](None)
    assert not gate.locked() and not control.collecting()


@pytest.mark.parametrize(
    ("recovering", "disconnect"),
    [(False, False), (False, True), (True, False)],
)
def test_drop_http_receipt_read_after_restart_and_explicit_seal(
    monkeypatch: pytest.MonkeyPatch, recovering: bool, disconnect: bool
) -> None:
    proof = _proof()
    now = _NOW
    ticket = uuid4()
    lane = Mock(spec=Successor)
    study = Mock()
    bridge = study.bridge
    lane.study = study
    bridge.clock.side_effect = lambda: now
    bridge.registration.seal = _SEAL
    lane.plan = Mock(ticket=ticket)
    lane.position.return_value.vote = None
    journal = lane.position.return_value.journal
    journal.ticket.ticket = ticket
    journal.ticket.lane = 2
    journal.checkpoints = (Mock(),)
    journal.position = 2
    journal.references = (uuid4(), uuid4())
    journal.steps = ()
    journal.ticket.references.return_value = journal.references
    worker = Mock(ticket=journal.ticket, bridge=bridge)
    worker.lease.head = _HEAD
    worker.lease.until = _NOW + timedelta(seconds=180)
    worker.args.return_value = (ticket, "bound", uuid4(), 1, uuid4(), _HEAD)
    run: Mock = lane.claim.return_value
    run.worker = worker
    run.sources.journal = journal
    journal.head = _HEAD
    view = View("advance", 2, ticket, "b" * 64, _HEAD, 0)
    monkeypatch.setattr(Control, "_fresh_view", Mock(return_value=view))
    status = "resumable" if recovering else "ready"
    claim = "comparison_resume" if recovering else "comparison_accept"
    writes: list[str] = []
    started, resume, finished = Event(), Event(), Event()
    disconnected: list[Callable[[], bool]] = []
    runtime = Mock()
    host = _host(lane, lambda: now)
    restarted = _host(lane, lambda: now)
    context = Mock(
        user_id=proof.owner,
        session_id=proof.session,
        credential_digest=proof.credential_digest,
        policy_version=proof.policy_version,
    )
    lost = Event()

    def check(*args: object, **kwargs: object) -> Mock:
        # Hold only the final HTTP acknowledgement. The Worker has already
        # detached. Let the real ASGI watcher observe the connection loss.
        if disconnect and writes == ["comparison_accept"]:
            assert lost.wait(5)
        return context

    async def disconnect_after_acceptance() -> bool:
        nonlocal now
        if not started.is_set():
            return False
        now = _NOW + timedelta(seconds=62)
        # await_connected_worker sets its cancellation event on returning True.
        asyncio.get_running_loop().call_soon(lost.set)
        return True

    checks = Mock(side_effect=check)
    monkeypatch.setattr(http, "authorize_strategy", checks)

    def bind(
        _host: Host,
        owner: UUID,
        session: UUID,
        authorize: Callable[[], None],
        cancelled: Callable[[], bool],
    ) -> Mock:
        assert (owner, session) == (proof.owner, proof.session)
        authorize()
        if not disconnected and status in ("ready", "resumable"):
            bridge.authorize = authorize
            bridge.cancelled = cancelled
        return study

    monkeypatch.setattr(Host, "bind", bind)

    def apply(method: str, *args: object) -> object:
        nonlocal status
        if method == "comparison_accept":
            assert status == "ready" and args == (*worker.args(_HEAD), cursor)
            writes.append(method)
            status = "running"
            return True
        if method == "comparison_progress" and args == (None, None):
            return "absent" if status == "ready" else status
        assert method == "comparison_progress" and args[0] == ticket
        if cursor is not None and args[1] != cursor:
            raise PermissionError
        return status

    bridge.apply.side_effect = apply

    def acquire(*args: object, **kwargs: object) -> Mock:
        nonlocal status, now
        if status == "resumable":
            assert recovering and args[1] is None and kwargs == {"resume": cursor}
            writes.append("comparison_resume")
            status = "running"
            # The claim was committed in time, but its acknowledgement was late.
            now += timedelta(seconds=11)
        elif status == "approved" and not recovering:
            assert args[1] is None and kwargs == {"resume": approved["cursor"]}
            writes.append("recover_seal")
        else:
            assert not kwargs
            if status == "approved":
                assert args[1] is not None
        return run

    lane.claim.side_effect = acquire

    async def step(*, collect_only: bool = False, require_witness: bool = False) -> str:
        nonlocal status
        if require_witness:
            assert not collect_only and status == "approved"
            status = "sealed"
            writes.append("seal")
            return "recorded"
        try:
            assert collect_only and status == "running"
            started.set()
            assert resume.wait(5)
            assert current_authorization() is proof
            assert not bridge.cancelled()
            bridge.authorize()
            writes.append("collect")
            status = "proposed"
            return "wait"
        finally:
            finished.set()

    run.step.side_effect = step

    def call(
        target: Host, action: str, expected: object = None, *, code: int = 200
    ) -> dict[str, object]:
        body = dict(experiment="controlled-pair-v1", action=action, registration=_SEAL)
        if action == "locate":
            del body["registration"]
        if expected is not None:
            body.update(ticket=str(ticket), expected=str(expected))
        raw = json.dumps(body).encode()
        request = Mock(spec=Request)
        request.receive = AsyncMock(return_value={"type": "http.request", "body": raw})
        request.is_disconnected = AsyncMock(return_value=False)
        if disconnect and action == "advance" and not writes:
            request.is_disconnected.side_effect = disconnect_after_acceptance
        runtime.strategy.controlled_study = target
        with authorization_scope(proof):
            response = asyncio.run(
                http.quality_study_request(request, runtime, Mock(), len(raw))
            )
        assert response.status_code == code
        payload: dict[str, object] = json.loads(bytes(response.body))["data"] or {}
        return payload

    cursor: object = None
    try:
        first = call(host, "read")
        cursor = first["cursor"]
        assert first["collection"] == status
        checks.reset_mock()
        bridge.apply.reset_mock()
        located = call(restarted, "locate")
        bridge.apply.assert_called_once_with("comparison_progress", None, None)
        assert located == (
            {"found": True, "registration": _SEAL} if recovering else {"found": False}
        )
        assert all(not c.kwargs["activity"] for c in checks.call_args_list)
        # An accepted request must never be submitted as a new task again.
        call(host, "advance" if recovering else "resume", cursor, code=403)
        assert call(restarted, "progress", cursor)["status"] == status
        assert not writes and not lane.claim.called
        checks.reset_mock()
        if recovering:
            call(host, "resume", cursor, code=403)
            checks.reset_mock()
            assert not writes
            packet = bridge.registration
            packet.order.owner = proof.owner
            packet.trial = host.trial
            packet.deployment = host.config.release
            monkeypatch.setattr(
                Registration, "model_validate_json", Mock(return_value=packet)
            )
            assert isinstance(cursor, str)
            pickup = Mock(
                side_effect=[
                    True,
                    Recovery(proof, ticket, cursor, now + timedelta(seconds=10)),
                ]
            )
            observed = Mock()
            monkeypatch.setattr(collection, "_OBSERVATION", observed)
            monkeypatch.setattr(adapter, "wake", pickup)
            # No HTTP context remains. Only the new application process runs.
            assert current_authorization() is None
            host.activate(Mock())
        elif disconnect:
            # The HTTP adapter can withhold a reply after durable acceptance.
            assert call(host, "advance", cursor, code=403) == {}
            assert lost.is_set() and now == _NOW + timedelta(seconds=62)
            assert not bridge.cancelled() and host.control.collecting()
        else:
            assert call(host, "advance", cursor) == {
                "status": "accepted",
                "ticket": str(ticket),
                "cursor": cursor,
            }
        assert started.wait(5)
        if recovering:
            assert pickup.call_count == 2 and not checks.called
            observed.study_failure.assert_not_called()
        disconnected.append(bridge.cancelled)
        if not disconnect:
            now += timedelta(seconds=62)
        assert call(host, "read")["collection"] == "running"
        assert call(restarted, "locate") == {"found": True, "registration": _SEAL}
        assert call(restarted, "progress", cursor)["status"] == "running"
        assert all(not c.kwargs["activity"] for c in checks.call_args_list[-2:])
        call(host, "advance", cursor, code=403)
        call(restarted, "advance", cursor, code=403)
        call(restarted, "progress", "9" * 64, code=403)
        call(restarted, "resume", cursor, code=403)
        for status in ("observing", "resumable"):
            assert call(host, "progress", cursor)["status"] == "running"
        status = "running"
        assert writes == [claim]
        resume.set()
        assert finished.wait(5)
        host._comparisons.submit(lambda: None).result(timeout=5)
        assert writes == [claim, "collect"]
        assert call(restarted, "progress", cursor)["status"] == "proposed"
        call(restarted, "advance", cursor, code=403)
        status = "approved"
        assert call(restarted, "progress", cursor)["status"] == "approved"
        call(restarted, "advance", cursor, code=403)
        approved = call(restarted, "read")
        assert approved["collection"] == "approved"
        assert approved["head"] == _HEAD and approved["cursor"] != cursor
        # Spend at most one recovery. Keep a live recovered lease for sealing.
        sealing_host = host if recovering else restarted
        assert call(sealing_host, "advance", approved["cursor"]) == {
            "status": "recorded"
        }
        assert call(restarted, "progress", cursor)["status"] == "sealed"
        expected = [claim, "collect"]
        if not recovering:
            expected.append("recover_seal")
        assert writes == [*expected, "seal"]
        assert lane.claim.call_count == 2
    finally:
        resume.set()
        host.close()
        restarted.close()


@pytest.mark.parametrize("reason", ["wrong", "expired", "disconnected", "unknown"])
def test_no_collection_without_confirmed_acceptance(reason: str) -> None:
    proof = _proof()
    host = _host(Mock(), lambda: _NOW)
    gate = ComparisonRequest(
        uuid4() if reason == "wrong" else proof.owner,
        proof.session,
        lambda: proof.deadline if reason == "expired" else _NOW,
        host._comparisons,
        _study_checks,
        (Mock(), lambda: reason == "disconnected"),
    )
    run = Mock()
    run.worker.ticket.lane = 2
    run.worker.lease.head = run.sources.journal.head = _HEAD
    run.worker.args.return_value = ()
    run.worker.bridge.apply.return_value = None
    finished = Mock()
    try:
        with authorization_scope(proof), pytest.raises((PermissionError, RuntimeError)):
            gate.handoff(run, "f" * 64, finished)
    finally:
        host.close()
    assert run.worker.bridge.apply.call_count == int(reason == "unknown")
    run.step.assert_not_called()
    finished.assert_not_called()


@pytest.mark.parametrize("outcome", ["revoked", "expired", "unknown", "proposed"])
def test_recheck_after_commit_before_any_contact(outcome: str) -> None:
    proof = _proof()
    host = _host(Mock(), lambda: _NOW)
    committed = False
    gate = ComparisonRequest(
        proof.owner,
        proof.session,
        lambda: proof.deadline if committed and outcome == "expired" else _NOW,
        host._comparisons,
        _study_checks,
        (Mock(), lambda: False),
    )
    run = Mock()
    run.worker.ticket.lane = 2
    run.worker.lease.head = run.sources.journal.head = _HEAD
    run.worker.args.return_value = ()
    finished = Mock()

    def apply(method: str, *args: object) -> object:
        nonlocal committed
        if method == "comparison_accept":
            committed = True
            return True
        assert method == "comparison_progress"
        if outcome == "revoked":
            raise SessionAuthorizationRequired()
        return outcome

    run.worker.bridge.apply.side_effect = apply
    try:
        with authorization_scope(proof):
            gate.handoff(run, "1" * 64, finished)
    finally:
        host.close()
    assert gate.request is None
    finished.assert_called_once_with(None)
    run.step.assert_not_called()


@pytest.mark.parametrize("outcome", ["complete", "partial", "unknown", "expired"])
def test_review_turn_recovery_keeps_original_issue_clock(outcome: str) -> None:
    path = (54, 55, 56, 57)
    worker = Mock()
    worker.ticket.lane = 2
    worker.lease.head = _HEAD
    worker.bridge.registration.effective_path.return_value = path
    worker.bridge.registration.acquisition_seconds = 180
    elapsed = 180 if outcome == "expired" else 75
    worker.bridge.clock.return_value = _NOW + timedelta(seconds=elapsed)
    receipts = tuple(
        Mock(call=call, issued=_NOW, confirmed=True) for call in contacts(path)
    )
    if outcome == "unknown":
        receipts[2].confirmed = False
    trace = worker.trace.return_value
    trace.receipts = receipts[:3] if outcome == "partial" else receipts
    recovered = Steps()
    if outcome == "complete":
        assert recovered.start(worker, _HEAD, strategy=True) == 105
        assert recovered.reuse(54)
        with pytest.raises(JointStop):
            recovered.reuse(54)
    else:
        with pytest.raises(JointStop):
            recovered.start(worker, _HEAD, strategy=True)
    worker.renew.assert_not_called()
    worker.bridge.apply.assert_not_called()


@pytest.mark.parametrize("outcome", ["expired", "different", "wrong_ticket"])
def test_detached_resume_does_not_authorize_foreign_work(outcome: str) -> None:
    proof = _proof()
    now = _NOW
    host = _host(Mock(), lambda: now)
    ticket = uuid4()
    request = ComparisonRequest(
        proof.owner,
        proof.session,
        lambda: now,
        host._comparisons,
        _study_checks,
        (Mock(), lambda: False),
    )
    run = Mock()
    run.worker.ticket.lane = 2
    run.worker.ticket.ticket = uuid4() if outcome == "wrong_ticket" else ticket
    run.worker.lease.head = run.sources.journal.head = _HEAD
    try:
        with authorization_scope(proof):
            request.resume(ticket, _HEAD)
            if outcome == "expired":
                now = proof.deadline
        active = _proof() if outcome == "different" else proof
        with (
            authorization_scope(active),
            pytest.raises((SessionAuthorizationRequired, PermissionError)),
        ):
            request.handoff(run, _HEAD, Mock())
    finally:
        host.close()
    run.worker.bridge.apply.assert_not_called()
    run.step.assert_not_called()


@pytest.mark.parametrize("action", ["progress", "resume"])
def test_progress_never_accepts_missing_or_extra_fields(action: str) -> None:
    fields = dict(experiment="controlled-pair-v1", action=action, registration=_SEAL)
    for extra in ({}, {"ticket": str(uuid4())}, {"expected": _HEAD}):
        with pytest.raises(ValueError):
            Command.model_validate({**fields, **extra})
    with pytest.raises(ValueError):
        Command.model_validate(
            dict(**fields, ticket=str(uuid4()), expected=_HEAD, permission=str(uuid4()))
        )


def test_no_downgrade_from_seal_to_collection_or_from_collection_to_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    worker = Mock()
    worker.ticket.lane = 2
    worker.bridge.registration = Mock(
        dispatch_retry=None, comparison=Mock(), third=None
    )
    sources = Mock()
    j = sources.journal
    j.ticket = worker.ticket
    j.steps, j.checkpoints, j.position = (), (Mock(),), 2
    sources.target.return_value = (Mock(), Mock())
    run = Run(sources, worker, Mock(), InlineResearchReportExecutor(), Mock(), Mock())
    monkeypatch.setattr(Run, "check", Mock())
    compare = AsyncMock(return_value="wait")
    monkeypatch.setattr(Run, "_compare", compare)
    worker.bridge.registration.third = Mock()
    with pytest.raises(PermissionError, match="Missing signed source references"):
        asyncio.run(run.step(collect_only=True))
    worker.bridge.registration.third = None
    with pytest.raises(PermissionError, match="Invalid comparison handoff"):
        asyncio.run(run.step())
    monkeypatch.setattr(Witness, "read", Mock(return_value=None))
    with pytest.raises(
        PermissionError, match="Missing independent comparison approval"
    ):
        asyncio.run(run.step(require_witness=True))
    assert asyncio.run(run.step(collect_only=True)) == "wait"
    compare.assert_awaited_once()
    monkeypatch.setattr(Witness, "read", Mock(return_value=Mock(approved=None)))
    with pytest.raises(
        PermissionError, match="Missing independent comparison approval"
    ):
        asyncio.run(run.step(require_witness=True))
    with pytest.raises(PermissionError, match="Comparison was already proposed"):
        asyncio.run(run.step(collect_only=True))
    j.checkpoints = (Mock(), Mock())
    with pytest.raises(PermissionError, match="Invalid comparison handoff"):
        asyncio.run(run.step(collect_only=True))
    compare.assert_awaited_once()
