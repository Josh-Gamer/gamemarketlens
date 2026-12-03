"""Compact PDF evidence entries; all internal citation targets remain present."""

from __future__ import annotations

from typing import TYPE_CHECKING

from game_market_intel.publication.appendix import evidence_link, excerpt
from game_market_intel.publication.appendix_reuse import return_links
from game_market_intel.publication.commercial_layout import words

if TYPE_CHECKING:
    from game_market_intel.publication.model import (
        PublicationClaim,
        PublicationFact,
        PublicationSection,
    )
    from game_market_intel.publication.renderer import _Layout


def original_notes(layout: _Layout) -> None:
    """Share identical notes only; retain every chapter's own navigation."""
    from game_market_intel.publication.renderer import WIDTH, _lines

    groups: dict[tuple[str, str], list[PublicationSection]] = {}
    for section in layout.p.sections:
        if section.reader_notes and section.limitation:
            # No normalization or semantic merging of distinct qualifications.
            key = (
                section.limitation,
                "" if layout.p.saved_evidence_url else section.key,
            )
            groups.setdefault(key, []).append(section)
    for (note, _), sections in groups.items():
        shared = len(sections) > 1
        title = (
            words(
                layout.p.report_language,
                "Shared original note",
                "共用的原始说明",
                "共用的原始說明",
            )
            if shared
            else layout.copy("Original saved note / ") + sections[0].title
        )
        links = [
            (
                layout.copy("Return to chapter note")
                + (" / " + section.title if shared else ""),
                "note-reading-" + section.key,
            )
            for section in sections
        ]
        tail = sum(
            len(_lines(label, WIDTH, 9)) * 9 * 1.46
            + (14 if index == len(links) - 1 else 5)
            for index, (label, _) in enumerate(links)
        )
        note_rows = len(_lines(note, WIDTH, 10))
        first_note = min(note_rows, 2) * 10 * 1.46
        if note_rows <= 2:
            first_note += 7 + tail
        layout.paragraph(
            title,
            size=11,
            display=True,
            keep_after=max(45, first_note),
            destinations=tuple("note-original-" + s.key for s in sections),
        )
        # The final note lines and their return links move together.
        layout.paragraph(note, size=10, color="#536A79", after=7, keep_after=tail)
        for index, (label, target) in enumerate(links):
            layout.paragraph(
                label,
                size=9,
                color=layout.accent,
                destination=target,
                after=14 if index == len(links) - 1 else 5,
            )


def introduction(layout: _Layout) -> None:
    if not layout.p.saved_evidence_url:
        return
    layout.heading(
        words(
            layout.p.report_language,
            "How to check the evidence",
            "如何核对证据",
            "如何核對證據",
        ),
        key="evidence-guide",
        keep_after=130,
    )
    layout.paragraph(
        words(
            layout.p.report_language,
            "This concise appendix keeps citation targets, source details, "
            "important limitations and contrasting evidence. Long passages may be "
            "marked as opening excerpts. Translation originals remain in this PDF. "
            "Repeated source passages link to one retained entry in this appendix. "
            "Full retained records and technical details are available in "
            "the saved report's Evidence view and original export.",
            "本附录保留引用编号、来源信息、重要限制和相反证据；长段原文可能标为开头摘录。"
            "译文对应原文仍保留在 PDF 中；重复来源段落链接到本附录中的同一条记录。"
            "完整记录与技术明细可在已保存报告的 Evidence "
            "和原始导出中核对。",
            "本附錄保留引用編號、來源資訊、重要限制和相反證據；長段原文可能標為開頭摘錄。"
            "譯文對應原文仍保留在 PDF 中；重複來源段落連結到本附錄中的同一筆紀錄。"
            "完整紀錄與技術明細可在已儲存報告的 Evidence "
            "和原始匯出中核對。",
        ),
        size=10,
    )
    evidence_link(layout)
    layout.paragraph(
        words(
            layout.p.report_language,
            "Saved Evidence requires the report owner's normal access; "
            "this link grants no sharing permission. Original-source websites "
            "may change or become unavailable. "
            "Opening either link does not refresh this report.",
            "已保存的 Evidence 仍需报告所属账户的正常访问权限，此链接不授予分享权限。"
            "原来源网页可能变化或无法访问；打开链接不会更新本报告。",
            "已儲存的 Evidence 仍需報告所屬帳戶的正常存取權限，此連結不授予分享權限。"
            "原來源網頁可能變化或無法存取；開啟連結不會更新本報告。",
        ),
        size=9,
        color="#536A79",
    )


def claim_row(
    layout: _Layout, claim: PublicationClaim, chapter: str, *, show_chapter: bool
) -> None:
    from game_market_intel.publication.evidence_copy import evidence_text
    from game_market_intel.publication.renderer import BOTTOM, WIDTH, M, _lines

    inset = WIDTH * 0.42
    text = f"[{layout.citations[claim.key]}] " + evidence_text(
        layout.p.report_language, claim.classification
    )
    lines = _lines(text, inset - 12, 9)
    keys = (*claim.facts, *claim.sources)
    height = max(len(lines) * 13.5 + 4, reference_height(layout, keys, inset=inset))
    required = height + (42 if claim.original_text else 0)
    if show_chapter or layout.y - required < BOTTOM:
        layout.paragraph(
            chapter,
            size=10,
            display=True,
            color=layout.accent,
            destination=claim.section,
            after=5,
            keep_after=required,
        )
    layout.ensure(required)
    layout.anchor(claim.key)
    start = layout.y
    reading = "reading-" + claim.key
    destination = reading if reading in layout.anchors else claim.section
    for i, line in enumerate(lines):
        layout.line(line, M, start - 10 - 13.5 * i, 9, destination=destination)
    references(layout, keys, inset=inset)
    layout.y = min(layout.y, start - height)


