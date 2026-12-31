"""The server's ordered scope precedes both halves of the name lookup."""

from __future__ import annotations

import asyncio
import json
from contextlib import nullcontext
from datetime import timedelta
from hashlib import sha256
from typing import TYPE_CHECKING, cast
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from pydantic import SecretStr, ValidationError
from sqlalchemy.engine import Connection, Engine

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_search_admission as serial
from game_market_intel.api.bff_joint_config import JointKeySource
from game_market_intel.api.bff_lookup_exchange import name_pin
from game_market_intel.api.bff_lookup_host import Host, Packet, Search
from game_market_intel.api.bff_search_channel import register_observation, witness
from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.wikidata_transport import WikidataHttpResponse
from game_market_intel.research_reports.joint_contract import JointStop
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission
from game_market_intel.storage.postgresql.search_catalog import CONTRACT

if TYPE_CHECKING:
    import test_experiment_lookup as reviews
    import test_experiment_quiescence as cuts
    import test_lookup_register as enrollment
    import test_provider_window as fixtures
    from test_research_trial_transport import Admission
else:
    from tests.unit import test_experiment_lookup as reviews
    from tests.unit import test_experiment_quiescence as cuts
    from tests.unit import test_lookup_register as enrollment
    from tests.unit import test_provider_window as fixtures
    from tests.unit.test_research_trial_transport import Admission


def sample(
    monkeypatch: pytest.MonkeyPatch, *, second: bool = False
) -> tuple[serial.Offer, Host, BusinessSessionAuthorization]:
    owner, origin = uuid4(), uuid4()
    host = Host(
        uuid4(),
        "b" * 40,
        JointKeySource({}),
        Mock(spec=Engine),
        SecretStr("unused"),
        contract=CONTRACT,
    )
    hold = igdb_maintenance.IssuanceHold()
    monkeypatch.setattr(igdb_maintenance, "issuance", hold)
    one = Search(mode="name", game_name="Amber Window", language="en")
    two = Search(mode="name", game_name="Blank Ledger", language="en")
    query = two if second else one
    plan = serial.Sequence(
        decision=digest("independent bounded acceptance"),
        names=(name_pin(one), name_pin(two)),
    )
    at = cuts.AFTER
    starts = at - timedelta(minutes=11 if second else 0)
    window = fixtures.scope().model_copy(
        update={
            "authorization": plan.key,
            "starts": starts,
            "ends": starts + timedelta(minutes=30),
            "turns": 2,
            "period_seconds": 600,
        }
    )

    def offer(fence: str) -> Packet:
        with pytest.MonkeyPatch.context() as p:
            p.setattr(
                cuts,
                "digest",
                lambda v: fence if v == "one interval" else digest(v),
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
                p,
                host.build,
                owner,
                origin,
                "3" * 64,
                "4" * 64,
                search_proof=name_pin(query),
            )
            return Packet(
                manifest=manifest, review=review, title=query.game_name, search=query
            )

    pin = offer("5" * 64).scope_pin(host.trial)
    proof = BusinessSessionAuthorization(
        owner, uuid4(), bytes(32), at + timedelta(minutes=2)
    )
    payload = serial.Offer(
        window=window.model_copy(update={"pin": pin}),
        sequence=plan,
        ordinal=2 if second else 1,
        evidence=offer(json.loads(hold.bind(pin))["reference"]),
    )
    return serial.Offer.model_validate_json(payload.model_dump_json()), host, proof


