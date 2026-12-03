"""Cover links must reach owned prose; measured PDF text must fit its band."""

from __future__ import annotations

import io
from typing import Any

import pytest
from pypdf import PdfReader
from pypdf.generic import Destination
from reportlab.pdfbase import pdfmetrics  # type: ignore[import-untyped]

from game_market_intel.publication.model import TextBlock
from game_market_intel.publication.renderer import render_pdf
from tools.verification.publication_fixtures import prepared

PLATFORMS = "Source-listed platforms (release not independently verified)"
THREE = "PC (Microsoft Windows), PlayStation 5, Xbox Series X|S"
SIX = (
    "PC (Microsoft Windows), Mac, PlayStation 5, Xbox Series X|S, "
    "Nintendo Switch 2, Nintendo Switch"
)


def spans(page: Any) -> list[tuple[str, float, float, float, float]]:
    result: list[tuple[str, float, float, float, float]] = []

    def visit(text: str, cm: Any, tm: Any, font: Any, size: float) -> None:
        if text.strip():
            name = "GMLDisplay" if "GMLDisplay" in str(font) else "GMLText"
            width = float(pdfmetrics.stringWidth(text.rstrip(), name, size))
            result.append((text.strip(), float(tm[4]), float(tm[5]), width, size))

    page.extract_text(visitor_text=visit)
    return result


def links(page: Any) -> list[Any]:
    return [
        ref.get_object()
        for ref in page.get("/Annots", [])
        if ref.get_object().get("/Dest")
    ]


def target(reader: PdfReader, annotation: Any) -> tuple[int, float]:
    dest = annotation["/Dest"]
    page = next(
        i for i, item in enumerate(reader.pages) if item.indirect_reference == dest[0]
    )
    return page, float(dest[3])


def action_links(reader: PdfReader) -> list[Any]:
    labels = [
        span for span in spans(reader.pages[0]) if span[0] == "Read complete finding"
    ]
    found = []
    for _, x, y, width, _ in labels:
        matches = [
            link
            for link in links(reader.pages[0])
            if abs(float(link["/Rect"][0]) - x) < 0.1
            and abs(float(link["/Rect"][1]) - (y - 2)) < 0.1
            and float(link["/Rect"][2]) >= x + width - 0.1
        ]
        assert len(matches) == 1
        found.append(matches[0])
    assert found, "At least one actual cover finding action must be exercised"
    return found


def test_cover_action_reaches_complete_owned_body_and_keeps_index_links() -> None:
    publication, assets = prepared("bilingual-no-image")
    reader = PdfReader(io.BytesIO(render_pdf(publication, assets)))
    actions = action_links(reader)
    assert len(actions) == len(publication.highlights)
    for finding, action in zip(publication.highlights, actions, strict=True):
        claim_id = finding.references[0]
        claim = next(item for item in publication.claims if item.key == claim_id)
        section = next(
            item for item in publication.sections if item.key == claim.section
        )
        block = next(item for item in section.blocks if claim_id in item.references)
        page, top = target(reader, action)
        below = " ".join(
            s[0] for s in spans(reader.pages[page]) if top - 160 < s[2] < top
        )
        assert " ".join(block.text.split())[:80] in below
        assert "claim-" not in below.split("\n")[0][:30]
        # The Cxx link in the body still points to the original claim index.
        marker = f"[C{publication.claims.index(claim) + 1:02d}]"
        index_links = [
            link
            for link in links(reader.pages[page])
            if any(
                text == marker and abs(float(link["/Rect"][1]) - (y - 2)) < 0.1
                for text, _, y, _, _ in spans(reader.pages[page])
            )
        ]
        assert index_links
        index_page, index_top = target(reader, index_links[0])
        index_text = " ".join(
            s[0]
            for s in spans(reader.pages[index_page])
            if index_top - 100 < s[2] < index_top
        )
        assert claim_id in index_text and "Owned chapter:" in index_text
        assert (index_page, index_top) != (page, top)
    # Inspect actual C/F/S label rectangles and the evidence beneath each target.
    expected = {
        **{f"[F{i:02d}]": f.key for i, f in enumerate(publication.facts, 1)},
        **{f"[S{i:02d}]": s.key for i, s in enumerate(publication.sources, 1)},
    }
    seen = set()
    for evidence_page in reader.pages:
        for text, x, y, _, _ in spans(evidence_page):
            if text not in expected:
                continue
            annotation = next(
                link
                for link in links(evidence_page)
                if abs(float(link["/Rect"][0]) - x) < 0.1
                and abs(float(link["/Rect"][1]) - (y - 2)) < 0.1
            )
            destination, top = target(reader, annotation)
            body = " ".join(
                s[0] for s in spans(reader.pages[destination]) if top - 110 < s[2] < top
            )
            assert expected[text] in body
            seen.add(text[1])
    assert seen == {"F", "S"}
    for section in publication.sections:
        annotation = next(
            link
            for link in links(reader.pages[1])
            if any(
                text == section.title
                and abs(float(link["/Rect"][0]) - x) < 0.1
                and abs(float(link["/Rect"][1]) - (y - 2)) < 0.1
                for text, x, y, _, _ in spans(reader.pages[1])
            )
        )
        destination, top = target(reader, annotation)
        body = " ".join(
            s[0] for s in spans(reader.pages[destination]) if top - 130 < s[2] < top
        )
        assert section.title in body


