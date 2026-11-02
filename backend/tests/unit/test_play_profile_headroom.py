"""Real bounded transport with synthetic dense profiles; no external calls."""

from __future__ import annotations

import asyncio
import json
from copy import deepcopy
from typing import TYPE_CHECKING, Any

import httpx
import pytest

from game_market_intel.identity.transport import GAMES_RESPONSE_BYTES
from game_market_intel.sources.igdb_game_profile import (
    UPSTREAM_BODY_BYTES,
    IgdbGameProfileSourceError,
)

if TYPE_CHECKING:
    from test_competition_transport import Ledger, Upstream, source
    from test_igdb_language_support import row
    from test_igdb_play_profile import payload
    from test_language_collection import language_plan
    from test_play_collection import play_plan
else:
    from tests.unit.test_competition_transport import Ledger, Upstream, source
    from tests.unit.test_igdb_language_support import row
    from tests.unit.test_igdb_play_profile import payload
    from tests.unit.test_language_collection import language_plan
    from tests.unit.test_play_collection import play_plan


def dense() -> dict[str, Any]:
    data = payload()
    data["summary"], data["storyline"] = "界" * 6000, "境" * 6000
    data["language_supports"] = [row(i) for i in range(192)]
    for item in data["language_supports"]:
        item["language"]["name"] = "文" * 60
        item["language"]["native_name"] = "語" * 60
    first = data["multiplayer_modes"][0]
    data["multiplayer_modes"] = [
        {
            **deepcopy(first),
            "id": 1000 + i,
            "platform": {"id": 6, "name": "界" * 96},
        }
        for i in range(64)
    ]
    return data


class BodyUpstream(Upstream):
    def __init__(self, ledger: Ledger, body: bytes) -> None:
        super().__init__(ledger)
        self.body = body

    def handle(self, request: httpx.Request) -> httpx.Response:
        response = super().handle(request)
        if request.url.path.endswith("/games"):
            return httpx.Response(
                200, content=self.body, headers={"Content-Type": "application/json"}
            )
        return response


@pytest.mark.parametrize("escaped", [False, True])
def test_dense_play_and_languages_share_the_already_planned_body_budget(
    escaped: bool,
) -> None:
    current = play_plan()
    body = json.dumps([dense()], ensure_ascii=escaped).encode()
    assert (len(body) > UPSTREAM_BODY_BYTES) is escaped
    assert len(body) < GAMES_RESPONSE_BYTES
    ledger = Ledger(current)
    upstream = BodyUpstream(ledger, body)
    retained = asyncio.run(
        source(upstream).acquire_language_profile(
            current, current.profiles[0], ledger, check=lambda: None
        )
    )
    assert retained.coverage.state == "available"
    assert len(retained.coverage.rows) == 192
    assert retained.multiplayer is not None
    assert retained.multiplayer.state == "available"
    assert len(retained.multiplayer.rows) == 64
    assert upstream.stages == ["token", "validate", "games", "revoke"]
    assert all(
        r.state == "settled" and r.spent_usd_nano == 0
        for r in ledger.rows.values()
        if r.call.call_id.startswith("igdb-")
    )


@pytest.mark.parametrize("version,excess", [(1, False), (2, False), (2, True)])
def test_response_bound_and_old_version_refusal_remain_exact(
    version: int,
    excess: bool,
) -> None:
    current = language_plan() if version == 1 else play_plan()
    value = payload()
    if version == 1:
        del value["multiplayer_modes"]
    body = json.dumps([value]).encode()
    cap = UPSTREAM_BODY_BYTES + 1 if version == 1 else GAMES_RESPONSE_BYTES + excess
    body += b" " * (cap - len(body))
    ledger = Ledger(current)
    upstream = BodyUpstream(ledger, body)
    request = source(upstream).acquire_language_profile(
        current, current.profiles[0], ledger, check=lambda: None
    )
    if version == 1 or excess:
        with pytest.raises(IgdbGameProfileSourceError) as raised:
            asyncio.run(request)
        assert raised.value.category == "source_response_invalid"
    else:
        retained = asyncio.run(request)
        assert retained.multiplayer and retained.multiplayer.state == "available"
    assert upstream.stages == ["token", "validate", "games", "revoke"]
    stages = {
        r.call.stage: r
        for r in ledger.rows.values()
        if r.call.call_id.startswith("igdb-")
    }
    assert stages["revoke"].state == "settled"
    # A transport overflow is not an acknowledged complete response: keep its
    # dispatch for recovery. A known parser refusal keeps already settled costs.
    assert stages["games"].state == ("dispatched" if excess else "settled")
    assert all(
        r.spent_usd_nano is None for r in stages.values() if r.state != "settled"
    )
