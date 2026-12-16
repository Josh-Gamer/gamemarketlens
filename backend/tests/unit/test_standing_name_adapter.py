"""Offline-only SC132 name adapter tests. No database or network is opened.

The test harness uses backend, backend/src and backend/tests/unit on the
module search path, like the existing shared synthetic fixtures. Real
transaction/lock behavior still requires an isolated SC132 PostgreSQL run.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Connection, Engine

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_standing_name as draft
from game_market_intel.api.bff_lookup_exchange import name_pin
from game_market_intel.api.bff_lookup_host import Packet, Search
from game_market_intel.api.bff_provider_window import Window
from game_market_intel.api.bff_search_admission import Key, search_draw
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
    current_authorization,
)
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_archive_grant import ArchivedGrant
from game_market_intel.services.experiment_quiescence import alternative
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.services.provider_liability import DiscoveryGap, JointRisk
from game_market_intel.storage.postgresql.product_observation_catalog import (
    CONTRACT as PRIOR,
)
from game_market_intel.storage.postgresql.standing_catalog import CONTRACT

if TYPE_CHECKING:
    import test_experiment_archive_grant as grants
    import test_experiment_lookup as reviews
    import test_experiment_quiescence as cuts
    import test_lookup_register as enrollment
else:
    from tests.unit import test_experiment_archive_grant as grants
    from tests.unit import test_experiment_lookup as reviews
    from tests.unit import test_experiment_quiescence as cuts
    from tests.unit import test_lookup_register as enrollment

_BUILD = "b" * 40
_REQUEST = GameIdentityMatchResolveRequest(
    game_name="Synthetic Compass", platform="Windows", language="en", region="US"
)


def _envelope(
    window: Window,
    proof: BusinessSessionAuthorization,
    trial: UUID,
    origin: UUID,
    fence: str,
) -> Packet:
    # Adapt the existing exact template and the test_provider_liability pair.
    # The authentication business grant and both unknowns remain distinct.
    with pytest.MonkeyPatch.context() as p:
        p.setattr(cuts, "digest", lambda v: fence if v == "one interval" else digest(v))
        p.setattr(
            reviews,
            "digest",
            lambda v: (
                window.permission if v == "new independent permission" else digest(v)
            ),
        )
        spec, review = enrollment.manifest(
            p, _BUILD, proof.owner, origin, "3" * 64, "4" * 64
        )
    release = spec.clearance
    old, d = release.original, release.decision
    assert isinstance(old, ArchivedGrant) and review.capacity is not None
    gap = DiscoveryGap(
        version="discovery-cleanup-unconfirmed-v1",
        trial=digest(str(trial)),
        parent=digest("old closed discovery"),
        permit=digest("missing permit"),
        accounting=digest("retained debit"),
        dispatched=old.issued - timedelta(days=2),
        recovery_recorded=old.issued - timedelta(days=1),
        parent_state="failed-closed",
        issuance="unknown",
        cleanup="unconfirmed",
        attribution="possibly-shared",
        maximum_nano=0,
    )
    joint = JointRisk(
        version="provider-joint-risk-v1",
        discovery=gap,
        study=old.evidence.incident,
        application=old.evidence.application,
        deployment=release.case.request.deployment,
        account=release.case.account,
        owner=d.owner,
        decision=window.authorization,
        inventory=digest("isolated joint inventory"),
        verified=old.evidence.verified,
        expires=d.until,
        withdrawn=False,
    )
    review = review.model_copy(
        update={
            "capacity": review.capacity.model_copy(update={"unknown": 2}),
            "exposures": (*review.exposures, joint.exposure(fence)),
        }
    )
    ticket = spec.assignment.ticket.model_copy(update={"review": review.key})
    assignment = spec.assignment.model_copy(update={"ticket": ticket})
    release = release.model_copy(update={"joint": joint})
    result = alternative(
        release.population,
        release.baseline,
        release.observation,
        release.interval,
        release.case,
        expected=ticket.binding.key,
        current=release.case.key,
        deployments=release.population.key,
        exclusive=fence,
        head=release.baseline.key,
        at=cuts.AFTER,
    )
    decision = d.model_copy(
        update={
            "assignment": assignment.key,
            "mandate": ticket.key,
            "acceptance": joint.acceptance(release),
            "impact": release.impact(result),
        }
    )
    release = release.model_copy(update={"decision": decision})
    order = spec.order.model_copy(
        update={
            "assignment": assignment.key,
            "mandate": ticket.key,
            "clearance": release.key,
        }
    )
    template = replace(spec, assignment=assignment, order=order, clearance=release)
    template.verify()
    return Packet(manifest=template, review=review, title="name")


class Harness:
    def __init__(
        self, patch: pytest.MonkeyPatch, *, profile: bool = False, image: bool = False
    ) -> None:
        owner, trial, origin = uuid4(), uuid4(), uuid4()
        self.proof = BusinessSessionAuthorization(
            owner, uuid4(), bytes(32), cuts.AFTER + timedelta(minutes=3)
        )
        # Both templates need the same incident despite randomly generated IDs.
        source = grants.source(patch)
        patch.setattr(enrollment, "source", lambda _: source)
        window = Window(
            pin="1" * 64,
            authorization=digest("isolated standing decision"),
            starts=cuts.AFTER - timedelta(minutes=11),
            ends=cuts.AFTER + timedelta(hours=1),
            purpose="product",
            uses=("name", "image")
            if image
            else ("name", "profile")
            if profile
            else ("name", "identity"),
            identities=(),
            period_seconds=600,
            turns=8,
        )
        pin = _envelope(window, self.proof, trial, origin, "5" * 64).scope_pin(trial)
        window = window.model_copy(update={"pin": pin})
        hold = igdb_maintenance.IssuanceHold()
        patch.setattr(igdb_maintenance, "issuance", hold)
        audience = digest(["serial-name-owner-v1", _BUILD, str(trial), str(owner)])
        fence = json.loads(hold.bind(pin, audience=audience))["reference"]
        self.template = _envelope(window, self.proof, trial, origin, fence)
        assert self.template.scope_pin(trial) == pin
        self.parent = uuid4()
        self.search = Search(mode="name", **_REQUEST.model_dump())
        self.raw = draft.Observation(
            window=window,
            purpose="name",
            ordinal=5,
            previous=uuid4(),
            result=digest("closed predecessor"),
            lane="name",
            intent=name_pin(self.search),
            recovery=None,
            evidence=draft._Evidence(
                manifest=self.template.manifest, review=self.template.review
            ),
        ).model_dump_json()
        self.now = cuts.AFTER
        self.steps: list[str] = []
        self.claims: list[dict[str, object]] = []
        self.connections: list[MagicMock] = []
        self.current = True
        self.lock = True
        self.fault = ""
        self.engine = Mock(
            spec=Engine,
            echo=False,
            hide_parameters=True,
            dialect=SimpleNamespace(name="postgresql", driver="psycopg"),
            url=SimpleNamespace(host="127.0.0.1", query={}),
        )
        self.engine.connect.side_effect = self.connect
        self.adapter = draft.NameAdapter(
            self.engine,
            CONTRACT,
            trial,
            _BUILD,
            owner,
            window,
            self.enrol,
            lambda: True,
        )
        patch.setattr(draft, "_now", lambda: self.now)
        patch.setattr(draft, "Session", self.session)
        patch.setattr(draft, "bind_transaction_authorization", self.bind)

    @contextmanager
    def connect(self) -> Iterator[MagicMock]:
        c = MagicMock(spec=Connection)
        c.in_transaction.return_value = False
        self.connections.append(c)
        try:
            yield c
        finally:
            c.close()

    def session(self, c: MagicMock) -> MagicMock:
        c.detach.assert_called_once_with()
        session = MagicMock()
        session.__enter__.return_value = session
        session.begin.side_effect = lambda: self.begin(c)
        session.scalar.side_effect = self.scalar
        return session

    @contextmanager
    def begin(self, c: MagicMock) -> Iterator[None]:
        c.in_transaction.return_value = True
        try:
            yield
            command = self.steps[-1]
            self.steps.append("commit:" + command)
            if self.fault == command:
                raise TimeoutError("private fixture error")
        finally:
            c.in_transaction.return_value = False

    def bind(self, session: object, owner: UUID) -> None:
        assert owner == self.proof.owner and current_authorization() is self.proof
        self.steps.append("login")

    def scalar(self, sql: object, args: dict[str, object] | None = None) -> object:
        if sql is draft._LOCK:
            self.steps.append("lock")
            return self.lock
        assert args is not None
        assert args["parent"] == self.parent
        assert args["request"] == search_draw(self.parent)
        assert args["owner"] == self.proof.owner
        assert args["scope"] == self.adapter.window.permission
        if sql is draft._DRAW:
            self.steps.append("draw")
            self.claims.append(args)
            return self.raw if len(self.claims) == 1 else "no-unclaimed-offer"
        assert sql is draft._CURRENT
        assert args["name"] == name_pin(self.search)
        self.steps.append("current")
        return self.current and "enrolled" in self.steps

    def enrol(self, window: Window, key: Key, packet: Packet) -> None:
        assert self.steps[-1] == "commit:draw"
        self.connections[-1].close.assert_called_once_with()
        assert window == self.adapter.window and key.search == self.search
        assert packet == self.template
        self.steps.append("enrolled")
        if self.fault == "enrolled":
            raise TimeoutError("private fixture error")

    def admit(self) -> draft.NameLease:
        return self.adapter.admit(
            self.proof.owner, self.adapter.trial, self.parent, _REQUEST
        )


def test_after_period_and_fourth_draw_no_extra_admission(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    h = Harness(monkeypatch)
    with authorization_scope(h.proof):
        lease = h.admit()
        assert h.steps == [
            "login",
            "draw",
            "commit:draw",
            "enrolled",
            "login",
            "current",
            "commit:current",
        ]
        assert h.claims[0]["name"] == name_pin(h.search)
        assert h.claims[0]["until"] == h.proof.admission_deadline
        assert _REQUEST.game_name not in h.raw + repr(h.claims) + repr(lease)
        assert str(h.proof.session) not in h.raw + repr(h.claims)
        assert lease.until == h.template.manifest.order.deadline
        assert h.adapter.window.starts + timedelta(minutes=10) < h.now
        for _ in range(3):
            with lease.companion() as active:
                assert active()
                assert h.steps[-4:] == ["login", "lock", "current", "commit:current"]
                h.connections[-1].close.assert_not_called()
                with pytest.raises(Unconfirmed):
                    with lease.companion():
                        pytest.fail("overlapping companion")
            assert not active()
            h.connections[-1].close.assert_called_once_with()
        with pytest.raises(Unconfirmed):
            with lease.companion():
                pytest.fail("fourth companion")
        assert len(h.connections) == len({id(c) for c in h.connections}) == 5
        assert len(h.claims) == 1 and h.steps.count("enrolled") == 1


@pytest.mark.parametrize("fault", ["draw", "enrolled", "current"])
def test_unknown_never_retries_or_returns_a_lease(
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
) -> None:
    h = Harness(monkeypatch)
    h.fault = fault
    with authorization_scope(h.proof), pytest.raises(Unconfirmed) as error:
        h.admit()
    assert error.value.__context__ is None
    assert "private fixture error" not in str(error.value)
    assert len(h.claims) == 1
    assert h.steps.count("enrolled") == int(fault != "draw")
    assert h.steps.count("current") == int(fault == "current")
    assert "lock" not in h.steps


def test_restart_cannot_replay_a_committed_parent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    h = Harness(monkeypatch)
    with authorization_scope(h.proof):
        h.admit()
        h.adapter = replace(h.adapter)
        with pytest.raises(Unconfirmed):
            h.admit()
    assert len(h.claims) == 2 and h.claims[0] == h.claims[1]
    assert h.steps.count("enrolled") == 1
    assert h.steps.count("current") == 1


@pytest.mark.parametrize("reason", ["login", "owner", "prior", "remote", "expired"])
def test_preserve_old_refusals_before_any_claim(
    monkeypatch: pytest.MonkeyPatch,
    reason: str,
) -> None:
    h = Harness(monkeypatch)
    if reason == "prior":
        h.adapter = replace(h.adapter, contract=PRIOR)
    if reason == "remote":
        h.engine.url.host = "example.invalid"
    if reason == "expired":
        h.now = h.proof.admission_deadline
    if reason == "owner":
        h.adapter = replace(h.adapter, owner=uuid4())
    with authorization_scope(None if reason == "login" else h.proof):
        with pytest.raises(Unconfirmed):
            h.admit()
    assert not h.connections


@pytest.mark.parametrize(
    "mismatch",
    ["intent", "hint", "risk", "recovery", "expired", "duplicate", "payload"],
)
def test_bad_or_stale_observation_cannot_reach_registration(
    monkeypatch: pytest.MonkeyPatch,
    mismatch: str,
) -> None:
    h = Harness(monkeypatch)
    data = json.loads(h.raw)
    if mismatch == "intent":
        data["intent"] = digest("different name")
    if mismatch == "hint":
        data["intent"] = name_pin(h.search.model_copy(update={"region": "CA"}))
    if mismatch == "risk":
        del data["evidence"]["manifest"]["clearance"]["joint"]
    if mismatch == "recovery":
        data["recovery"] = digest("no recovery release")
    if mismatch == "expired":
        h.now = h.template.manifest.order.deadline
    if mismatch == "payload":
        data["evidence"]["title"] = _REQUEST.game_name
    h.raw = json.dumps(data)
    if mismatch == "duplicate":
        h.raw = '{"lane":"name",' + h.raw[1:]
    with authorization_scope(h.proof), pytest.raises(Unconfirmed):
        h.admit()
    assert h.steps == ["login", "draw", "commit:draw"]


@pytest.mark.parametrize("reason", ["revoke", "lock", "clock", "login"])
def test_every_companion_rechecks_the_original_grant(
    monkeypatch: pytest.MonkeyPatch,
    reason: str,
) -> None:
    h = Harness(monkeypatch)
    with authorization_scope(h.proof):
        lease = h.admit()
        with lease.companion() as active:
            assert active()
        proof = h.proof
        if reason == "revoke":
            h.current = False
        if reason == "lock":
            h.lock = False
        if reason == "clock":
            h.now = lease.until
        if reason == "login":
            proof = replace(h.proof, session=uuid4())
        with authorization_scope(proof), pytest.raises(Unconfirmed):
            with lease.companion():
                pytest.fail("stale grant")
        h.current = h.lock = True
        h.now = cuts.AFTER
        with pytest.raises(Unconfirmed):
            with lease.companion():
                pytest.fail("failed companion cannot re-arm")
    assert len(h.claims) == 1 and h.steps.count("enrolled") == 1
    for c in h.connections:
        c.close.assert_called_once_with()


def test_local_expiry_and_cancellation_release_the_barrier(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    h = Harness(monkeypatch)
    with authorization_scope(h.proof):
        lease = h.admit()
        with pytest.raises(TimeoutError):
            with lease.companion() as active:
                assert active()
                h.now = lease.until
                assert not active()
                raise TimeoutError()
        h.connections[-1].close.assert_called_once_with()
        assert not active()
        assert h.steps.count("lock") == 1
