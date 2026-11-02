"""Screenshot selection, rendering and private-cache compatibility stay bounded."""

from __future__ import annotations

import io
import threading
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import httpx
import pytest
from PIL import Image
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle, select_candidates
from game_market_intel.publication.durable_visual_codec import (
    decode_bundle,
    encode_bundle,
)
from game_market_intel.publication.renderer import render_pdf
from tools.verification.publication_asset_scenario import VisualScenario
from tools.verification.publication_fixtures import BASIS, NOW, prepared

if TYPE_CHECKING:
    from test_saved_visual_configuration import visual_config
else:
    from tests.unit.test_saved_visual_configuration import visual_config


@pytest.mark.parametrize("count", [0, 1, 2, 5])
def test_actual_transport_prefers_screenshots_without_new_requests(count: int) -> None:
    scenario = VisualScenario(screenshot_count=count)
    bundle = scenario.provider("a" * 64, UUID(int=1)).prepare(
        14593, "a" * 64, threading.Event(), owner_user_id=UUID(int=1)
    )
    assert len(bundle.images) == min(3, count + 2)
    shots = [i for i in bundle.images if i.provenance.kind == "screenshot"]
    assert [i.provenance.asset_id for i in shots] == list(range(3, 3 + min(count, 2)))
    assert len({i.provenance.image_id for i in bundle.images}) == len(bundle.images)
    assert scenario.calls.count("cdn") == len(bundle.images) <= 3
    assert scenario.calls.count("metadata") == 1 and scenario.calls[-1] == "revoke"
    assert sum(len(i.data) for i in bundle.images) <= 8 * 1024 * 1024


def test_selection_skips_duplicates_and_supports_screenshot_only_games() -> None:
    asset = {"id": 1, "image_id": "same", "width": 1600, "height": 900}
    shots = [asset, asset, {**asset, "id": 2, "image_id": "other"}]
    selected = select_candidates(
        [{"id": 14593, "artworks": [asset], "screenshots": shots}], 14593
    )
    assert [(i.kind, i.image_id) for i in selected] == [
        ("artwork", "same"),
        ("screenshot", "other"),
    ]
    selected = select_candidates([{"id": 14593, "screenshots": shots}], 14593)
    assert [i.image_id for i in selected] == ["same", "other"]


@pytest.mark.parametrize("with_images", [False, True])
def test_pdf_renders_every_admitted_screenshot_or_no_images(
    with_images: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    publication, empty = prepared("bilingual-no-image")
    assert publication.igdb_id is not None
    scenario = VisualScenario(game_id=publication.igdb_id, screenshot_count=5)
    original_wire = scenario.wire

    def distinct_artwork(request: httpx.Request) -> httpx.Response:
        response = original_wire(request)
        if (
            request.url.host == "images.igdb.com"
            and "original-synthetic" in request.url.path
        ):
            # The shared fixture repeats screenshot 1 as its hero. This case
            # needs three distinct assets; duplicate suppression is tested separately.
            output = io.BytesIO()
            Image.new("RGB", (1600, 900), "#336677").save(output, format="PNG")
            return httpx.Response(200, content=output.getvalue())
        return response

    monkeypatch.setattr(scenario, "wire", distinct_artwork)
    assets = (
        scenario.provider(publication.canonical_sha256, UUID(int=1)).prepare(
            publication.igdb_id,
            publication.canonical_sha256,
            threading.Event(),
            owner_user_id=UUID(int=1),
        )
        if with_images
        else empty
    )
    if with_images:
        assert len({image.data for image in assets.images}) == 3
    reader = PdfReader(io.BytesIO(render_pdf(publication, assets)))
    text = "\n".join(page.extract_text() for page in reader.pages)
    assert len(reader.pages) > 10
    assert publication.canonical_sha256 in text
    assert all(section.title in text for section in publication.sections)
    assert ("Screenshot 1 / presentation asset" in text) == with_images
    assert ("Screenshot 2 / presentation asset" in text) == with_images
    assert "Screenshot 3 / presentation asset" not in text
    assert bool(sum(len(page.images) for page in reader.pages)) == with_images


def test_two_screenshots_round_trip_and_duplicate_shots_are_rejected() -> None:
    scenario = VisualScenario(screenshot_count=2)
    bundle = scenario.provider("a" * 64, UUID(int=1)).prepare(
        14593, "a" * 64, threading.Event(), owner_user_id=UUID(int=1)
    )
    config = replace(
        visual_config(),
        starts_at=NOW - timedelta(seconds=1),
        ends_at=NOW + timedelta(minutes=5),
        use_basis=BASIS,
    )
    encoded = encode_bundle(bundle, config)
    assert decode_bundle(encoded, config).images == bundle.images
    shot = bundle.images[-1]
    with pytest.raises(ValueError, match="private visual cache"):
        encode_bundle(AssetBundle((shot, shot)), config)
    with pytest.raises(ValueError, match="private visual cache"):
        encode_bundle(AssetBundle((*bundle.images, shot)), config)
