"""Memory repairs keep exact embedded images and TrueType subset bytes."""

from __future__ import annotations

import io
from dataclasses import replace
from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfReader
from pypdf.generic import DictionaryObject, NumberObject, StreamObject
from reportlab.lib.utils import ImageReader  # type: ignore[import-untyped]
from reportlab.pdfbase.ttfonts import TTFont  # type: ignore[import-untyped]
from reportlab.pdfgen.canvas import Canvas  # type: ignore[import-untyped]

from game_market_intel.publication.font_tables import GlyphBytes, bound_glyph_table
from game_market_intel.publication.jpeg_image import SavedJpeg, image_reader
from tools.verification.publication_fixtures import prepared


@pytest.mark.parametrize(
    "font_name", ["GMLText-Regular.ttf", "GMLDisplay-Semibold.ttf"]
)
def test_zero_copy_table_keeps_exact_subset_bytes(font_name: str) -> None:
    font_path = (
        Path(__file__).resolve().parents[2]
        / "src/game_market_intel/publication/fonts"
        / font_name
    )
    font = TTFont("SyntheticSubset", str(font_path))
    points = [ord(char) for char in "Aaéê中文繁體한국어"]
    points = [code for code in points if code in font.face.charToGlyph]
    before = font.face.makeSubset(points)
    original_head = font.face.get_table("head")
    bound_glyph_table(font)
    table = font.face.get_table("glyf")
    assert isinstance(table, GlyphBytes)
    assert table.data is font.face._ttf_data
    assert font.face.get_table("head") == original_head
    assert font.face.makeSubset(points) == before


def test_saved_jpeg_embeds_exact_bytes_without_rgb_decode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, assets = prepared("rich-artwork")
    image = assets.images[0]
    reader = image_reader(image)
    assert isinstance(reader, SavedJpeg)

    def unexpected_decode(self: object) -> bytes:
        raise AssertionError("Saved JPEG must not decode RGB for its cache key.")

    monkeypatch.setattr(ImageReader, "getRGBData", unexpected_decode)
    output = io.BytesIO()
    canvas = Canvas(output, invariant=1)
    canvas.drawImage(reader, 10, 10, 200, 100, mask="auto")
    canvas.drawImage(image_reader(image), 10, 120, 100, 50, mask="auto")
    canvas.showPage()
    canvas.save()
    page = PdfReader(io.BytesIO(output.getvalue())).pages[0]
    resources = page["/Resources"].get_object()
    assert isinstance(resources, DictionaryObject)
    objects = resources["/XObject"].get_object()
    assert isinstance(objects, DictionaryObject)
    assert len(objects) == 1  # Same bytes reuse one image, irrespective of size.
    embedded = next(iter(objects.values())).get_object()
    assert isinstance(embedded, StreamObject)
    assert embedded.get_data() == image.data
    width, height = embedded["/Width"], embedded["/Height"]
    assert isinstance(width, NumberObject) and isinstance(height, NumberObject)
    assert int(width) == image.provenance.width
    assert int(height) == image.provenance.height


def test_image_header_mismatch_rejects_and_legacy_png_keeps_reader() -> None:
    _, assets = prepared("rich-artwork")
    image = assets.images[0]
    wrong = replace(image, provenance=replace(image.provenance, width=1))
    with pytest.raises(ValueError, match="dimensions"):
        image_reader(wrong)
    output = io.BytesIO()
    Image.new("RGB", (32, 24), "navy").save(output, format="PNG")
    legacy = replace(image, data=output.getvalue())
    assert isinstance(image_reader(legacy), ImageReader)
