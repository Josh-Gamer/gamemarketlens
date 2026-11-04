"""Bound per-subset glyph copies for the pinned ReportLab TrueType adapter."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class GlyphBytes:
    data: bytes
    offset: int
    length: int

    def __getitem__(self, selected: slice) -> bytes:
        start, stop, step = selected.indices(self.length)
        # ReportLab requests individual glyph slices. Keep their bytes contract
        # without first duplicating the complete multi-megabyte glyf table.
        return self.data[self.offset + start : self.offset + stop : step]


def bound_glyph_table(font: Any) -> None:
    face = font.face
    original = face.get_table
    position, length = face.get_table_pos("glyf")
    glyphs = GlyphBytes(face._ttf_data, position, length)

    def get_table(tag: str) -> Any:
        return glyphs if tag == "glyf" else original(tag)

    # Per controlled font instance only; never patch the dependency globally.
    # Paired subset-byte tests pin this ReportLab integration behavior.
    face.get_table = get_table
