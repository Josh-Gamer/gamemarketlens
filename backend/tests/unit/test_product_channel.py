"""The product witness grants no new source, parent or dynamic target."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from types import SimpleNamespace
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, Mock
from uuid import UUID, uuid4

import pytest
from pydantic import SecretStr
from sqlalchemy import Connection, Engine

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_product_channel as channel
from game_market_intel.api.bff_joint_config import JointKeySource
from game_market_intel.api.bff_lookup_host import Host, Packet
from game_market_intel.api.bff_provider_query import GameRead, Purpose
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.product_observation_catalog import CONTRACT
from game_market_intel.storage.postgresql.search_catalog import CONTRACT as SEARCH

if TYPE_CHECKING:
    import test_experiment_lookup as reviews
    import test_experiment_quiescence as cuts
    import test_lookup_register as enrollment
    import test_provider_window as fixtures
else:
    from tests.unit import test_experiment_lookup as reviews
    from tests.unit import test_experiment_quiescence as cuts
    from tests.unit import test_lookup_register as enrollment
    from tests.unit import test_provider_window as fixtures


def sample(
    monkeypatch: pytest.MonkeyPatch,
    purpose: Purpose = "identity",
    *,
    restricted: bool = False,
) -> tuple[channel.Offer, Host, BusinessSessionAuthorization, GameRead]:
    owner, origin = uuid4(), uuid4()
    engine = Mock(
        spec=Engine,
        echo=False,
        hide_parameters=True,
        dialect=SimpleNamespace(name="postgresql"),
        url=SimpleNamespace(host="127.0.0.1"),
    )
    host = Host(
        uuid4(), "b" * 40, JointKeySource({}), engine, SecretStr("x"), contract=CONTRACT
    )
    hold = igdb_maintenance.IssuanceHold()
    monkeypatch.setattr(igdb_maintenance, "issuance", hold)
    clock = Mock()
    clock.now.return_value = cuts.AFTER
    monkeypatch.setattr(channel, "datetime", clock)
    window = fixtures.scope().model_copy(
        update={
            "purpose": "product",
            "uses": ("identity", "image", "profile", "discovery", "reference"),
            "starts": cuts.AFTER - timedelta(minutes=11),
        }
    )
    if restricted:
        window = window.model_copy(
            update={
                "uses": ("profile",),
                "profile_target": digest(
                    ["profile-target-v1", 713, digest("current product permission")]
                ),
            }
        )

    def template(fence: str) -> Packet:
        with pytest.MonkeyPatch.context() as p:
            p.setattr(
                cuts, "digest", lambda v: fence if v == "one interval" else digest(v)
            )
            p.setattr(
                reviews,
                "digest",
                lambda v: (
                    window.permission
                    if v == "new independent permission"
                    else digest(v)
                ),
            )
            manifest, review = enrollment.manifest(
                p, host.build, owner, origin, "3" * 64, "4" * 64
            )
            return Packet(manifest=manifest, review=review, title="Private title")

    pin = template("5" * 64).scope_pin(host.trial)
    proof = BusinessSessionAuthorization(
        owner, uuid4(), bytes(32), cuts.AFTER + timedelta(minutes=2)
    )
    item = channel.Offer(
        window=window.model_copy(update={"pin": pin}),
        purpose=purpose,
        ordinal=5,
        previous=uuid4(),
        result=digest("previous result"),
        evidence=template(json.loads(hold.bind(pin))["reference"]),
    )
    query = GameRead(
        purpose=purpose,
        owner=owner,
        trial=host.trial,
        parent=uuid4(),
        slot=0,
        game=713,
        target=713,
        visual_permit=uuid4() if purpose == "image" else None,
        visual_channel="pdf" if purpose == "image" else None,
        visual_proof=digest("visual") if purpose == "image" else None,
        rights=digest("current product permission"),
        until=proof.deadline,
    )
    return item, host, proof, query


def test_only_approved_non_secret_template_reaches_operator(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item, _, proof, _ = sample(monkeypatch)
    raw = channel.witness(item)
    stored = json.loads(raw)
    assert set(stored["evidence"]) == {"manifest", "review"}
    assert item.evidence.title not in raw and str(proof.session) not in raw
    c = Mock(spec=Connection)
    c.in_transaction.return_value = True
    c.scalar.return_value = True
    pin = sha256(raw.encode()).hexdigest()

    def register(offer: channel.Offer, approved: str = pin) -> None:
        channel.register_observation(
            c, offer, command=uuid4(), approved_sha256=approved
        )

    for changes in (
        {"ordinal": item.window.turns + 1},
        {"previous": UUID(int=0)},
        {"result": "0" * 64},
        {"purpose": "ordinary"},
        # In scope, but only a different worker is fenced for discovery.
        {"purpose": "discovery"},
        {"purpose": "name"},
        {"ordinal": 1},
        {"purpose": "image"},
        {"window": item.window.model_copy(update={"uses": ("identity", "name")})},
    ):
        with pytest.raises(Unconfirmed):
            register(item.model_copy(update=changes))
    with pytest.raises(Unconfirmed):
        register(item, digest("other wire"))
    c.scalar.assert_not_called()
    register(item)
    c.scalar.assert_called_once()
    params = c.scalar.call_args.args[1]
    assert params["wire"] == raw and params["pin"] == pin
    assert params["scope"] == item.window.permission
    assert params["previous"] == item.previous and params["result"] == item.result


def database(monkeypatch: pytest.MonkeyPatch, item: channel.Offer) -> MagicMock:
    db = MagicMock()
    db.scalar.return_value = channel.witness(item)
    sessions = MagicMock()
    sessions.return_value.__enter__.return_value = db
    monkeypatch.setattr(channel, "Session", sessions)
    monkeypatch.setattr(channel, "bind_transaction_authorization", Mock())
    return db


@pytest.mark.parametrize("purpose", ["identity", "image", "profile"])
def test_product_claim_pins_original_step_and_unlisted_game(
    monkeypatch: pytest.MonkeyPatch, purpose: Purpose
) -> None:
    item, host, proof, query = sample(monkeypatch, purpose)
    db = database(monkeypatch, item)
    with authorization_scope(proof):
        template = channel.take(host, item.window, query, proof.session)
        result = item.window.bind(host, template, query, query.request, cuts.AFTER)
    db.scalar.assert_called_once()
    values = db.scalar.call_args.args[1]
    assert values["use_case"] == query.purpose
    assert values["scope"] == item.window.permission
    assert values["parent"] == query.parent and values["request"] == query.request
    assert values["binding"] == query.key and values["rights"] == query.rights
    assert values["until"] == query.until
    assert values["visual_permit"] == query.visual_permit
    assert values["visual_channel"] == query.visual_channel
    assert values["visual_proof"] == query.visual_proof
    assert template.manifest.order.subject == 27
    assert result.manifest.order.subject == values["target"] == values["game"] == 713
    assert result.product == query


def test_restricted_profile_cannot_change_target_or_drop_its_commitment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item, host, proof, query = sample(monkeypatch, "profile", restricted=True)
    db = database(monkeypatch, item)
    with authorization_scope(proof):
        for bad in (
            {"game": 714, "target": 714},
            {"rights": digest("another title or permission")},
            {"purpose": "identity"},
        ):
            changed = query.model_copy(update=bad)
            with pytest.raises(Unconfirmed):
                channel.take(host, item.window, changed, proof.session)
            with pytest.raises(Unconfirmed):
                item.window.bind(
                    host, item.evidence, changed, query.request, cuts.AFTER
                )
        db.scalar.assert_not_called()
        stripped = item.window.model_copy(update={"profile_target": None})
        assert "profile_target" not in stripped.model_dump()
        assert stripped.permission != item.window.permission
        with pytest.raises(Unconfirmed):
            channel.witness(item.model_copy(update={"window": stripped}))
        for uses in (("profile", "image"), ("identity",)):
            with pytest.raises(Unconfirmed):
                _ = item.window.model_copy(update={"uses": uses}).permission
        evidence = channel.take(host, item.window, query, proof.session)
        bound = item.window.bind(host, evidence, query, query.request, cuts.AFTER)
        assert bound.product == query
        db.scalar.assert_called_once()


def test_wrong_session_or_parent_cannot_spend_observation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item, host, proof, query = sample(monkeypatch)
    db = database(monkeypatch, item)
    with pytest.raises(Unconfirmed):
        channel.take(host, item.window, query, proof.session)
    with authorization_scope(proof):
        for changes in (
            {"owner": uuid4()},
            {"trial": uuid4()},
            {"target": 81},
            {"rights": "0" * 64},
            {"until": cuts.AFTER},
            {"purpose": "discovery"},
        ):
            with pytest.raises(Unconfirmed):
                channel.take(
                    host, item.window, query.model_copy(update=changes), proof.session
                )
        with pytest.raises(Unconfirmed):
            channel.take(host, item.window, query, uuid4())
        with pytest.raises(Unconfirmed):
            channel.take(
                replace(host, contract=SEARCH), item.window, query, proof.session
            )
    db.scalar.assert_not_called()


@pytest.mark.parametrize(
    "failure", ["scope", "purpose", "wire", "deadline", "session", "commit"]
)
def test_mismatch_or_lost_acknowledgement_never_retries(
    monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    item, host, proof, query = sample(monkeypatch)
    db = database(monkeypatch, item)
    if failure == "scope":
        host = replace(host, build="a" * 40)
    elif failure == "purpose":
        # Keep a valid non-image request so the mismatched witness is
        # rejected after claim, independently of artwork permission checks.
        query = query.model_copy(update={"purpose": "profile"})
    elif failure == "wire":
        db.scalar.return_value = db.scalar.return_value + " "
    elif failure == "deadline":
        query = query.model_copy(update={"until": cuts.AFTER + timedelta(seconds=1)})
    elif failure == "session":
        # Idle expiry is excluded from dataclass equality. A replacement
        # proof must not inherit a claim made by the previous login context.
        changed = replace(proof, idle_deadline=cuts.AFTER)
        monkeypatch.setattr(
            channel, "current_authorization", Mock(side_effect=[proof, changed])
        )
    elif failure == "commit":
        db.begin.return_value.__exit__.side_effect = RuntimeError("private fault")
    with authorization_scope(proof), pytest.raises(Unconfirmed) as caught:
        channel.take(host, item.window, query, proof.session)
    assert "private fault" not in str(caught.value)
    db.begin.return_value.__exit__.assert_called_once()
    db.scalar.assert_called_once()


@pytest.mark.parametrize("confirmed", [True, False])
def test_only_definite_no_claim_may_skip(
    monkeypatch: pytest.MonkeyPatch, confirmed: bool
) -> None:
    item, host, proof, query = sample(monkeypatch)
    db = database(monkeypatch, item)
    db.scalar.return_value = "no-unclaimed-offer"
    if not confirmed:
        db.begin.return_value.__exit__.side_effect = RuntimeError("lost receipt")
    with authorization_scope(proof), pytest.raises(Unconfirmed) as error:
        channel.take(host, item.window, query, proof.session)
    assert isinstance(error.value, channel.Unavailable) is confirmed
    db.begin.return_value.__exit__.assert_called_once()
    db.scalar.assert_called_once()


def test_missing_original_image_approval_cannot_claim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item, host, proof, query = sample(monkeypatch, "image")
    db = database(monkeypatch, item)
    with authorization_scope(proof):
        for name in ("visual_permit", "visual_channel", "visual_proof"):
            invalid = query.model_copy(update={name: None})
            with pytest.raises(Unconfirmed):
                channel.take(host, item.window, invalid, proof.session)
    db.scalar.assert_not_called()
