"""SC132 name binding regression. No sends, clients, real database or secrets.

Use the synthetic dual-risk sample in test_standing_name_adapter. The core
packet, window, worker, joint review and scope checks are never mocked. These
tests intentionally require the SC132 implementation under review. In the
unmodified predecessor the positive cases must fail, never skip or xfail.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock
from uuid import UUID, uuid4

import pytest
from pydantic import SecretStr

from game_market_intel.api import bff_standing_name as channel
from game_market_intel.api.bff_joint_config import JointKeySource
from game_market_intel.api.bff_lookup_exchange import name_pin
from game_market_intel.api.bff_lookup_host import Host, Packet
from game_market_intel.api.bff_provider_window import Discovery
from game_market_intel.api.bff_search_admission import Key
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.authentication.business_session import authorization_scope
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.services.provider_liability import JointRisk
from game_market_intel.storage.postgresql.lookup_catalog import CONTRACT as SC128
from game_market_intel.storage.postgresql.product_observation_catalog import (
    CONTRACT as SC131,
)
from game_market_intel.storage.postgresql.provider_catalog import CONTRACT as SC129
from game_market_intel.storage.postgresql.search_catalog import CONTRACT as SC130
from game_market_intel.storage.postgresql.standing_catalog import CONTRACT as SC132

if TYPE_CHECKING:
    import test_standing_name_adapter as fixtures
    from test_search_admission import sample as serial_sample
else:
    from tests.unit import test_standing_name_adapter as fixtures
    from tests.unit.test_search_admission import sample as serial_sample


def _discovery(h: fixtures.Harness, contract: str = SC132) -> Discovery:
    controller = Host(
        h.adapter.trial,
        h.adapter.build,
        JointKeySource({}),
        h.engine,
        SecretStr("unused-synthetic"),
        contract=contract,
    )
    # No observed packet may be obtained from a generic controller callback.
    return Discovery(
        h.adapter.window,
        controller,
        Mock(side_effect=AssertionError("unexpected observation")),
        lambda: True,
    )


def _key(h: fixtures.Harness) -> Key:
    return h.adapter._key(h.proof.owner, h.adapter.trial, h.parent, fixtures._REQUEST)


def _template(h: fixtures.Harness, key: Key) -> Packet:
    return channel._template(h.raw, h.adapter.window, key, h.adapter.fence)


def test_actual_name_binding_preserves_joint_scope_and_hints(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    h = fixtures.Harness(monkeypatch)
    route = _discovery(h)
    with authorization_scope(h.proof):
        key = _key(h)
        template = _template(h, key)
        assert template == h.template
        assert template.search is None and template.product is None
        assert template.manifest.order.subject is not None
        template.check(key.trial, h.now, scoped=True, standing=True)
        worker = route._worker()
        other = route._worker()
        assert worker is not route.controller and worker is not other
        assert worker.contract == other.contract == SC132
        assert worker.commitments() != other.commitments()
        bound = route.window.bind(worker, template, key.search, key.draw, h.now)
        bound.check(key.trial, h.now, scoped=True, standing=True)
        bound.manifest.verify()
        bound = Packet.model_validate_json(bound.model_dump_json())
        bound.check(key.trial, h.now, scoped=True, standing=True)
        prior = template.manifest.clearance
        release = bound.manifest.clearance
        order = bound.manifest.order
        assert bound.search == key.search and bound.title == key.search.game_name
        assert (
            bound.search.model_dump(exclude={"mode"}) == fixtures._REQUEST.model_dump()
        )
        assert bound.product is None and order.subject is None
        assert (
            order.request == key.draw and order.origin == template.manifest.order.origin
        )
        assert order.owner_id == h.proof.owner and order.deployment == key.build
        assert worker.commitments() == {
            "executor": order.executor,
            "custodian": order.custodian,
        }
        assert release.decision.purpose == "ordinary-name-search-v1"
        assert release.decision.identity_proof == name_pin(h.search)
        assert release.decision.permission == route.window.permission
        assert release.decision.acceptance == prior.decision.acceptance
        assert release.joint is not None and release.joint == prior.joint
        assert release.joint.decision == route.window.authorization
        assert release.joint.discovery.trial == digest(str(key.trial))
        assert release.baseline == prior.baseline
        assert release.baseline.events[-1].phase == "unknown"
        assert release.joint.discovery.cleanup == "unconfirmed"
        assert bound.scope_pin(key.trial) == route.window.pin
        assert bound.review == template.review and len(bound.review.exposures) == 2
        assert order.deadline == template.manifest.order.deadline
        assert order.deadline <= route.window.lease_end(release.decision.approved)
        assert order.assignment != template.manifest.order.assignment
        assert order.operation != template.manifest.order.operation
        assert release.decision.impact != prior.decision.impact
        assert release.decision.maximum_nano == 0
    assert not h.connections


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("game_name", "Synthetic Compass II"),
        ("language", "zh-CN"),
        ("platform", "Other"),
        ("region", "CA"),
        ("release_or_edition", "Expanded"),
    ],
)
def test_original_intent_and_post_binding_each_detect_changed_input(
    monkeypatch: pytest.MonkeyPatch,
    field: str,
    value: str,
) -> None:
    h = fixtures.Harness(monkeypatch)
    route = _discovery(h)
    with authorization_scope(h.proof):
        key = _key(h)
        changed = type(key.search).model_validate(
            {**key.search.model_dump(), field: value}
        )
        # The unbound packet intentionally carries no title commitment.
        # The operator observation and provider_draw own the original intent.
        assert name_pin(changed) != key.name
        with pytest.raises(Unconfirmed):
            _template(h, replace(key, search=changed))
        packet = route.window.bind(
            route._worker(), _template(h, key), key.search, key.draw, h.now
        )
        tampered = packet.model_copy(
            update={"search": changed, "title": changed.game_name}
        )
        with pytest.raises(Unconfirmed):
            tampered.check(key.trial, h.now, scoped=True, standing=True)
    assert not h.connections


@pytest.mark.parametrize("contract", [SC128, SC129, SC130, SC131])
def test_legacy_binding_still_rejects_joint_packet(
    monkeypatch: pytest.MonkeyPatch,
    contract: str,
) -> None:
    h = fixtures.Harness(monkeypatch)
    route = _discovery(h, contract)
    with authorization_scope(h.proof):
        key = _key(h)
        template = _template(h, key)
        with pytest.raises(Unconfirmed):
            template.check(key.trial, h.now, scoped=True)
        with pytest.raises(Unconfirmed):
            route.window.bind(route.controller, template, key.search, key.draw, h.now)
    assert not h.connections


def test_independent_prior_approval_cannot_be_relabelled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    offer, host, _ = serial_sample(monkeypatch)
    packet = offer.evidence
    assert packet.manifest.clearance.joint is None
    at = packet.manifest.assignment.ticket.opens
    packet.check(host.trial, at, scoped=True)
    with pytest.raises(Unconfirmed):
        packet.check(host.trial, at, scoped=True, standing=True)


def test_bad_authority_and_stale_or_wrong_scope(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    h = fixtures.Harness(monkeypatch)
    route = _discovery(h)
    with authorization_scope(h.proof):
        key = _key(h)
        packet = _template(h, key)
        worker = route._worker()
        for update in (
            {"authorization": digest("unrelated decision")},
            {"pin": digest("other interval")},
            {"uses": ("identity",)},
            {"turns": route.window.turns + 1},
        ):
            with pytest.raises(Unconfirmed):
                route.window.model_copy(update=update).bind(
                    worker, packet, key.search, key.draw, h.now
                )
        for draw in (
            UUID(int=0),
            packet.manifest.order.request,
            packet.manifest.order.origin,
        ):
            with pytest.raises(Unconfirmed):
                route.window.bind(worker, packet, key.search, draw, h.now)
        with pytest.raises((PermissionError, Unconfirmed)):
            packet.check(
                key.trial, packet.manifest.order.deadline, scoped=True, standing=True
            )
        with pytest.raises(Unconfirmed):
            packet.check(key.trial, h.now, standing=True)
    assert not h.connections


@pytest.mark.parametrize("wrong", ["decision", "trial"])
def test_internally_consistent_but_unrelated_joint_record(
    monkeypatch: pytest.MonkeyPatch,
    wrong: str,
) -> None:
    # Change fixture data BEFORE computing both opinion/acceptance and scope
    # pins. A broken digest is not an adequate test for the wrong authority.
    def unrelated(**data: object) -> JointRisk:
        initial = JointRisk.model_validate(data)
        if wrong == "decision":
            return initial.model_copy(update={"decision": digest("another decision")})
        gap = initial.discovery.model_copy(update={"trial": digest(str(other_trial))})
        return initial.model_copy(update={"discovery": gap})

    other_trial = uuid4()
    monkeypatch.setattr(fixtures, "JointRisk", unrelated)
    h = fixtures.Harness(monkeypatch)
    route = _discovery(h)
    with authorization_scope(h.proof):
        key = _key(h)
        release = h.template.manifest.clearance
        assert release.joint is not None
        assert release.joint.acceptance(release) == release.decision.acceptance
        assert h.template.scope_pin(key.trial) == route.window.pin
        with pytest.raises(Unconfirmed):
            _template(h, key)
        with pytest.raises((PermissionError, Unconfirmed)):
            route.window.bind(route._worker(), h.template, key.search, key.draw, h.now)
    assert not h.connections


def test_rejected_admission_never_starts_either_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Exercise the existing pre-fork BFF seam. No actual transport is present.
    h = fixtures.Harness(monkeypatch)
    route = _discovery(h)
    client = Mock()
    client.source_gate.scheduled = True
    client.reviewed_search = None
    client.configuration.version = "private-research-v2"
    client.configuration.trial_id = h.adapter.trial
    client.admission.window.return_value.private_access = True
    client.serial_search.covers.return_value = True
    transport = Mock(operation=h.parent)
    resolver = Mock()
    session = AsyncMock()
    session.__aenter__.return_value = resolver, transport
    client._transport.return_value = transport
    client._discovery.return_value = session
    entered = Mock()
    fork = AsyncMock(side_effect=AssertionError("unexpected fork"))
    monkeypatch.setattr(GameIdentityMatchService, "resolve", fork)

    def refuse(
        owner: UUID, trial: UUID, parent: UUID, request: GameIdentityMatchResolveRequest
    ) -> None:
        key = h.adapter._key(owner, trial, parent, request)
        packet = _template(h, key)
        changed = route.window.model_copy(
            update={"authorization": digest("unrelated decision")}
        )
        worker = route._worker()
        try:
            changed.bind(worker, packet, key.search, key.draw, h.now)
        except Unconfirmed:
            entered()
            raise
        pytest.fail("wrong standing decision was accepted")

    client.serial_search.admit.side_effect = refuse
    with (
        authorization_scope(h.proof),
        pytest.raises(JointStop, match="identity_admission"),
    ):
        asyncio.run(
            BffTrialResearch._search_owned(client, h.proof.owner, fixtures._REQUEST)
        )
    entered.assert_called_once_with()
    client._transport.assert_called_once()
    client._discovery.assert_called_once()
    assert client._discovery.call_args.args[0] is transport
    client.serial_search.admit.assert_called_once()
    fork.assert_not_awaited()
    resolver.resolve.assert_not_called()
    client.wikidata_identity.search_entities.assert_not_called()
    client.wikidata_identity.get_match_entities.assert_not_called()
    transport._call.assert_not_called()
    session.__aexit__.assert_awaited_once()
    assert transport.failed is True
    assert not h.connections
