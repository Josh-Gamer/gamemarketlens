"""Normal submit, present and confirm paths with synthetic transactions."""

from __future__ import annotations

from concurrent.futures import Future
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from test_standing_choice import _proofs
from test_standing_exchange import CLIENT_PROFILES, fixture
from test_standing_handoff import Round
from test_standing_previous_cycle import _binding
from test_standing_profile_choices import Batch

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_client_confirmation as client
from game_market_intel.api import bff_standing_delivery as delivery
from game_market_intel.api import bff_standing_exchange as port
from game_market_intel.api.bff_delivery_models import ConfirmDelivery
from game_market_intel.api.bff_provider_query import GameRead
from game_market_intel.api.bff_standing_handoff import ChoiceRelay
from game_market_intel.api.bff_standing_result import NameResult
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.model_recovery import canonical_sha256 as pin
from game_market_intel.services.experiment_turn import Unconfirmed

if TYPE_CHECKING:
    from pathlib import Path

    from test_standing_result import _response, _rows
else:
    from tests.unit.test_standing_result import _response, _rows


@pytest.mark.parametrize(
    "fault",
    ["none", "rollback", "commit_unknown", "missing_service", "withdraw", "late"],
)
def test_service_commit_barrier(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fault: str
) -> None:
    batch = Batch(tmp_path, timedelta(seconds=615))
    s, first, db = fixture(monkeypatch)
    s.host.contract = CLIENT_PROFILES[-1]
    auth = s.db.proof
    w = first.source.window.model_copy(update={"uses": ("name", "profile"), "turns": 4})
    b = _binding(
        replace(
            batch.base.admission.binding,
            owner=auth.owner,
            trial=s.host.trial,
            build=s.host.build,
            ends=w.ends,
        ),
        w,
    )
    hold = igdb_maintenance.IssuanceHold()
    hold.bind(b.window.pin, audience=s.service.audience)
    monkeypatch.setattr(igdb_maintenance, "issuance", hold)
    stopped: Future[None] = Future()
    relay = ChoiceRelay(
        b, current=lambda: s.running, now=lambda: s.db.now, stopped=stopped
    )
    source = replace(s.controller, window=b.window, choice_relay=relay)
    job = replace(first, source=source)
    runtime = MagicMock()
    runtime.configuration.trial_id = b.trial
    runtime.serial_search = replace(s.service, controller=source, intake=True)
    runtime.reviewed_search = None
    service = MagicMock()
    service.return_value.__enter__.return_value = db
    monkeypatch.setattr(client, "Session", service)
    monkeypatch.setattr(client, "bind_transaction_authorization", MagicMock())
    result, request, candidate, _ = batch.client[1]
    item = GameRead(
        purpose="profile",
        owner=auth.owner,
        trial=b.trial,
        parent=uuid4(),
        slot=0,
        rights=batch.tasks[1].intent,
        game=request.igdb_id,
        target=request.igdb_id,
        until=job.deadline,
    )
    try:
        with authorization_scope(auth):
            db.scalar.side_effect = (1, job.deadline, job.deadline)
            with delivery.receiving() as response:
                job.submit().receive(pin("observation"), result)
                challenge = response.header()
                assert response.ordered_profile_selection
            receipt = ConfirmDelivery(
                action="confirm_delivery",
                challenge=challenge,
                receipt=result.client_receipt(challenge),
            )
            assert client.confirm(runtime, auth.owner, receipt).challenge == challenge
            profile = replace(job, request=item, selection=(challenge, candidate))
            now = s.db.now
            if fault == "withdraw":
                stopped.set_result(None)
                assert relay.closed
                with pytest.raises(Unconfirmed):
                    relay.confirmed(b.window, auth.session, challenge, receipt.receipt)
                assert db.scalar.call_count == 3
                return
            db.scalar.side_effect = (now, 0 if fault == "rollback" else 2)
            exits = db.begin.return_value.__exit__
            if fault == "commit_unknown":
                exits.side_effect = TimeoutError()
            with delivery.receiving():
                if fault in {"rollback", "commit_unknown"}:
                    with pytest.raises(Unconfirmed):
                        profile.submit()
                    committed = exits.call_args.args[0] is None
                    assert committed == (fault == "commit_unknown")
                else:
                    assert profile.submit().ordinal == 2
                with pytest.raises(Unconfirmed):
                    profile.submit()
            assert db.scalar.call_count == 5
            clock, start = db.scalar.call_args_list[-2:]
            assert str(clock.args[0]) == "SELECT pg_catalog.clock_timestamp()"
            assert start.args[0] is port._START
            assert start.args[1]["parent"] == item.parent
            if fault == "missing_service":
                relay.close()
            elif fault == "late":
                s.db.now = job.deadline
            if fault == "none":
                got = relay.take(challenge, item.parent)
                assert (got.game, got.candidate, got.witnessed) == (
                    item.game,
                    candidate,
                    now,
                )
                assert len(got.pairs) == 2 and got.pairs[1] == (got.game, got.candidate)
                calculated = pin(["gml-client-name-v1", challenge, got.pairs])
                assert calculated == receipt.receipt
            with pytest.raises(Unconfirmed):
                relay.take(challenge, item.parent)
            assert relay.closed and db.scalar.call_count == 5
    finally:
        relay.close()
        batch.rig.clean()


def test_idle_revocation_clears_both_stores(tmp_path: Path) -> None:
    r = Round(tmp_path)
    b = r.batch
    binding = b.base.admission.binding
    relay = ChoiceRelay(
        binding, current=lambda: r.live, now=lambda: b.rig.at, stopped=r.stopped
    )
    try:
        assert r.active(2) and r.active(2, "after")
        result = NameResult(_response(*_rows()))
        session = uuid4()
        events = _proofs(b)
        for n in (1, 3):
            name, profile = b.tasks[n - 1 : n + 1]
            event = events[n + 1]
            b.rig.at = name.submitted
            relay.present(
                binding.window,
                session,
                n,
                event.challenge,
                result._pairs,
                name.deadline,
            )
            if n == 1:
                relay.confirmed(
                    binding.window,
                    session,
                    event.challenge,
                    result.client_receipt(event.challenge),
                )
                b.rig.at = event.witnessed
                relay.select(
                    binding.window,
                    session,
                    profile.parent,
                    event.game,
                    (event.challenge, event.candidate),
                    event.witnessed,
                    profile.deadline,
                )
                relay.committed(2, profile.parent)
                relay.take(event.challenge, profile.parent)
                relay.profile_presented(
                    binding.window,
                    session,
                    2,
                    profile.parent,
                    "0" + "b" * 63,
                    pin("profile"),
                    profile.deadline,
                )
                assert not relay.confirming(
                    binding.window, session, "0" + "b" * 63, pin("profile")
                )
        # No next request is needed, even between pairs.
        assert not relay.closed and not r.hold.closed
        r.stopped.set_result(None)
        assert relay.closed and r.hold.closed
        with pytest.raises(Unconfirmed):
            relay.confirmed(
                binding.window,
                session,
                event.challenge,
                result.client_receipt(event.challenge),
            )
    finally:
        relay.close()
        r.close()
