"""Artwork category selection and blank-image defense share one bounded request."""

from __future__ import annotations

import io
import threading
from uuid import UUID

import httpx
import pytest
from PIL import Image

from game_market_intel.publication.assets import (
    AssetUnavailable,
    safe_image,
    select_candidates,
)
from tools.verification.publication_asset_scenario import VisualScenario
from tools.verification.publication_fixtures import BASIS, NOW


def asset(identifier: int, name: str | None = None) -> dict[str, object]:
    row: dict[str, object] = {
        "id": identifier,
        "image_id": f"synthetic-{identifier}",
        "width": 3200,
        "height": 1800,
    }
    if name is not None:
        # These are synthetic IDs; classification never guesses supplier enums.
        row["image_type"] = {"id": 100 + identifier, "name": name}
    return row


@pytest.mark.parametrize("name", ["Key art with logo", "Key art without logo"])
def test_keyart_beats_larger_logo_concept_and_unclassified(name: str) -> None:
    keyart = {**asset(5, name), "width": 1600, "height": 900}
    selected = select_candidates(
        [
            {
                "id": 1,
                "artworks": [
                    asset(1, "Game logo (black)"),
                    asset(2, "Game logo (color)"),
                    asset(3, "Concept art"),
                    asset(4),
                    keyart,
                ],
            }
        ],
        1,
    )
    assert [item.asset_id for item in selected] == [5]


@pytest.mark.parametrize(
    "name",
    ["Game logo (black)", "Game logo (white)", "Game logo (color)", "Future type"],
)
def test_logo_and_unknown_categories_fall_back_to_cover(name: str) -> None:
    cover = {**asset(2), "width": 400, "height": 600}
    selected = select_candidates(
        [{"id": 1, "artworks": [asset(1, name)], "cover": cover}], 1
    )
    assert [(item.kind, item.asset_id) for item in selected] == [("cover", 2)]


@pytest.mark.parametrize("name", [None, "Concept art", " KEY ART WITH LOGO "])
def test_supported_and_historical_artwork_remains_usable(name: str | None) -> None:
    selected = select_candidates([{"id": 1, "artworks": [asset(2, name)]}], 1)
    assert selected[0].asset_id == 2


@pytest.mark.parametrize(
    "category",
    [
        0,
        True,
        [],
        {},
        {"id": 1},
        {"id": True, "name": "Concept art"},
        {"id": 1, "name": 7},
        {"id": 1, "name": "x" * 101},
        {"id": 1, "name": "Concept art", "url": "https://example.test/"},
    ],
)
def test_malformed_category_does_not_weaken_metadata_boundary(category: object) -> None:
    with pytest.raises(AssetUnavailable):
        select_candidates(
            [{"id": 1, "artworks": [{**asset(2), "image_type": category}]}], 1
        )


@pytest.mark.parametrize("current", [None, "Artwork", "Unrecognized transitional type"])
def test_legacy_specific_category_keeps_wide_artwork(current: str | None) -> None:
    artwork = asset(1, current)
    artwork["artwork_type"] = {"id": 102, "name": "Key art with logo"}
    cover = {**asset(2), "width": 400, "height": 600}
    selected = select_candidates([{"id": 1, "artworks": [artwork], "cover": cover}], 1)
    assert [(item.kind, item.asset_id) for item in selected] == [
        ("artwork", 1),
        ("cover", 2),
    ]


@pytest.mark.parametrize("logo_field", ["image_type", "artwork_type"])
@pytest.mark.parametrize(
    "logo", ["Game logo (black)", "Game logo (white)", "Game logo (color)"]
)
def test_either_explicit_logo_category_vetoes_conflicting_keyart(
    logo_field: str, logo: str
) -> None:
    row = asset(1, "Key art with logo")
    row["artwork_type"] = {"id": 102, "name": "Key art without logo"}
    row[logo_field] = {"id": 103, "name": logo}
    cover = {**asset(2), "width": 400, "height": 600}
    selected = select_candidates([{"id": 1, "artworks": [row], "cover": cover}], 1)
    assert [(item.kind, item.asset_id) for item in selected] == [("cover", 2)]


def test_malformed_legacy_category_is_not_hidden_by_valid_current_category() -> None:
    row = asset(1, "Key art with logo")
    row["artwork_type"] = {"id": 1, "name": 7}
    with pytest.raises(AssetUnavailable):
        select_candidates([{"id": 1, "artworks": [row]}], 1)


def pixels(color: str, *, feature: bool = False) -> bytes:
    image: Image.Image = Image.new("RGB", (800, 450), color)
    if feature:
        image.paste("white", (200, 100, 400, 300))
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


@pytest.mark.parametrize("color,feature", [("black", True), ("#010102", False)])
def test_dark_but_nonblank_art_is_not_rejected(color: str, feature: bool) -> None:
    assert safe_image(
        pixels(color, feature=feature),
        game_id=1,
        kind="artwork",
        asset_id=1,
        image_id="synthetic",
        size="1080p",
        fetched_at=NOW,
        use_basis=BASIS,
    ).data


@pytest.mark.parametrize("blank", [False, True])
@pytest.mark.parametrize("category_field", ["image_type", "artwork_type"])
def test_one_metadata_and_one_cdn_request_with_cleanup(
    blank: bool, category_field: str
) -> None:
    scenario = VisualScenario()
    fetched: list[str] = []

    def wire(request: httpx.Request) -> httpx.Response:
        response = scenario.wire(request)
        if request.url.host == "api.igdb.com":
            assert "artworks.image_type.name" in request.content.decode()
            assert "artworks.artwork_type.name" in request.content.decode()
            body = response.json()
            artwork = body[0]["artworks"][0]
            artwork[category_field] = {"id": 101, "name": "Key art with logo"}
            body[0]["artworks"].insert(0, asset(99, "Game logo (black)"))
            return httpx.Response(200, json=body)
        if request.url.host == "images.igdb.com":
            fetched.append(str(request.url))
            if blank:
                return httpx.Response(200, content=pixels("black"))
        return response

    provider = scenario.provider("a" * 64, UUID(int=1))
    provider.transport = httpx.MockTransport(wire)
    provider.image_limit = 1
    result = provider.prepare(
        14593, "a" * 64, threading.Event(), owner_user_id=UUID(int=1)
    )
    assert bool(result.images) is not blank
    assert len(fetched) == 1 and fetched[0].endswith("/original-synthetic.jpg")
    assert scenario.calls == ["token", "validate", "metadata", "cdn", "revoke"]
    assert result.cleanup == "confirmed"
