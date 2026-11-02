"""Saved image placement, duplicate suppression and permission boundaries."""

from __future__ import annotations

import io
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from PIL import Image
from pypdf import PdfReader

from game_market_intel.publication.assets import (
    SIZES,
    AssetBundle,
    AssetKind,
    SafeImage,
    VisualAdmission,
    safe_image,
)
from game_market_intel.publication.image_layout import BodyImageSlot, body_image
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.renderer import _Layout, render_pdf
from game_market_intel.publication.web_images import WebPresentation
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
    translation_sources,
)
from tools.verification.publication_fixtures import prepared

if TYPE_CHECKING:
    from test_event_snapshot import capture
else:
    from tests.unit.test_event_snapshot import capture

NOW = datetime(2026, 11, 2, tzinfo=UTC)
OWNER = UUID(int=1)


def picture(kind: AssetKind, number: int) -> SafeImage:
    pixels = Image.new(
        "RGB", (300, 450) if kind == "cover" else (800, 450), (20 + number * 25, 70, 90)
    )
    raw = io.BytesIO()
    pixels.save(raw, format="PNG")
    return safe_image(
        raw.getvalue(),
        game_id=42,
        kind=kind,
        asset_id=number,
        image_id=f"synthetic-{number}",
        size=SIZES[kind],
        fetched_at=NOW,
        use_basis="synthetic-display",
    )


def test_two_existing_shots_have_distinct_sections() -> None:
    cover, first, second = (
        picture("cover", 1),
        picture("screenshot", 2),
        picture("screenshot", 3),
    )
    images = (cover, first, second)
    assert body_image(images, "positioning") is first
    assert body_image(images, "experience") is second
    assert body_image((), "positioning") is None
    assert body_image((cover, first), "experience") is None


@pytest.mark.parametrize("identity", [False, True])
def test_duplicates_do_not_fill_a_second_section(identity: bool) -> None:
    first, duplicate = picture("screenshot", 2), picture("screenshot", 3)
    duplicate = (
        replace(
            duplicate,
            provenance=replace(
                duplicate.provenance, image_id=first.provenance.image_id
            ),
        )
        if identity
        else first
    )
    assert body_image((first, duplicate), "positioning") is first
    assert body_image((first, duplicate), "experience") is None


def test_screenshot_used_as_web_hero_is_not_repeated() -> None:
    first, second = picture("screenshot", 2), picture("screenshot", 3)
    assert body_image((first,), "positioning", hero_fallback=True) is None
    assert body_image((first, second), "positioning", hero_fallback=True) is second
    assert body_image((first, second), "experience", hero_fallback=True) is None
    artwork = replace(first, provenance=replace(first.provenance, kind="artwork"))
    assert body_image((artwork, first, second), "positioning") is second
    assert body_image((artwork, first, second), "experience") is None


def test_web_section_uses_same_owner_digest_expiry_and_provenance() -> None:
    grant = VisualAdmission(
        42,
        "a" * 64,
        NOW - timedelta(seconds=1),
        NOW + timedelta(minutes=5),
        "synthetic-display",
        True,
        False,
        True,
        OWNER,
        "web",
    )
    cover, first, second = (
        picture("cover", 1),
        picture("screenshot", 2),
        picture("screenshot", 3),
    )
    web = WebPresentation(grant, AssetBundle((cover, first, second)))
    hero = web.select(42, "a" * 64, NOW, OWNER)
    assert hero is not None
    slots: tuple[tuple[BodyImageSlot, SafeImage], ...] = (
        ("positioning", first),
        ("experience", second),
    )
    for slot, expected in slots:
        result = web.select(42, "a" * 64, NOW, OWNER, section=slot)
        assert result is not None and result.kind == "screenshot"
        assert result.data != hero.data
        assert web.select(42, "a" * 64, NOW, UUID(int=2), section=slot) is None
        assert web.select(42, "b" * 64, NOW, OWNER, section=slot) is None
        assert web.select(42, "a" * 64, grant.ends_at, OWNER, section=slot) is None
        with Image.open(io.BytesIO(result.data)) as decoded:
            assert decoded.size == (
                expected.provenance.width,
                expected.provenance.height,
            )
    wrong_game = replace(first, provenance=replace(first.provenance, game_id=43))
    wrong_basis = replace(
        second, provenance=replace(second.provenance, use_basis="other")
    )
    denied = WebPresentation(grant, AssetBundle((cover, wrong_game, wrong_basis)))
    assert denied.select(42, "a" * 64, NOW, OWNER, section="positioning") is None
    web.close()
    assert web.select(42, "a" * 64, NOW, OWNER, section="positioning") is None


def test_pdf_shots_are_separate_and_canonical_text_is_retained(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    publication, _ = prepared("rich-artwork")
    shots = (picture("screenshot", 2), picture("screenshot", 3))
    placements: list[tuple[int, int]] = []
    original = _Layout.picture

    def capture(
        self: _Layout, image: SafeImage, x: float, y: float, w: float, h: float
    ) -> None:
        placements.append((image.provenance.asset_id, self.canvas.getPageNumber()))
        original(self, image, x, y, w, h)

    monkeypatch.setattr(_Layout, "picture", capture)
    rendered = render_pdf(publication, AssetBundle(shots))
    reader = PdfReader(io.BytesIO(rendered))
    assert len(placements) == 2
    first_page, second_page = placements[0][1], placements[1][1]
    assert first_page < second_page
    assert "Product positioning" in reader.pages[first_page - 1].extract_text()
    assert "Core experience" in reader.pages[second_page - 1].extract_text()
    text = "\n".join(page.extract_text() for page in reader.pages)
    assert text.count("Screenshot 1 / presentation") == 1
    assert text.count("Screenshot 2 / presentation") == 1
    assert publication.canonical_sha256 in text


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_sparse_chapter_keeps_its_picture_with_reading_context(
    language: ReportLanguage,
) -> None:
    canonical, saved, _ = capture("mixed")
    original = JointReportExport.model_validate_json(canonical)
    units = translation_sources(
        original.report.structured_facts,
        original.report.report_claims,
        original.critic_evidence,
    )
    # The fixture retains its English original, not a fabricated translation.
    presentation = JointReportPresentation(
        language=language,
        translations=(),
        untranslated_unit_ids=tuple(unit.unit_id for unit in units),
        coverage="partial" if units else "complete",
    )
    publication = from_joint(
        canonical, exported_at=saved.completed_at, presentation=presentation
    )
    assert publication.igdb_id is not None
    shots = tuple(
        replace(
            image,
            provenance=replace(image.provenance, game_id=publication.igdb_id),
        )
        for image in (picture("screenshot", 2), picture("screenshot", 3))
    )
    pdf = PdfReader(io.BytesIO(render_pdf(publication, AssetBundle(shots))))
    image_pages = [page for page in pdf.pages if page.images]
    assert len(image_pages) == 2
    sections = (
        "product_positioning",
        "core_experience_and_differentiation",
    )
    for page, key in zip(image_pages, sections, strict=True):
        title = next(row.title for row in publication.sections if row.key == key)
        assert title in page.extract_text()
