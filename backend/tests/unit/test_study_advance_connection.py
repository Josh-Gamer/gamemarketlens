"""SC155 claims survive a lost HTTP receipt, never a revoked authorization."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from threading import Event
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from starlette.requests import Request
from starlette.responses import Response

from game_market_intel.api import bff_quality_study as http
from game_market_intel.api import bff_study_host as adapter
from game_market_intel.api.bff_study_collection import AdvanceConnection
from game_market_intel.api.bff_study_host import Continuation, Host
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    SessionAuthorizationRequired,
    authorization_scope,
)
from game_market_intel.research_reports.quality_pair.experiment_admission import (
    Registration,
)
from game_market_intel.services import experiment_cited_round as voting
from game_market_intel.services.experiment_bridge import Bridge
from game_market_intel.services.experiment_control import Control, View
from game_market_intel.services.experiment_deployment import Runtime
from game_market_intel.services.experiment_native import REQUIRED
from game_market_intel.services.experiment_successor import Successor

_NOW = datetime(2026, 12, 1, tzinfo=UTC)
_SEAL = "a" * 64
_RETRY = "b" * 64
_HEAD = "c" * 64
_CURSOR = "d" * 64


def _proof() -> BusinessSessionAuthorization:
    return BusinessSessionAuthorization(
        uuid4(), uuid4(), b"x" * 32, _NOW + timedelta(minutes=3)
    )


def _dispatch_registration() -> Mock:
    return Mock(
        seal=_SEAL,
        dispatch_retry=_RETRY,
        registered_retry=None,
        operator_retry=None,
        seal_retry=None,
        third=None,
        frozen=None,
    )


def test_dispatch_recovery_requires_its_own_profile_and_no_collection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    old = {adapter.CITATION_RECOVERY_PROFILE}
    current = {adapter.DISPATCH_RECOVERY_PROFILE}
    packet = _dispatch_registration()
    link = packet.continuation
    link.acquisition_seconds = 180
    assert adapter._timing_supported(packet, current)
    assert not adapter._timing_supported(packet, old)
    assert not adapter._timing_supported(packet, current | old)
    with monkeypatch.context() as patch:
        patch.setattr(packet, "frozen", object())
        assert not adapter._timing_supported(packet, current)
        assert not adapter._timing_supported(packet, {adapter.FROZEN_SEGMENTS_PROFILE})
    for field in ("observer", "comparison", "citation_retry"):
        with monkeypatch.context() as patch:
            patch.setattr(link.lookup_retry, field, None)
            assert not adapter._timing_supported(packet, current)

    host = Host(
        Mock(repair=None),
        uuid4(),
        Mock(),
        Mock(),
        Mock(),
        Mock(),
        Continuation(Mock(), Mock()),
    )
    study = Mock()
    study.bridge.registration = packet
    engine = Mock()
    monkeypatch.setattr(Registration, "model_validate_json", Mock(return_value=packet))
    monkeypatch.setattr(Host, "bind", Mock(return_value=study))
    try:
        host.activate(engine)
        assert host._pickup.poll is None
        assert host.locate(uuid4(), uuid4(), Mock(), Mock()) == {"found": False}
        with pytest.raises(PermissionError):
            host.control.progress(study, uuid4(), _CURSOR)
        study.bridge.apply.assert_not_called()
        engine.begin.assert_not_called()
    finally:
        host.close()
    packet.dispatch_retry = None
    assert not adapter._timing_supported(packet, current)
    assert adapter._timing_supported(packet, old)


@pytest.mark.parametrize("fault", ["before", "seal", "issue", "settle", "revoked"])
def test_advance_lost_connection_reconnects_by_original_cursor(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    proof = _proof()
    ticket = uuid4()
    now = _NOW
    lane = Mock(spec=Successor)
    lane.plan = Mock(ticket=ticket)
    study = lane.study = Mock()
    study.bridge.registration = _dispatch_registration()
    study.bridge.clock.side_effect = lambda: now
    state = lane.position.return_value
    state.vote = None
    j = state.journal
    j.ticket.ticket, j.ticket.lane = ticket, 2
    j.checkpoints = (Mock(),) if fault == "seal" else (Mock(), Mock())
    j.position = 2
    worker = Mock(ticket=j.ticket)
    worker.lease.head = _HEAD
    # Thirty seconds of the HTTP request elapsed before this simulated claim.
    worker.lease.until = _NOW + timedelta(seconds=30 + 60)
    run = lane.claim.return_value
    run.worker = worker
    view = View("advance", 2, ticket, _CURSOR, _HEAD, 0)
    read = Mock(return_value=view)
    monkeypatch.setattr(Control, "_fresh_view", read)
    transport = Mock()
    host = Host(
        Mock(repair=None),
        uuid4(),
        Mock(),
        lambda: now,
        Mock(
            configured_streams=REQUIRED,
            synthetic=False,
            transport_factory=None,
            igdb_credentials=None,
            reviewed_igdb=None,
            critic_key=None,
        ),
        transport,
        Continuation(Mock(), Mock(return_value=lane)),
    )
    runtime = Mock()
    runtime.strategy.controlled_study = host
    authorized = Mock(
        user_id=proof.owner,
        session_id=proof.session,
        credential_digest=proof.credential_digest,
        policy_version=proof.policy_version,
    )
    gate = Mock(return_value=authorized)
    monkeypatch.setattr(http, "authorize_strategy", gate)
    lost, ready = Event(), Event()
    effects: list[str] = []

    async def disconnect() -> bool:
        nonlocal now
        if not ready.is_set():
            return False
        now = _NOW + timedelta(seconds=62)
        asyncio.get_running_loop().call_soon(lost.set)
        return True

    def bound(config: Runtime, *args: object, **kwargs: object) -> Mock:
        def check() -> None:
            identity = config.identity()
            assert (identity.owner, identity.session) == (proof.owner, proof.session)
            if config.approved() != host.config.pin:
                raise PermissionError("Inactive command.")

        if fault == "before" and not lost.is_set():
            ready.set()
            assert lost.wait(5)
        check()
        study.bridge.current.side_effect = check
        return study

    monkeypatch.setattr(Runtime, "bind", bound)

    async def step() -> str:
        nonlocal now
        now = _NOW + timedelta(seconds=30)
        if fault == "seal":
            effects.append("sealed")
        elif fault == "settle":
            effects.extend(("issue", "confirm", "send", "receive"))
        else:
            effects.append("issue")
        ready.set()
        assert lost.wait(5) and now == _NOW + timedelta(seconds=62)
        if fault == "revoked":
            gate.side_effect = SessionAuthorizationRequired()
        study.bridge.current()
        if fault == "issue":
            effects.extend(("confirm", "send", "receive"))
        if fault != "seal":
            effects.append("settle")
        study.bridge.current()
        effects.append("readback")
        read.return_value = replace(view, cursor="e" * 64)
        return "recorded" if fault == "seal" else "answered"

    run.step.side_effect = step

    def call(action: str, *, drop: bool = False) -> Response:
        body = dict(experiment="controlled-pair-v1", action=action, registration=_SEAL)
        if action == "advance":
            body.update(ticket=str(ticket), expected=_CURSOR)
        raw = json.dumps(body).encode()
        request = Mock(spec=Request)
        request.receive = AsyncMock(return_value={"type": "http.request", "body": raw})
        request.is_disconnected = (
            AsyncMock(side_effect=disconnect) if drop else AsyncMock(return_value=False)
        )
        with authorization_scope(proof):
            return asyncio.run(
                http.quality_study_request(request, runtime, Mock(), len(raw))
            )

    try:
        response = call("advance", drop=True)
        assert lost.is_set() and json.loads(bytes(response.body))["data"] is None
        study.bridge.apply.assert_not_called()
        transport.assert_not_called()
        if fault == "before":
            assert response.status_code == 403 and not effects
            lane.claim.assert_not_called()
            return
        if fault == "revoked":
            assert response.status_code == 401 and effects == ["issue"]
            return
        assert response.status_code == 503
        assert response.headers["X-GML-Error-Class"] == "outcome_unknown"
        assert "set-cookie" not in response.headers
        assert effects == (
            ["sealed", "readback"]
            if fault == "seal"
            else ["issue", "confirm", "send", "receive", "settle", "readback"]
        )
        progress = call("read")
        assert progress.status_code == 200
        assert json.loads(bytes(progress.body))["data"]["cursor"] == "e" * 64
        assert call("advance").status_code == 403
        lane.claim.assert_called_once()
        run.step.assert_called_once_with()
    finally:
        host.close()


def test_original_session_and_tighter_deadline_survive_disconnect() -> None:
    proof = _proof()
    now = _NOW
    disconnected = Event()
    with authorization_scope(proof):
        connection = AdvanceConnection(disconnected.is_set, lambda: now)
        connection.accept()
        disconnected.set()
        assert not connection()
        with pytest.raises(PermissionError):
            connection.accept()
        for changed in (
            None,
            replace(proof, owner=uuid4()),
            replace(proof, session=uuid4()),
            replace(proof, credential_digest=b"y" * 32),
            replace(proof, idle_deadline=now),
        ):
            with (
                authorization_scope(changed),
                pytest.raises(SessionAuthorizationRequired),
            ):
                connection()
        now = proof.deadline
        with pytest.raises(SessionAuthorizationRequired):
            connection()


@pytest.mark.parametrize("valid", [True, False])
def test_panel_checks_its_own_lease_before_acceptance(
    monkeypatch: pytest.MonkeyPatch, valid: bool
) -> None:
    bridge = Bridge(
        Mock(),
        Mock(seal=_SEAL),
        Mock(),
        Mock(synthetic=False),
        Mock(),
        Mock(),
        lambda: _NOW,
        Mock(),
    )
    snapshot = Mock(events=())
    gate = Mock(approval=_HEAD)
    gate.expected.seal = _SEAL
    gate.expected.key = _HEAD
    proof = _proof()
    bridge.registration.order.owner = proof.owner
    until = _NOW + timedelta(seconds=30)
    gate.expected.expires = proof.admission_deadline
    gate.auditor.read.return_value.current.prior = Mock(now=_NOW, until=until)
    journal = Mock(head=_HEAD)
    journal.ticket = Mock(
        binding=_CURSOR, stopped=None, deadline=proof.admission_deadline
    )
    gate._books.return_value = journal
    vote = voting.Round(Mock(key=_CURSOR), journal, Mock(head=_HEAD, kind="prepare"))
    worker = Mock(lease=Mock(head=_HEAD if valid else "f" * 64, until=until))
    monkeypatch.setattr(Bridge, "claim", Mock(return_value=worker))
    monkeypatch.setattr(Bridge, "snapshot", Mock(return_value=snapshot))
    monkeypatch.setattr(voting, "independent", Mock())
    monkeypatch.setattr(voting, "Confirmations", Mock())
    monkeypatch.setattr(voting.Round, "confirm", Mock())
    accept = Mock()
    worker.prepare.side_effect = lambda _: accept.assert_called_once()
    if valid:
        for current in (None, _proof(), replace(proof, deadline=until)):
            with (
                authorization_scope(current),
                pytest.raises((SessionAuthorizationRequired, PermissionError)),
            ):
                vote.execute(bridge, gate, snapshot, None, Mock(), accepted=accept)
            accept.assert_not_called()
            worker.prepare.assert_not_called()
        with authorization_scope(proof):
            result = vote.execute(bridge, gate, snapshot, None, Mock(), accepted=accept)
            assert result == ("recorded", worker)
        worker.prepare.assert_called_once()
    else:
        with pytest.raises(PermissionError):
            vote.execute(bridge, gate, snapshot, None, Mock(), accepted=accept)
        accept.assert_not_called()
        worker.prepare.assert_not_called()
