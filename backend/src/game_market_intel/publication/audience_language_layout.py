"""Paginated language listings; absence means unknown, never unsupported."""

from __future__ import annotations

from typing import TYPE_CHECKING

from reportlab.pdfbase.pdfdoc import PDFString  # type: ignore[import-untyped]

from game_market_intel.publication.commercial_layout import words
from game_market_intel.sources.igdb_language_support import (
    IgdbLanguage,
    IgdbLanguageSupportRow,
    IgdbLanguageSupports,
)

if TYPE_CHECKING:
    from game_market_intel.publication.renderer import _Layout


def language_gap(layout: _Layout, coverage: IgdbLanguageSupports | None) -> str:
    language = layout.p.report_language
    if coverage is None:
        return words(
            language,
            "No saved language coverage is available.",
            "没有可读取的已保存语言资料。",
            "沒有可讀取的已儲存語言資料。",
        )
    if coverage.reason in {"too_many_relations", "projection_too_large"}:
        return words(
            language,
            "The source language list exceeded the accepted size; "
            "no shortened list is presented.",
            "来源语言列表超过接受上限，未展示截短的列表。",
            "來源語言清單超過接受上限，未展示截短的清單。",
        )
    if coverage.reason in {"not_returned", "null", "empty"}:
        return words(
            language,
            "This source snapshot supplied no language list.",
            "该来源快照未提供语言列表。",
            "該來源快照未提供語言清單。",
        )
    return words(
        language,
        "No usable language entries were retained.",
        "未保留可用的语言记录。",
        "未保留可用的語言紀錄。",
    )


def language_groups(
    coverage: IgdbLanguageSupports,
) -> tuple[tuple[IgdbLanguageSupportRow, ...], ...]:
    # Equal labels can have distinct identities. Never join by text or locale.
    groups: dict[int, list[IgdbLanguageSupportRow]] = {}
    for row in coverage.rows:
        groups.setdefault(row.language.id, []).append(row)
    return tuple(tuple(rows) for rows in groups.values())


def _language_label(identity: IgdbLanguage, linked: bool) -> tuple[str, str | None]:
    from game_market_intel.publication.renderer import font_covers

    fields = tuple(
        dict.fromkeys(
            v for v in (identity.name, identity.native_name, identity.locale) if v
        )
    )
    exact = " · ".join(fields)
    if linked:
        printable = tuple(v for v in fields if font_covers(v))
        if printable != fields:
            return " · ".join(printable) or f"IGDB #{identity.id}", exact
    return exact, None


