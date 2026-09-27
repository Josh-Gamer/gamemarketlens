"""Original website game-world motifs, drawn as bounded print-safe vectors.

Coordinates derive from the repository's world-map-night.svg. Fixed geometry
needs no SVG parser, image fetch, embedded bitmap, transparency or new font.
"""

from __future__ import annotations

from typing import Any

from reportlab.lib.colors import HexColor  # type: ignore[import-untyped]


def world_map(
    canvas: Any,
    x: float,
    top: float,
    scale: float,
    *,
    ink: str,
    accent: str,
) -> None:
    canvas.saveState()
    canvas.translate(x, top)
    canvas.scale(scale, -scale)
    canvas.setStrokeColor(HexColor(ink))
    canvas.setFillColor(HexColor(accent))
    canvas.setLineWidth(1.3)
    canvas.setLineJoin(1)

    def path(points: tuple[tuple[float, float], ...], *, fill: bool = False) -> None:
        shape = canvas.beginPath()
        shape.moveTo(*points[0])
        for point in points[1:]:
            shape.lineTo(*point)
        canvas.drawPath(shape, stroke=not fill, fill=fill)

    for px, py, half, depth in (
        (470, 116, 96, 44),
        (648, 344, 82, 38),
        (388, 489, 70, 34),
    ):
        rise = half * 0.575
        path(
            (
                (px, py),
                (px + half, py - rise),
                (px + 2 * half, py),
                (px + 2 * half, py + depth),
                (px + half, py + rise + depth),
                (px, py + depth),
                (px, py),
                (px + half, py + rise),
                (px + 2 * half, py),
            )
        )
        path(((px + half, py + rise), (px + half, py + rise + depth)))
        inset = half * 0.38
        path(
            (
                (px + inset, py),
                (px + half, py - rise * 0.62),
                (px + 2 * half - inset, py),
                (px + half, py + rise * 0.62),
                (px + inset, py),
            )
        )
    for px, py, size in ((343, 143, 10), (711, 91, 6)):
        path(
            (
                (px - size * 1.5, py - size / 2),
                (px - size / 2, py - size / 2),
                (px - size / 2, py - size * 1.5),
                (px + size / 2, py - size * 1.5),
                (px + size / 2, py - size / 2),
                (px + size * 1.5, py - size / 2),
                (px + size * 1.5, py + size / 2),
                (px + size / 2, py + size / 2),
                (px + size / 2, py + size * 1.5),
                (px - size / 2, py + size * 1.5),
                (px - size / 2, py + size / 2),
                (px - size * 1.5, py + size / 2),
                (px - size * 1.5, py - size / 2),
            )
        )
    canvas.circle(576, 306, 9, stroke=1, fill=0)
    canvas.circle(680, 514, 6, stroke=1, fill=0)
    path(((594, 386), (601, 379), (608, 386), (601, 393), (594, 386)))
    canvas.setDash(4, 9)
    for points in (
        ((566, 215), (566, 252), (526, 275), (568, 301)),
        ((585, 306), (632, 306), (693, 341)),
        ((576, 315), (576, 379), (458, 447)),
        ((528, 506), (586, 540), (674, 516)),
        ((686, 510), (730, 485), (730, 429)),
        ((470, 118), (416, 87), (416, 0)),
        ((458, 563), (458, 607), (400, 640)),
    ):
        path(points)
    canvas.setDash()
    path(((570, 306), (576, 297), (582, 306), (576, 315), (570, 306)), fill=True)
    for px, py in ((628, 234), (638, 244), (628, 254), (322, 542), (332, 552)):
        canvas.rect(px, py, 5, 5, fill=1, stroke=0)
    canvas.restoreState()


def page_margins(canvas: Any, width: float, height: float, margin: float) -> None:
    """Clip decoration to the outer margins, leaving all text furniture clear."""
    canvas.saveState()
    clip = canvas.beginPath()
    clip.rect(0, 52, margin - 10, height - 106)
    clip.rect(width - margin + 10, 52, margin - 10, height - 106)
    canvas.clipPath(clip, stroke=0, fill=0)
    world_map(canvas, -276, height - 32, 0.55, ink="#DFEAE7", accent="#EEE3D6")
    world_map(canvas, width - 344, height - 205, 0.55, ink="#DFEAE7", accent="#EEE3D6")
    canvas.restoreState()