@pytest.mark.parametrize("platforms", [THREE, SIX, "Platform " * 9, "Platform " * 10])
def test_actual_cover_text_stays_inside_metadata_columns_and_background(
    platforms: str,
) -> None:
    publication, assets = prepared("bilingual-no-image")
    publication = publication.model_copy(
        update={
            "metadata": (
                (PLATFORMS, platforms),
                ("Developer", "Invented Studio"),
                ("Publisher", "Invented Publisher"),
            )
        }
    )
    reader = PdfReader(io.BytesIO(render_pdf(publication, assets)))
    rectangles: list[tuple[float, ...]] = []

    def operand(op: bytes, args: Any, cm: Any, tm: Any) -> None:
        if op == b"re":
            rectangles.append(tuple(float(value) for value in args))

    reader.pages[0].extract_text(visitor_operand_before=operand)
    band = next(
        r
        for r in rectangles
        if abs(r[0] - 42) < 0.1 and r[2] > 500 and 20 < r[3] < 150 and 250 < r[1] < 490
    )
    x, y, width, height = band
    cover = spans(reader.pages[0])
    start = next(s[2] for s in cover if s[0].startswith("Source-listed platforms"))
    end = next(s[2] for s in cover if s[0] == "In a nutshell")
    metadata = [s for s in cover if end + 25 < s[2] <= start]
    for text, left, bottom, measured_width, size in metadata:
        # Shared notes sit below the band and may span the full width.
        if bottom < y:
            continue
        column = int((left - x) // (width / 3))
        assert 0 <= column < 3, text
        assert left >= x + column * width / 3 + 12 - 0.1, text
        assert left + measured_width <= x + (column + 1) * width / 3 - 12 + 0.1
        assert bottom >= y + 6, text
        assert bottom + size <= y + height - 3, text
    if platforms.startswith("Platform"):
        rows = [s for s in metadata if s[0].startswith("Platform")]
        assert len(rows) == (3 if platforms.count("Platform") == 9 else 4)
    assert any(text == "Source-listed platforms" for text, *_ in cover)
    assert "not independently verified" in (
        " ".join(reader.pages[0].extract_text().split())
    )


@pytest.mark.parametrize(
    "case", ["rich-artwork", "partial-cover", "bilingual-no-image"]
)
@pytest.mark.parametrize("count", [0, 1, 2, 3])
def test_long_bilingual_metadata_has_bounded_cover_and_complete_profile(
    case: str, count: int
) -> None:
    publication, assets = prepared(case)
    fields = (
        (PLATFORMS, SIX + ", " + "Invented long platform, " * 25),
        (
            "Developer with a deliberately long retained label " * 3,
            "合成开发团队 " * 35,
        ),
        ("Publisher", "Invented independent publisher consortium " * 25),
    )[:count]
    title = "合成游戏 / An unusually long but valid saved research title " * 4
    publication = publication.model_copy(update={"metadata": fields, "title": title})
    reader = PdfReader(io.BytesIO(render_pdf(publication, assets)))
    cover = spans(reader.pages[0])
    assert all(20 <= y and y + size <= 842 for _, _, y, _, size in cover)
    assert all(x >= 0 and x + width <= 596 for _, x, _, width, _ in cover)
    assert "In a nutshell" in reader.pages[0].extract_text()
    cover_text = " ".join(reader.pages[0].extract_text().split())
    assert "Scope & limitations" in cover_text
    assert assets.images or "No game images" in cover_text
    for metric in publication.metrics:
        assert metric.label in cover_text and metric.value in cover_text
        assert " ".join(metric.qualification.split()) in cover_text
    if count:
        rectangles: list[tuple[float, ...]] = []

        def operand(op: bytes, args: Any, cm: Any, tm: Any) -> None:
            if op == b"re":
                rectangles.append(tuple(float(value) for value in args))

        reader.pages[0].extract_text(visitor_operand_before=operand)
        band = next(
            r
            for r in rectangles
            if abs(r[0] - 42) < 0.1
            and r[2] > 500
            and 20 < r[3] < 150
            and 250 < r[1] < 490
        )
        left, bottom, width, height = band
        metadata = [s for s in cover if bottom <= s[2] < bottom + height]
        assert metadata
        for text, x, y, measured_width, size in metadata:
            column = int((x - left) // (width / count))
            assert 0 <= column < count, text
            assert x >= left + column * width / count + 12 - 0.1, text
            assert x + measured_width <= left + (column + 1) * width / count - 11.9
            assert bottom + 6 <= y and y + size <= bottom + height - 3, text
    profile = next(
        item
        for item in reader.outline
        if isinstance(item, Destination) and item.title == "Game profile"
    )
    page = reader.get_destination_page_number(profile)
    assert page is not None
    # Exclude running furniture when complete metadata spans a page break.
    body = "".join(
        "".join(text.split())
        for item in reader.pages[page:]
        for text, _, y, _, _ in spans(item)
        if 45 < y < 798
    )
    assert "".join(title.split()) in body
    for label, value in fields:
        assert "".join((label + ": " + value).split()) in body
    # Preview continuation links go to the complete profile, not an appendix ID.
    for link in links(reader.pages[0]):
        destination, _ = target(reader, link)
        if "Game profile" in reader.pages[destination].extract_text():
            assert destination == page


@pytest.mark.parametrize("value", ["", "Unknown"])
def test_unknown_metadata_keeps_visible_field(value: str) -> None:
    publication, assets = prepared("bilingual-no-image")
    publication = publication.model_copy(update={"metadata": (("Developer", value),)})
    reader = PdfReader(io.BytesIO(render_pdf(publication, assets)))
    assert "Developer" in reader.pages[0].extract_text()
    assert "Unknown" in reader.pages[0].extract_text()


def test_multiple_highlights_same_fact_keep_distinct_owned_block_targets() -> None:
    publication, assets = prepared("bilingual-no-image")
    # Two different claims citing a common fact must never share the first
    # incidental reference in another chapter as their prose destination.
    pairs = [
        (left, right)
        for left in publication.claims
        for right in publication.claims
        if left.key != right.key
        and set(left.facts) & set(right.facts)
        and left.section != right.section
    ]
    assert pairs
    left, right = pairs[0]
    selected = (left, right)
    blocks = tuple(
        next(
            block
            for section in publication.sections
            if section.key == claim.section
            for block in section.blocks
            if claim.key in block.references
        )
        for claim in selected
    )
    highlights = tuple(
        TextBlock(text=f"Selected synthetic finding {i}.", references=(claim.key,))
        for i, claim in enumerate(selected)
    )
    publication = publication.model_copy(
        update={"highlights": highlights, "metrics": (), "metadata": ()}
    )
    reader = PdfReader(io.BytesIO(render_pdf(publication, assets)))
    actions = action_links(reader)
    assert len(actions) == 2
    locations = [target(reader, action) for action in actions]
    assert locations[0] != locations[1]
    for block, (page, top) in zip(blocks, locations, strict=True):
        text = " ".join(
            s[0] for s in spans(reader.pages[page]) if top - 180 < s[2] < top
        )
        assert " ".join(block.text.split())[:90] in text


def test_merged_typed_claims_reach_their_complete_shared_body() -> None:
    publication, assets = prepared("bilingual-no-image")
    section = next(
        s for s in publication.sections if s.key == "professional_critic_evaluation"
    )
    block = next(b for b in section.blocks if b.label.endswith("aggregates"))
    owned = tuple(
        c
        for c in publication.claims
        if c.key in block.references and c.section == section.key
    )
    assert len(owned) >= 2
    publication = publication.model_copy(
        update={
            "highlights": tuple(
                TextBlock(text=f"Typed observation {i}.", references=(c.key,))
                for i, c in enumerate(owned[:2])
            ),
            "metrics": (),
            "metadata": (),
        }
    )
    reader = PdfReader(io.BytesIO(render_pdf(publication, assets)))
    actions = action_links(reader)
    assert len(actions) == 2
    for action in actions:
        page, top = target(reader, action)
        body = " ".join(
            s[0] for s in spans(reader.pages[page]) if top - 180 < s[2] < top
        )
        assert block.label in body
        assert " ".join(block.text.split())[:90] in body


def test_long_summary_reading_target_follows_actual_page_break(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from game_market_intel.publication.renderer import BOTTOM, _Layout

    publication, assets = prepared("bilingual-no-image")
    claim = next(
        c
        for c in publication.claims
        if c.key == publication.highlights[0].references[0]
    )
    original = _Layout.block

    def at_boundary(
        self: _Layout,
        block: TextBlock,
        *,
        section: str | None = None,
        chapter_title: str | None = None,
        equivalents: tuple[TextBlock, ...] = (),
    ) -> None:
        if section == claim.section and claim.key in block.references:
            self.y = BOTTOM + 20
        original(
            self,
            block,
            section=section,
            chapter_title=chapter_title,
            equivalents=equivalents,
        )

    monkeypatch.setattr(_Layout, "block", at_boundary)
    reader = PdfReader(io.BytesIO(render_pdf(publication, assets)))
    page, top = target(reader, action_links(reader)[0])
    assert top > 700
    assert publication.highlights[0].text[:70] in (
        " ".join(reader.pages[page].extract_text().split())
    )
