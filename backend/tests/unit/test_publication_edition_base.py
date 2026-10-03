"""PDF/Markdown retain the selected edition and explicit base subjects."""

from __future__ import annotations

import hashlib
import io
from datetime import UTC, datetime
from pathlib import Path

from pypdf import PdfReader

from game_market_intel.publication.model import from_joint
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.research_reports.joint_report import JointReportExport

FIXTURE = Path(__file__).parents[3] / "frontend/src/test/edition-base-root.json"
NOW = datetime(2026, 10, 2, tzinfo=UTC)


def test_publication_distinguishes_base_prices_and_retains_originals() -> None:
    raw = FIXTURE.read_bytes()
    saved = JointReportExport.model_validate_json(raw, strict=True)
    publication = from_joint(raw, exported_at=NOW)
    assert publication.title == "Clockwork Orchard: Deluxe Edition"
    assert "verified base game: Clockwork Orchard" in publication.scope
    assert "Base-game prices do not establish" in publication.scope
    labels = {metric.label for metric in publication.metrics}
    assert "Base-game Top Critic Average" in labels
    assert "Steam base-game dated offer" in labels
    price = next(s for s in publication.sections if s.key == "pricing_and_promotions")
    assert price.blocks[0].label == "Research scope"
    assert price.blocks[0].text == (
        "Prices below are for the base game Clockwork Orchard. "
        "No verified price for Clockwork Orchard: Deluxe Edition is available."
    )
    for key in (
        "executive_summary",
        "player_feedback_themes",
        "professional_critic_evaluation",
    ):
        section = next(s for s in publication.sections if s.key == key)
        assert section.blocks[0].label == "Research scope"
        assert "does not establish edition-exclusive" in section.blocks[0].text
    assert price.blocks[0].text in saved.markdown
    assert publication.canonical_sha256 == hashlib.sha256(raw).hexdigest()
    assert FIXTURE.read_bytes() == raw


def test_edition_pdf_without_images_keeps_subject_notes_and_chapters() -> None:
    publication = from_joint(FIXTURE.read_bytes(), exported_at=NOW)
    data = render_pdf(publication)
    reader = PdfReader(io.BytesIO(data))
    pages = [page.extract_text() for page in reader.pages]
    assert len(pages) >= 14
    assert all(not page.images for page in reader.pages)
    text = " ".join(" ".join(pages).split())
    assert "Clockwork Orchard: Deluxe Edition" in " ".join(pages[0].split())
    assert (
        "No verified price for Clockwork Orchard: Deluxe Edition is available." in text
    )
    assert "gamemarketlens-joint-a4-v17" in text
    for section in publication.sections:
        assert section.title in text