@pytest.mark.parametrize("second", [False, True])
def test_only_current_observation_and_exact_request(
    second: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    offer, host, proof = sample(monkeypatch, second=second)
    at = cuts.AFTER
    clock = Mock()
    clock.now.return_value = at
    monkeypatch.setattr(serial, "datetime", clock)
    monkeypatch.setattr(serial, "Store", Mock())
    request = GameIdentityMatchResolveRequest(game_name=offer.evidence.title)
    current = Mock(return_value=True)
    take = Mock(return_value=offer)

    def barrier(key: serial.Key) -> nullcontext[None]:
        if not current(key):
            raise Unconfirmed()
        return nullcontext()

    gate = serial.Gate(
        host,
        take,
        current,
        digest(["serial-name-owner-v1", host.build, str(host.trial), str(proof.owner)]),
        barrier,
    )
    assert not gate.covers(uuid4())
    parent = uuid4()
    with pytest.raises(Unconfirmed):
        gate.admit(proof.owner, host.trial, parent, request)
    with authorization_scope(proof):
        for owner, trial in ((uuid4(), host.trial), (proof.owner, uuid4())):
            with pytest.raises(Unconfirmed):
                gate.admit(owner, trial, parent, request)
        take.assert_not_called()
        discovery, permitted = gate.admit(proof.owner, host.trial, parent, request)
        key = take.call_args.args[0]
        with permitted() as active:
            assert key.operation == parent and active()
        assert discovery.reserved == (key.draw, proof.session)
        query = Search(mode="name", **request.model_dump())
        with pytest.raises(Unconfirmed):
            discovery.run(query, key.draw, proof.owner, uuid4())
        with pytest.raises(Unconfirmed):
            discovery.run(query, uuid4(), proof.owner, proof.session)
        with pytest.raises(Unconfirmed):
            discovery.run("Other", key.draw, proof.owner, proof.session)
        for field, value in (
            ("game_name", "Another"),
            ("language", "zh-CN"),
            ("platform", "Windows"),
            ("region", "US"),
            ("release_or_edition", "Deluxe"),
        ):
            with pytest.raises(Unconfirmed):
                gate.admit(
                    proof.owner,
                    host.trial,
                    parent,
                    request.model_copy(update={field: value}),
                )
        for invalid in (
            offer.model_copy(update={"ordinal": 1 if second else 2}),
            offer.model_copy(
                update={"window": offer.window.model_copy(update={"turns": 3})}
            ),
        ):
            with pytest.raises(Unconfirmed):
                invalid.check(host, proof, key.name, at)
        current.return_value = False
        with pytest.raises(Unconfirmed), permitted():
            pytest.fail("Withdrawal must precede a later handoff")
        with pytest.raises(Unconfirmed):
            gate.admit(proof.owner, host.trial, parent, request)
        current.return_value = True
        with permitted() as active:
            clock.now.return_value = offer.evidence.manifest.order.deadline
            assert not active()
        with pytest.raises(Unconfirmed), permitted():
            pytest.fail("Expiry must prevent a later handoff")
        with pytest.raises((Unconfirmed, ValueError)):
            gate.admit(proof.owner, host.trial, parent, request)


def test_register_only_the_closed_reviewed_projection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item, _, _ = sample(monkeypatch)
    data = json.loads(item.model_dump_json())
    data["evidence"]["review"]["nested_extra"] = "not-for-storage"
    with pytest.raises(ValidationError):
        serial.Offer.model_validate_json(json.dumps(data))

    raw = witness(item)
    c = Mock(spec=Connection)
    c.in_transaction.return_value = True
    c.scalar.return_value = True
    pin = sha256(raw.encode()).hexdigest()

    def register(offer: serial.Offer, expected: str) -> None:
        register_observation(
            c,
            offer,
            command=uuid4(),
            previous=uuid4(),
            result=digest("prior result"),
            approved_sha256=expected,
        )

    with pytest.raises(Unconfirmed):
        register(item, digest("a different observation"))
    with pytest.raises(Unconfirmed):
        register(item.model_copy(update={"ordinal": 2}), pin)
    c.scalar.assert_not_called()
    register(item, pin)
    c.scalar.assert_called_once()
    submitted = c.scalar.call_args.args[1]
    assert submitted["wire"] == raw and submitted["pin"] == pin
    assert item.evidence.title not in raw and "not-for-storage" not in raw
    assert set(json.loads(raw)["evidence"]) == {"review", "manifest"}


def test_refused_or_unconfirmed_claim_cannot_launch_wikidata_or_igdb() -> None:
    research = Mock()
    research.source_gate.scheduled = True
    research.reviewed_search = None
    research.configuration.version = "private-research-v2"
    research.serial_search.admit.side_effect = Unconfirmed()
    transport = Mock()
    session = AsyncMock()
    session.__aenter__.return_value = Mock(), transport
    research._transport.return_value = transport
    research._discovery.return_value = session
    query = GameIdentityMatchResolveRequest(game_name="Unreviewed")
    with pytest.raises(JointStop, match="identity_admission"):
        asyncio.run(BffTrialResearch._search_owned(research, uuid4(), query))
    research._transport.assert_called_once()
    research._discovery.assert_called_once()
    assert research._discovery.call_args.args[0] is transport
    research.serial_search.admit.assert_called_once()
    research.wikidata_identity.search_entities.assert_not_called()
    session.__aenter__.return_value[0].resolve.assert_not_called()
    assert transport.failed is True
    session.__aexit__.assert_awaited_once()


@pytest.mark.parametrize("withdraw", [False, True])
def test_last_dispatch_check_and_one_call_per_stage(withdraw: bool) -> None:
    admission = Admission()
    wire = AsyncMock(
        return_value=WikidataHttpResponse(200, "application/json", "2", False, b"{}")
    )
    transport = TrialIdentityTransport(
        cast(ResearchTrialAdmission, admission), uuid4(), Mock()
    )
    transport.paired_search = lambda: nullcontext(lambda: not withdraw)

    async def run() -> None:
        await transport.begin()
        if not withdraw:
            await transport._call("wikidata:search", wire)
        with pytest.raises(JointStop):
            await transport._call("wikidata:search", wire)
        with pytest.raises(JointStop):
            await transport._call("token", wire)
        await transport.close()

    asyncio.run(run())
    assert wire.await_count == int(not withdraw)
    assert not transport.failed and transport.failure is not None
    assert [a for a, _ in admission.calls] == [
        "begin",
        "permit",
        "finish" if withdraw else "observe",
        "close",
    ]
