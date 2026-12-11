"""One vector/text A4 editorial renderer. Input contains no HTML or remote fetches."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from typing import Any
from unicodedata import east_asian_width

from PIL import Image
from reportlab.lib.colors import HexColor  # type: ignore[import-untyped]
from reportlab.lib.utils import ImageReader  # type: ignore[import-untyped]
from reportlab.pdfbase import pdfmetrics  # type: ignore[import-untyped]
from reportlab.pdfgen.canvas import Canvas  # type: ignore[import-untyped]

from game_market_intel.publication import appendix_facts, coverage_groups
from game_market_intel.publication.assets import AssetBundle, SafeImage
from game_market_intel.publication.audience_layout import evidence as audience_evidence
from game_market_intel.publication.audience_layout import language_sources
from game_market_intel.publication.audience_layout import section as audience_section
from game_market_intel.publication.commercial import (
    AUDIENCE_CHAPTER,
    COMMERCIAL_CHAPTER,
)
from game_market_intel.publication.commercial_layout import (
    evidence as commercial_evidence,
)
from game_market_intel.publication.commercial_layout import (
    evidence_rows as commercial_rows,
)
from game_market_intel.publication.commercial_layout import (
    section as commercial_section,
)
from game_market_intel.publication.copy import publication_text
from game_market_intel.publication.dates import reader_timestamp
from game_market_intel.publication.font_tables import bound_glyph_table
from game_market_intel.publication.image_copy import image_status
from game_market_intel.publication.image_layout import BodyImageSlot, body_image
from game_market_intel.publication.jpeg_image import image_reader
from game_market_intel.publication.model import (
    MAX_PAGES,
    MAX_PDF_BYTES,
    Metric,
    Publication,
    PublicationLimit,
    PublicationSection,
    TextBlock,
)
from game_market_intel.publication.news import evidence as news_evidence
from game_market_intel.publication.news import section as news_section
from game_market_intel.publication.play_layout import section as play_section
from game_market_intel.publication.reader import critic_metric_text
from game_market_intel.publication.reading_notes import label as reading_label
from game_market_intel.publication.strategy import evidence as strategy_evidence
from game_market_intel.publication.strategy import section as strategy_section
from game_market_intel.publication.translation import translation_label
from game_market_intel.publication.unicode_font import PublicationFont
from game_market_intel.publication.wordmark import draw_wordmark
from game_market_intel.publication.world_pattern import page_margins, world_map
from game_market_intel.research_reports.joint_contract import NO_SECTION_CLAIMS

ROOT = Path(__file__).parent
TOKENS = json.loads((ROOT / "brand-tokens.json").read_text(encoding="utf-8"))
W, H = 595.2756, 841.8898
M, BOTTOM, TOP = 42.0, 57.0, H - 66.0
WIDTH = W - 2 * M


def _fonts() -> str:
    manifest = json.loads((ROOT / "fonts/manifest.json").read_text(encoding="utf-8"))
    for record, name in zip(manifest["fonts"], ("GMLText", "GMLDisplay"), strict=True):
        path = ROOT / "fonts" / record["file"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
            raise ValueError("Controlled PDF font integrity failed.")
        if name not in pdfmetrics.getRegisteredFontNames():
            font = PublicationFont(name, str(path))
            bound_glyph_table(font)
            pdfmetrics.registerFont(font)
    return str(manifest["font_version"])


def font_covers(text: str, name: str = "GMLText") -> bool:
    glyphs = pdfmetrics.getFont(name).face.charToGlyph
    return all(c.isspace() or ord(c) in glyphs for c in text)


def _font(text: str, display: bool = False) -> str:
    if display and font_covers(text, "GMLDisplay"):
        return "GMLDisplay"
    name = "GMLText"
    if not font_covers(text, name):
        raise ValueError(
            "This report contains a character outside the embedded font repertoire."
        )
    return name


def _lines(text: str, width: float, size: float, display: bool = False) -> list[str]:
    font = _font(text, display)
    widths: dict[str, float] = {}
    result: list[str] = []
    # Bound each line incrementally; CJK and overlong unbroken URLs wrap as text.
    for paragraph in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        current = ""
        used = 0.0
        for char in paragraph:
            if char not in widths:
                widths[char] = float(pdfmetrics.stringWidth(char, font, size))
            cw = widths[char]
            if used + cw > width and current:
                # Choose the latest legal boundary, including CJK before a
                # Latin word. Keep closing punctuation with preceding text.
                candidate = current + char
                cut = len(current)
                for boundary in range(len(current), 0, -1):
                    left, right = candidate[boundary - 1], candidate[boundary]
                    if (
                        right in "，。！？；：、）》」』】〕〉”’)]}"
                        or left in "（《「『【〔〈“‘([{"
                    ):
                        continue
                    if (
                        left.isspace()
                        or right.isspace()
                        or any(
                            east_asian_width(value) in {"W", "F"}
                            for value in (left, right)
                        )
                    ):
                        cut = boundary
                        break
                result.append(candidate[:cut].rstrip())
                current = candidate[cut:].lstrip()
                used = float(pdfmetrics.stringWidth(current, font, size))
            else:
                current += char
                used += cw
        result.append(current.rstrip())
    return result


def _reading_groups(
    publication: Publication, blocks: tuple[TextBlock, ...]
) -> tuple[tuple[TextBlock, ...], ...]:
    """Consolidate exact repeated product copy, retaining every original mapping."""
    claims = {row.key: row for row in publication.claims}
    facts = {row.key: row for row in publication.facts}
    groups: list[list[TextBlock]] = []
    matches: dict[tuple[str, str, str, bool], int] = {}
    for block in blocks:
        owned = [claims[key] for key in block.references if key in claims]
        key = None
        if (
            not block.supporting_detail
            and block.url is None
            and len(owned) == 1
            and owned[0].classification == "observation"
            and len(owned[0].facts) == 1
        ):
            fact = facts[owned[0].facts[0]]
            if fact.qualifications in {
                "metadata_text",
                "store_text",
            } and not fact.locator.startswith("/edition_base/"):
                key = (
                    fact.text,
                    block.text,
                    block.label,
                    block.original_reference is not None,
                )
        if key is not None and key in matches:
            groups[matches[key]].append(block)
        else:
            if key is not None:
                matches[key] = len(groups)
            groups.append([block])
    return tuple(tuple(group) for group in groups)


class _Layout:
    def __init__(
        self, publication: Publication, assets: AssetBundle, theme: str
    ) -> None:
        self.p, self.assets = publication, assets
        self.image_status = image_status(publication.report_language, assets.status)
        self.font_version = _fonts()
        if theme not in TOKENS["themes"]:
            raise ValueError("Unknown controlled PDF theme.")
        self.accent = TOKENS["themes"][theme]
        self.out = io.BytesIO()
        self.canvas: Any = Canvas(
            self.out, pagesize=(W, H), pageCompression=1, invariant=1
        )
        self.canvas.setTitle(publication.title + " | GameMarketLens")
        self.canvas.setAuthor("GameMarketLens")
        self.canvas.setSubject(
            "Derived saved joint research / "
            + publication.coverage
            + "; research "
            + publication.generated_at
            + "; exported "
            + publication.exported_at
        )
        self.canvas.setCreator(
            "GameMarketLens / "
            + publication.template_version
            + " / "
            + self.font_version
        )
        self.page = 0
        self.y = TOP
        # Canonical ordering is independent of consolidated reading blocks.
        self.citations = {
            **{s.key: f"S{i:02d}" for i, s in enumerate(publication.sources, 1)},
            **{f.key: f"F{i:02d}" for i, f in enumerate(publication.facts, 1)},
            **{c.key: f"C{i:02d}" for i, c in enumerate(publication.claims, 1)},
        }
        self.strategy_citations = {
            row.evidence_id: str(index)
            for index, row in enumerate(
                publication.strategy.evidence if publication.strategy else (), 1
            )
        }
        self.anchors: set[str] = set()
        # Record the first printed body passage for evidence without an owning claim.
        self.cited_chapters: dict[str, str | None] = {
            fact.key: None for fact in publication.facts if not fact.claims
        }

    def copy(self, english: str, **values: str) -> str:
        return publication_text(self.p.report_language, english, **values)

    def color(self, value: str) -> None:
        self.canvas.setFillColor(HexColor(value))

    def brand_mark(self, x: float, y: float, size: float, color: str) -> None:
        # Exact 48-unit cut-aperture master, translated from SVG's downward Y axis.
        points = (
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
        )
        path = self.canvas.beginPath()
        for i, (px, py) in enumerate(points):
            method = path.moveTo if i == 0 else path.lineTo
            method(x + px * size / 48, y + (48 - py) * size / 48)
        path.close()
        self.color(color)
        self.canvas.drawPath(path, fill=1, stroke=0)

    def rect(self, x: float, y: float, w: float, h: float, color: str) -> None:
        self.color(color)
        self.canvas.rect(x, y, w, h, fill=1, stroke=0)

    def line(
        self,
        text: str,
        x: float,
        y: float,
        size: float = 11,
        color: str = "#172D3D",
        display: bool = False,
        url: str | None = None,
        destination: str | None = None,
    ) -> None:
        font = _font(text, display)
        self.color(color)
        self.canvas.setFont(font, size)
        self.canvas.drawString(x, y, text)
        box = (x, y - 2, x + pdfmetrics.stringWidth(text, font, size), y + size)
        if url:
            self.canvas.linkURL(url, box, relative=0, thickness=0)
        if destination:
            self.canvas.linkRect("", destination, box, relative=0, thickness=0)

    def anchor(self, key: str, title: str | None = None, level: int = 0) -> None:
        if key in self.anchors:
            return
        self.canvas.bookmarkPage(key, fit="XYZ", left=0, top=self.y + 15, zoom=0)
        self.anchors.add(key)
        if title:
            self.canvas.addOutlineEntry(title, key, level=level, closed=False)

    def new_page(self, *, cover: bool = False) -> None:
        if self.page:
            self.canvas.showPage()
        self.page += 1
        if self.page > MAX_PAGES:
            raise PublicationLimit()
        self.rect(0, 0, W, H, "#FFFFFF")
        page_margins(self.canvas, W, H, M)
        self.y = TOP
        if not cover:
            self.rect(0, H - 4, W, 4, "#10202F")
            self.rect(M, H - 4, 62, 4, self.accent)
            self.brand_mark(M, H - 35, 20, TOKENS["accent"])
            draw_wordmark(self.canvas, M + 27, H - 30.5, 11, "#10202F")
            self.line(self.copy("JOINT RESEARCH"), W - 137, H - 31, 8.5, "#536A79")
            self.rect(M, H - 44, WIDTH, 0.6, "#CFDEE4")
        self.rect(M, 43, WIDTH - 43, 0.6, "#CFDEE4")
        footer = (
            "Synthetic demonstration"
            if self.p.synthetic
            else "Derived from saved research"
        )
        self.line(self.copy(footer), M, 27, 8.5, "#536A79")
        self.line(
            "gamemarketlens.com",
            M + 210,
            27,
            8.5,
            "#536A79",
            url="https://gamemarketlens.com",
        )
        self.rect(W - M - 30, 20, 30, 25, "#10202F")
        number = f"{self.page:02d}"
        font = _font(number, True)
        width = float(pdfmetrics.stringWidth(number, font, 10))
        # Digits sit on the baseline: center their cap-height, not the line box.
        cap_height = float(pdfmetrics.getFont(font).face.capHeight) * 10 / 1000
        self.line(
            number,
            W - M - 15 - width / 2,
            32.5 - cap_height / 2,
            10,
            "#FFFFFF",
            True,
        )

    def ensure(self, height: float) -> None:
        if self.y - height < BOTTOM:
            self.new_page()

    def paragraph(
        self,
        text: str,
        *,
        size: float = 11,
        color: str = "#172D3D",
        display: bool = False,
        indent: float = 0,
        url: str | None = None,
        destination: str | None = None,
        after: float = 9,
        keep_after: float = 0,
        destinations: tuple[str, ...] = (),
    ) -> None:
        # Keep the measured font across every wrapped line of a mixed-script
        # paragraph; a Latin-only continuation must not switch to display type.
        display = display and _font(text, True) == "GMLDisplay"
        rows = _lines(text, WIDTH - indent, size, display)
        leading = size * 1.46
        self.ensure(min(len(rows), 2) * leading)
        for i, row in enumerate(rows):
            if len(rows) - i <= 2:
                self.ensure((len(rows) - i) * leading + after + keep_after)
            self.ensure(leading)
            if i == 0:
                # Bind only after the actual first-line pagination decision.
                for key in destinations:
                    self.anchor(key)
            self.line(
                row, M + indent, self.y - size, size, color, display, url, destination
            )
            self.y -= leading
        self.y -= after

    def heading(
        self,
        title: str,
        *,
        key: str,
        number: str = "",
        level: int = 0,
        keep_after: float = 213,
    ) -> None:
        inset = 82 if number else 19
        rows = _lines(title, WIDTH - inset - 18, 19, True)
        height = len(rows) * 26 + 30
        # Default: status line + the first block's maximum190pt keep.
        # Appendices can reserve their first measured figure instead.
        self.ensure(height + 17 + keep_after)
        self.anchor(key, title, level)
        self.rect(M, self.y - height, WIDTH, height, "#10202F")
        self.rect(M, self.y - height, 4, height, self.accent)
        center = self.y - height / 2
        if number:
            ascent, descent = pdfmetrics.getAscentDescent(_font(number, True), 33)
            self.line(
                number, M + 16, center - (ascent + descent) / 2, 33, "#74D4E4", True
            )
            self.rect(M + 65, self.y - height + 13, 0.6, height - 26, "#395461")
        # Center the complete text block using the actual embedded fallback font.
        ascent = pdfmetrics.getAscent(_font(rows[0], True), 19)
        descent = pdfmetrics.getDescent(_font(rows[-1], True), 19)
        baseline = center + ((len(rows) - 1) * 26 - ascent - descent) / 2
        for i, row in enumerate(rows):
            self.line(row, M + inset, baseline - i * 26, 19, "#FFFFFF", True)
        self.y -= height + 17

    def metric_cards(
        self, metrics: tuple[Metric, ...], *, compact: bool = False
    ) -> tuple[list[tuple[int, list[str], list[str], list[str]]], float]:
        cell = WIDTH / len(metrics)
        cards = []
        for metric in metrics:
            size = 29 if len(_lines(metric.value, cell - 28, 29, True)) == 1 else 17
            if compact:
                size = 17
            labels = _lines(metric.label, cell - 28, 8.5)
            values = _lines(metric.value, cell - 28, size, True)
            notes = _lines(metric.qualification, cell - 28, 8.5)
            cards.append((size, labels, values, notes))
        height = max(
            len(labels) * 11
            + len(values) * (size + 3)
            + len(notes) * 11
            + (28 if compact else 40)
            for size, labels, values, notes in cards
        )
        return cards, float(height)

    def metric_strip(
        self, metrics: tuple[Metric, ...], *, dark: bool = False, compact: bool = False
    ) -> None:
        if not metrics:
            return
        cell = WIDTH / len(metrics)
        cards, height = self.metric_cards(metrics, compact=compact)
        self.ensure(height + 10)
        for i, (size, labels, values, notes) in enumerate(cards):
            x = M + i * cell
            self.rect(
                x, self.y - height, cell - 8, height, "#10202F" if dark else "#EFF5F7"
            )
            self.rect(x, self.y - height, cell - 8, 2, self.accent)
            y = self.y - 15
            for row in labels:
                self.line(row, x + 13, y, 8.5, "#B9D4DE" if dark else "#536A79")
                y -= 11
            y -= size + 1
            for row in values:
                self.line(
                    row, x + 13, y, size, "#74D4E4" if dark else self.accent, True
                )
                y -= size + 3
            for row in notes:
                self.line(row, x + 13, y, 8.5, "#B9D4DE" if dark else "#536A79")
                y -= 11
        self.y -= height + 12

    def block(
        self,
        block: TextBlock,
        *,
        section: str | None = None,
        chapter_title: str | None = None,
        equivalents: tuple[TextBlock, ...] = (),
    ) -> None:
        readings = (block, *equivalents)
        references = tuple(
            dict.fromkeys(key for row in readings for key in row.references)
        )
        tail = (
            (25 if block.references else 0)
            + (24 if block.url else 0)
            + (24 if block.original_reference else 0)
        )
        label_height = len(_lines(block.label, WIDTH, 9, True)) * 13.14 + 3
        text_height = len(_lines(block.text, WIDTH, 11)) * 16.06 + 10
        self.ensure(min(190, label_height + text_height + tail))
        # Typed blocks can cite claims owned by other chapters. Only the owned
        # body occurrence supplies a reading target; C/F/S keep their index IDs.
        destinations = tuple(
            "reading-" + claim.key
            for claim in self.p.claims
            if claim.section == section
            and any(
                claim.key in row.references
                and (
                    row.original_reference is None
                    or row.original_reference
                    == (
                        claim.key
                        if claim.classification == "analysis_inference"
                        else claim.facts[0]
                    )
                )
                for row in readings
            )
        )
        if section == "professional_critic_evaluation" and any(
            fact.key == block.original_reference and fact.translation_reading
            for fact in self.p.facts
        ):
            destinations += ("reading-" + str(block.original_reference),)
        if chapter_title is not None:
            for key in references:
                if key in self.cited_chapters and self.cited_chapters[key] is None:
                    self.cited_chapters[key] = chapter_title
                    destinations += ("passage-" + key,)
        if block.label:
            self.paragraph(
                block.label,
                size=9,
                color=self.accent,
                display=True,
                after=3,
                keep_after=35,
                destinations=destinations,
            )
        self.paragraph(
            block.text,
            after=5,
            keep_after=tail,
            destinations=() if block.label else destinations,
        )
        if block.original_reference:
            self.paragraph(
                translation_label(self.p.report_language, "original"),
                size=9,
                color=self.accent,
                destination=block.original_reference,
                after=5,
            )
        if references:
            x = M
            self.ensure(18)
            for key in references:
                label = f"[{self.citations[key]}]"
                width = float(pdfmetrics.stringWidth(label, "GMLText", 8.5)) + 9
                if x + width > W - M:
                    self.y -= 18
                    self.ensure(18)
                    x = M
                self.line(label, x, self.y - 9, 8.5, self.accent, destination=key)
                x += width
            self.y -= 18
        if equivalents:
            self.paragraph(
                {
                    "en": "Identical source wording is shown once, "
                    "with all references. Repeated wording is not independent "
                    "corroboration.",
                    "zh-CN": "相同来源文字合并展示，保留全部引用；"
                    "重复表述不代表独立佐证。",
                    "zh-TW": "相同來源文字合併展示，保留全部引用；"
                    "重複表述不代表獨立佐證。",
                }[self.p.report_language or "en"],
                size=9,
                color="#536A79",
            )
        if block.url:
            self.paragraph(
                self.copy("Original source"),
                size=9,
                color=self.accent,
                url=block.url,
                after=7,
            )
        self.y -= 5

    def picture(
        self, image: SafeImage, x: float, y: float, width: float, height: float
    ) -> None:
        # Aspect-fit only: no stretched covers, cropped attribution or repeated KV.
        p = image.provenance
        ratio = min(width / p.width, height / p.height)
        iw, ih = p.width * ratio, p.height * ratio
        self.canvas.drawImage(
            image_reader(image),
            x + (width - iw) / 2,
            y + (height - ih) / 2,
            iw,
            ih,
            mask="auto",
        )

    def cover(self) -> None:
        self.new_page(cover=True)
        self.anchor("executive-brief", self.copy("Executive brief"))
        hero_bottom = H - 350
        self.rect(0, hero_bottom, W, 350, "#10202F")
        hero = next(
            (a for a in self.assets.images if a.provenance.kind == "artwork"), None
        )
        cover = next(
            (a for a in self.assets.images if a.provenance.kind == "cover"), None
        )
        if hero:
            self.picture(hero, 0, hero_bottom, W, 296)
            # Preserve the image focus on the right; protect only the text zone.
            # One bounded alpha image avoids seams between transparent vector strips.
            veil = Image.new("RGBA", (256, 128))
            veil.putdata(
                [
                    (
                        16,
                        32,
                        47,
                        int(
                            255
                            * (
                                1
                                - (1 - 0.95 * (1 - x / 255) ** 1.4)
                                * (1 - 0.92 * max(0, (y - 69) / 58) ** 1.4)
                            )
                        ),
                    )
                    for y in range(128)
                    for x in range(256)
                ]
            )
            self.canvas.drawImage(
                ImageReader(veil), 0, hero_bottom, W, 296, mask="auto"
            )
        else:
            self.canvas.saveState()
            clip = self.canvas.beginPath()
            clip.rect(0, hero_bottom, W, 296)
            self.canvas.clipPath(clip, stroke=0, fill=0)
            world_map(self.canvas, 0, H - 52, W / 800, ink="#31515B", accent="#806A53")
            self.canvas.restoreState()
            if cover:
                self.rect(W - 191, hero_bottom + 34, 158, 234, "#284453")
                self.picture(cover, W - 186, hero_bottom + 39, 148, 224)
        self.rect(0, H - 54, W, 54, "#10202F")
        self.brand_mark(M, H - 43, 32, TOKENS["accent_light"])
        draw_wordmark(self.canvas, M + 42, H - 36, 18, "#FFFFFF")
        self.line(self.copy("RESEARCH EDITION"), W - 140, H - 31, 8.5, "#B9D4DE")
        self.line(self.copy("GAME / MARKET / EVIDENCE"), M, H - 95, 9, "#74D4E4")
        title_width = WIDTH - 210
        title_size = 37 if hero else 33
        title_rows = _lines(self.p.title, title_width, title_size, True)
        if len(title_rows) > 3:
            title_size = 25
            title_rows = _lines(self.p.title, title_width, title_size, True)
        full_title_below = len(title_rows) > 3
        if full_title_below:
            title_rows = _lines("Saved game research", title_width, title_size, True)
        title_top = H - 160 if len(title_rows) < 3 else H - 134
        for i, row in enumerate(title_rows):
            self.line(
                row, M, title_top - i * title_size * 1.2, title_size, "#FFFFFF", True
            )
        self.rect(M, hero_bottom + 61, 48, 3, "#74D4E4")
        self.line(
            self.copy(
                "Joint game evidence / {coverage} coverage",
                coverage=self.copy(self.p.coverage),
            ),
            M,
            hero_bottom + 38,
            10,
            "#FFFFFF",
        )
        self.line(
            self.copy(
                "Original research: {time}", time=reader_timestamp(self.p.generated_at)
            ),
            M,
            hero_bottom + 19,
            8.5,
            "#B9D4DE",
        )
        self.rect(0, hero_bottom - 3, W, 3, self.accent)
        self.y = hero_bottom - 14
        if self.p.synthetic:
            self.paragraph(
                self.copy(
                    "SYNTHETIC DEMONSTRATION / invented research and test visuals"
                ),
                size=8.5,
                color="#865519",
                display=True,
                after=8,
            )
        if full_title_below:
            self.paragraph(
                self.copy("Full game title in Game profile"),
                size=8.5,
                color=self.accent,
                destination="game_profile",
                after=5,
            )
        metadata = self.p.metadata[:3]
        if metadata:
            cell = WIDTH / len(metadata)
            text_width = cell - 24
            cards = []
            for label, value in metadata:
                if label.startswith("Source-listed platforms"):
                    label = "Source-listed platforms"
                labels = _lines(self.copy(label or "Unknown field"), text_width, 8.5)
                shown_value = value or self.copy("Unknown")
                value_display = _font(shown_value, True) == "GMLDisplay"
                values = _lines(shown_value, text_width, 9, value_display)
                # A finite preview preserves room for findings, metrics and scope.
                # Every full label/value remains in Game profile.
                labels = labels[:2]
                if len(values) > 4:
                    values = values[:3] + [self.copy("More in Game profile")]
                cards.append((labels, values, value_display))
            label_height = max(len(labels) for labels, _, _ in cards) * 11
            height = 16 + label_height + max(len(v) for _, v, _ in cards) * 11
            self.rect(M, self.y - height, WIDTH, height, "#EFF5F7")
            for i, (labels, values, value_display) in enumerate(cards):
                x = M + 12 + i * cell
                if i:
                    self.rect(x - 12, self.y - height + 10, 0.6, height - 20, "#CFDEE4")
                for j, row in enumerate(labels):
                    self.line(row, x, self.y - 14 - j * 11, 8.5, "#536A79")
                for j, row in enumerate(values):
                    self.line(
                        row,
                        x,
                        self.y - 18 - label_height - j * 11,
                        9,
                        "#172D3D",
                        value_display,
                        destination="game_profile"
                        if row == self.copy("More in Game profile")
                        else None,
                    )
            self.y -= height + 6
            qualification = (
                self.copy("Releases not independently verified. ")
                if any(k.startswith("Source-listed platforms") for k, _ in metadata)
                else ""
            )
            self.paragraph(
                qualification + self.copy("Complete metadata in Game profile"),
                size=8.5,
                color=self.accent,
                destination="game_profile",
                after=9,
            )
        self.line("01", M, self.y - 23, 24, self.accent, True)
        self.line(self.copy("In a nutshell"), M + 44, self.y - 23, 24, "#10202F", True)
        self.y -= 36
        self.paragraph(
            self.copy(
                "Selected highlights. Complete findings and qualifications "
                "in chapter 01."
            ),
            size=8.5,
            color="#536A79",
            after=9,
        )
        brief_metrics = [
            metric
            for metric in self.p.metrics
            if len(_lines(metric.label, WIDTH / 2 - 28, 8.5)) <= 1
            and len(_lines(metric.value, WIDTH / 2 - 28, 17, True)) == 1
            and len(_lines(metric.qualification, WIDTH / 2 - 28, 8.5)) <= 3
        ][:2]
        coverage_note = self.copy(
            "Coverage is {coverage}. Source availability does not "
            "establish complete market knowledge. Export adds no research "
            "and does not refresh facts.",
            coverage=self.copy(self.p.coverage),
        )
        scope_height = (
            9 * 1.46
            + 3
            + sum(
                len(_lines(text, WIDTH, 8.5)) * 8.5 * 1.46 + after
                for text, after in (
                    (self.p.scope, 3),
                    (coverage_note, 3),
                    (self.image_status, 0),
                )
            )
        )
        scope_top = BOTTOM + scope_height + 2
        metric_height = (
            self.metric_cards(tuple(brief_metrics))[1] + 12 if brief_metrics else 0
        )
        fallback = self.copy(
            "Read the complete Executive summary in chapter 01 for "
            "findings with their full qualifications."
        )
        if self.p.sections[0].status == "chapter_guide":
            fallback = {
                "en": "Open the reading guide to find the analysis and its sources.",
                "zh-CN": "打开阅读指引，按主题查看分析和出处。",
                "zh-TW": "開啟閱讀指引，依主題查看分析和出處。",
            }[self.p.report_language or "en"]
        fallback_height = len(_lines(fallback, WIDTH, 10)) * 14.6 + 8
        remaining = self.y - scope_top - 12 - metric_height
        compact_metrics = bool(brief_metrics) and remaining < fallback_height
        if compact_metrics:
            metric_height = (
                self.metric_cards(tuple(brief_metrics), compact=True)[1] + 12
            )
            remaining = self.y - scope_top - 12 - metric_height
        selected = 0
        for finding in self.p.highlights:
            text = critic_metric_text(finding.text, self.p.critic_numbers)
            rows = _lines(text, WIDTH - 12, 11)
            needed = len(rows) * 16.06 + 25.41
            if needed > remaining:
                continue
            self.rect(M, self.y - needed + 5, 2, needed - 5, self.accent)
            self.paragraph(text, indent=12, after=4)
            self.paragraph(
                self.copy("Read complete finding"),
                size=8.5,
                color=self.accent,
                destination=(
                    "executive_summary"
                    if self.p.strategy is not None and not finding.references
                    else "reading-" + finding.references[0]
                ),
                indent=12,
                after=9,
            )
            remaining -= needed
            selected += 1
        if not selected:
            self.paragraph(fallback, size=10, destination="executive_summary", after=8)
        if brief_metrics:
            self.y = min(self.y, scope_top + 12 + metric_height)
            self.metric_strip(tuple(brief_metrics), dark=True, compact=compact_metrics)
        self.y = min(scope_top, self.y - 12)
        self.paragraph(self.copy("Scope & limitations"), size=9, display=True, after=3)
        self.paragraph(self.p.scope, size=8.5, color="#536A79", after=3)
        self.paragraph(coverage_note, size=8.5, color="#536A79", after=3)
        self.paragraph(self.image_status, size=8.5, color="#536A79", after=0)
        if self.page != 1:
            raise PublicationLimit()

    def contents(self) -> None:
        self.new_page()
        self.anchor("contents", self.copy("The research at a glance"))
        self.line(
            self.copy("THE RESEARCH AT A GLANCE"), M, self.y - 10, 9, self.accent, True
        )
        self.line(self.copy("Inside the report"), M, self.y - 54, 34, "#10202F", True)
        self.line(
            self.copy(
                "{count} chapters / saved evidence / explicit limitations",
                count=str(len(self.p.sections)),
            ),
            M,
            self.y - 79,
            10,
            "#536A79",
        )
        self.y -= 110
        start = self.y
        cell = (WIDTH - 26) / 2
        row_count = (len(self.p.sections) + 1) // 2
        row_height = 511 / row_count
        for index, section in enumerate(self.p.sections):
            column, row_number = divmod(index, row_count)
            x = M + column * (cell + 26)
            top = start - row_number * row_height
            self.rect(x, top, cell, 0.6, "#CFDEE4")
            self.line(
                f"{index + 1:02d}",
                x,
                top - 27,
                21,
                self.accent,
                True,
                destination=section.key,
            )
            rows = _lines(section.title, cell - 42, 10.5, True)
            for row_index, row in enumerate(rows):
                self.line(
                    row,
                    x + 40,
                    top - 17 - row_index * 14,
                    10.5,
                    "#172D3D",
                    True,
                    destination=section.key,
                )
            status_y = top - 22 - len(rows) * 14
            self.line(
                {
                    "en": "Browse by topic",
                    "zh-CN": "按主题阅读",
                    "zh-TW": "依主題閱讀",
                }[self.p.report_language or "en"]
                if section.status == "chapter_guide"
                else self.copy(
                    "Supplier estimates and coverage"
                    if section.key == COMMERCIAL_CHAPTER
                    else "Geography and language coverage"
                    if section.key == AUDIENCE_CHAPTER
                    else "Analysis with cited sources"
                    if section.cited_base_gap
                    else "Evidence available"
                    if section.status == "available"
                    else "See limitations"
                ),
                x + 40,
                status_y,
                8.5,
                "#536A79",
                destination=section.key,
            )
        self.y = start - row_count * row_height - 5
        if self.p.strategy is not None:
            self.paragraph(
                {
                    "en": "Strategic analysis: evidence and methods",
                    "zh-CN": "战略分析：证据与方法",
                    "zh-TW": "策略分析：證據與方法",
                }[self.p.report_language or "en"],
                size=11,
                color=self.accent,
                destination="strategic-evidence",
                after=7,
            )
        self.paragraph(
            self.copy("Sources & evidence appendix"),
            size=11,
            color=self.accent,
            destination="sources",
            after=7,
        )
        self.paragraph(
            self.copy("Publication details & visual provenance"),
            size=11,
            color=self.accent,
            destination="publication",
            after=7,
        )

    def translation_return(self, key: str) -> None:
        claim = next((claim for claim in self.p.claims if claim.key == key), None)
        section_key = claim.section if claim else "professional_critic_evaluation"
        section = next(row for row in self.p.sections if row.key == section_key)
        self.paragraph(
            translation_label(self.p.report_language, "return") + " / " + section.title,
            size=9,
            color=self.accent,
            destination="reading-" + key,
            after=7,
        )

    def section_notes(self, section: PublicationSection) -> None:
        if not section.limitation:
            return
        notes = section.reader_notes or (section.limitation,)
        title = self.copy("Evidence limits and checks")
        if section.reader_notes:
            title += " / " + reading_label(
                self.p.report_language,
                "Original note (appendix)",
                "原始说明（附录）",
                "原始說明（附錄）",
            )
        # The original-note link belongs to the heading, not a trailing line
        # that can occupy an otherwise empty page before the next chapter.
        self.paragraph(
            title,
            size=9,
            color=self.accent if section.reader_notes else "#865519",
            display=True,
            after=4,
            keep_after=min(2, len(_lines(notes[0], WIDTH, 10))) * 14.6 + 16,
            destination=(
                "note-original-" + section.key if section.reader_notes else None
            ),
            destinations=(
                ("note-reading-" + section.key,) if section.reader_notes else ()
            ),
        )
        for index, note in enumerate(notes):
            self.paragraph(
                note,
                size=10,
                color="#536A79",
                after=16 if index == len(notes) - 1 else 7,
            )

    def body(self) -> None:
        """Draw chapters followed by their retained evidence appendices."""
        self.new_page()
        if self.p.report_language is not None:
            self.paragraph(
                translation_label(self.p.report_language, "notice"),
                size=10,
                color="#536A79",
                after=16,
            )
        if self.p.reading_notes:
            self.anchor("reading-notes-overview")
            self.paragraph(
                reading_label(
                    self.p.report_language,
                    "Report saved. You can start reading.",
                    "报告已保存，可以开始阅读。",
                    "報告已儲存，可以開始閱讀。",
                ),
                size=11,
            )
            for reading_summary, _ in self.p.reading_notes:
                self.paragraph(reading_summary, size=10, color="#536A79", after=7)
            self.paragraph(
                reading_label(
                    self.p.report_language,
                    "View explanation (appendix)",
                    "查看说明（附录）",
                    "查看說明（附錄）",
                ),
                size=10,
                color=self.accent,
                destination="reading-notes",
                after=16,
            )
        gaps = coverage_groups.groups(self.p)
        for i, section in enumerate(self.p.sections, 1):
            coverage_group = gaps.get(section.key)
            if coverage_group is not None:
                if section is coverage_group[0]:
                    coverage_groups.draw(self, coverage_group, i)
                continue
            image_slot: BodyImageSlot | None = (
                "positioning"
                if section.key == "product_positioning"
                else "experience"
                if section.key == "core_experience_and_differentiation"
                else None
            )
            shot = body_image(self.assets.images, image_slot) if image_slot else None
            # Begin illustrated chapters together with their reading context.
            # Otherwise a short section can strand its picture on the next page.
            if shot is not None or (
                self.p.strategy is not None
                and any(
                    figure.section == section.key for figure in self.p.strategy.figures
                )
            ):
                self.ensure(TOP - BOTTOM)
            self.heading(section.title, key=section.key, number=f"{i:02d}")
            if (
                section.key == "executive_summary"
                and section.status == "chapter_guide"
                and not section.blocks
            ):
                for chapter_number, item in enumerate(self.p.sections, 1):
                    if item.blocks:
                        self.paragraph(
                            f"{chapter_number:02d}  {item.title}",
                            color=self.accent,
                            destination=item.key,
                            after=6,
                        )
                continue
            strategy_section(self, section.key)
            commercial_section(self, section.key)
            audience_section(self, section.key)
            play_section(self, section.key)
            if section.key in {COMMERCIAL_CHAPTER, AUDIENCE_CHAPTER}:
                continue
            news_section(self, section.key)
            if section.key == "recent_developments":
                if self.p.news is not None:
                    continue
                if (
                    not section.blocks
                    and not section.cited_base_gap
                    and section.limitation == NO_SECTION_CLAIMS
                    and section.status == "insufficient_evidence"
                ):
                    if section.reader_notes:
                        self.paragraph(
                            reading_label(
                                self.p.report_language,
                                "Original report note (appendix)",
                                "原始报告说明（附录）",
                                "原始報告說明（附錄）",
                            ),
                            size=9,
                            color=self.accent,
                            destination="note-original-" + section.key,
                            destinations=("note-reading-" + section.key,),
                        )
                    continue
            if (
                self.p.strategy is not None
                and self.p.strategy.executive_finding_ids
                and section.key == "executive_summary"
            ):
                self.paragraph(
                    {
                        "en": "Supporting observations and summary notes (appendix)",
                        "zh-CN": "支持摘要的原始观察与说明（附录）",
                        "zh-TW": "支持摘要的原始觀察與說明（附錄）",
                    }[self.p.report_language or "en"],
                    size=9,
                    color=self.accent,
                    destination="summary-observations",
                )
                continue
            if shot is not None:
                # Keep the picture with the following evidence opening, rather
                # than leaving it alone after a chapter's final limitations.
                self.ensure(455)
                self.picture(shot, M, self.y - 198, WIDTH, 198)
                self.y -= 207
                self.paragraph(
                    self.copy(
                        "Screenshot {index} / presentation asset; "
                        "not additional market evidence.",
                        index="1" if image_slot == "positioning" else "2",
                    ),
                    size=8.5,
                    color="#536A79",
                    after=16,
                )
            original_label = (
                {
                    "en": "Original evidence: ",
                    "zh-CN": "原始证据：",
                    "zh-TW": "原始證據：",
                }[self.p.report_language or "en"]
                if self.p.strategy is not None or section.key == "recent_developments"
                else ""
            )
            self.paragraph(
                self.copy("Analysis with cited sources")
                if section.cited_base_gap
                else original_label
                + (
                    self.copy("Evidence available")
                    if section.status == "available"
                    else self.copy("Status: ")
                    + (
                        section.status.replace("_", " ")
                        if self.p.report_language in (None, "en")
                        else self.copy(section.status)
                    )
                ),
                size=9,
                color="#536A79",
                after=9,
            )
            if section.key in {
                "professional_critic_evaluation",
                "pricing_and_promotions",
            }:
                matching = tuple(
                    metric
                    for metric in self.p.metrics
                    if (metric.kind == "critic")
                    == (section.key == "professional_critic_evaluation")
                )
                self.metric_strip(matching)
            if section.key == "game_profile":
                self.paragraph(self.p.title, size=14, display=True)
                for label, value in self.p.metadata:
                    self.paragraph(
                        self.copy(label) + ": " + (value or self.copy("Unknown")),
                        size=10,
                    )
            for group in _reading_groups(self.p, section.blocks):
                if not group[0].supporting_detail:
                    self.block(
                        group[0],
                        section=section.key,
                        chapter_title=section.title,
                        equivalents=group[1:],
                    )
            if any(block.supporting_detail for block in section.blocks):
                self.paragraph(
                    {
                        "en": "Additional retained critic records (appendix)",
                        "zh-CN": "其他保留的媒体记录（附录）",
                        "zh-TW": "其他保留的媒體記錄（附錄）",
                    }[self.p.report_language or "en"],
                    size=9,
                    color=self.accent,
                    destination="critic-details",
                )
            self.section_notes(section)
        # Reuse a sparse final body page instead of leaving only a few lines
        # before an otherwise forced appendix page. The heading keeps its space.
        if self.y < TOP - 180:
            self.new_page()

        if self.p.strategy is not None and self.p.strategy.executive_finding_ids:
            summary = next(s for s in self.p.sections if s.key == "executive_summary")
            self.heading(
                {
                    "en": "Summary supporting observations",
                    "zh-CN": "摘要的原始观察",
                    "zh-TW": "摘要的原始觀察",
                }[self.p.report_language or "en"],
                key="summary-observations",
            )
            for block in summary.blocks:
                self.block(block, section=summary.key)
            self.section_notes(summary)
        details = [
            (section.key, block)
            for section in self.p.sections
            for block in section.blocks
            if block.supporting_detail
        ]
        if details:
            self.heading(
                {
                    "en": "Additional retained critic records",
                    "zh-CN": "其他保留的媒体记录",
                    "zh-TW": "其他保留的媒體記錄",
                }[self.p.report_language or "en"],
                key="critic-details",
            )
            for section_key, block in details:
                self.block(block, section=section_key)
        if self.p.reading_notes:
            self.heading(
                reading_label(
                    self.p.report_language, "Reading notes", "阅读说明", "閱讀說明"
                ),
                key="reading-notes",
            )
            for reading_summary, explanation in self.p.reading_notes:
                self.ensure(85)
                self.paragraph(reading_summary, size=11)
                self.paragraph(explanation, size=10, color="#536A79")
            self.paragraph(
                reading_label(
                    self.p.report_language,
                    "Reading or reopening this saved version does not start "
                    "new research or translation.",
                    "阅读或重开此已保存版本，不会重新研究或翻译。",
                    "閱讀或重開此已儲存版本，不會重新研究或翻譯。",
                ),
                size=10,
            )
            self.paragraph(
                reading_label(
                    self.p.report_language, "Return to reading", "返回正文", "返回正文"
                ),
                size=10,
                color=self.accent,
                destination="reading-notes-overview",
            )
        appendix_facts.introduction(self)
        strategy_evidence(self)
        news_evidence(self)
        commercial_evidence(self)
        audience_evidence(self)
        self.heading(self.copy("Sources & evidence"), key="sources")
        self.paragraph(
            reading_label(
                self.p.report_language,
                "Follow a citation to its chapter, evidence record or source. "
                "Additional records are grouped by source in saved Evidence.",
                "点击引用编号可查看所属章节、证据记录或来源。"
                "其他记录按来源归组，全文见已保存的 Evidence。",
                "點選引用編號可查看所屬章節、證據記錄或來源。"
                "其他記錄按來源分組，全文見已儲存的 Evidence。",
            )
            if self.p.saved_evidence_url
            else self.copy(
                "Select a citation in the text to open its evidence. "
                "A chapter link takes you back to the passage that cites the record."
            ),
            size=10,
        )
        for source in self.p.sources:
            self.ensure(70)
            self.anchor(source.key)
            self.paragraph(
                f"[{self.citations[source.key]}] {source.attribution}",
                size=11,
                display=True,
                after=4,
            )
            if not self.p.saved_evidence_url:
                self.paragraph(source.key, size=8.5, color="#536A79", after=4)
            self.paragraph(
                source.scope + self.copy("; retrieved ") + source.retrieved_at,
                size=9,
                color="#536A79",
                after=4,
            )
            self.paragraph(
                source.url, size=8.5, color=self.accent, url=source.url, after=13
            )
        self.paragraph(
            self.copy("Saved source outcomes"), size=14, display=True, keep_after=70
        )
        for block in self.p.outcomes:
            self.block(block)
        appendix_facts.original_notes(self)
        claim_intro = (
            reading_label(
                self.p.report_language,
                "C identifies a claim, F its evidence and S its source. "
                "Select a chapter title or a reference to open it.",
                "C 为结论，F 为证据记录，S 为来源。点击章节名或引用编号可跳转。",
                "C 為結論，F 為證據記錄，S 為來源。點選章節名或引用編號可跳轉。",
            )
            if self.p.saved_evidence_url
            else self.copy(
                "Each saved claim retains its ID, classification, chapter and exact "
                "fact/source mapping. Structured observations use reader projections; "
                "their exact fields follow below. Original claim strings remain in "
                "the canonical JSON and Evidence view."
            )
        )
        first_claim = 100 if self.p.claims else 0
        self.paragraph(
            self.copy("Claim index / original ownership"),
            size=14,
            display=True,
            keep_after=len(_lines(claim_intro, WIDTH, 10)) * 14.6 + 11 + first_claim,
        )
        self.paragraph(claim_intro, size=10, keep_after=first_claim)
        chapters = {section.key: section.title for section in self.p.sections}
        chapter_order = {key: index for index, key in enumerate(chapters)}
        ordered_claims = (
            sorted(self.p.claims, key=lambda claim: chapter_order[claim.section])
            if self.p.saved_evidence_url
            else self.p.claims
        )
        previous_chapter: str | None = None
        for claim in ordered_claims:
            chapter = chapters[claim.section]
            if self.p.saved_evidence_url:
                appendix_facts.claim_row(
                    self, claim, chapter, show_chapter=claim.section != previous_chapter
                )
                previous_chapter = claim.section
            else:
                self.ensure(100)
                self.anchor(claim.key)
                self.paragraph(
                    f"[{self.citations[claim.key]}] {claim.key} / "
                    f"{claim.classification}",
                    size=9,
                    color=self.accent,
                    after=4,
                )
                self.paragraph(
                    self.copy("Owned chapter: ") + chapter,
                    size=9,
                    color=self.accent,
                    destination=claim.section,
                    after=4,
                )
            if claim.original_text is not None:
                self.paragraph(
                    translation_label(self.p.report_language, "appendix"),
                    size=9,
                    display=True,
                    after=4,
                    keep_after=40,
                )
                self.paragraph(claim.original_text, size=10, keep_after=25)
                self.translation_return(claim.key)
            if self.p.saved_evidence_url:
                continue
            for key in (*claim.facts, *claim.sources):
                self.paragraph(
                    f"[{self.citations[key]}] {key}",
                    size=8.5,
                    color=self.accent,
                    destination=key,
                    after=3,
                )
        reading_keys = (
            appendix_facts.reading_fact_keys(self)
            if self.p.saved_evidence_url
            else set()
        )
        if self.p.saved_evidence_url and any(
            f.key in reading_keys for f in self.p.facts
        ):
            self.paragraph(
                reading_label(
                    self.p.report_language, "Cited evidence", "引用的证据", "引用的證據"
                ),
                size=14,
                display=True,
                keep_after=100,
            )
        additional = []
        for fact in self.p.facts:
            if self.p.saved_evidence_url:
                if fact.key in reading_keys:
                    appendix_facts.fact_entry(self, fact)
                else:
                    additional.append(fact)
                continue
            location, target = appendix_facts.citation_location(self, fact)
            tail_height = sum(
                len(_lines(text, WIDTH, 8.5)) * 12.41 + after
                for text, after in (
                    (self.copy("Locator: ") + fact.locator, 4),
                    (location, 4),
                    (self.copy("Source: ") + fact.source, 13),
                )
            )
            self.ensure(
                min(240, 40 + len(_lines(fact.text, WIDTH, 10)) * 14.6 + tail_height)
            )
            self.anchor(fact.key)
            self.paragraph(
                f"[{self.citations[fact.key]}] {fact.key} / {fact.qualifications}",
                size=9,
                color=self.accent,
                display=True,
                after=4,
            )
            self.paragraph(fact.text, size=10, after=5, keep_after=tail_height)
            self.paragraph(
                self.copy("Locator: ") + fact.locator,
                size=8.5,
                color="#536A79",
                after=4,
            )
            self.paragraph(
                location,
                size=8.5,
                color=self.accent if target else "#536A79",
                destination=target,
                after=4,
            )
            self.paragraph(
                self.copy("Source: ") + fact.source,
                size=8.5,
                color=self.accent,
                destination=fact.source,
                after=13,
            )
            for key in fact.translation_claims:
                self.translation_return(key)
            if fact.translation_reading:
                self.translation_return(fact.key)
        appendix_facts.additional_records(self, additional)
        if not self.p.saved_evidence_url:
            self.new_page()
        self.heading(self.copy("Publication & provenance"), key="publication")
        for label, value in (
            ("Original research", reader_timestamp(self.p.generated_at)),
            ("PDF exported", reader_timestamp(self.p.exported_at)),
            ("Template", self.p.template_version),
            ("Brand", TOKENS["version"] + " / cut-aperture G"),
            ("Fonts", self.font_version),
            ("Canonical JSON SHA-256", self.p.canonical_sha256),
        ):
            self.paragraph(
                f"{self.copy(label)}: {value}", size=9, color="#536A79", after=7
            )
        self.paragraph(
            self.copy(
                "The canonical JSON and Markdown remain the immutable originals. "
                "Export time does not refresh research, price quotes, source rights "
                "or report acceptance. No new model research call, report slot or fee "
                "operation is created; rendering and optional image requests still "
                "consume computing/network resources."
            ),
            size=10,
        )
        rights = self.copy(
            "Image availability is separate from six-stream research coverage. "
            "IGDB is the retrieval service; it is not asserted to own all image "
            "copyrights. Image retention follows the report's applicable image "
            "permission. Exporting does not extend that permission or guarantee "
            "recovery of unsaved image bytes."
        )
        rights_height = len(_lines(rights, WIDTH, 9)) * 9 * 1.46 + 9
        self.paragraph(self.image_status, size=10, keep_after=rights_height)
        self.paragraph(rights, size=9, color="#536A79")
        for asset in self.assets.images:
            p = asset.provenance
            self.paragraph(
                f"IGDB {p.game_id} / {p.kind} {p.asset_id} / {p.image_id}",
                size=11,
                display=True,
                keep_after=40,
            )
            self.paragraph(
                f"{p.width} x {p.height}px; requested {p.size}; "
                f"fetched {reader_timestamp(p.fetched_at)}.\n"
                f"Received SHA-256: {p.received_sha256}\n"
                f"Embedded safe-image SHA-256: {p.safe_sha256}\n"
                f"Use basis: {p.use_basis}",
                size=9,
                keep_after=len(_lines(p.source_url, WIDTH, 8.5)) * 8.5 * 1.46 + 9,
            )
            self.paragraph(p.source_url, size=8.5, color=self.accent, url=p.source_url)

    def finish(self) -> bytes:
        self.cover()
        self.contents()
        self.body()
        expected = (
            set(self.citations)
            | {s.key for s in self.p.sections}
            | {
                "executive_summary"
                if self.p.strategy is not None and not block.references
                else "reading-" + block.references[0]
                for block in self.p.highlights
            }
            | {
                "reading-" + fact.key
                for fact in self.p.facts
                if fact.translation_reading
            }
        )
        if self.p.strategy is not None:
            expected |= {
                "strategy-" + row.evidence_id for row in self.p.strategy.evidence
            }
            expected |= {
                "strategy-review-" + row.finding.finding_id
                for row in self.p.strategy.findings
            }
            if self.p.strategy.executive_finding_ids:
                expected.add("summary-observations")
            expected |= {"strategy-" + row.figure_id for row in self.p.strategy.figures}
            expected |= {
                "strategy-finding-" + row.finding.finding_id
                for row in self.p.strategy.findings
            }
        if (
            self.p.strategy is not None
            and self.p.strategy.version != "strategy-reader-v1"
        ):
            expected |= {"competition-scope", "competition-discovery"}
            expected |= {
                "strategy-" + f.figure_id for f in self.p.strategy.history_figures
            }
            expected |= {
                "strategy-data-" + f.figure_id for f in self.p.strategy.history_figures
            }
            expected |= {"strategy-" + c.conflict_id for c in self.p.strategy.conflicts}
        if any(block.supporting_detail for s in self.p.sections for block in s.blocks):
            expected.add("critic-details")
        if self.p.news is not None:
            expected |= {"news-coverage", "news-original"}
            expected |= {
                "news-evidence-" + row.evidence.evidence_id
                for row in self.p.news.presentation.evidence
            }
            expected |= {
                prefix + row.event.event_id
                for row in self.p.news.presentation.events
                for prefix in ("news-event-", "news-review-")
            }
        if self.p.commercial is not None:
            expected |= {"commercial-coverage"}
            expected |= {
                "commercial-evidence-" + row.key for row in commercial_rows(self)
            }
        if language_sources(self):
            expected |= {"audience-coverage"}
            expected |= {
                "audience-evidence-" + row.subject_id for row in language_sources(self)
            }
        if not expected.issubset(self.anchors):
            raise ValueError("PDF reference destinations are incomplete.")
        self.canvas.save()
        data = self.out.getvalue()
        if not data.startswith(b"%PDF-") or len(data) > MAX_PDF_BYTES:
            raise PublicationLimit()
        return data


def render_pdf(
    publication: Publication,
    assets: AssetBundle = AssetBundle(),
    *,
    theme: str = "ocean",
) -> bytes:
    if type(publication) is not Publication or type(assets) is not AssetBundle:
        raise ValueError("PDF renderer requires validated presentation data.")
    for image in assets.images:
        if hashlib.sha256(image.data).hexdigest() != image.provenance.safe_sha256:
            raise ValueError("PDF image integrity failed.")
    return _Layout(publication, assets, theme).finish()
