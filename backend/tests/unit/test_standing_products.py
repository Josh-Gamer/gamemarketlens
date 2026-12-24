"""SC133 selected identities and artwork. No business transport or credentials."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from dataclasses import replace
from time import monotonic
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import UUID, uuid4

import pytest

from game_market_intel.api import bff_product_channel as channel
from game_market_intel.api.bff_lookup_store import Store
from game_market_intel.api.bff_provider_query import GameRead
from game_market_intel.api.bff_provider_visual import ImageRead
from game_market_intel.api.bff_standing_connection import StandingConnection
from game_market_intel.api.bff_standing_lanes import LANES, CompanionLease, Lane
from game_market_intel.api.bff_standing_name import owner_pin
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.publication.assets import VisualAdmission, VisualChannel
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.trial_policy import TrialSelection
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.disposition_catalog import CONTRACT

if TYPE_CHECKING:
    import test_standing_name_adapter as fixtures
    from test_profile_review import Lane as Runtime
    from test_standing_bound import _discovery
else:
    from tests.unit import test_standing_name_adapter as fixtures
    from tests.unit.test_profile_review import Lane as Runtime
    from tests.unit.test_standing_bound import _discovery

_LANES = ("identity", "prepared", "web", "pdf")


def _read(h: fixtures.Harness, lane: Lane) -> GameRead:
    assert lane in _LANES
    channel_id: VisualChannel | None = (
        lane if lane in ("prepared", "web", "pdf") else None
    )
    return GameRead(
        owner=h.proof.owner,
        trial=h.adapter.trial,
        parent=h.parent,
        slot=0,
        purpose="identity" if lane == "identity" else "image",
        game=701,
        target=701,
        until=h.proof.admission_deadline,
        rights=digest("synthetic permission"),
        selected_product=lane == "identity",
        visual_channel=channel_id,
        visual_permit=uuid4() if channel_id else None,
        visual_proof=digest("artwork proof") if channel_id else None,
        prefer_cover=lane == "web",
        wide=lane == "prepared",
        images=1 if lane == "prepared" else 3,
    )


@pytest.mark.parametrize("lane", _LANES)
@pytest.mark.parametrize(
    "case",
    ["valid", "cross", "revoke", "lost", "parent", "intent", "purpose", "old"],
)
def test_draw_uses_exact_observed_lane_and_original_claim(
    monkeypatch: pytest.MonkeyPatch, lane: Lane, case: str
) -> None:
    h = fixtures.Harness(monkeypatch, image=lane != "identity")
    draw = _read(h, lane)
    route = _discovery(h) if case == "old" else _discovery(h, CONTRACT)
    worker = route._worker()
    observed = json.loads(h.raw)
    observed.update(lane=lane, purpose=LANES[lane], intent=draw.rights)
    if case == "cross":
        observed["lane"] = "web" if lane == "pdf" else "pdf"
    elif case == "parent":
        observed["previous"] = str(draw.parent)
    elif case == "intent":
        observed["intent"] = digest("other intention")
    elif case == "purpose":
        observed["purpose"] = "name"
    db = MagicMock()
    db.__enter__.return_value = db
    db.scalar.side_effect = [json.dumps(observed), "no-unclaimed-offer"]
    if case == "lost":
        db.begin.return_value.__exit__.side_effect = TimeoutError("synthetic")
    monkeypatch.setattr(channel, "Session", Mock(return_value=db))
    monkeypatch.setattr(channel, "bind_transaction_authorization", h.bind)
    session = h.proof.session
    current = Mock(side_effect=[True, False] if case == "revoke" else None)
    current.return_value = True

    with authorization_scope(h.proof):
        with pytest.raises(Unconfirmed):
            channel.take(worker, route.window, draw, session)
        db.scalar.assert_not_called()
        if case != "valid":
            with pytest.raises(Unconfirmed):
                channel.take(
                    worker, route.window, draw, session, companion_current=current
                )
            assert db.scalar.call_count == int(case != "old")
            return
        packet = channel.take(
            worker, route.window, draw, session, companion_current=current
        )
        statement, args = db.scalar.call_args.args
        assert "gmi.provider_draw(" in str(statement)
        assert args["visual_permit"] == draw.visual_permit
        assert args["visual_channel"] == draw.visual_channel
        assert args["visual_proof"] == draw.visual_proof
        assert args["binding"] == draw.key and args["rights"] == draw.rights
        assert packet.title == lane
        bound = route.window.bind(worker, packet, draw, draw.request, h.now)
        bound.check(worker.trial, h.now, scoped=True, standing=True)
        assert bound.manifest.clearance.decision.use == LANES[lane]
        assert bound.manifest.clearance.decision.identity_proof == draw.key
        assert bound.product == draw and bound.search is None
        assert not Store(h.engine, h.proof, bound.manifest, CONTRACT).report_owned
        with pytest.raises(Unconfirmed):
            route.window.bind(worker, packet, h.search, draw.request, h.now)
        if lane != "identity":
            other = _read(h, "web" if lane == "pdf" else "pdf")
            with pytest.raises(Unconfirmed):
                route.window.bind(worker, packet, other, other.request, h.now)
        with pytest.raises(channel.Unavailable):
            channel.take(worker, route.window, draw, session, companion_current=current)
        assert db.scalar.call_count == 2


@pytest.mark.parametrize("lane", ["prepared", "web", "pdf"])
def test_image_no_auxiliary_fence_never_spends_claim(
    monkeypatch: pytest.MonkeyPatch, lane: VisualChannel
) -> None:
    h = fixtures.Harness(monkeypatch, image=True)
    discovery = _discovery(h, CONTRACT)
    audience = owner_pin(h.adapter.build, h.adapter.trial, h.proof.owner)
    route = StandingConnection(discovery, audience)
    assert route.accompanied("image") is None
    guarded = replace(discovery, companion_current=lambda *_: False)
    installed = StandingConnection(guarded, audience)
    assert installed.accompanied("image") is guarded
    assert installed.accompanied("identity", owner=h.proof.owner) is None
    consume = Mock(return_value=True)
    sql = Mock(side_effect=AssertionError("No draw permitted"))
    monkeypatch.setattr(channel, "Session", sql)
    clock = Mock()
    clock.now.return_value = h.now
    monkeypatch.setattr("game_market_intel.api.bff_provider_window.datetime", clock)
    grant = VisualAdmission(
        701,
        digest("visual"),
        h.now,
        h.proof.admission_deadline,
        "fixture",
        True,
        True,
        True,
        h.proof.owner,
        "pdf" if lane == "pdf" else "web",
    )
    with authorization_scope(h.proof):
        for source in (discovery, guarded):
            image = ImageRead(source, h.parent, uuid4(), lane)
            with pytest.raises(Unconfirmed):
                image.acquire(
                    grant,
                    lambda: True,
                    consume,
                    lambda: True,
                    1 if lane == "prepared" else 3,
                    lane == "web",
                    lane == "prepared",
                )
    consume.assert_not_called()
    sql.assert_not_called()


class _Prepared(Exception):
    """End the fixture before any secondary lookup or manifest write."""


@pytest.mark.parametrize(
    "case", ["allowed", "name", "scope", "unfenced", "unknown", "bundle"]
)
def test_exact_preparation_rechecks_release_before_other_sources(case: str) -> None:
    sample = Runtime()
    route = sample.channel
    route.controller.contract = CONTRACT
    route.controller.build = "b" * 40
    route.reserved = None
    route.companion_intake = False
    route.companion_current = None if case == "unfenced" else Mock(return_value=True)
    uses = ("name",) if case == "name" else ("name", "identity")
    route.window = route.window.model_copy(update={"uses": uses})
    audience = owner_pin(route.controller.build, route.controller.trial, sample.owner)
    sample.runtime.serial_search = StandingConnection(
        route, "a" * 64 if case == "scope" else audience
    )
    sample.runtime.reviewed_search = None
    sample.runtime.observation = None
    sample.admission.revision.side_effect = _Prepared()
    selection = TrialSelection(
        igdb_id=1950, selected_title="Clockwork Orchard", language="en"
    )
    row = dict(sample.row)
    row.pop("summary")
    row.pop("url")
    row["slug"] = "clockwork-orchard"
    if case == "unknown":
        row.pop("release_dates")
    if case == "bundle":
        row["game_type"] = {"type": "Bundle"}
    body = json.dumps([row]).encode()
    reply = IdentityHttpResponse(200, "application/json", str(len(body)), body)

    def exact(
        query: GameRead,
        session: UUID,
        permitted: Callable[[GameRead], bool],
        *,
        retain: Callable[[CompanionLease], None],
    ) -> object:
        assert permitted(query)
        retain(CompanionLease.bind(query, session, query.until))
        assert query.purpose == "identity" and query.selected_product
        assert query.parent == sample.parent.operation
        assert query.game == selection.igdb_id
        return query.project(reply, sample.at)

    route.read.side_effect = exact
    assert sample.login is not None
    with authorization_scope(sample.login):
        with pytest.raises(_Prepared if case == "allowed" else JointStop):
            asyncio.run(
                BffTrialResearch.prepare(
                    sample.runtime,
                    sample.owner,
                    selection,
                    source_deadline=monotonic() + 10,
                )
            )
    assert route.read.call_count == int(case in ("allowed", "unknown", "bundle"))
    assert sample.admission.revision.call_count == int(case == "allowed")
    if route.read.called:
        assert sample.admission.discovery.call_args.kwargs == {
            "failed": case != "allowed"
        }
    assert not sample.raw.mock_calls and not sample.resolver.mock_calls


@pytest.mark.parametrize("lane", ("identity", "prepared"))
@pytest.mark.parametrize(
    "fault",
    (
        "ok",
        "authority",
        "late",
        "withdrawn",
        "after-commit",
        "unrelated",
        "repeated",
        "ordinal",
        "lane",
        "intent",
        "purpose",
        "previous",
        "duplicate",
        "lost-ack",
        "legacy",
        "wrong-hook",
    ),
)
def test_preparation_draw_captures_only_its_own_observation(
    monkeypatch: pytest.MonkeyPatch, lane: Lane, fault: str
) -> None:
    from datetime import timedelta
    from hashlib import sha256

    from game_market_intel.api.bff_standing_exchange import Job, Submitted
    from game_market_intel.api.bff_standing_name import Observation
    from game_market_intel.api.bff_standing_wait import Handoff
    from game_market_intel.storage.postgresql import intake_catalog

    h = fixtures.Harness(monkeypatch, image=lane == "prepared")
    query = _read(h, lane)
    session = h.proof.session
    contract = CONTRACT if fault == "legacy" else intake_catalog.CONTRACT
    current = Mock(return_value=True)
    if fault == "after-commit":
        current.side_effect = [True, False]
    route = replace(
        _discovery(h, contract), companion_current=current, companion_intake=True
    )
    host = route._worker()
    row = json.loads(h.raw)
    row.update(lane=lane, purpose=LANES[lane], intent=query.rights)
    if fault == "ordinal":
        row["ordinal"] += 1
    if fault == "intent":
        row["intent"] = digest("other")
    if fault == "lane":
        row["lane"] = "pdf"
    if fault == "purpose":
        row["purpose"] = "name"
    if fault == "previous":
        row["previous"] = str(query.parent)
    raw = json.dumps(row)
    if fault == "duplicate":
        raw = '{"ordinal":5,' + raw[1:]
    until = Observation.model_validate_json(raw).evidence.manifest.order.deadline
    if fault == "late":
        until -= timedelta(microseconds=1)
    original = (
        query.model_copy(update={"parent": uuid4()}) if fault == "unrelated" else query
    )
    live = Mock(return_value=True)
    note = Handoff(Submitted(Job(route, original, session, until, live), 5))
    note._remaining = lambda: 60.0
    note.claim(route, original, session)
    live.return_value = fault != "withdrawn"
    db = MagicMock()
    db.__enter__.return_value = db
    db.scalar.return_value = raw
    if fault == "lost-ack":
        db.begin.return_value.__exit__.side_effect = TimeoutError("synthetic")
    monkeypatch.setattr(channel, "Session", Mock(return_value=db))
    monkeypatch.setattr(channel, "bind_transaction_authorization", h.bind)

    def capture(item: GameRead, value: str) -> None:
        note.capture(item, value)
        if fault == "repeated":
            note.capture(item, value)

    def draw() -> None:
        packet = channel.take(
            host,
            route.window,
            query,
            session,
            companion_current=None if fault == "authority" else current,
            companion_claim=capture,
            profile_claim=capture if fault == "wrong-hook" else None,
        )
        assert packet.title == lane

    with authorization_scope(h.proof):
        if fault == "ok":
            draw()
            assert db.scalar.call_count == 1 and current.call_count == 2
            assert db.scalar.call_args.args[1]["binding"] == query.key
            assert note.observation == sha256(raw.encode()).hexdigest()
            return
        with pytest.raises(Unconfirmed):
            draw()
    if fault in ("legacy", "wrong-hook", "authority"):
        db.scalar.assert_not_called()
        return
    assert db.scalar.call_count == 1
    if fault in ("lost-ack", "after-commit"):
        assert note.observation is not None
    else:
        assert db.begin.return_value.__exit__.call_args.args[0] is not None
        if fault != "repeated":
            assert note.observation is None
