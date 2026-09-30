"""Joint collection matches selected identity bounds and classifies redirects."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import timedelta
from typing import TYPE_CHECKING

import httpx
import pytest

from game_market_intel.research_reports.joint_contract import JointMissing
from game_market_intel.services.joint_execution import JointExecution
from game_market_intel.sources.igdb_critic_identity import IgdbCriticGameProfileAdapter
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileProjectionError
from game_market_intel.sources.joint_igdb_identity import JointIgdbIdentityAdapter
from game_market_intel.sources.joint_transport import JointSourceTransport
from game_market_intel.sources.steam_store_transport import HttpxSteamStoreTransport
from game_market_intel.storage.postgresql.joint_sources import JointRun
from tools.verification.joint_fixtures import JointFixtures

if TYPE_CHECKING:
    import test_joint_game_evidence as base
else:
    from tests.unit import test_joint_game_evidence as base


@pytest.mark.parametrize("count", [32, 33, 64, 65])
def test_joint_external_ids_match_identity_bound_without_weakening_legacy(
    count: int,
) -> None:
    payload = JointFixtures().itad.bound_payload()
    steam = payload[0]["external_games"][0]
    payload[0]["external_games"] = [
        {"uid": str(i), "external_game_source": {"name": "Other"}}
        for i in range(count - 1)
    ] + [steam]
    adapter = JointIgdbIdentityAdapter(base.scope(("igdb",)))
    if count <= 64:
        profile = adapter.project(payload, 1950, retrieved_at=base.NOW)
        assert profile.steam_app_id == int(steam["uid"])
    else:
        with pytest.raises(IgdbGameProfileProjectionError):
            adapter.project(payload, 1950, retrieved_at=base.NOW)
    if count > 32:
        with pytest.raises(IgdbGameProfileProjectionError):
            IgdbCriticGameProfileAdapter().project(payload, 1950, retrieved_at=base.NOW)
    if count == 64:
        payload[0]["external_games"][0] = {
            "uid": "999999",
            "external_game_source": {"name": "Steam"},
        }
        with pytest.raises(IgdbGameProfileProjectionError):
            adapter.project(payload, 1950, retrieved_at=base.NOW)


class UnreadableBody(httpx.AsyncByteStream):
    async def __aiter__(self) -> AsyncIterator[bytes]:
        pytest.fail("Redirect/invalid encoding body must never be consumed.")
        yield b""


@pytest.mark.parametrize("status", [200, 302, 307])
def test_steam_redirect_status_precedes_compressed_body_without_following(
    status: int,
) -> None:
    selected = base.scope(("steam_store",))
    admission = base.SyntheticAdmission(selected)
    arrivals: list[str] = []

    def reply(request: httpx.Request) -> httpx.Response:
        arrivals.append(str(request.url))
        return httpx.Response(
            status,
            headers={
                "Content-Encoding": "gzip",
                "Location": "https://store.steampowered.com/agecheck/app/123456/",
            },
            stream=UnreadableBody(),
        )

    async def exercise() -> None:
        transport = JointSourceTransport(
            admission,
            JointRun(base.OWNER, base.RUN, base.MANIFEST, selected.sha256),
            base.GRANT,
            "steam_store",
            selected,
            asyncio.Lock(),
            execution=JointExecution(
                base.NOW + timedelta(seconds=240), lambda: base.NOW
            ),
            transport=httpx.MockTransport(reply),
            clock=lambda: base.NOW,
        )
        try:
            source = HttpxSteamStoreTransport(transport=transport)
            if status == 200:
                with pytest.raises(JointMissing, match="invalid_upstream_response"):
                    await source.fetch_product_page(123456)
            else:
                result = await source.fetch_product_page(123456)
                assert result.status_code == status and result.body == b""
                assert result.location_headers == (
                    "https://store.steampowered.com/agecheck/app/123456/",
                )
                assert transport.receipt.failure is None
            assert transport.receipt.dispatches == transport.receipt.responses == 1
        finally:
            await transport.close_owned()

    asyncio.run(exercise())
    assert arrivals == ["https://store.steampowered.com/app/123456/"]
    assert admission.actions == ["observe"]
