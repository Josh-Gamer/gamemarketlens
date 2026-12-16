"""Synthetic seam tests only. No provider calls, DB setup, login or execution.

Shares the unsigned, generated fixtures of test_standing_name_adapter. The
test-only worker, binding and Store doubles exercise ordering and refusal.
They are NOT evidence for catalog admission, signature validity, SQL semantics,
session lock behavior on a real backend or successful supplier business.
"""

from __future__ import annotations

from dataclasses import replace
from threading import Lock
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import uuid4

import pytest

from game_market_intel.api import bff_lookup_keeper
from game_market_intel.api import bff_standing_connection as bridge
from game_market_intel.api.bff_lookup_host import Host, Packet
from game_market_intel.api.bff_provider_window import Discovery, Window
from game_market_intel.api.bff_search_admission import Key, search_draw
from game_market_intel.api.bff_trial_identity import _CAPS
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.research_reports.trial_policy import (
    TRIAL_DURATION,
    ResearchTrialWindow,
)
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.research_trial import TrialPermissions
from game_market_intel.storage.postgresql.research_trial_configuration import (
    TrialSourceUse,
)
from game_market_intel.storage.postgresql.standing_catalog import CONTRACT

if TYPE_CHECKING:
    from test_standing_name_adapter import _REQUEST, Harness
else:
    from tests.unit.test_standing_name_adapter import _REQUEST, Harness


class Setup:
    def __init__(self, patch: pytest.MonkeyPatch) -> None:
        h = self.db = Harness(patch)
        h.engine.dialect.driver = "psycopg"
        h.engine.url.query = {}
        self.running = True
        self.scheduled = True
        self.host = Mock(
            spec=Host,
            engine=h.engine,
            trial=h.adapter.trial,
            build=h.adapter.build,
            contract=CONTRACT,
        )
        self.worker = Mock(
            spec=Host,
            engine=h.engine,
            trial=h.adapter.trial,
            build=h.adapter.build,
            contract=CONTRACT,
            once=Lock(),
        )
        self.make_worker = Mock(return_value=self.worker)
        self.controller = Discovery(
            h.adapter.window, self.host, Mock(side_effect=AssertionError), lambda: True
        )
        self.service = bridge.StandingConnection(
            self.controller,
            digest(
                [
                    "serial-name-owner-v1",
                    h.adapter.build,
                    str(h.adapter.trial),
                    str(h.proof.owner),
                ]
            ),
        )
        self.window = ResearchTrialWindow(
            version="private-research-v2",
            owner_user_id=h.proof.owner,
            trial_id=h.adapter.trial,
            starts_at=h.now,
            ends_at=h.now + TRIAL_DURATION,
            retention_until=None,
        )
        self.permissions = TrialPermissions(
            outcome="available",
            providers=("igdb", "wikidata"),
            canonical_sources=("IGDB", "Wikidata"),
            retention_until=None,
            use_versions=tuple(
                TrialSourceUse(
                    stream="igdb" if stream == "igdb" else "wikidata",
                    version="synthetic-v1",
                    storage=False,
                    model_text=False,
                    model_metrics=False,
                    display=True,
                    export=False,
                )
                for stream in ("igdb", "wikidata")
            ),
        )
        self.store = Mock()
        self.store.return_value.enroll.side_effect = self.enrol
        self.binder = Mock(side_effect=self.bind)

    def seams(self, patch: pytest.MonkeyPatch) -> None:
        # Only replace missing integration seams inside this synthetic test.
        # No production process, role or database is involved.
        patch.setattr(bff_lookup_keeper, "_CATALOGS", (CONTRACT,))
        patch.setattr(Discovery, "_worker", self.make_worker)
        patch.setattr(bridge, "_bind", self.binder)
        patch.setattr(bridge, "Store", self.store)

    def bind(self, worker: Host, window: Window, key: Key, template: Packet) -> Packet:
        h = self.db
        assert worker is self.worker and template == h.template
        assert (
            window == h.adapter.window
            and key.name
            == h.adapter._key(h.proof.owner, h.adapter.trial, h.parent, _REQUEST).name
        )
        assert key.draw == search_draw(h.parent)
        assert h.steps[-1] == "commit:draw"
        h.connections[-1].close.assert_called_once_with()
        # Opaque mock acknowledged only by the fake Store below. No fake
        # approval can pass the real Window.bind, Store or Host checks.
        packet = Mock(spec=Packet)
        packet.manifest = Mock()
        packet.manifest.order = template.manifest.order.model_copy(
            update={"request": key.draw, "subject": None}
        )
        return packet

    def enrol(self) -> None:
        h = self.db
        assert self.store.call_count == 1
        engine, proof, spec, contract = self.store.call_args.args
        assert engine is h.engine and proof is h.proof
        assert contract == CONTRACT
        assert spec.order.request == search_draw(h.parent)
        h.steps.append("enrolled")
        if h.fault == "enrolled":
            raise TimeoutError("synthetic database detail")

    def admit(self) -> tuple[Discovery, bridge.Barrier]:
        h = self.db
        return self.service.admit(
            h.proof.owner,
            h.adapter.trial,
            h.parent,
            _REQUEST,
            parent=self.window,
            permissions=self.permissions,
            scheduled=self.scheduled,
            parent_active=lambda: self.running,
        )


def test_legacy_keeper_fails_before_drawing(monkeypatch: pytest.MonkeyPatch) -> None:
    scenario = Setup(monkeypatch)
    h = scenario.db
    monkeypatch.setattr(bff_lookup_keeper, "_CATALOGS", ())
    with authorization_scope(h.proof), pytest.raises(Unconfirmed) as error:
        scenario.admit()
    assert type(error.value) is Unconfirmed
    assert not h.claims and not h.connections
    scenario.host.run.assert_not_called()


