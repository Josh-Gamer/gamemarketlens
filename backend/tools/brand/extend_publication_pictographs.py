"""Extend the pinned reader font with standalone monochrome emoji outlines."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

BASE_SHA256 = "a48982e8dfae297a9d2185641ff7d5f80096aee4ea1a974636e8ecbe3a819fb6"
EMOJI_SHA256 = "de6c18832938afc99caf132b39d6a30a19bac7f2e812e28db2535b4608d27551"


def build(baseline: Path, source: Path, output: Path) -> None:
    for path, expected in ((baseline, BASE_SHA256), (source, EMOJI_SHA256)):
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Publication font input differs from the pinned source.")
    with TTFont(baseline, recalcTimestamp=False) as font, TTFont(source) as emoji:
        existing = font.getBestCmap()
        symbols = emoji.getGlyphSet(location={"wght": 400})
        scale = font["head"].unitsPerEm / emoji["head"].unitsPerEm
        additions = {}
        for code, name in sorted(emoji.getBestCmap().items()):
            # This renderer uses individual outlines. Skin-tone modifiers require
            # sequence shaping, so do not present them as independent pictographs.
            if (
                code in existing
                or not 0x1F300 <= code <= 0x1FAFF
                or 0x1F3FB <= code <= 0x1F3FF
            ):
                continue
            outline = DecomposingRecordingPen(symbols)
            symbols[name].draw(outline)
            pen = TTGlyphPen(None)
            outline.replay(TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
            glyph = pen.glyph()
            if not glyph.numberOfContours:
                continue
            key = f"pictograph{code:X}"
            glyph.recalcBounds(font["glyf"])
            font["glyf"][key] = glyph
            width = round(symbols[name].width * scale)
            font["hmtx"].metrics[key] = (width, glyph.xMin)
            font["vmtx"].metrics[key] = (font["head"].unitsPerEm, 0)
            additions[code] = key
        # In this monochrome edition both presentation selectors retain their
        # Unicode identity in ToUnicode without adding a mark or advance.
        selector = "presentationSelector"
        font["glyf"][selector] = TTGlyphPen(None).glyph()
        font["hmtx"].metrics[selector] = (0, 0)
        font["vmtx"].metrics[selector] = (0, 0)
        for table in font["cmap"].tables:
            if table.isUnicode() and table.format in (4, 12):
                table.cmap.update({0xFE0E: selector, 0xFE0F: selector})
                if table.format == 12:
                    table.cmap.update(additions)
        if not {0x1F44D, 0x1F44E} <= additions.keys():
            raise ValueError("Required feedback pictographs are missing.")
        for record in font["name"].names:
            if record.nameID == 0:
                value = (
                    record.toUnicode() + "; Emoji outlines Copyright 2013 Google LLC"
                )
            elif record.nameID == 3:
                value = "GMLText-Regular-2.004-pictographs-v4"
            else:
                continue
            record.string = value.encode(record.getEncoding())
        font.save(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("baseline", "source", "output"):
        parser.add_argument(option, type=Path)
    args = parser.parse_args()
    build(args.baseline, args.source, args.output)
