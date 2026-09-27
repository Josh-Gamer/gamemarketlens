"""Reproduce the original R6 identity exports in a new external directory.

No live services, installed system fonts, or repository asset overwrites are used.
Run from the managed backend environment with --output pointing outside the repo.
"""

import argparse
import hashlib
import json
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont


def generate(root: Path, output: Path) -> None:
    font_path = (
        root / "backend/src/game_market_intel/publication/fonts/GMLDisplay-Semibold.ttf"
    )
    font = TTFont(font_path)
    glyphs = font.getGlyphSet()
    cmap = font.getBestCmap()
    units = font["head"].unitsPerEm
    night = "#101a27"
    cyan = "#9be3df"
    paper = "#f8f8f3"
    marks = {
        "cut-aperture": [
            [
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
        ],
        "focus-frame": [
            [(5, 5), (22, 5), (22, 11), (11, 11), (11, 22), (5, 22)],
            [(26, 5), (43, 5), (43, 22), (37, 22), (37, 11), (26, 11)],
            [(5, 26), (11, 26), (11, 37), (22, 37), (22, 43), (5, 43)],
            [(26, 37), (37, 37), (37, 26), (43, 26), (43, 43), (26, 43)],
            [(24, 16), (32, 24), (24, 32), (16, 24)],
        ],
        "evidence-layers": [
            [(4, 12), (24, 2), (44, 12), (24, 22)],
            [(4, 22), (24, 32), (44, 22), (44, 30), (24, 40), (4, 30)],
            [(4, 36), (24, 46), (44, 36), (44, 42), (24, 52), (4, 42)],
        ],
    }
    # The layer proposal fits the same 48-unit optical square after a vertical scale.
    marks["evidence-layers"] = [
        [(x, y * 0.86) for x, y in shape] for shape in marks["evidence-layers"]
    ]

    def paths(name, color):
        return "".join(
            '<path fill="'
            + color
            + '" d="M'
            + " ".join(f"{x:g} {y:g}" for x, y in shape)
            + 'Z"/>'
            for shape in marks[name]
        )

    def svg(body, width=48, height=48, title="GameMarketLens"):
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" '
            f'viewBox="0 0 {width:g} {height:g}" role="img" '
            f'aria-label="{title}">{body}</svg>\n'
        )

    def write(name, data):
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        assert not path.exists(), path
        content = data.encode("utf-8") if isinstance(data, str) else data
        path.write_bytes(content)
        assert path.read_bytes() == content
        return path

    def word_paths(color, size=25, x=0, y=34):
        result = []
        scale = size / units
        for character in "GameMarketLens":
            name = cmap[ord(character)]
            pen = SVGPathPen(glyphs)
            glyphs[name].draw(pen)
            result.append(
                f'<path fill="{color}" transform="translate({x:g} {y:g}) '
                f'scale({scale:g} {-scale:g})" d="{pen.getCommands()}"/>'
            )
            x += glyphs[name].width * scale - 0.38
        return "".join(result), x

    for name in marks:
        write(
            "directions/" + name + ".svg",
            svg(
                paths(name, cyan), title="GameMarketLens " + name + " original proposal"
            ),
        )
    for label, fg, bg in [
        ("dark", cyan, night),
        ("light", night, paper),
        ("mono", night, None),
        ("reversed", "#ffffff", None),
    ]:
        write("exports/symbol-" + label + ".svg", svg(paths("cut-aperture", fg)))
        text, width = word_paths(
            "#ffffff" if label in ("dark", "reversed") else night, x=62
        )
        write(
            "exports/horizontal-" + label + ".svg",
            svg(paths("cut-aperture", fg) + text, width + 2, 48),
        )
        text, width = word_paths(
            "#ffffff" if label in ("dark", "reversed") else night, x=0
        )
        write("exports/wordmark-" + label + ".svg", svg(text, width + 2, 48))
        text, width = word_paths(
            "#ffffff" if label in ("dark", "reversed") else night, size=21, x=0, y=99
        )
        write(
            "exports/compact-" + label + ".svg",
            svg(
                '<g transform="translate(58 0) scale(1.25)">'
                + paths("cut-aperture", fg)
                + "</g>"
                + text,
                max(width, 178),
                110,
            ),
        )
    write(
        "brand-master.svg",
        svg(paths("cut-aperture", cyan), title="GameMarketLens cut-aperture master"),
    )
    write("exports/micro-mark.svg", svg(paths("cut-aperture", cyan)))
    write(
        "exports/favicon.svg",
        svg(
            '<path fill="'
            + night
            + '" d="M0 0H48V48H0Z"/>'
            + paths("cut-aperture", cyan)
        ),
    )

    def mark_image(
        size, name="cut-aperture", background=night, foreground=cyan, safe=False
    ):
        scale = 4
        img = Image.new("RGBA", (size * scale, size * scale), background)
        draw = ImageDraw.Draw(img)
        inset = 0.23 if safe else 0.09
        span = size * scale * (1 - 2 * inset)
        origin = size * scale * inset
        for shape in marks[name]:
            draw.polygon(
                [(origin + x / 48 * span, origin + y / 48 * span) for x, y in shape],
                fill=foreground,
            )
        return img.resize((size, size), Image.Resampling.LANCZOS)

    def png(name, img):
        from io import BytesIO

        buffer = BytesIO()
        img.save(buffer, format="PNG")
        return write(name, buffer.getvalue())

    for size in (16, 32):
        png(f"exports/favicon-{size}.png", mark_image(size))
    for size in (16, 32, 48, 128):
        png(f"exports/extension-{size}.png", mark_image(size))
    for size in (192, 512):
        png(f"exports/app-{size}.png", mark_image(size))
    png("exports/apple-touch-icon.png", mark_image(180))
    png("exports/maskable-512.png", mark_image(512, safe=True))
    from io import BytesIO

    ico = BytesIO()
    mark_image(256).save(ico, format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])
    write("exports/favicon.ico", ico.getvalue())

    def font_at(size):
        return ImageFont.truetype(str(font_path), size)

    og = Image.new("RGB", (1200, 630), night)
    draw = ImageDraw.Draw(og)
    draw.line((64, 94, 1136, 94), fill="#344a59", width=1)
    logo = mark_image(60)
    og.paste(logo, (64, 138), logo)
    draw.text((143, 148), "GameMarketLens", font=font_at(34), fill=paper)
    draw.text((64, 267), "Know the game.", font=font_at(70), fill=paper)
    draw.text((64, 353), "Trace the evidence.", font=font_at(70), fill=cyan)
    draw.text(
        (68, 527),
        "Evidence-backed game market intelligence",
        font=font_at(23),
        fill="#a9bfcc",
    )
    for offset in range(3):
        draw.line(
            (947 + offset * 30, 213, 1073 + offset * 30, 87), fill="#2b4857", width=2
        )
    png("exports/opengraph.png", og)
    board = Image.new("RGB", (1500, 1060), paper)
    draw = ImageDraw.Draw(board)
    draw.text(
        (54, 34), "GameMarketLens / Identity studies", font=font_at(36), fill=night
    )
    draw.text(
        (56, 88),
        "Original vectors. Three distinct directions. "
        "Recommendation, not author aesthetic approval.",
        font=font_at(19),
        fill="#526571",
    )
    labels = [
        (
            "cut-aperture",
            "01  CUT APERTURE",
            "Recommended",
            "Open G / clipped frame / strong micro silhouette",
        ),
        (
            "focus-frame",
            "02  FOCUS FRAME",
            "Alternative",
            "Four corners / centered lens / symmetric weight",
        ),
        (
            "evidence-layers",
            "03  EVIDENCE LAYERS",
            "Alternative",
            "Stacked source planes / directional rhythm",
        ),
    ]
    for i, (key, title, caption, description) in enumerate(labels):
        x = 54 + i * 482
        draw.rectangle((x, 145, x + 445, 920), fill="white", outline="#ced6d8", width=1)
        draw.text((x + 24, 166), title, font=font_at(21), fill=night)
        draw.text((x + 24, 204), caption, font=font_at(16), fill="#086a71")
        draw.rectangle((x + 24, 252, x + 421, 491), fill=night)
        logo = mark_image(170, key)
        board.paste(logo, (x + 138, 285), logo)
        light = mark_image(142, key, background="white", foreground=night)
        board.paste(light, (x + 70, 527), light)
        mono = mark_image(100, key, background="white", foreground="#000000")
        board.paste(mono, (x + 265, 548), mono)
        draw.text(
            (x + 24, 694),
            "MICRO / 16     24     32     48",
            font=font_at(15),
            fill="#526571",
        )
        at = x + 24
        for size in (16, 24, 32, 48):
            icon = mark_image(size, key)
            board.paste(icon, (at, 735 + (48 - size) // 2), icon)
            at += 90
        # Hand-wrap proposal notes, not scaled screenshot text.
        words = description.split(" / ")
        for n, word in enumerate(words):
            draw.text((x + 24, 822 + n * 24), word, font=font_at(15), fill="#526571")
    draw.text(
        (56, 966),
        "Recommended: Cut Aperture — compact G recognition, "
        "stable negative space, one-color reproduction.",
        font=font_at(20),
        fill=night,
    )
    draw.text(
        (56, 1004),
        "Focus Frame is balanced but more generic. "
        "Evidence Layers is descriptive but loses separation at 16 px.",
        font=font_at(18),
        fill="#526571",
    )
    png("comparison-board.png", board)
    records = []
    for path in sorted(output.rglob("*")):
        if path.is_file():
            records.append(
                {
                    "file": path.relative_to(output).as_posix(),
                    "bytes": path.stat().st_size,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            )
    write(
        "asset-inventory.json",
        json.dumps(
            {
                "brand": "GameMarketLens",
                "revision": "r6-cut-aperture-v1",
                "source": (
                    "Original geometric paths; wordmark outlines from "
                    "repository OFL GMLDisplay font"
                ),
                "files": records,
            },
            indent=2,
        )
        + "\n",
    )
    print(
        f"Generated {len(records)} brand assets and their SHA-256 inventory in {output}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    output = args.output.expanduser().resolve()
    if output == root or root in output.parents:
        parser.error("Output must be outside the repository.")
    if output.exists():
        parser.error(
            "Output must be a new directory; existing files are never replaced."
        )
    output.mkdir(parents=True)
    generate(root, output)


if __name__ == "__main__":
    main()