def reference_height(
    layout: _Layout, keys: tuple[str, ...], *, inset: float = 0
) -> float:
    from reportlab.pdfbase import pdfmetrics  # type: ignore[import-untyped]

    from game_market_intel.publication.renderer import WIDTH

    used = 0.0
    rows = 1
    for key in keys:
        width = (
            float(pdfmetrics.stringWidth(f"[{layout.citations[key]}]", "GMLText", 9))
            + 10
        )
        if used + width > WIDTH - inset:
            rows += 1
            used = 0.0
        used += width
    return rows * 18 + 4


def references(layout: _Layout, keys: tuple[str, ...], *, inset: float = 0) -> None:
    """Wrap links using the same widths reserved after their source text."""
    from reportlab.pdfbase import pdfmetrics

    from game_market_intel.publication.renderer import M, W

    x = M + inset
    layout.ensure(18)
    for key in keys:
        label = f"[{layout.citations[key]}]"
        width = float(pdfmetrics.stringWidth(label, "GMLText", 9)) + 10
        if x + width > W - M:
            layout.y -= 18
            layout.ensure(18)
            x = M + inset
        layout.line(label, x, layout.y - 10, 9, layout.accent, destination=key)
        x += width
    layout.y -= 22


def reading_fact_keys(layout: _Layout) -> set[str]:
    """Keep every record used in a chapter, translation or reviewed finding."""
    keys = {key for claim in layout.p.claims for key in claim.facts}
    blocks = (
        *layout.p.highlights,
        *layout.p.outcomes,
        *(block for section in layout.p.sections for block in section.blocks),
    )
    for block in blocks:
        keys.update(block.references)
        if block.original_reference:
            keys.add(block.original_reference)
    if layout.p.strategy:
        keys.update(row.original_fact_id for row in layout.p.strategy.evidence)
    keys.update(
        fact.key
        for fact in layout.p.facts
        if fact.translation_claims or fact.translation_reading
    )
    return keys


def additional_records(layout: _Layout, records: list[PublicationFact]) -> None:
    """Keep citation targets and link to the full saved records."""
    if not records:
        return
    language = layout.p.report_language
    layout.paragraph(
        words(
            language, "Additional retained records", "其他已保存记录", "其他已儲存記錄"
        ),
        size=12,
        display=True,
        after=5,
        keep_after=44,
    )
    by_source: dict[str, list[PublicationFact]] = {}
    for record in records:
        by_source.setdefault(record.source, []).append(record)
    for source in layout.p.sources:
        if source.key not in by_source:
            continue
        group = by_source[source.key]
        labels = ", ".join(f"[{layout.citations[f.key]}]" for f in group)
        layout.paragraph(
            f"{source.attribution} · {labels}",
            size=9,
            color=layout.accent,
            destinations=tuple(f.key for f in group),
            destination=source.key,
            after=5,
        )
    evidence_link(layout)


def citation_location(layout: _Layout, fact: PublicationFact) -> tuple[str, str | None]:
    if fact.claims:
        claims = ", ".join(f"[{layout.citations[key]}] {key}" for key in fact.claims)
        return layout.copy("Claims: ") + claims, None
    chapter = layout.cited_chapters.get(fact.key)
    if chapter is not None:
        return layout.copy("Cited in {chapter}", chapter=chapter), "passage-" + fact.key
    return layout.copy("Retained source record"), None


def fact_entry(layout: _Layout, fact: PublicationFact) -> None:
    from game_market_intel.publication.renderer import WIDTH, _lines

    source = next(row for row in layout.p.sources if row.key == fact.source)
    locations: list[tuple[str, str | None]] = list(return_links(layout, fact.key))
    if not fact.claims:
        locations.append(citation_location(layout, fact))
    return_height = sum(
        len(_lines(label, WIDTH, 9)) * 9 * 1.46 + 9 for label, _ in locations
    )
    counter_ids = {
        evidence_id
        for item in (layout.p.strategy.findings if layout.p.strategy else ())
        for evidence_id in item.finding.counterevidence
    }
    is_counter = any(
        row.evidence_id in counter_ids and row.original_fact_id == fact.key
        for row in (layout.p.strategy.evidence if layout.p.strategy else ())
    )
    layout.ensure(100)
    layout.anchor(fact.key)
    layout.paragraph(
        f"[{layout.citations[fact.key]}] {source.attribution} · {fact.qualifications}",
        size=10,
        color=layout.accent,
        keep_after=40,
        after=5,
    )
    excerpt(
        layout,
        fact.text,
        preserve=is_counter
        or bool(fact.translation_claims)
        or fact.translation_reading,
        keep_after=reference_height(layout, (fact.source, *fact.claims))
        + return_height,
    )
    references(layout, (fact.source, *fact.claims))
    for label, destination in locations:
        layout.paragraph(
            label,
            size=9,
            destination=destination,
            color=layout.accent if destination else "#536A79",
        )
    for key in fact.translation_claims:
        layout.translation_return(key)
    if fact.translation_reading:
        layout.translation_return(fact.key)