def test_exact_template_is_never_a_bound_name(monkeypatch: pytest.MonkeyPatch) -> None:
    scenario = Setup(monkeypatch)
    h = scenario.db
    with authorization_scope(h.proof):
        key = h.adapter._key(h.proof.owner, h.adapter.trial, h.parent, _REQUEST)
        monkeypatch.setattr(Window, "bind", Mock(return_value=h.template))
        with pytest.raises(Unconfirmed):
            bridge._bind(scenario.worker, h.adapter.window, key, h.template)
    assert not h.connections


def test_two_commits_and_separate_locked_reads(monkeypatch: pytest.MonkeyPatch) -> None:
    scenario = Setup(monkeypatch)
    scenario.seams(monkeypatch)
    h = scenario.db
    with authorization_scope(h.proof):
        discovery, companion = scenario.admit()
        assert discovery.controller is scenario.worker
        assert discovery.reserved == (search_draw(h.parent), h.proof.session)
        assert h.steps == [
            "login",
            "draw",
            "commit:draw",
            "enrolled",
            "login",
            "current",
            "commit:current",
        ]
        for _ in range(3):
            with companion() as live:
                assert live()
                assert h.steps[-4:] == ["login", "lock", "current", "commit:current"]
                assert not h.connections[-1].in_transaction()
                h.connections[-1].close.assert_not_called()
            h.connections[-1].close.assert_called_once_with()
            assert not live()
        with pytest.raises(Unconfirmed):
            with companion():
                pytest.fail("fourth companion")
        assert len({id(c) for c in h.connections}) == 5
        assert len(h.claims) == 1 and h.steps.count("enrolled") == 1
        assert discovery.active()
    assert not discovery.active()
    scenario.worker.run.assert_not_called()


@pytest.mark.parametrize(
    "case",
    [
        "host",
        "driver",
        "no-schedule",
        "locked-worker",
        "wrong-trial",
        "expired",
        "permission",
        "stale-source",
        "deadline",
        "cap",
        "extra-stage",
    ],
)
def test_local_failure_never_consumes_a_draw(
    monkeypatch: pytest.MonkeyPatch,
    case: str,
) -> None:
    scenario = Setup(monkeypatch)
    scenario.seams(monkeypatch)
    h = scenario.db
    if case == "host":
        h.engine.url.query = {"hostaddr": "192.0.2.1"}
    if case == "driver":
        h.engine.dialect.driver = "other"
    if case == "no-schedule":
        scenario.scheduled = False
    if case == "locked-worker":
        scenario.worker.once.acquire()
    if case == "wrong-trial":
        scenario.window = scenario.window.model_copy(update={"trial_id": uuid4()})
    if case == "expired":
        h.now = scenario.window.ends_at
    if case == "permission":
        scenario.permissions = scenario.permissions.model_copy(
            update={"providers": ("igdb",)}
        )
    if case == "stale-source":
        one, two = scenario.permissions.use_versions
        scenario.permissions = scenario.permissions.model_copy(
            update={"use_versions": (one, two.model_copy(update={"display": False}))}
        )
    if case == "deadline":
        scenario.running = False
    if case == "cap":
        monkeypatch.setitem(_CAPS, "wikidata:match_enrichment", 1572865)
    if case == "extra-stage":
        monkeypatch.setitem(_CAPS, "wikidata:new_stage", 1)
    with authorization_scope(h.proof), pytest.raises(Unconfirmed) as error:
        scenario.admit()
    assert type(error.value) is Unconfirmed
    assert not h.claims and not h.connections
    scenario.store.assert_not_called()


@pytest.mark.parametrize(
    ("fault", "stage"),
    [
        ("draw", "claim"),
        ("bad-template", "claim"),
        ("binding", "binding"),
        ("enrolled", "registration"),
        ("current", "readback"),
        ("withdrawn", "readback"),
    ],
)
def test_ambiguous_or_unusable_admission_never_returns_either_leg(
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
    stage: str,
) -> None:
    scenario = Setup(monkeypatch)
    scenario.seams(monkeypatch)
    h = scenario.db
    h.fault = fault
    if fault == "bad-template":
        h.raw = "{}"
    if fault == "binding":
        scenario.binder.side_effect = ValueError("synthetic database detail")
    if fault == "withdrawn":
        h.current = False
    with authorization_scope(h.proof), pytest.raises(bridge.Reconcile) as error:
        scenario.admit()
    assert error.value.stage == stage
    assert error.value.__context__ is None
    assert "synthetic database detail" not in str(error.value)
    assert len(h.claims) == 1
    assert h.steps.count("enrolled") == int(stage in {"registration", "readback"})
    assert h.steps.count("current") == int(stage == "readback")
    assert "lock" not in h.steps
    scenario.worker.run.assert_not_called()


def test_cancel_during_barrier_and_no_replay(monkeypatch: pytest.MonkeyPatch) -> None:
    scenario = Setup(monkeypatch)
    scenario.seams(monkeypatch)
    h = scenario.db
    with authorization_scope(h.proof):
        discovery, companion = scenario.admit()
        with companion() as live:
            assert live()
            scenario.running = False
            assert not live() and not discovery.active()
        h.connections[-1].close.assert_called_once_with()
        with pytest.raises(Unconfirmed):
            with companion():
                pytest.fail("cancelled parent")
        scenario.running = True
        scenario.service = replace(scenario.service)
        with pytest.raises(bridge.Reconcile):
            scenario.admit()
    assert h.claims[0] == h.claims[1]
    assert h.steps.count("enrolled") == 1
    scenario.worker.run.assert_not_called()
