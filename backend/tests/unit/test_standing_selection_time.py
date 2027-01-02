"""Selection custody may outlive a timely receipt, never a pending one."""

from __future__ import annotations

from concurrent.futures import Future
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from test_standing_exchange import fixture
from test_standing_tenth_wait import _service

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_client_confirmation as client
from game_market_intel.api.bff_choice_qualification import CheckedRow
from game_market_intel.api.bff_delivery_models import ConfirmDelivery
from game_market_intel.api.bff_standing_handoff import ChoiceRelay
from game_market_intel.api.bff_tenth_wait import SC188, SC189, selection_login
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.model_recovery import canonical_sha256 as pin
from game_market_intel.services.experiment_turn import Unconfirmed


@pytest.mark.parametrize("cycle", [23, 40, True, 24.0, 28.0, 34.0])
def test_restricted_cycle(cycle: int) -> None:
    with pytest.raises(ValueError, match="selection cycle"):
        selection_login("a", "b", "c", "d", cycle)


@pytest.mark.parametrize(
    ("ordinal", "cycle", "profile"),
    [
        (1, 24, SC188),
        (3, 27, SC188),
        (1, 24, SC189),
        (3, 27, SC189),
        (1, 28, SC189),
        (3, 33, SC189),
        (1, 34, SC189),
        (3, 39, SC189),
    ],
)
@pytest.mark.parametrize(
    "fault", ["none", "legacy", "late", "segment", "unqualified", "wrong", "revoked"]
)
def test_selection_handoff(
    monkeypatch: pytest.MonkeyPatch, ordinal: int, cycle: int, fault: str, profile: str
) -> None:
    s, _, db = fixture(monkeypatch)
    s.host.contract = profile
    start = s.db.now
    auth = replace(s.db.proof, deadline=start + timedelta(seconds=500))
    b = _service(auth.owner, auth.session, s.host.trial, start, s.host.build)
    wait = b.wait
    assert wait is not None
    original = sha256(str(auth.session).encode("ascii")).hexdigest()
    approved = selection_login(wait.plan, wait.first, wait.third, original, cycle)
    assert approved == pin(
        [
            "standing-selection-v1",
            cycle,
            wait.plan,
            wait.first,
            wait.third,
            original,
            600,
        ]
    )
    if fault != "legacy":
        wait = replace(wait, login=approved)
        assert not replace(wait, third=pin("changed")).matches(auth.session, profile)
        assert not replace(wait, plan=pin("wrong")).matches(auth.session, profile)
        assert not wait.retains(auth.session, "")
        if cycle >= 28:
            assert not wait.matches(auth.session, SC188)
    b = replace(b, wait=wait, contract=profile)
    assert wait.matches(auth.session, profile) and not wait.matches(uuid4(), profile)
    held = igdb_maintenance.IssuanceHold()
    held.bind(b.window.pin, audience=s.service.audience)
    monkeypatch.setattr(igdb_maintenance, "issuance", held)
    relay = ChoiceRelay(
        b, current=lambda: s.running, now=lambda: s.db.now, stopped=Future()
    )
    relay._slot = ordinal
    source = replace(s.controller, window=b.window, choice_relay=relay)
    runtime = MagicMock()
    runtime.configuration.trial_id = b.trial
    runtime.serial_search = replace(s.service, controller=source, intake=True)
    runtime.reviewed_search = None
    service = MagicMock()
    service.return_value.__enter__.return_value = db
    monkeypatch.setattr(client, "Session", service)
    monkeypatch.setattr(client, "bind_transaction_authorization", MagicMock())
    end = start + timedelta(seconds=180)
    db.scalar.side_effect = (end,)
    challenge, candidate = "0" + "c" * 63, "idc-" + "a" * 12
    checked = CheckedRow(uuid4(), challenge, 5, candidate, pin("t"), pin("s"))
    pairs = ((5, candidate),)
    receipt = ConfirmDelivery(
        action="confirm_delivery",
        challenge=challenge,
        receipt=pin(["gml-client-name-v1", challenge, pairs]),
    )
    headers: dict[str, str] = {}
    try:
        with authorization_scope(auth):
            relay.present(
                b.window,
                auth.session,
                ordinal,
                challenge,
                pairs,
                end,
                checked=None if fault == "unqualified" else checked,
                selection_end=b.window.lease_end(start),
            )
            assert relay._until == end
            s.db.now = end if fault == "late" else end - timedelta(seconds=1)
            if fault == "late":
                with pytest.raises((Unconfirmed, JointStop)):
                    client.confirm(runtime, auth.owner, receipt, headers=headers)
                assert not headers and relay.closed
                return
            client.confirm(runtime, auth.owner, receipt, headers=headers)
            if fault in ("legacy", "unqualified"):
                assert not headers and relay._until == end
                return
            limit = auth.admission_deadline
            assert relay._until == limit
            assert headers["X-GML-Selection-Until"] == (
                f"z24.{challenge}.{int(limit.timestamp())}"
            )
            assert headers["Cache-Control"] == "no-store"
            s.db.now = limit if fault == "segment" else end + timedelta(seconds=20)
            parent = uuid4()
            if fault == "revoked":
                s.running = False

            def select() -> None:
                relay.select(
                    b.window,
                    auth.session,
                    parent,
                    5,
                    (challenge, candidate),
                    s.db.now,
                    limit + timedelta(seconds=30),
                    qualification=(checked.client, checked.title),
                )

            if fault in ("segment", "revoked"):
                with pytest.raises(Unconfirmed):
                    select()
                assert relay.closed
                return
            select()
            relay.committed(ordinal + 1, parent)
            if fault == "wrong":
                with pytest.raises(Unconfirmed):
                    relay.take(challenge, uuid4(), number=ordinal + 1)
                return
            event = relay.take(challenge, parent, number=ordinal + 1)
            assert event.transfer_end == limit
            assert relay._event is None
            assert relay._list is None
            assert relay._checked is None
            with pytest.raises(Unconfirmed):
                relay.take(challenge, parent, number=ordinal + 1)
    finally:
        relay.close()  # Cancel the pending expiry, including on assertion failure.


@pytest.mark.parametrize(("session", "limit"), [(499, 499), (800, 540)])
def test_selection_expiry_starts_before_offer(
    monkeypatch: pytest.MonkeyPatch, session: int, limit: int
) -> None:
    from test_standing_tenth_wait import _install

    from game_market_intel.api import bff_standing_connection as bridge
    from game_market_intel.api import bff_standing_name as names
    from game_market_intel.api.bff_standing_exchange import Job

    if TYPE_CHECKING:
        from test_standing_runtime import Run
    else:
        from tests.unit.test_standing_runtime import Run

    run = Run(monkeypatch)
    _install(run, 3, SC189)
    origin = run.now
    run.session = replace(run.session, deadline=origin + timedelta(seconds=session))
    run.now += timedelta(seconds=17)
    monkeypatch.setattr(names, "_now", lambda: run.now)
    wait = MagicMock()
    monkeypatch.setattr(bridge, "await_offer", wait)
    with authorization_scope(run.session):
        run.connection.stage(
            run.owner,
            run.trial,
            uuid4(),
            run.original,
            run.parent,
            run.permissions,
            lambda: 163.0,
            submitted_at=origin,
        )
    job = wait.call_args.args[0]
    assert isinstance(job, Job)
    assert job.deadline == origin + timedelta(seconds=180)
    assert job.selection_end == origin + timedelta(seconds=limit)
