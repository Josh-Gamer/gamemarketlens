"""Reproduce the approved 600-weight wordmark and GML exports offline.

The original R6 generator remains the historical v1 reproducibility owner.
This generator writes only to a new external directory; installation is explicit.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.qu2cuPen import Qu2CuPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

SOURCE_SHA256 = "65dbcedb6596a41c30869729eb31cb57d1f5edfe365684314bba8a1994eaa4cb"
G = (
    "M14 3H34L45 14V18H36L31 12H17L12 17V31L17 36H31L36 31V29"
    "H24V21H45V34L34 45H14L3 34V14Z"
)
GML = (
    G
    + "M58 45V3H67L84 21L101 3H110V45H101V17L84 35L67 17V45ZM120 3H129V36H155V45H120V3Z"
)


def generate(root: Path, output: Path) -> None:
    source = root / "frontend/brand/sources/PlusJakartaSans-SemiBold.ttf"
    assert hashlib.sha256(source.read_bytes()).hexdigest() == SOURCE_SHA256
    font = TTFont(source)
    units = font["head"].unitsPerEm
    assert units == 1000
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    shaping = ImageFont.truetype(str(source), units)
    word = "GameMarketLens"
    bounds = BoundsPen(glyphs)
    for char in word:
        glyphs[cmap[ord(char)]].draw(bounds)
    assert bounds.bounds is not None
    _, bottom, _, top = bounds.bounds
    # Center the visible outlines, rather than the font em box.
    baseline = 500 + (top + bottom) / 2
    pen = SVGPathPen(
        glyphs, ntos=lambda n: f"{n:.3f}".rstrip("0").rstrip(".") if n else "0"
    )
    adjustments = {"eM": -12, "tL": -10}
    cumulative = 0
    for index, char in enumerate(word):
        if index:
            cumulative += adjustments.get(word[index - 1 : index + 1], 0)
        x = shaping.getlength(word[: index + 1]) - shaping.getlength(char) + cumulative
        glyphs[cmap[ord(char)]].draw(TransformPen(pen, (1, 0, 0, -1, x, baseline)))
    width = shaping.getlength(word) + cumulative
    outline = pen.getCommands()

    def svg(body: str, w: float, h: float) -> str:
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" '
            f'viewBox="0 0 {w:g} {h:g}" role="img" '
            f'aria-label="GameMarketLens">{body}</svg>\n'
        )

    def write(name: str, value: str) -> None:
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        assert not path.exists()
        path.write_text(value, encoding="utf-8", newline="\n")
        assert path.read_text(encoding="utf-8") == value

    for mode, color, mark in [
        ("dark", "#f1f6f4", "#9be3df"),
        ("light", "#101a27", "#101a27"),
        ("mono", "#101a27", "#101a27"),
        ("reversed", "#ffffff", "#ffffff"),
    ]:
        word_path = f'<path fill="{color}" d="{outline}"/>'
        write(f"exports/wordmark-{mode}.svg", svg(word_path, width, 1000))
        scaled = f'<g transform="translate(62 10.5) scale(.027)">{word_path}</g>'
        write(
            f"exports/horizontal-{mode}.svg",
            svg(f'<path fill="{mark}" d="{G}"/>' + scaled, 64 + width * 0.027, 48),
        )
        write(
            f"exports/compact-{mode}.svg",
            svg(f'<path fill="{mark}" d="{GML}"/>', 158, 48),
        )
    write(
        "web-wordmark.svg",
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {width:g} 1000"><path fill="#f1f6f4" d="{outline}"/></svg>\n',
    )

    recording = RecordingPen()
    parse_path(outline, Qu2CuPen(recording, max_err=0.001, all_cubic=True))
    rows = []
    for operation, values in recording.value:
        assert operation in {"moveTo", "lineTo", "curveTo", "closePath"}
        flat = tuple(round(n, 4) for point in values for n in point)
        rows.append(f"    ({operation!r}, {flat!r}),")
    module = (
        '''"""Generated fixed GameMarketLens wordmark; no runtime font or SVG parsing.

