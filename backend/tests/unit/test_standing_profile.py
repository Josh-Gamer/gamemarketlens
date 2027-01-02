"""SC132 selected-profile draws use an independent observation, never a name ticket."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest

from game_market_intel.api import bff_lookup_host as lookup
from game_market_intel.api import bff_product_channel as channel
from game_market_intel.api import bff_provider_window as provider
from game_market_intel.api import bff_standing_progress as progress
from game_market_intel.api import bff_standing_wait as wait
from game_market_intel.api.bff_http_common import await_worker
from game_market_intel.api.bff_provider_query import GameRead
from game_market_intel.api.bff_standing_connection import StandingConnection
from game_market_intel.api.bff_standing_exchange import Job, Submitted
from game_market_intel.api.bff_standing_name import owner_pin
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.service import IdentityServiceError
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.acquisition_catalog import CONTRACT as SC139
from game_market_intel.storage.postgresql.standing_catalog import CONTRACT

if TYPE_CHECKING:
    import test_standing_name_adapter as samples
    from test_profile_review import BODY, Lane
    from test_standing_bound import _discovery
else:
    from tests.unit import test_standing_name_adapter as samples
    from tests.unit.test_profile_review import BODY, Lane
    from tests.unit.test_standing_bound import _discovery


def _install(lane: Lane) -> StandingConnection:
    branch = lane.channel
    branch.controller.contract = CONTRACT
    branch.controller.build = "4" * 40
    branch.window = branch.window.model_copy(update={"uses": ("name", "profile")})
    lane.runtime.reviewed_search = None
    serial = StandingConnection(
        branch, owner_pin(branch.controller.build, branch.controller.trial, lane.owner)
    )
    lane.runtime.serial_search = serial
    return serial


@pytest.mark.parametrize(
    ("ordinal", "fault"),
    [(2, ""), (4, ""), (2, "draw"), (4, "entry"), (2, "readback")],
)
def test_profile_admitted_only_after_committed_entry_readback(
    monkeypatch: pytest.MonkeyPatch, ordinal: int, fault: str
) -> None:
    h = samples.Harness(monkeypatch, profile=True)
    proof = h.proof
    keys, relay = Mock(), Mock()
    keys.igdb.return_value.client_id = keys.client_id.return_value
    base = _discovery(h, SC139)
    route = replace(
        base, controller=replace(base.controller, keys=keys), choice_relay=relay
    )
    query = GameRead(
        owner=proof.owner,
        trial=h.adapter.trial,
        parent=h.parent,
        purpose="profile",
        slot=0,
        game=701,
        target=701,
        until=proof.admission_deadline,
        rights=digest("approved exact profile"),
    )
    job = Job(route, query, proof.session, query.until, lambda: True)
    handoff = wait.Handoff(Submitted(job, ordinal))
    data = json.loads(h.raw)
    data.update(purpose="profile", lane="profile", intent=query.rights, ordinal=ordinal)
    db = MagicMock()
    db.__enter__.return_value = db
    db.scalar.return_value = json.dumps(data)
    if fault == "draw":
        db.begin.return_value.__exit__.side_effect = TimeoutError()
    monkeypatch.setattr(channel, "Session", Mock(return_value=db))
    monkeypatch.setattr(channel, "bind_transaction_authorization", h.bind)
    clock = Mock()
    clock.now.return_value = h.now
    monkeypatch.setattr(provider, "datetime", clock)
    monkeypatch.setattr(lookup, "datetime", clock)
    store = MagicMock(proof=proof, report_owned=False)
    store.query.side_effect = [{"outcome": "admitted"}, {"outcome": "running"}]
    store.inspect.return_value = Mock(enabled=True, cleanup=True, facts=())
    if fault == "entry":
        store.transaction.return_value.__exit__.side_effect = TimeoutError()
    monkeypatch.setattr(lookup, "Store", Mock(return_value=store))
    monkeypatch.setattr(lookup, "launch", MagicMock())
    finish = Mock(return_value=True)
    monkeypatch.setattr(lookup, "_finish", finish)
    business = Mock()
    monkeypatch.setattr(lookup, "Business", Mock(return_value=business))

    async def exercise() -> None:
        state = progress.Progress(relay, proof.session, ordinal)

        def before_send(*args: object) -> None:
            assert state.snapshot() == ("admitted", job.deadline)
            raise Unconfirmed()

        business.run.side_effect = before_send

        def readback() -> Mock:
            store.transaction.return_value.__exit__.assert_called_once()
            assert state.snapshot() == ("registered", job.deadline)
            return Mock(enabled=fault != "readback", cleanup=True, facts=(), at=h.now)

        store.current.side_effect = readback
        with progress.observing(state):
            progress.registered(job, handoff)
            failure = TimeoutError if fault == "entry" else Unconfirmed
            with pytest.raises(failure), wait.profile_claim(handoff) as capture:
                await await_worker(
                    lambda: route.read(
                        query, proof.session, lambda _: True, profile_claim=capture
                    )
                )
            assert handoff.observation is not None
            expected = "registered" if fault else "admitted"
            assert state.snapshot() == (expected, job.deadline)
            # An exited worker's context cannot signal this request again.
            wait.profile_admitted(query, proof.session)
            assert state.snapshot() == (expected, job.deadline)

    with authorization_scope(proof):
        asyncio.run(exercise())
    assert store.enroll.call_count == int(fault != "draw")
    entered = int(fault in ("", "readback"))
    assert store.current.call_count == finish.call_count == entered
    assert business.run.call_count == int(not fault)


@pytest.mark.parametrize("reason", ["title", "lost", "cancel"])
def test_declined_parent_closes_failed_once(reason: str) -> None:
    lane = Lane()
    _install(lane)
    if reason == "title":
        lane.row["name"] = "A different game"
    elif reason == "cancel":
        lane.channel.read.side_effect = asyncio.CancelledError()
    else:
        lane.channel.read.side_effect = Unconfirmed()
    with pytest.raises((JointStop, IdentityServiceError, asyncio.CancelledError)):
        lane.run()
    lane.channel.read.assert_called_once()
    begin, close = lane.admission.discovery.call_args_list
    assert begin.args[2] == "begin" and close.args[2] == "close"
    assert close.kwargs == {"failed": True}
    assert not lane.raw.mock_calls and not lane.resolver.mock_calls


def test_cleanup_may_outlast_lease_but_delivery_must_not(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    h = samples.Harness(monkeypatch, profile=True)
    base = _discovery(h)
    worker = Mock(spec=base.controller)
    worker.contract = CONTRACT
    clock = Mock()
    clock.now.return_value = h.now
    monkeypatch.setattr("game_market_intel.api.bff_provider_window.datetime", clock)
    monkeypatch.setattr(type(base), "_worker", lambda _: worker)
    monkeypatch.setattr(channel, "take", Mock(return_value=h.template))
    monkeypatch.setattr(type(base.window), "bind", Mock(return_value=h.template))
    query = GameRead(
        owner=h.proof.owner,
        trial=h.adapter.trial,
        parent=h.parent,
        purpose="profile",
        slot=0,
        game=701,
        target=701,
        until=h.proof.admission_deadline,
        rights=digest("approved profile"),
    )
    end = h.template.manifest.order.deadline
    assert h.now < end < min(base.window.ends, query.until)

    def complete(*args: object, output: list[object], consume: object) -> None:
        clock.now.return_value = end
        output.append(object())

    worker.run.side_effect = complete
    with pytest.raises(Unconfirmed):
        base.read(query, h.proof.session, lambda _: True)
    worker.run.assert_called_once()


def test_profile_dispatch_seals_original_request_and_use() -> None:
    lane = Lane()
    _install(lane)
    review = lane.run(dispatch=True)
    lane.closed()
    query = lane.channel.read.call_args.args[0]
    (use,) = lane.admission.permissions.return_value.use_versions
    assert review.igdb_id == BODY["igdb_id"] == query.game
    assert query.rights == digest(
        ["selected-profile-v1", BODY, use.model_dump(mode="json")]
    )
    assert query.rights != digest(
        [
            "selected-profile-v1",
            {**BODY, "selected_title": "Other"},
            use.model_dump(mode="json"),
        ]
    )
    assert query.rights != digest(
        ["selected-profile-v1", BODY, {**use.model_dump(mode="json"), "export": False}]
    )
    assert query.rights != digest(
        ["selected-identity-v1", BODY, use.model_dump(mode="json")]
    )
    allowed = lane.channel.read.call_args.args[2]
    assert not allowed(query.model_copy(update={"game": 701, "target": 701}))


@pytest.mark.parametrize(
    "wrong", ["contract", "simultaneous", "owner", "uses", "uninstalled"]
)
def test_other_controller_cannot_authorize_profile(wrong: str) -> None:
    lane = Lane()
    serial = _install(lane)
    if wrong == "contract":
        lane.channel.controller.contract = "wrong"
    elif wrong == "simultaneous":
        lane.runtime.reviewed_search = lane.channel
    elif wrong == "owner":
        lane.runtime.serial_search = replace(serial, audience="a" * 64)
    elif wrong == "uses":
        lane.channel.window = lane.channel.window.model_copy(update={"uses": ("name",)})
    else:
        lane.runtime.serial_search = None
        lane.runtime.reviewed_search = lane.channel
    with pytest.raises(JointStop):
        lane.run()
    lane.channel.read.assert_not_called()
    assert not lane.admission.mock_calls


@pytest.mark.parametrize(
    "fault",
    [
        "",
        "no-headroom",
        "intent",
        "lane",
        "purpose",
        "previous",
        "repair",
        "lost",
        "no_offer",
        "session",
        "other",
        "slot",
        "late",
        "mix",
        "target",
    ],
)
def test_commit_then_bind_only_the_reviewed_profile(
    monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    h = samples.Harness(monkeypatch, profile=True)
    base = _discovery(h)
    host = base._worker()
    proof = h.proof
    query = GameRead(
        owner=proof.owner,
        trial=host.trial,
        parent=h.parent,
        purpose="profile",
        slot=0,
        game=701,
        target=701,
        until=proof.admission_deadline,
        rights=digest("approved exact profile"),
    )
    data = json.loads(h.raw)
    data.update(purpose="profile", lane="profile", intent=query.rights)
    if fault in ("lane", "purpose"):
        data[fault] = "name"
    elif fault == "intent":
        data["intent"] = digest("other game")
    elif fault == "repair":
        data["recovery"] = digest("original")
    elif fault == "previous":
        data["previous"] = str(h.parent)
    elif fault == "slot":
        query = query.model_copy(update={"slot": 1})
    elif fault == "other":
        query = query.model_copy(update={"purpose": "identity"})
    elif fault == "late":
        query = query.model_copy(update={"until": h.now})
    elif fault == "target":
        query = query.model_copy(update={"target": 702})
    db = MagicMock()
    db.__enter__.return_value = db
    db.scalar.return_value = (
        "no-unclaimed-offer" if fault == "no_offer" else json.dumps(data)
    )
    if fault == "lost":
        db.begin.return_value.__exit__.side_effect = TimeoutError("synthetic")
    monkeypatch.setattr(channel, "Session", Mock(return_value=db))
    monkeypatch.setattr(channel, "bind_transaction_authorization", h.bind)
    with authorization_scope(proof):
        if fault == "no-headroom":
            claim = Mock(side_effect=Unconfirmed)
            with pytest.raises(Unconfirmed):
                channel.take(
                    replace(host, contract=SC139),
                    base.window,
                    query,
                    proof.session,
                    profile_claim=claim,
                )
            claim.assert_called_once_with(query, db.scalar.return_value)
            db.scalar.assert_called_once()
            assert db.begin.return_value.__exit__.call_args.args[0] is Unconfirmed
            return
        if fault and fault != "mix":
            session = uuid4() if fault == "session" else proof.session
            with pytest.raises(Unconfirmed):
                channel.take(host, base.window, query, session)
            assert db.scalar.call_count == int(
                fault not in ("session", "late", "other", "target", "slot")
            )
            return
        packet = channel.take(host, base.window, query, proof.session)
        assert packet.product is None and packet.search is None
        assert packet.title == "profile"
        statement, args = db.scalar.call_args.args
        assert "gmi.provider_draw(" in str(statement)
        assert (
            args["parent"] == query.parent
            and args["binding"] == query.key
            and args["rights"] == query.rights
        )
        assert args["game"] == args["target"] == 701 and args["use_case"] == "profile"
        if fault == "mix":
            with pytest.raises(Unconfirmed):
                base.window.bind(host, packet, h.search, query.request, h.now)
            return
        bound = base.window.bind(host, packet, query, query.request, h.now)
        bound.check(host.trial, h.now, scoped=True, standing=True)
        assert bound.product == query and bound.search is None
        assert bound.manifest.order.subject == query.game
        assert bound.manifest.clearance.joint == h.template.manifest.clearance.joint
        assert bound.manifest.clearance.decision.identity_proof == query.key
        assert db.scalar.call_count == 1
