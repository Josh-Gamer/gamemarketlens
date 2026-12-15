"""Standing authority is independent of short-lived discovery work."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, cast
from unittest.mock import Mock
from uuid import uuid4

import pytest
from pydantic import SecretStr
from sqlalchemy.engine import Engine

from game_market_intel import igdb_maintenance
from game_market_intel.api import bff_provider_window as provider
from game_market_intel.api.bff_joint_config import IGDB_KEYS, JointKeySource
from game_market_intel.api.bff_lookup_exchange import name_pin, result_pin
from game_market_intel.api.bff_lookup_host import Host, Packet, Search
from game_market_intel.api.bff_provider_search import AuthorizedSearch
from game_market_intel.api.bff_provider_window import (
    Controller,
    Discovery,
    Identity,
    Window,
)
from game_market_intel.api.bff_study_config import RELEASE
from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
    authorization_scope,
)
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.models import NameIdentityRequest
from game_market_intel.identity.wikidata import WikidataIdentityService
from game_market_intel.research_reports.model_recovery import canonical_sha256 as digest
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.provider_catalog import CONTRACT
from game_market_intel.storage.postgresql.search_catalog import CONTRACT as OBSERVED

if TYPE_CHECKING:
    import test_experiment_lookup as reviews
    import test_experiment_quiescence as cuts
    import test_game_identity_matches as matches
    import test_lookup_register as enrollment
else:
    from tests.unit import test_experiment_lookup as reviews
    from tests.unit import test_experiment_quiescence as cuts
    from tests.unit import test_game_identity_matches as matches
    from tests.unit import test_lookup_register as enrollment


@pytest.mark.parametrize("failure", ["expired", "session", "trial", "dispatch"])
def test_denied_draw_preserves_independent_source(failure: str) -> None:
    owner, trial = uuid4(), uuid4()
    auth = BusinessSessionAuthorization(
        owner, uuid4(), bytes(32), datetime.now(UTC) + timedelta(minutes=5)
    )
    host = Mock(
        spec=Host,
        trial=trial,
        build="b" * 40,
        keys=JointKeySource({}),
        engine=Mock(spec=Engine),
        authenticated=SecretStr("unused"),
    )
    observed = Mock(side_effect=Unconfirmed())
    policy = Discovery(scope(), host, observed, lambda: True)
    wiki = matches._FakeWikidataService(
        result=matches._wikidata_result(
            matches._wikidata_candidate("Q123", "Synthetic Lantern", "video game")
        )
    )

    async def execute() -> None:
        deadline = asyncio.get_running_loop().time() + (
            -1 if failure == "expired" else 15
        )
        resolver = AuthorizedSearch(
            policy,
            owner if failure != "session" else uuid4(),
            uuid4(),
            trial if failure != "trial" else uuid4(),
            deadline,
        )
        pair = GameIdentityMatchService(resolver, cast(WikidataIdentityService, wiki))
        result = await pair.resolve(matches._request())
        assert [r.provider for r in result.data.provider_records] == ["wikidata"]
        statuses = {s.provider: s.status for s in result.data.provider_statuses}
        assert statuses["wikidata"] == "completed"
        assert statuses["igdb"] in ("failed", "unavailable")

    host.contract = CONTRACT
    with authorization_scope(auth):
        asyncio.run(execute())
    assert wiki.calls == 1
    assert observed.call_count == int(failure == "dispatch")
    host.run.assert_not_called()


def scope() -> Window:
    return Window(
        pin=digest("not installed"),
        authorization=digest("reviewed owner policy"),
        starts=cuts.AFTER,
        ends=cuts.AFTER + timedelta(minutes=35),
        purpose="name",
        identities=(),
        turns=7,
        period_seconds=900,
    )


@pytest.mark.parametrize("contract", [CONTRACT, OBSERVED])
def test_product_controller_preserves_installed_contract(
    monkeypatch: pytest.MonkeyPatch, contract: str
) -> None:
    start = datetime.now(UTC)
    trial = uuid4()
    build = "a" * 40
    login = SecretStr("isolated")
    admission = Mock(return_value=None)
    monkeypatch.setattr(provider, "check_admission", admission)
    source = JointKeySource(
        {RELEASE: build, IGDB_KEYS[0]: "synthetic", IGDB_KEYS[1]: "synthetic"}
    )
    engine = Mock(spec=Engine, echo=False, hide_parameters=True)
    window = scope().model_copy(
        update={
            "purpose": "product",
            "uses": (
                "identity",
                "profile",
                "image",
                "discovery",
                "reference",
                "ordinary",
            ),
            "starts": start,
            "ends": start + timedelta(minutes=30),
        }
    )
    observe = Mock(side_effect=AssertionError("boot must not draw"))
    active = Mock(return_value=True)
    controller = Controller(window, observe, active)
    hold = igdb_maintenance.IssuanceHold()
    monkeypatch.setattr(igdb_maintenance, "issuance", hold)

    def connect(
        candidate: Controller, profiles: set[str] | None = None
    ) -> Discovery | None:
        return candidate.connect(
            {contract} if profiles is None else profiles, trial, source, engine, login
        )

    assert connect(controller) is None
    hold.bind(window.pin)
    assert connect(controller, {CONTRACT, OBSERVED}) is None
    assert connect(controller, set()) is None
    assert connect(controller, {"other"}) is None
    active.return_value = False
    assert connect(controller) is None
    active.return_value = True
    admission.assert_not_called()
    discovery = connect(controller)
    assert discovery is not None
    assert discovery.controller.contract == contract
    assert discovery.controller.trial == trial
    assert discovery.controller.build == build
    assert discovery.window == window
    admission.assert_called_once_with(login)
    if contract == OBSERVED:
        for unsupported in (
            scope(),
            window.model_copy(update={"uses": ("name", "identity")}),
            window.model_copy(update={"uses": ()}),
            window.model_copy(update={"uses": ("image", "image")}),
        ):
            assert connect(Controller(unsupported, observe, active)) is None
    other = igdb_maintenance.IssuanceHold()
    other.bind(window.pin, audience=digest("serial boot"))
    monkeypatch.setattr(igdb_maintenance, "issuance", other)
    assert connect(controller) is None
    admission.assert_called_once_with(login)
    observe.assert_not_called()


def test_fresh_lease_cannot_renew_the_grant_or_reset_its_terms() -> None:
    w = scope()
    for minutes, end in ((0, 10), (11, 15), (15, 25), (29, 30), (30, 35)):
        assert w.lease_end(w.starts + timedelta(minutes=minutes)) == (
            w.starts + timedelta(minutes=end)
        )
    for at in (w.starts - timedelta(microseconds=1), w.ends):
        with pytest.raises(Unconfirmed):
            w.lease_end(at)
    for update in (
        {"period_seconds": 600},
        {"turns": 8},
        {"starts": w.starts + timedelta(seconds=1)},
        {"ends": w.ends + timedelta(seconds=1)},
        {"purpose": "exact"},
        {"authorization": digest("other")},
    ):
        assert w.model_copy(update=update).permission != w.permission


@pytest.mark.parametrize("exact", [False, True])
def test_server_draw_binds_discovered_identity_and_specific_authority(
    monkeypatch: pytest.MonkeyPatch, exact: bool
) -> None:
    owner, origin = uuid4(), uuid4()
    host = Host(
        uuid4(),
        "b" * 40,
        JointKeySource({}),
        Mock(spec=Engine),
        SecretStr("unused"),
        contract=CONTRACT,
    )
    w = scope()
    if exact:
        target = Identity(game=86, title="Synthetic Meadow", proof=digest("crosscheck"))
        w = w.model_copy(
            update={"purpose": "exact", "identities": (target,), "turns": 1}
        )
    hold = igdb_maintenance.IssuanceHold()
    monkeypatch.setattr(igdb_maintenance, "issuance", hold)

    def observation(fence: str) -> Packet:
        with pytest.MonkeyPatch.context() as p:
            p.setattr(
                cuts, "digest", lambda v: fence if v == "one interval" else digest(v)
            )
            p.setattr(
                reviews,
                "digest",
                lambda v: (
                    w.permission if v == "new independent permission" else digest(v)
                ),
            )
            title = "Synthetic Meadow"
            query = None if exact else Search(mode="name", game_name=title)
            manifest, proof = enrollment.manifest(
                p,
                host.build,
                owner,
                origin,
                "3" * 64,
                "4" * 64,
                search_proof=name_pin(query) if query else None,
            )
            assert manifest.order.subject == (27 if exact else None)
            return Packet(manifest=manifest, review=proof, title=title, search=query)

    pin = observation("5" * 64).scope_pin(host.trial)
    w = w.model_copy(update={"pin": pin})
    sample = observation(json.loads(hold.bind(pin))["reference"])
    key = uuid4()
    game: int | str = 86 if exact else "Unlisted River"
    packet = w.bind(host, sample, game, key, w.starts)
    order = packet.manifest.order
    assert order.request == key
    assert order.origin == origin and order.owner_id == owner
    assert order.subject == (86 if exact else None)
    assert order.operation != sample.manifest.order.operation
    assert packet.manifest.clearance.decision.permission == w.permission
    if not exact:
        query = name_pin(NameIdentityRequest(mode="name", game_name=str(game)))
        assert packet.manifest.clearance.decision.identity_proof == query
        assert result_pin(order.operation, query, ()) != result_pin(
            order.operation, digest("other search"), ()
        )
        assert packet.search is not None
        changed = packet.search.model_copy(update={"platform": "Windows"})
        with pytest.raises(Unconfirmed):
            packet.model_copy(update={"search": changed}).check(
                host.trial, w.starts, scoped=True
            )
        with pytest.raises(ValueError):
            packet.search.platform = "Windows"
        moved = packet.model_copy(update={"title": "Another River"})
        with pytest.raises(Unconfirmed):
            moved.check(host.trial, w.starts, scoped=True)
    with pytest.raises(Unconfirmed):
        packet.check(host.trial, w.starts)
    with pytest.raises(Unconfirmed):
        w.bind(host, sample, 87, uuid4(), w.starts)
    with pytest.raises(Unconfirmed):
        w.bind(host, sample, game, origin, w.starts)
    with pytest.raises(Unconfirmed):
        w.model_copy(update={"turns": 45}).bind(host, sample, game, uuid4(), w.starts)