Plus Jakarta Sans 600, OFL-1.1. Source and reproduction: frontend/brand/README.md.
Only these constant paths are drawn. Hidden text preserves the brand's PDF search.
"""
from typing import Any

from reportlab.lib.colors import HexColor  # type: ignore[import-untyped]

WIDTH = '''
        + str(width)
        + """
COMMANDS = (
"""
        + "\n".join(rows)
        + """
)


def draw_wordmark(canvas: Any, x: float, y: float, height: float, color: str) -> None:
    canvas.saveState()
    canvas.translate(x, y + height)
    canvas.scale(height / 1000, -height / 1000)
    path = canvas.beginPath()
    for operation, coordinates in COMMANDS:
        if operation == "moveTo":
            path.moveTo(*coordinates)
        elif operation == "lineTo":
            path.lineTo(*coordinates)
        elif operation == "curveTo":
            path.curveTo(*coordinates)
        else:
            path.close()
    canvas.setFillColor(HexColor(color))
    canvas.drawPath(path, stroke=0, fill=1)
    canvas.restoreState()
    text = canvas.beginText(x, y + height * .22)
    text.setFont("GMLDisplay", height)
    text.setTextRenderMode(3)
    text.textOut("GameMarketLens")
    text.setTextRenderMode(0)
    canvas.drawText(text)
"""
    )
    formatted = subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "format",
            "--stdin-filename",
            "wordmark.py",
            "-",
        ],
        input=module,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        cwd=root / "backend",
    ).stdout
    write("wordmark.py", formatted)
    night, paper, cyan = "#101a27", "#f8f8f3", "#9be3df"
    og = Image.new("RGB", (1200, 630), night)
    draw = ImageDraw.Draw(og)
    body = (
        root / "backend/src/game_market_intel/publication/fonts/GMLDisplay-Semibold.ttf"
    )
    draw.line((64, 94, 1136, 94), fill="#344a59", width=1)
    points = [
        (14, 3),
        (34, 3),
        (45, 14),
        (45, 18),
        (36, 18),
        (31, 12),
        (17, 12),
        (12, 17),
        (12, 31),
        (17, 36),
        (31, 36),
        (36, 31),
        (36, 29),
        (24, 29),
        (24, 21),
        (45, 21),
        (45, 34),
        (34, 45),
        (14, 45),
        (3, 34),
        (3, 14),
    ]
    draw.polygon([(64 + px * 1.25, 138 + py * 1.25) for px, py in points], fill=cyan)
    brand_font = ImageFont.truetype(str(source), 34)
    cumulative = 0
    for index, char in enumerate(word):
        if index:
            cumulative += adjustments.get(word[index - 1 : index + 1], 0) * 34 / 1000
        x = (
            brand_font.getlength(word[: index + 1])
            - brand_font.getlength(char)
            + cumulative
        )
        draw.text(
            (143 + x, 168 + (top + bottom) * 34 / 2000),
            char,
            font=brand_font,
            fill=paper,
            anchor="ls",
        )
    for y, text, color in [
        (267, "Know the game.", paper),
        (353, "Trace the evidence.", cyan),
    ]:
        draw.text((64, y), text, font=ImageFont.truetype(str(body), 70), fill=color)
    draw.text(
        (68, 527),
        "Evidence-backed game market intelligence",
        font=ImageFont.truetype(str(body), 23),
        fill="#a9bfcc",
    )
    for offset in range(3):
        draw.line(
            (947 + offset * 30, 213, 1073 + offset * 30, 87), fill="#2b4857", width=2
        )
    og.save(output / "exports/opengraph.png", format="PNG")
    records = [
        {
            "file": p.relative_to(output).as_posix(),
            "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
        }
        for p in sorted(output.rglob("*"))
        if p.is_file()
    ]
    write(
        "identity-inventory.json",
        json.dumps(
            {
                "revision": "r6-identity-preferences-v2",
                "font_sha256": SOURCE_SHA256,
                "pair_adjustments": adjustments,
                "width": width,
                "visible_center_y": 500,
                "outline_baseline": baseline,
                "files": records,
            },
            indent=2,
        )
        + "\n",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    output = args.output.resolve()
    assert (
        output.is_absolute() and not output.is_relative_to(root) and not output.exists()
    )
    output.mkdir(parents=True)
    generate(root, output)


if __name__ == "__main__":
    main()