def language_table(
    layout: _Layout,
    coverage: IgdbLanguageSupports,
    *,
    game_title: str,
    evidence_destination: str,
) -> None:
    from game_market_intel.publication.renderer import BOTTOM, WIDTH, M, _lines

    language = layout.p.report_language
    groups = language_groups(coverage)
    # Body overview only: the appendix retains every exact source relation.
    visible = groups[:24]
    evidence_url = layout.p.saved_evidence_url
    labels = {
        group[0].language.id: _language_label(
            group[0].language, evidence_url is not None
        )
        for group in visible
    }
    layout.paragraph(
        words(
            language,
            "IGDB lists support for this game record, without platform or edition "
            "coverage. “Not listed” means unknown, not unsupported. "
            "Source language names are retained.",
            "IGDB 列出的是该游戏档案的支持情况，未区分平台或版本。"
            "“未列出”表示未知，不代表不支持。语言名称保留来源用语。",
            "IGDB 列出的是該遊戲檔案的支援情況，未區分平台或版本。"
            "「未列出」表示未知，不代表不支援。語言名稱保留來源用語。",
        ),
        size=9,
        color="#536A79",
        keep_after=70 if coverage.rows else 28,
    )
    if not coverage.rows:
        layout.paragraph(language_gap(layout, coverage))
    else:
        if len(groups) > len(visible):
            layout.paragraph(
                words(
                    language,
                    f"Overview: first {len(visible)} of {len(groups)} languages, "
                    "in source order, not a ranking. View the complete saved list "
                    "through the language evidence appendix.",
                    f"概览：按来源顺序显示 {len(groups)} 种语言中的前 "
                    f"{len(visible)} 种，不代表优先排名。"
                    "通过语言证据附录核对完整列表。",
                    f"概覽：依來源順序顯示 {len(groups)} 種語言中的前 "
                    f"{len(visible)} 種，不代表優先排名。"
                    "透過語言證據附錄核對完整清單。",
                ),
                size=9,
                color=layout.accent,
                destination=evidence_destination,
                keep_after=70,
            )
        if any(original is not None for _, original in labels.values()):
            layout.paragraph(
                words(
                    language,
                    "Follow linked language names to their saved original spellings.",
                    "点击带链接的语言名称，可在已保存的报告中查看原文拼写。",
                    "點選帶連結的語言名稱，可在已儲存的報告中查看原文拼寫。",
                ),
                size=9,
                url=evidence_url,
                color=layout.accent,
                keep_after=70,
            )
        headers = (
            words(language, "Language", "语言", "語言"),
            words(language, "Interface", "界面", "介面"),
            words(language, "Subtitles", "字幕", "字幕"),
            words(language, "Audio", "音频", "音訊"),
        )
        widths = (WIDTH * 0.4, WIDTH * 0.2, WIDTH * 0.2, WIDTH * 0.2)
        offsets = (0.0, widths[0], sum(widths[:2]), sum(widths[:3]))
        need_header = True
        for group in visible:
            identity = group[0].language
            label, original = labels[identity.id]
            kinds = {row.language_support_type.kind for row in group}
            cells = (
                label,
                *(
                    words(language, "Listed", "已列出", "已列出")
                    if kind in kinds
                    else words(language, "Not listed", "未列出", "未列出")
                    for kind in ("interface", "subtitles", "audio")
                ),
            )
            lines = tuple(
                _lines(cell, width - 16, 9)
                for cell, width in zip(cells, widths, strict=True)
            )
            height = max(len(cell) for cell in lines) * 14 + 14
            if layout.y - height - (30 if need_header else 0) < BOTTOM:
                layout.new_page()
                layout.paragraph(
                    game_title
                    + " · "
                    + words(language, "Language support", "语言支持", "語言支援"),
                    size=10,
                    after=5,
                    keep_after=30 + height,
                )
                need_header = True
            if need_header:
                layout.rect(M, layout.y - 25, WIDTH, 25, "#EEF1ED")
                for label, offset in zip(headers, offsets, strict=True):
                    layout.line(label, M + offset + 8, layout.y - 16, size=9)
                layout.y -= 30
                need_header = False
            for cell, offset in zip(lines, offsets, strict=True):
                for index, line in enumerate(cell):
                    layout.line(
                        line,
                        M + offset + 8,
                        layout.y - 14 - index * 14,
                        size=9,
                        color=layout.accent if offset == 0 and original else "#172D3D",
                    )
            if evidence_url and original is not None:
                # Preserve the exact spelling as Unicode in the link annotation.
                layout.canvas.linkURL(
                    evidence_url,
                    (M, layout.y - height, M + widths[0], layout.y),
                    thickness=0,
                    Contents=PDFString(original),
                )
            layout.y -= height
            layout.rect(M, layout.y, WIDTH, 0.5, "#CFDBDF")
        layout.y -= 12
        # Unknown source labels remain explicit for the overview, without
        # guessing that “Voice” means Audio. The appendix lists all types.
        for group in visible:
            other = tuple(
                dict.fromkeys(
                    row.language_support_type.name
                    for row in group
                    if row.language_support_type.kind == "other"
                )
            )
            if other:
                identity = group[0].language
                label, original = labels[identity.id]
                preferred = identity.name or identity.native_name or identity.locale
                layout.paragraph(
                    (label if original else preferred or label)
                    + ": "
                    + words(
                        language,
                        "Other source types: ",
                        "其他来源类型：",
                        "其他來源類型：",
                    )
                    + " · ".join(other),
                    size=9,
                )
    if coverage.omissions:
        count = len(coverage.omissions)
        layout.paragraph(
            words(
                language,
                f"Excluded source entries: {count}. All usable entries, exclusion "
                "reasons and original positions can be checked "
                "through the evidence appendix.",
                f"{count} 条来源记录未收录。可通过证据附录核对全部可用记录、"
                "未收录原因与原始位置。",
                f"{count} 條來源紀錄未收錄。可透過證據附錄核對全部可用紀錄、"
                "未收錄原因與原始位置。",
            ),
            size=9,
            color="#536A79",
        )
