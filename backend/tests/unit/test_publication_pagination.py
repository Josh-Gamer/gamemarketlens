"""Chapter titles must stay with substantive content at a page boundary."""

from __future__ import annotations

import io

import pytest
from pypdf import PdfReader
from pypdf.generic import Destination

from game_market_intel.publication.model import TextBlock
from game_market_intel.publication.renderer import BOTTOM, _Layout, render_pdf
from tools.verification.publication_fixtures import prepared


def test_title_and_first_long_block_share_a_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    publication, assets = prepared("bilingual-no-image")
    first_words = "Invented boundary evidence stays with its chapter heading."
    sections = tuple(
        section.model_copy(
            update={"blocks": (TextBlock(text=(first_words + " ") * 30),)}
        )
        if section.key == "product_positioning"
        else section
        for section in publication.sections
    )
    publication = publication.model_copy(update={"sections": sections})
    original_heading = _Layout.heading

    def at_page_boundary(
        self: _Layout,
        title: str,
        *,
        key: str,
        number: str = "",
        level: int = 0,
    ) -> None:
        if key == "product_positioning":
            self.y = BOTTOM + 220
        original_heading(self, title, key=key, number=number, level=level)

    monkeypatch.setattr(_Layout, "heading", at_page_boundary)
    reader = PdfReader(io.BytesIO(render_pdf(publication, assets)))
    destination = next(
        item
        for item in reader.outline
        if isinstance(item, Destination) and item.title == "Product positioning"
    )
    page_number = reader.get_destination_page_number(destination)
    assert page_number is not None
    page_text = " ".join(reader.pages[page_number].extract_text().split())
    assert first_words in page_text
