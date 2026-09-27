"""Fail closed at publication, decoded-pixel, page and output ceilings."""

from __future__ import annotations

import io

import pytest
from PIL import Image

from game_market_intel.publication import renderer
from game_market_intel.publication.assets import AssetUnavailable, safe_image
from game_market_intel.publication.model import (
    MAX_CANONICAL_BYTES,
    PublicationLimit,
    from_joint,
)
from tools.verification.publication_fixtures import BASIS, NOW, canonical, prepared


def test_oversized_canonical_is_rejected_before_decode() -> None:
    with pytest.raises(PublicationLimit):
        from_joint(b" " * (MAX_CANONICAL_BYTES + 1), exported_at=NOW)


def test_pixels_over_the_measured_budget_are_rejected() -> None:
    output = io.BytesIO()
    Image.new("RGB", (2100, 1001), "white").save(output, format="PNG")
    with pytest.raises(AssetUnavailable):
        safe_image(
            output.getvalue(),
            game_id=1,
            kind="artwork",
            asset_id=1,
            image_id="synthetic-large",
            size="1080p",
            fetched_at=NOW,
            use_basis=BASIS,
        )


@pytest.mark.parametrize("limit", ["MAX_PAGES", "MAX_PDF_BYTES"])
def test_renderer_never_returns_truncated_success(
    limit: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    publication, assets = prepared("bilingual-no-image")
    monkeypatch.setattr(renderer, limit, 2)
    with pytest.raises(PublicationLimit):
        renderer.render_pdf(publication, assets)


def test_publication_text_budget_rejects_full_overflow() -> None:
    raw = canonical("rich-artwork")
    publication = from_joint(raw, exported_at=NOW)
    value = publication.model_dump()
    value["scope"] = "x" * 300001
    with pytest.raises(PublicationLimit):
        type(publication).model_validate(value, strict=True)
