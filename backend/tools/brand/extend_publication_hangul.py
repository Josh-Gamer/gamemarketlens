"""Offline, pinned-source rebuild of the publication font's Hangul extension."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

SOURCE = "990c807e79c25662a5a9ecf7f971baeb2bf2eab9a559e5ecf15cdfdb8561d21f"
BASELINES = {
    "ae0fcd4f77088a9ef42b681fd6730bbf165ab28ec38a4cbd08139425ff957239",
    "a48982e8dfae297a9d2185641ff7d5f80096aee4ea1a974636e8ecbe3a819fb6",
}
RESULT = "a48982e8dfae297a9d2185641ff7d5f80096aee4ea1a974636e8ecbe3a819fb6"


def build(source: Path, baseline: Path, output: Path) -> None:
    if hashlib.sha256(source.read_bytes()).hexdigest() != SOURCE:
        raise ValueError("Font source does not match the pinned upstream asset.")
    if hashlib.sha256(baseline.read_bytes()).hexdigest() not in BASELINES:
        raise ValueError("Font baseline is not an approved derivative.")
    previous = TTFont(baseline)
    font = TTFont(source)
    old_cmap, source_cmap = previous.getBestCmap(), font.getBestCmap()
    kept = set(old_cmap)
    modern = set(range(0xAC00, 0xD7A4))
    if not kept <= source_cmap.keys() or not modern <= source_cmap.keys():
        raise ValueError("Font source lacks the required repertoire.")
    kept.update(
        code
        for code in source_cmap
        if 0x1100 <= code <= 0x11FF
        or 0x3130 <= code <= 0x318F
        or 0xA960 <= code <= 0xA97F
        or 0xAC00 <= code <= 0xD7FF
    )
    options = subset.Options()
    options.name_IDs = ["*"]
    options.name_legacy = True
    options.name_languages = ["*"]
    # The PDF renderer uses cmap glyphs, not alternate regional shaping tables.
    options.layout_features = []
    selected = subset.Subsetter(options=options)
    selected.populate(unicodes=kept)
    selected.subset(font)
    font = instantiateVariableFont(font, {"wght": 400}, inplace=True)
    names = {
        1: "GMLText",
        2: "Regular",
        3: "GMLText-Regular-2.004-hangul-v2",
        4: "GMLText Regular",
        6: "GMLText-Regular",
        16: "GMLText",
        17: "Regular",
    }
    for record in font["name"].names:
        if record.nameID in names:
            record.string = names[record.nameID].encode(record.getEncoding())
    new_cmap = font.getBestCmap()
    if not kept <= new_cmap.keys() or any(
        previous["hmtx"][glyph] != font["hmtx"][new_cmap[code]]
        for code, glyph in old_cmap.items()
    ):
        raise ValueError("Font rebuild changed a retained glyph metric.")
    font.recalcTimestamp = False
    font["head"].modified = previous["head"].modified
    font.save(output)
    if hashlib.sha256(output.read_bytes()).hexdigest() != RESULT:
        raise ValueError("Font rebuild differs from the accepted output.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.source, args.baseline, args.output)
