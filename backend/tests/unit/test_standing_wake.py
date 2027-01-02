"""Exercise the login path with synthetic DB, operator and source boundaries."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from threading import Event
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest
from psycopg import Connection
from starlette.requests import ClientDisconnect, Request
from starlette.responses import Response
from starlette.types import Message

from game_market_intel.api import bff_standing_connection as bridge
from game_market_intel.api import bff_standing_delivery as delivery
from game_market_intel.api import bff_standing_exchange as exchange
from game_market_intel.api import bff_standing_progress as progress
from game_market_intel.api import bff_trial_identity as identity
from game_market_intel.api import bff_trial_runtime as runtime
from game_market_intel.api.bff_provider_window import Discovery
from game_market_intel.api.bff_research_http_common import _with_disconnect
from game_market_intel.api.bff_standing_handoff import ChoiceRelay
from game_market_intel.api.bff_standing_monitor import Pending
from game_market_intel.api.bff_standing_wait import WaitBudget, channel
from game_market_intel.api.bff_standing_watch import Progress
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.discovery_observation import (
    reset_discovery_observer,
    set_discovery_observer,
)
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.storage.postgresql.acquisition_catalog import CONTRACT
from tools.standing_inventory import Unobserved
from tools.standing_queue import wake_name, wake_profile
from tools.standing_session import EventTask

if TYPE_CHECKING:
    from test_game_identity_matches import _igdb_candidate
    from test_private_research_identity import Wiki
    from test_standing_connection import Setup
    from test_standing_control import Rig
    from test_standing_name_adapter import _REQUEST
    from test_standing_queue import setup
    from test_standing_runtime import Run
else:
    from tests.unit.test_game_identity_matches import _igdb_candidate
    from tests.unit.test_private_research_identity import Wiki
    from tests.unit.test_standing_connection import Setup
    from tests.unit.test_standing_control import Rig
    from tests.unit.test_standing_name_adapter import _REQUEST
    from tests.unit.test_standing_queue import setup
    from tests.unit.test_standing_runtime import Run


def test_wait_refusal_keeps_first_cause_without_resampling() -> None:
    seconds = Mock(return_value=0.0)
    cancelled = Event()
    budget = WaitBudget(seconds, cancelled.is_set)
    assert budget.detail() == {}
    assert not budget.check(False, "authorization_lost")
    seconds.assert_not_called()
    assert budget() == 0.0
    cancelled.set()
    assert budget() == 0.0
    assert not budget.check(False, "receiver_closed")
    assert budget.detail() == {"wait_cause": "authorization_lost"}
    seconds.assert_called_once_with()


@pytest.mark.parametrize(
    "fault",
    [
        "ok",
        "nonempty",
        "igdb-failed",
        "cancel",
        "disconnect",
        "receiver-idle",
        "receiver-wake",
        "receiver-recheck",
        "receiver-blocked",
        "authorization-lost",
        "expired",
        "revoked",
        "wrong-channel",
        "payload",
        "late",
        "no-room",
        "draw",
        "ordinal",
        "denied",
        "lost-submit",
        "lost-receipt",
    ],
)
def test_login_to_product(monkeypatch: pytest.MonkeyPatch, fault: str) -> None:
    real = bridge.StandingConnection.admit
    run = Run(monkeypatch)
    monkeypatch.setattr(bridge.StandingConnection, "admit", real)
    s = Setup(monkeypatch)
    h = s.db
    run.owner, run.trial, run.session = h.proof.owner, h.adapter.trial, h.proof
    run.original, run.parent, run.permissions = _REQUEST, s.window, s.permissions
    run.admission.window.return_value = run.parent
    s.host.contract = s.worker.contract = CONTRACT
    service = s.service
    relay = Mock(spec=ChoiceRelay, closed=False, needs_qualification=False)
    if fault.startswith("receiver-"):
        s.host.contract = s.worker.contract = delivery.CLIENT_PROFILES[-1]
        relay.matches.return_value = True
        # This receiver has no extended name-wait binding.
        relay.tenth_name.return_value = None
        relay.waiting_allowed.return_value = True
        service = replace(service, controller=replace(s.controller, choice_relay=relay))
    run.app = replace(
        run.app,
        configuration=run.app.configuration.model_copy(
            update={"trial_id": run.trial, "owner_user_id": run.owner}
        ),
        serial_search=replace(service, intake=True),
    )
    monkeypatch.setattr(identity, "uuid4", lambda: h.parent)
    monkeypatch.setattr(Discovery, "_worker", s.make_worker)

    def bind(*args: object) -> Mock:
        packet: Mock = s.binder(*args)
        packet.search = h.search
        return packet

    monkeypatch.setattr(bridge, "_bind", bind)
    monkeypatch.setattr(bridge, "Store", s.store)
    s.store.return_value.enroll.side_effect = lambda: h.steps.append("enrolled")
    s.worker.run.return_value = ()
    events = run.events
    registered = Mock()
    admitted = Mock(side_effect=lambda _: events.append(h.steps[-1]))
    monkeypatch.setattr(progress, "registered", registered)
    monkeypatch.setattr(progress, "admitted", admitted)
    if fault == "expired":
        seconds = (h.proof.admission_deadline - h.now).total_seconds()
        budget = WaitBudget(lambda: 0.0 if "wake" in events else seconds)
        monkeypatch.setattr(runtime, "WaitBudget", Mock(return_value=budget))
    listening, resume, abandoned = Event(), Event(), Event()
    if fault == "disconnect":
        monkeypatch.setattr(runtime, "Event", lambda: abandoned)
    if fault == "nonempty":
        s.worker.run.return_value = (_igdb_candidate(123, _REQUEST.game_name),)
    if fault == "igdb-failed":
        s.worker.run.side_effect = TimeoutError("synthetic")
        wiki = Wiki("name_only")
        wiki.title = _REQUEST.game_name
        run.app = replace(run.app, wikidata_identity=wiki)

        def journal(
            owner: object, operation: object, action: str, **values: int | str
        ) -> dict[str, str]:
            assert owner == run.owner and operation == h.parent
            if action in {"begin", "close"}:
                return run.record(run.owner, h.parent, action, **values)
            events.append(action)
            if action == "permit":
                assert values["key"] in {"wikidata:search", "wikidata:match_enrichment"}
                return {"outcome": "permitted"}
            assert action == "observe" and int(values["maximum_bytes"]) > 0
            return {"outcome": "completed"}

        run.admission.discovery.side_effect = journal

    sig = channel(h.adapter.window.permission, h.parent)
    assert len(sig) <= 63 and str(h.parent) not in sig
    peer = MagicMock(spec=Connection)

    def listen(*args: object, **kwargs: object) -> Iterator[Mock]:
        assert events[-1] == "submit" and not run.operation
        registered.assert_called_once()
        admitted.assert_not_called()
        events.append("wake")
        if fault == "authorization-lost":
            monkeypatch.setattr(bridge, "current_authorization", lambda: None)
        if fault == "receiver-blocked":
            relay.waiting_allowed.return_value = False
        if fault == "disconnect":
            listening.set()
            assert abandoned.wait(4)
            return
        if fault in {"receiver-idle", "receiver-wake"}:
            relay.closed = True
            relay.waiting_allowed.return_value = False
            if fault == "receiver-idle":
                return
        if fault == "receiver-recheck":
            relay.waiting_allowed.side_effect = lambda: events.count("permissions") < 2
        if fault == "cancel":
            listening.set()
            assert resume.wait(5)
        if fault == "late":
            h.now = h.proof.admission_deadline
        if fault == "revoked":
            run.failure = "permissions"
        yield Mock(
            channel="other" if fault == "wrong-channel" else sig,
            payload="other" if fault == "payload" else "",
        )
        raise AssertionError("second wake")

    peer.notifies.side_effect = listen
    listener = MagicMock()
    listener.connection.driver_connection = peer
    listener.in_transaction.return_value = False

    @contextmanager
    def connect() -> Iterator[MagicMock]:
        if "listen" not in events:
            events.append("listen")
            try:
                yield listener
            finally:
                events.append("disconnected")
        else:
            assert "disconnected" in events and run.operation == h.parent
            with h.connect() as c:
                yield c

    h.engine.connect.side_effect = connect
    db = MagicMock()

    def scalar(query: object, args: dict[str, object]) -> int:
        assert args["parent"] == h.parent
        if query is exchange._START:
            assert events[-1] == "listen" and run.operation is None
            listener.detach.assert_called_once()
            listener.begin.return_value.__exit__.assert_called_once()
            events.append("submit")
            if fault == "lost-submit":
                raise TimeoutError("synthetic secret")
            return 4 if fault == "ordinal" else 5
        assert query is exchange._FINISH
        assert args["observation"] == sha256(h.raw.encode()).hexdigest()
        assert "close" in events and "enrolled" in h.steps
        events.append("receive")
        if fault == "lost-receipt":
            raise TimeoutError("synthetic secret")
        return True

    monkeypatch.setattr(exchange, "Session", db)
    monkeypatch.setattr(exchange, "bind_transaction_authorization", Mock())
    db.return_value.__enter__.return_value.scalar.side_effect = scalar
    if fault == "denied":
        h.raw = "no-unclaimed-offer"
    if fault == "no-room":
        import json
        from datetime import timedelta

        raw = json.loads(h.raw)
        raw["evidence"]["manifest"]["order"]["deadline"] = (
            h.now + timedelta(seconds=24)
        ).isoformat()
        h.raw = json.dumps(raw)
    if fault == "draw":
        h.fault = "draw"
    if fault == "cancel":

        async def cancel() -> None:
            task = asyncio.create_task(run.app.search(run.owner, run.original))
            try:
                assert await asyncio.to_thread(listening.wait, 3)
                task.cancel()
                await asyncio.sleep(0)
            finally:
                resume.set()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(task, timeout=4)

        with authorization_scope(run.session):
            asyncio.run(cancel())
    elif fault == "disconnect":

        async def disconnect() -> None:
            async def receive() -> Message:
                assert await asyncio.to_thread(listening.wait, 3)
                return {"type": "http.disconnect"}

            async def operation() -> Response:
                await run.app.search(run.owner, run.original)
                raise AssertionError("unexpected response")

            with pytest.raises(ClientDisconnect):
                await _with_disconnect(Request({"type": "http"}, receive), operation)
            assert abandoned.is_set() and events[-1] == "disconnected"

        observed: list[dict[str, object]] = []
        token = set_discovery_observer(observed.append)
        try:
            with authorization_scope(run.session):
                asyncio.run(disconnect())
        finally:
            reset_discovery_observer(token)
        assert {"search_stage": "cancelled_before_admission"} in observed
        assert any(
            item.get("wait_stage") == "task_inactive"
            and item.get("transaction") == "submit_returned"
            and item.get("wait_cause") == "cancelled_before_admission"
            for item in observed
        )
        assert peer.notifies.call_count == 1
    elif fault.startswith("receiver-") or fault in {
        "authorization-lost",
        "expired",
        "late",
    }:
        stages: list[dict[str, object]] = []
        token = set_discovery_observer(stages.append)
        try:
            with delivery.receiving(), pytest.raises(JointStop) as refusal:
                run.execute()
        finally:
            reset_discovery_observer(token)
        if fault == "receiver-recheck":
            assert {"search_stage": "receiver_unavailable"} in stages
        else:
            reason = {
                "receiver-idle": "receiver_closed",
                "receiver-wake": "receiver_closed",
                "receiver-blocked": "unknown",
                "authorization-lost": "authorization_lost",
                "expired": "monotonic_expired",
                "late": "task_deadline",
            }[fault]
            (first,) = [item for item in stages if "wait_stage" in item]
            assert first["transaction"] == "submit_returned"
            assert first["wait_cause"] == reason
            assert first["wait_stage"] == (
                "receiver_unavailable"
                if fault.startswith("receiver-")
                else "task_inactive"
            )
        assert refusal.value.reason == "identity_admission"
        assert peer.notifies.call_count == 1
        assert events.count("permissions") == (2 if fault == "receiver-recheck" else 1)
    elif fault == "igdb-failed":
        response = run.execute()
        independent, failed = response.matches.provider_statuses
        assert independent.status == "completed" and failed.status == "failed"
        assert response.matches.matches and events.count("close") == 1
        assert events.count("permit") == events.count("observe") == 2
        assert len(h.claims) == s.worker.run.call_count == 1
        assert "receive" not in events
        run.ordinary.assert_not_awaited()
        return
    elif fault in {"ok", "nonempty"}:
        response = run.execute()
        expected = "completed" if fault == "nonempty" else "empty"
        assert response.matches.provider_statuses[-1].status == expected
    else:
        with pytest.raises(JointStop) as error:
            run.execute()
        assert "synthetic secret" not in str(error.value)
    assert events.count("submit") == 1 and events.count("disconnected") == 1
    if fault == "lost-submit":
        registered.assert_not_called()
    if fault in {"ok", "nonempty", "lost-receipt"}:
        admitted.assert_called_once()
        assert admitted.call_args.args[0] is registered.call_args.args[1]
        approved = events.index("commit:current")
        assert events.index("begin") < approved < events.index("wiki")
        assert events.index("wake") < events.index("begin") < events.index("close")
        assert events[-1] == "receive" and events.count("receive") == 1
        assert len(h.claims) == s.worker.run.call_count == events.count("wiki") == 1
    else:
        admitted.assert_not_called()
        assert "receive" not in events and "enrolled" not in h.steps
        s.worker.run.assert_not_called()
        run.neither()
        if fault in {"draw", "ordinal", "denied", "no-room"}:
            assert len(h.claims) == 1
        else:
            assert not h.claims and "begin" not in events


@pytest.mark.parametrize("fault", ["ok", "parent", "closed", "marker"])
def test_only_independent_offer_can_wake(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    r = Rig(monkeypatch, tmp_path)
    _, work, _ = setup(r)
    writer = MagicMock()
    monitor = replace(r.monitor, watch=replace(r.monitor.watch, writer=writer))
    event = EventTask(r.intent, monitor, None, work)
    state = Pending("offered", Progress("offered", work.observation, "c" * 64, 0, 0))
    if fault == "parent":
        event = replace(event, intent=replace(r.intent, parent=uuid4()))
    if fault == "closed":
        state = replace(state, phase="settling")
    if fault == "marker":
        state = replace(state, progress=replace(state.progress, observation="d" * 64))
    if fault == "ok":
        with pytest.raises(Unobserved):
            wake_profile(event, state)
        writer.assert_not_called()
        wake_name(event, state)
        args = writer.return_value.__enter__.return_value.execute.call_args.args
        assert str(args[0]) == "SELECT pg_notify(:signal, '')"
        assert args[1] == {
            "signal": channel(work.item.window.permission, r.intent.parent)
        }
    else:
        with pytest.raises(Unobserved):
            wake_name(event, state)
        writer.assert_not_called()
