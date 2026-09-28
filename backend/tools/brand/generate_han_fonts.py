"""Reproduce the manifest's bounded Han subsets from two verified OFL sources.

No download, installation or repository overwrite. This manifest fixes the glyph
allocation, so wording changes do not silently reshuffle all font chunks.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

DIGESTS = {
    "Regular": "e2bc8a2e7f37474b774fff8db758681ece40bb6947a90d571bce9dd60671a8e4",
    "Medium": "a94e558a2fe972bee4f46bce0843abff37063fd68c33f1e7d9058f6f09432b01",
}


def make_font(source: Path, style: str, codepoints: list[int]) -> bytes:
    font = TTFont(source, recalcTimestamp=False)
    options = subset.Options()
    options.name_IDs = ["*"]
    options.name_legacy = True
    options.name_languages = ["*"]
    options.recalc_timestamp = False
    selected = subset.Subsetter(options=options)
    selected.populate(unicodes=codepoints)
    selected.subset(font)
    names = {
        1: "GML Han",
        2: style,
        3: f"GMLHan-{style}-2.005-UI2",
        4: f"GML Han {style}",
        6: f"GMLHan-{style}",
        16: "GML Han",
        17: style,
    }
    for record in font["name"].names:
        if record.nameID in names:
            record.string = names[record.nameID].encode(record.getEncoding())
    font["CFF "].cff.fontNames = [f"GMLHan-{style}"]
    top = font["CFF "].cff.topDictIndex[0]
    top.FamilyName = "GML Han"
    top.FullName = f"GML Han {style}"
    font.flavor = "woff"
    stream = io.BytesIO()
    font.save(stream)
    return stream.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    destination = args.output.resolve()
    assert not destination.is_relative_to(root) and not destination.exists()
    sources = {
        style: args.sources / f"SourceHanSansCN-{style}.otf" for style in DIGESTS
    }
    for style, path in sources.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == DIGESTS[style]
    manifest = json.loads(
        (root / "frontend/src/assets/fonts/han/font-manifest.json").read_text(
            encoding="utf-8"
        )
    )
    destination.mkdir(parents=True)
    coverage = set()
    for item in manifest["files"]:
        style = "Regular" if item["weight"] == 400 else "Medium"
        assert all(point > 127 for point in item["codepoints"])
        data = make_font(sources[style], style, item["codepoints"])
        assert len(data) == item["bytes"] <= 65536
        assert hashlib.sha256(data).hexdigest() == item["sha256"]
        (destination / item["file"]).write_bytes(data)
        coverage.update(item["codepoints"])
    catalog = json.loads(
        (root / "frontend/src/i18n/zh-CN.json").read_text(encoding="utf-8")
    )
    required = {ord(c) for text in catalog.values() for c in text if ord(c) >= 0x2E80}
    assert required <= coverage
    print(
        f"{len(manifest['files'])} identical fonts; {len(coverage)} characters; "
        "all interface Han covered"
    )


if __name__ == "__main__":
    main()
