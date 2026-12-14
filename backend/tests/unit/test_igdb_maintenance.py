"""One held Render process. All suppliers below are in-memory fixtures."""

from __future__ import annotations

import asyncio
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, cast
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest

from game_market_intel import igdb_maintenance
from game_market_intel.api import render_entry
from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.models import IgdbIdIdentityRequest
from game_market_intel.identity.service import (
    IdentityCredentials,
    IdentityResolverService,
    IdentityServiceError,
)
from game_market_intel.identity.transport import (
    REVOKE_URL,
    HttpxIgdbIdentityTransport,
    IdentityTransportUpstreamError,
)
from game_market_intel.identity.wikidata import WikidataIdentityService
from game_market_intel.publication.assets import IgdbPresentationAssets, VisualAdmission
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileSourceError,
    IgdbGameProfileSourceService,
)
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission

if TYPE_CHECKING:
    import test_game_identity_matches as matches
else:
    from tests.unit import test_game_identity_matches as matches

_PIN = "7" * 64
_KEY = "GMI_RENDER_IGDB_HOLD"


@pytest.fixture()
def boot(monkeypatch: pytest.MonkeyPatch) -> igdb_maintenance.IssuanceHold:
    policy = igdb_maintenance.IssuanceHold()
    monkeypatch.setattr(igdb_maintenance, "issuance", policy)
    return policy


@pytest.mark.parametrize("pin", [_PIN, None])
def test_render_startup_binds_before_build_and_cannot_change(
    pin: str | None,
    boot: igdb_maintenance.IssuanceHold,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    observed: list[bool] = []
    monkeypatch.setenv("PORT", "10001")
    if pin is None:
        monkeypatch.delenv(_KEY, raising=False)
    else:
        monkeypatch.setenv(_KEY, pin)

    def build(_: object) -> object:
        observed.append(boot.held())
        monkeypatch.delenv(_KEY, raising=False)
        return object()

    runner = Mock()
    monkeypatch.setattr(render_entry, "prepare_render_app", build)
    monkeypatch.setattr("game_market_intel.api.render_entry.uvicorn.run", runner)
    render_entry.main()
    runner.assert_called_once()
    assert observed == [pin is not None]
    receipt = capsys.readouterr().out.strip()
    assert _PIN not in receipt and boot.bind(pin) == receipt
    assert json.loads(receipt)["held"] == (pin is not None)
    with pytest.raises(ValueError):
        boot.bind(None if pin else _PIN)
    assert boot.held() == (pin is not None)


@pytest.mark.parametrize("pin", ["", "0" * 64, "X" * 64, "canary", _PIN + " "])
def test_invalid_startup_input_never_echoed(
    pin: str,
    boot: igdb_maintenance.IssuanceHold,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("PORT", "10001")
    monkeypatch.setenv(_KEY, pin)
    build = Mock()
    monkeypatch.setattr(render_entry, "prepare_render_app", build)
    with pytest.raises(SystemExit) as stop:
        render_entry.main()
    assert stop.value.code == 2
    build.assert_not_called()
    out = capsys.readouterr()
    assert not out.out and out.err == "Render preparation configuration invalid.\n"


def test_concurrent_bind_has_one_winner_and_no_late_fence(
    boot: igdb_maintenance.IssuanceHold,
) -> None:
    early = igdb_maintenance.IssuanceHold()
    assert not early.held()
    with pytest.raises(ValueError):
        early.bind(_PIN)
    start = threading.Barrier(2)

    def install(pin: str) -> bool:
        start.wait(timeout=3)
        try:
            boot.bind(pin)
        except ValueError:
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sum(pool.map(install, [_PIN, "f" * 64])) == 1
        assert all(pool.map(lambda _: boot.held(), range(24)))


def test_held_transport_no_grant_validation_or_query_and_cleanup_remains(
    boot: igdb_maintenance.IssuanceHold,
) -> None:
    network: list[str] = []
    observers: list[str] = []

    async def observe(request: httpx.Request) -> None:
        observers.append(str(request.url))

    def reply(request: httpx.Request) -> httpx.Response:
        network.append(str(request.url))
        return httpx.Response(200)

    async def run() -> None:
        client = HttpxIgdbIdentityTransport(
            observe, transport=httpx.MockTransport(reply)
        )
        with pytest.raises(IdentityTransportUpstreamError):
            await client.acquire_app_token("test", "fake", timeout_seconds=1)
        with pytest.raises(IdentityTransportUpstreamError):
            await client.validate_app_token("fake", timeout_seconds=1)
        with pytest.raises(IdentityTransportUpstreamError):
            await client.query_games("test", "fake", "query", timeout_seconds=1)
        assert network == observers == []
        await client.revoke_app_token("test", "fake", timeout_seconds=1)
        assert network == observers == [REVOKE_URL]

    boot.bind(_PIN)
    asyncio.run(run())


def test_identity_profile_and_discovery_stop_before_permit_and_keep_other_source(
    boot: igdb_maintenance.IssuanceHold,
) -> None:
    boot.bind(_PIN)
    credentials = IdentityCredentials("test", "fake")
    admission = Mock()
    raw = Mock()
    transport = TrialIdentityTransport(
        cast(ResearchTrialAdmission, admission), uuid4(), raw
    )
    resolver = IdentityResolverService(transport, credentials)
    exact = IgdbIdIdentityRequest(mode="igdb_id", igdb_id=17)
    profile = IgdbGameProfileSourceService(raw, credentials)
    with pytest.raises(IdentityServiceError) as denied:
        asyncio.run(resolver.resolve(exact))
    assert denied.value.category == "identity_configuration"
    with pytest.raises(IgdbGameProfileSourceError) as refused:
        asyncio.run(profile.acquire(17))
    assert refused.value.category == "identity_configuration"
    assert not profile.authentication_uncertain
    wiki = matches._FakeWikidataService(
        result=matches._wikidata_result(
            matches._wikidata_candidate("Q88", "Synthetic Lantern", "video game")
        )
    )
    service = GameIdentityMatchService(resolver, cast(WikidataIdentityService, wiki))
    result = asyncio.run(service.resolve(matches._request()))
    statuses = {s.provider: s.status for s in result.data.provider_statuses}
    assert statuses == {"igdb": "unavailable", "wikidata": "completed"}
    assert {r.provider for r in result.data.provider_records} == {"wikidata"}
    assert wiki.calls == 1
    assert not admission.mock_calls and not raw.mock_calls
    assert transport.requests == 0 and not transport.token_possible


def test_images_deny_before_credential_load_or_network(
    boot: igdb_maintenance.IssuanceHold,
) -> None:
    boot.bind(_PIN)
    owner = uuid4()
    now = datetime.now(UTC)
    grant = VisualAdmission(
        42,
        "b" * 64,
        now - timedelta(seconds=1),
        now + timedelta(minutes=1),
        "synthetic",
        True,
        False,
        True,
        owner,
        "web",
    )
    key = Mock()
    send = Mock()
    adapter = IgdbPresentationAssets(grant, key, transport=httpx.MockTransport(send))
    bundle = adapter.prepare(42, "b" * 64, threading.Event(), owner_user_id=owner)
    assert not bundle.requests and not bundle.images
    assert bundle.cleanup == "not_requested"
    assert bundle.stopped_after == "dispatch_denied"
    key.assert_not_called()
    send.assert_not_called()
