"""One vector/text A4 editorial renderer. Input contains no HTML or remote fetches."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from typing import Any

from reportlab.lib.colors import HexColor  # type: ignore[import-untyped]
from reportlab.lib.utils import ImageReader  # type: ignore[import-untyped]
from reportlab.pdfbase import pdfmetrics  # type: ignore[import-untyped]
from reportlab.pdfbase.ttfonts import TTFont  # type: ignore[import-untyped]
from reportlab.pdfgen.canvas import Canvas  # type: ignore[import-untyped]

from game_market_intel.publication.assets import AssetBundle, SafeImage
from game_market_intel.publication.model import (
    MAX_PAGES,
    MAX_PDF_BYTES,
    Publication,
    PublicationLimit,
    TextBlock,
)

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
            pdfmetrics.registerFont(TTFont(name, str(path)))
    return str(manifest["font_version"])


def _font(text: str, display: bool = False) -> str:
    name = "GMLDisplay" if display else "GMLText"
    glyphs = pdfmetrics.getFont(name).face.charToGlyph
    if display and any(ord(c) not in glyphs for c in text if not c.isspace()):
        name = "GMLText"
        glyphs = pdfmetrics.getFont(name).face.charToGlyph
    if any(ord(c) not in glyphs for c in text if not c.isspace()):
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
        last_space = -1
        for char in paragraph:
            if char not in widths:
                widths[char] = float(pdfmetrics.stringWidth(char, font, size))
            cw = widths[char]
            if used + cw > width and current:
                cut = last_space + 1 if last_space > 0 else len(current)
                result.append(current[:cut].rstrip())
                current = current[cut:].lstrip()
                used = float(pdfmetrics.stringWidth(current, font, size))
                last_space = current.rfind(" ")
            current += char
            used += cw
            if char.isspace():
                last_space = len(current) - 1
        result.append(current.rstrip())
    return result


class _Layout:
    def __init__(
        self, publication: Publication, assets: AssetBundle, theme: str
    ) -> None:
        self.p, self.assets = publication, assets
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
        claim_keys = dict.fromkeys(
            key
            for section in publication.sections
            for block in section.blocks
            for key in block.references
            if key.startswith("claim-")
        )
        self.citations = {
            **{s.key: f"S{i:02d}" for i, s in enumerate(publication.sources, 1)},
            **{f.key: f"F{i:02d}" for i, f in enumerate(publication.facts, 1)},
            **{key: f"C{i:02d}" for i, key in enumerate(claim_keys, 1)},
        }
        self.anchors: set[str] = set()

    def color(self, value: str) -> None:
        self.canvas.setFillColor(HexColor(value))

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
        self.y = TOP
        if not cover:
            self.line("GameMarketLens", M, H - 31, 11, "#10202F", True)
            self.line(
                "RESEARCH / " + self.p.coverage.upper(), W - 190, H - 31, 9, "#536A79"
            )
            self.rect(M, H - 44, WIDTH, 0.6, "#CFDEE4")
        self.rect(M, 43, WIDTH, 0.6, "#CFDEE4")
        footer = (
            "Synthetic demonstration"
            if self.p.synthetic
            else "Derived from saved research"
        )
        self.line(footer, M, 27, 8.5, "#536A79")
        self.line(
            "gamemarketlens.com",
            M + 210,
            27,
            8.5,
            "#536A79",
            url="https://gamemarketlens.com",
        )
        self.line(f"{self.page:02d}", W - M - 16, 27, 9, "#172D3D", True)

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
    ) -> None:
        rows = _lines(text, WIDTH - indent, size, display)
        leading = size * 1.46
        self.ensure(min(len(rows), 2) * leading)
        for i, row in enumerate(rows):
            if len(rows) - i <= 2:
                self.ensure((len(rows) - i) * leading + keep_after)
            self.ensure(leading)
            self.line(
                row, M + indent, self.y - size, size, color, display, url, destination
            )
            self.y -= leading
        self.y -= after

    def heading(
        self, title: str, *, key: str, number: str = "", level: int = 0
    ) -> None:
        rows = _lines(title, WIDTH - 48, 20, True)
        height = len(rows) * 26 + 19
        self.ensure(height + 218)
        self.anchor(key, title, level)
        self.rect(M, self.y - height, 3, height - 8, self.accent)
        if number:
            self.line(number, M + 13, self.y - 21, 11, self.accent, True)
        for i, row in enumerate(rows):
            self.line(row, M + 48, self.y - 21 - i * 26, 20, "#10202F", True)
        self.y -= height

    def block(self, block: TextBlock, *, anchor: bool = False) -> None:
        tail = (25 if block.references else 0) + (24 if block.url else 0)
        label_height = len(_lines(block.label, WIDTH, 9, True)) * 13.14 + 3
        text_height = len(_lines(block.text, WIDTH, 11)) * 16.06 + 10
        self.ensure(min(190, label_height + text_height + tail))
        if anchor:
            for key in block.references:
                if key.startswith("claim-"):
                    self.anchor(key)
        if block.label:
            self.paragraph(
                block.label,
                size=9,
                color=self.accent,
                display=True,
                after=3,
                keep_after=35,
            )
        self.paragraph(block.text, after=5, keep_after=tail)
        if block.references:
            x = M
            self.ensure(18)
            for key in block.references:
                label = f"[{self.citations[key]}]"
                width = float(pdfmetrics.stringWidth(label, "GMLText", 8.5)) + 9
                if x + width > W - M:
                    self.y -= 18
                    self.ensure(18)
                    x = M
                self.line(label, x, self.y - 9, 8.5, self.accent, destination=key)
                x += width
            self.y -= 18
        if block.url:
            self.paragraph(
                "Original source",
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
            ImageReader(io.BytesIO(image.data)),
            x + (width - iw) / 2,
            y + (height - ih) / 2,
            iw,
            ih,
            mask="auto",
        )

    def cover(self) -> None:
        self.new_page(cover=True)
        self.anchor("executive-brief", "Executive brief")
        self.rect(0, H - 295, W, 295, "#10202F")
        hero = next(
            (a for a in self.assets.images if a.provenance.kind == "artwork"), None
        )
        cover = next(
            (a for a in self.assets.images if a.provenance.kind == "cover"), None
        )
        if hero:
            self.picture(hero, 0, H - 295, W, 295)
            self.canvas.saveState()
            self.color("#10202F")
            self.canvas.setFillAlpha(0.66)
            self.canvas.rect(0, H - 295, W, 295, fill=1, stroke=0)
            self.canvas.restoreState()
        elif cover:
            self.picture(cover, W - 165, H - 264, 121, 174)
        else:
            # Original vector brand geometry; no fabricated official game art.
            for i in range(7):
                self.rect(
                    W - 175 + i * 20, H - 275 + i * 17, 7, 150 - i * 13, "#163546"
                )
        self.line("GameMarketLens", M, H - 47, 21, "#FFFFFF", True)
        self.line("Evidence-backed game market intelligence", M, H - 68, 9, "#B9D4DE")
        title_width = WIDTH - 145 if cover and not hero else WIDTH
        title_size = 29
        title_rows = _lines(self.p.title, title_width, title_size, True)
        if len(title_rows) > 4:
            title_size = 22
            title_rows = _lines(self.p.title, title_width, title_size, True)
        # A complete unusually long title flows to the brief below rather than clipping.
        full_title_below = len(title_rows) > 4
        title_rows = (
            _lines("Saved game research", title_width, 29, True)
            if full_title_below
            else title_rows
        )
        for i, row in enumerate(title_rows):
            self.line(
                row, M, H - 115 - i * (title_size * 1.2), title_size, "#FFFFFF", True
            )
        self.line(
            "Joint game evidence / " + self.p.coverage + " coverage",
            M,
            H - 255,
            10,
            "#74D4E4",
        )
        self.line("Original research: " + self.p.generated_at, M, H - 274, 9, "#FFFFFF")
        self.y = H - 310
        if self.p.synthetic:
            self.paragraph(
                "SYNTHETIC DEMONSTRATION / invented research and test visuals",
                size=9,
                color="#865519",
                display=True,
                after=8,
            )
        if full_title_below:
            self.paragraph(self.p.title, size=14, display=True)
        # Only whole metadata values that fit a bounded horizontal band are selected.
        metadata = [
            (k, v) for k, v in self.p.metadata if len(_lines(v, WIDTH / 3 - 18, 9)) <= 3
        ][:3]
        if metadata:
            height = 66
            self.rect(M, self.y - height, WIDTH, height, "#EFF5F7")
            for i, (label, value) in enumerate(metadata):
                x = M + 10 + i * WIDTH / len(metadata)
                cell = WIDTH / len(metadata) - 20
                self.line(label, x, self.y - 15, 8.5, "#536A79", True)
                for j, row in enumerate(_lines(value, cell, 9)):
                    self.line(row, x, self.y - 32 - j * 12, 9)
            self.y -= height + 15
        self.paragraph("In a nutshell", size=22, display=True, after=3)
        self.paragraph(
            "Selected highlights from the saved executive summary. Complete "
            "findings and qualifications follow in the fourteen chapters.",
            size=9,
            color="#536A79",
            after=10,
        )
        brief_metrics = [
            metric
            for metric in self.p.metrics
            if len(_lines(metric.label, WIDTH / 2 - 28, 8.5)) <= 2
            and len(_lines(metric.value, WIDTH / 2 - 28, 17, True)) == 1
            and len(_lines(metric.qualification, WIDTH / 2 - 28, 8.5)) <= 3
        ][:2]
        remaining = self.y - (295 if brief_metrics else 185)
        selected = 0
        for block in self.p.highlights:
            rows = _lines(block.text, WIDTH - 18, 11)
            needed = len(rows) * 16.06 + 26
            if needed > remaining:
                continue
            self.rect(M, self.y - needed + 5, 2, needed - 5, self.accent)
            self.paragraph(block.text, indent=12, after=4)
            self.paragraph(
                "Read complete finding",
                size=8.5,
                color=self.accent,
                destination=block.references[0],
                indent=12,
                after=9,
            )
            remaining -= needed
            selected += 1
        if not selected:
            self.paragraph(
                "The saved findings require more space to retain their "
                "qualifications. Read the complete Executive summary in chapter 01.",
                size=11,
                after=8,
            )
        if brief_metrics:
            self.y = min(self.y, 286)
            cell = WIDTH / len(brief_metrics)
            for i, metric in enumerate(brief_metrics):
                x = M + i * cell
                self.rect(x, self.y - 100, cell - 8, 100, "#EFF5F7")
                for j, row in enumerate(_lines(metric.label, cell - 28, 8.5)):
                    self.line(row, x + 10, self.y - 14 - j * 11, 8.5, "#536A79")
                self.line(metric.value, x + 10, self.y - 47, 17, self.accent, True)
                for j, row in enumerate(_lines(metric.qualification, cell - 28, 8.5)):
                    self.line(row, x + 10, self.y - 66 - j * 11, 8.5, "#536A79")
            self.y -= 110
        self.y = min(172, self.y)
        self.paragraph("Scope & limitations", size=10, display=True, after=3)
        self.paragraph(self.p.scope, size=8.5, color="#536A79", after=4)
        self.paragraph(
            "Coverage is "
            + self.p.coverage
            + ". Source availability does not establish complete market knowledge. "
            "PDF export adds no research and does not refresh facts.",
            size=8.5,
            color="#536A79",
            after=4,
        )
        self.paragraph(self.assets.status, size=8.5, color="#536A79", after=0)
        if self.page != 1:
            raise PublicationLimit()

    def contents(self) -> None:
        self.new_page()
        self.heading("The research at a glance", key="contents")
        for number, section in enumerate(self.p.sections, 1):
            self.ensure(32)
            self.line(
                f"{number:02d}",
                M,
                self.y - 13,
                10,
                self.accent,
                True,
                destination=section.key,
            )
            rows = _lines(section.title, WIDTH - 130, 10.5)
            for i, row in enumerate(rows):
                self.line(
                    row, M + 30, self.y - 13 - i * 14, 10.5, destination=section.key
                )
            self.line(
                "Available" if section.status == "available" else "See limitations",
                W - M - 94,
                self.y - 13,
                8.5,
                "#536A79",
            )
            self.y -= max(32, len(rows) * 14 + 10)
        self.paragraph(
            "Sources & evidence appendix",
            size=11,
            color=self.accent,
            destination="sources",
        )
        self.paragraph(
            "Publication details & visual provenance",
            size=11,
            color=self.accent,
            destination="publication",
        )

    def body(self) -> None:
        self.new_page()
        for i, section in enumerate(self.p.sections, 1):
            self.heading(section.title, key=section.key, number=f"{i:02d}")
            self.paragraph(
                "Status: " + section.status.replace("_", " "),
                size=9,
                color="#536A79",
                after=9,
            )
            if section.key == "game_profile":
                for label, value in self.p.metadata:
                    self.paragraph(label + ": " + value, size=10)
            for block in section.blocks:
                self.block(block, anchor=True)
            if section.limitation:
                self.ensure(55)
                self.paragraph(
                    "Saved limitation / pending checks",
                    size=9,
                    color="#865519",
                    display=True,
                    after=4,
                )
                self.paragraph(section.limitation, size=10, color="#536A79", after=16)
            if section.key == "core_experience_and_differentiation":
                shot = next(
                    (
                        a
                        for a in self.assets.images
                        if a.provenance.kind == "screenshot"
                    ),
                    None,
                )
                if shot:
                    self.ensure(224)
                    self.picture(shot, M, self.y - 198, WIDTH, 198)
                    self.y -= 207
                    self.paragraph(
                        "Screenshot / presentation asset; "
                        "not additional market evidence.",
                        size=8.5,
                        color="#536A79",
                    )
        self.new_page()
        self.heading("Sources & evidence", key="sources")
        self.paragraph(
            "All retained facts are listed below. Claim IDs identify cited facts; "
            "evidence-only entries were retained without becoming a selected claim. "
            "This appendix is a public presentation of evidence, "
            "not an internal execution trace.",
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
            self.paragraph(source.key, size=8.5, color="#536A79", after=4)
            self.paragraph(
                source.scope + "; retrieved " + source.retrieved_at,
                size=9,
                color="#536A79",
                after=4,
            )
            self.paragraph(
                source.url, size=8.5, color=self.accent, url=source.url, after=13
            )
        self.paragraph("Saved source outcomes", size=14, display=True, keep_after=70)
        for block in self.p.outcomes:
            self.block(block)
        for fact in self.p.facts:
            claim_mapping = (
                ", ".join(f"[{self.citations[key]}] {key}" for key in fact.claims)
                or "Evidence only; not selected as a claim"
            )
            tail_height = sum(
                len(_lines(text, WIDTH, 8.5)) * 12.41 + after
                for text, after in (
                    ("Locator: " + fact.locator, 4),
                    ("Claims: " + claim_mapping, 4),
                    ("Source: " + fact.source, 13),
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
                "Locator: " + fact.locator, size=8.5, color="#536A79", after=4
            )
            self.paragraph(
                "Claims: " + claim_mapping,
                size=8.5,
                color="#536A79",
                after=4,
            )
            self.paragraph(
                "Source: " + fact.source,
                size=8.5,
                color=self.accent,
                destination=fact.source,
                after=13,
            )
        self.new_page()
        self.heading("Publication & provenance", key="publication")
        for label, value in (
            ("Original research", self.p.generated_at),
            ("PDF exported", self.p.exported_at),
            ("Template", self.p.template_version),
            ("Fonts", self.font_version),
            ("Canonical JSON SHA-256", self.p.canonical_sha256),
        ):
            self.paragraph(label, size=9, color="#536A79", display=True, after=3)
            self.paragraph(value, size=10)
        self.paragraph(
            "The canonical JSON and Markdown remain the immutable originals. "
            "Export time does not refresh research, price quotes, source rights "
            "or report acceptance. No new model research call, report slot or fee "
            "operation is created; rendering and optional image requests still "
            "consume computing/network resources.",
            size=10,
        )
        self.paragraph(self.assets.status, size=10)
        for asset in self.assets.images:
            p = asset.provenance
            self.paragraph(
                f"IGDB {p.game_id} / {p.kind} {p.asset_id} / {p.image_id}",
                size=11,
                display=True,
            )
            self.paragraph(
                f"{p.width} x {p.height}px; requested {p.size}; "
                f"fetched {p.fetched_at}.\nReceived SHA-256: {p.received_sha256}\n"
                f"Embedded safe-image SHA-256: {p.safe_sha256}\n"
                f"Use basis: {p.use_basis}",
                size=9,
            )
            self.paragraph(p.source_url, size=8.5, color=self.accent, url=p.source_url)
        self.paragraph(
            "Image availability is separate from six-stream research coverage. "
            "IGDB is the retrieval service; it is not asserted to own all image "
            "copyrights. Images are held only for this export unless separately "
            "retained. Later exports may receive different assets; future "
            "recovery of unsaved image bytes is not promised.",
            size=9,
            color="#536A79",
        )

    def finish(self) -> bytes:
        self.cover()
        self.contents()
        self.body()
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
