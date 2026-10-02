"""Preparation preserves a single fetch while preferring usable wide imagery."""

from __future__ import annotations

import threading
from typing import TYPE_CHECKING

import httpx
import pytest

from game_market_intel.publication.preparation_visual import PreparedVisualDelivery
from tools.verification.publication_asset_scenario import VisualScenario

if TYPE_CHECKING:
    from test_joint_game_evidence import NOW, OWNER, manifest, scope
    from test_preparation_artwork import Claims
else:
    from tests.unit.test_joint_game_evidence import NOW, OWNER, manifest, scope
    from tests.unit.test_preparation_artwork import Claims


@pytest.mark.parametrize("available", ["artwork", "screenshot", "cover", "none"])
@pytest.mark.parametrize("failure", ["", "404"])
def test_single_wide_image_fallback_and_no_retry(available: str, failure: str) -> None:
    claims, scenario = Claims(), VisualScenario(failure, game_id=1950)
    fetched: list[str] = []

    def wire(request: httpx.Request) -> httpx.Response:
        if request.url.host == "images.igdb.com":
            fetched.append(request.url.path)
        response = scenario.wire(request)
        if request.url.host != "api.igdb.com":
            return response
        body = response.json()
        game = body[0]
        artwork = game["artworks"][0]
        artwork["image_type"] = {
            "id": 101,
            "name": "Key art with logo"
            if available == "artwork"
            else "Game logo (black)",
        }
        if available in {"cover", "none"}:
            game["screenshots"] = []
        if available == "none":
            game.pop("cover")
        return httpx.Response(200, json=body)

    service = PreparedVisualDelivery(
        claims,
        lambda: ("synthetic-client", "synthetic-secret"),
        lambda: NOW,
        lambda: httpx.MockTransport(wire),
        synthetic=True,
    )
    selected = manifest(scope())
    try:
        item = service.prepare(OWNER, selected, threading.Event())
        has_image = available != "none" and not failure
        assert (item is not None) == has_image
        if item is not None:
            image = service.release(item, OWNER)
            assert image is not None and image.kind == available
        expected_path = {
            "artwork": "/t_1080p/original-synthetic.jpg",
            "screenshot": "/t_720p/synthetic-screenshot-0.jpg",
            "cover": "/t_cover_big/synthetic-cover.jpg",
        }
        assert len(fetched) == (0 if available == "none" else 1)
        if fetched:
            assert fetched[0].endswith(expected_path[available])
        assert scenario.calls == [
            "token",
            "validate",
            "metadata",
            *(["cdn"] if available != "none" else []),
            "revoke",
        ]
        previous = list(scenario.calls)
        assert service.prepare(OWNER, selected, threading.Event()) is item
        assert scenario.calls == previous
    finally:
        service.close()


@pytest.mark.parametrize("cover,limit", [(True, 1), (False, 3)])
def test_invalid_single_image_policy_precedes_credentials(
    cover: bool, limit: int
) -> None:
    scenario = VisualScenario()
    provider = scenario.provider("a" * 64, OWNER)
    provider.single_wide_hero = True
    provider.prefer_cover = cover
    provider.image_limit = limit

    def forbidden() -> tuple[str, str]:
        raise AssertionError("Invalid image selection must not read credentials")

    provider.credentials = forbidden
    result = provider.prepare(14593, "a" * 64, threading.Event(), owner_user_id=OWNER)
    assert not result.images and not scenario.calls
