"""Reader regressions: geometry, exact duplicate provenance and source notes."""

from __future__ import annotations

import io
from typing import Any, cast

import pytest
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.evidence_copy import evidence_text
from game_market_intel.publication.model import (
    PublicationClaim,
    PublicationFact,
    TextBlock,
    from_joint,
)
from game_market_intel.publication.renderer import (
    BOTTOM,
    M,
    W,
    _Layout,
    _reading_groups,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from tools.verification.competition_reader_fixture import reader_fixture
from tools.verification.publication_fixtures import NOW
from tools.verification.strategy_language_fixture import presentation


@pytest.mark.parametrize("number", [1, 9, 10, 50, 100, 240])
def test_footer_digits_are_centered_in_the_actual_pdf(number: int) -> None:
    raw, _ = reader_fixture()
    layout = _Layout(from_joint(raw, exported_at=NOW), AssetBundle(), "ocean")
    layout.page = number - 1
    layout.new_page()
    layout.canvas.save()
    pdf = PdfReader(io.BytesIO(layout.out.getvalue()))
    centers: list[tuple[float, float]] = []

    def text(
        value: str, cm: list[float], tm: list[float], font: Any, size: float
    ) -> None:
        if value.strip() != f"{number:02d}" or tm[5] > 45:
            return
        widths = font["/Widths"]
        width = (
            sum(
                float(widths[ord(char) - int(font["/FirstChar"])])
                for char in value.strip()
            )
            * size
            / 1000
        )
        cap = float(font["/FontDescriptor"]["/CapHeight"]) * size / 1000
        centers.append((tm[4] + width / 2, tm[5] + cap / 2))

    for page in pdf.pages:
        page.extract_text(visitor_text=text)
    assert len(centers) == 1
    assert centers[0] == pytest.approx((W - M - 15, 32.5), abs=0.001)


def test_heading_reserves_its_gap_and_following_body_lines() -> None:
    raw, _ = reader_fixture()
    layout = _Layout(from_joint(raw, exported_at=NOW), AssetBundle(), "ocean")
    layout.new_page()
    layout.paragraph("Preceding content")
    layout.y = BOTTOM + 14.6 + 35
    layout.paragraph("Boundary heading", size=10, after=9, keep_after=35)
    layout.paragraph("Following first line\nFollowing second line")
    layout.canvas.save()
    pages = [
        page.extract_text()
        for page in PdfReader(io.BytesIO(layout.out.getvalue())).pages
    ]
    assert "Boundary heading" not in pages[0]
    assert "Boundary heading" in pages[1] and "Following second line" in pages[1]


def test_identical_product_copy_keeps_both_originals_and_return_destinations() -> None:
    raw, _ = reader_fixture()
    base = from_joint(raw, exported_at=NOW)
    originals = tuple(
        PublicationFact(
            key=f"fact-{i}",
            source=base.sources[i].key,
            locator=locator,
            text="Identical original product copy.",
            qualifications=kind,
            translation_claims=(f"claim-{i}",),
            claims=(f"claim-{i}",),
        )
        for i, (locator, kind) in enumerate(
            (("/summary", "metadata_text"), ("/short_description", "store_text"))
        )
    )
    claims = tuple(
        PublicationClaim(
            key=f"claim-{i}",
            section="product_positioning",
            classification="observation",
            facts=(fact.key,),
            sources=(fact.source,),
        )
        for i, fact in enumerate(originals)
    )
    blocks = tuple(
        TextBlock(
            text="One translated product description.",
            label="Observation",
            references=(claim.key, fact.key),
            original_reference=fact.key,
        )
        for claim, fact in zip(claims, originals, strict=True)
    )
    publication = base.model_copy(
        update={"facts": originals, "claims": claims, "report_language": "en"}
    )
    before = publication.model_dump_json()
    groups = _reading_groups(publication, blocks)
    assert groups == (blocks,)
    layout = _Layout(publication, AssetBundle(), "ocean")
    layout.new_page()
    layout.block(groups[0][0], section="product_positioning", equivalents=groups[0][1:])
    for claim, fact in zip(claims, originals, strict=True):
        assert "reading-" + claim.key in layout.anchors
        layout.anchor(claim.key)
        layout.anchor(fact.key)
        layout.paragraph(fact.text, destination="reading-" + claim.key)
    layout.canvas.save()
    pdf = PdfReader(io.BytesIO(layout.out.getvalue()))
    text = "".join(page.extract_text() for page in pdf.pages)
    assert text.count("One translated product description.") == 1
    assert text.count("Identical original product copy.") == 2
    assert all(f"[{kind}{i:02d}]" in text for kind in ("C", "F") for i in (1, 2))
    assert "not independent corroboration" in text
    assert publication.model_dump_json() == before
    # Different originals, translations and classifications stay separate.
    changed = publication.model_copy(
        update={
            "facts": (
                originals[0],
                originals[1].model_copy(update={"text": "Different original."}),
            )
        }
    )
    assert len(_reading_groups(changed, blocks)) == 2
    assert (
        len(
            _reading_groups(
                publication,
                (
                    blocks[0],
                    blocks[1].model_copy(update={"text": "Different translation."}),
                ),
            )
        )
        == 2
    )
    analysis = publication.model_copy(
        update={
            "claims": (
                claims[0],
                claims[1].model_copy(update={"classification": "analysis_inference"}),
            )
        }
    )
    assert len(_reading_groups(analysis, blocks)) == 2


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_igdb_common_note_is_not_repeated_for_each_field(language: str) -> None:
    raw, _ = reader_fixture()
    selected = cast(ReportLanguage, language)
    publication = from_joint(
        raw, exported_at=NOW, presentation=presentation(raw, selected)
    )
    note = evidence_text(selected, "igdb_metadata_note")
    assert (
        sum(
            block.text.count(note)
            for section in publication.sections
            for block in section.blocks
        )
        == 1
    )
