"""Compact platform-bound play tables and retained-source PDF evidence."""

from __future__ import annotations

from typing import TYPE_CHECKING

from game_market_intel.publication.commercial_layout import words
from game_market_intel.research_reports.audience_presentation import SubjectPlayReading
from game_market_intel.sources.igdb_multiplayer_modes import (
    IgdbMultiplayerModes,
    MultiplayerFeatures,
    MultiplayerRow,
)

if TYPE_CHECKING:
    from game_market_intel.publication.renderer import _Layout

PLAY_SECTION = "core_experience_and_differentiation"


def play_groups(coverage: IgdbMultiplayerModes) -> tuple[MultiplayerRow, ...]:
    groups: list[MultiplayerRow] = []
    for row in coverage.rows:
        previous = next(
            (
                item
                for item in groups
                if row.platform
                and item.platform
                and row.platform.id == item.platform.id
            ),
            None,
        )
        if previous is None:
            groups.append(row)
            continue
        values = previous.features.model_dump()
        for key, value in row.features.model_dump().items():
            if value is not None and not (type(value) is int and value == 0):
                values[key] = value
        platform = previous.platform
        if platform and platform.name is None and row.platform:
            platform = row.platform
        groups[groups.index(previous)] = previous.model_copy(
            update={"features": MultiplayerFeatures(**values), "platform": platform}
        )
    return tuple(groups)


def _platform(layout: _Layout, row: MultiplayerRow) -> str:
    if row.platform:
        return row.platform.name or words(
            layout.p.report_language, "Platform ID ", "平台来源编号 ", "平台來源編號 "
        ) + str(row.platform.id)
    return words(
        layout.p.report_language,
        "Platform unspecified · entry ",
        "未注明平台 · 记录 ",
        "未註明平台 · 紀錄 ",
    ) + str(row.source_index + 1)


def _flag(layout: _Layout, value: bool | None) -> str:
    return words(
        layout.p.report_language,
        *(
            ("Supported", "支持", "支援")
            if value is True
            else ("Not supported", "不支持", "不支援")
            if value is False
            else ("Not supplied", "未提供", "未提供")
        ),
    )


def _players(layout: _Layout, value: int | None) -> str:
    return (
        words(
            layout.p.report_language, f"{value} players", f"{value} 人", f"{value} 人"
        )
        if value
        else _flag(layout, None)
    )


def platform_table(layout: _Layout, row: MultiplayerRow) -> None:
    from game_market_intel.publication.renderer import WIDTH, M, _lines

    language, f = layout.p.report_language, row.features
    headers = (
        words(language, "Setting", "场景", "情境"),
        words(
            language, "Co-op / player limit", "合作支持／人数上限", "合作支援／人數上限"
        ),
        words(language, "Total player limit", "总人数上限", "總人數上限"),
    )
    cells = [headers]
    for label, support, coop, total in (
        (
            words(language, "Local / offline", "本地／离线", "本機／離線"),
            f.offlinecoop,
            f.offlinecoopmax,
            f.offlinemax,
        ),
        (
            words(language, "Online", "联机", "連線"),
            f.onlinecoop,
            f.onlinecoopmax,
            f.onlinemax,
        ),
    ):
        detail = _flag(layout, support)
        if support is True or coop:
            detail += (
                " · "
                + words(language, "Limit: ", "上限：", "上限：")
                + _players(layout, coop)
            )
        cells.append((label, detail, _players(layout, total)))
    widths = (WIDTH * 0.24, WIDTH * 0.44, WIDTH * 0.32)
    offsets = (0.0, widths[0], widths[0] + widths[1])
    measured = [
        tuple(
            _lines(cell, width - 16, 10)
            for cell, width in zip(record, widths, strict=True)
        )
        for record in cells
    ]
    heights = [max(len(cell) for cell in record) * 15 + 14 for record in measured]
    layout.paragraph(_platform(layout, row), size=11, keep_after=sum(heights) + 12)
    for index, (record, height) in enumerate(zip(measured, heights, strict=True)):
        if index == 0:
            layout.rect(M, layout.y - height, WIDTH, height, "#EEF1ED")
        for lines, offset in zip(record, offsets, strict=True):
            for line_no, line in enumerate(lines):
                layout.line(line, M + offset + 8, layout.y - 15 - line_no * 15, size=10)
        layout.y -= height
        layout.rect(M, layout.y, WIDTH, 0.5, "#CFDBDF")
    layout.y -= 10
    labels = (
        (f.campaigncoop, ("Campaign co-op", "战役合作", "戰役合作")),
        (f.dropin, ("Drop-in play", "中途加入", "中途加入")),
        (f.lancoop, ("LAN co-op", "局域网合作", "區域網路合作")),
        (f.splitscreen, ("Split screen", "分屏", "分割畫面")),
        (f.splitscreenonline, ("Online split screen", "联机分屏", "連線分割畫面")),
    )
    known = [
        words(language, *label) + ": " + _flag(layout, value)
        for value, label in labels
        if value is not None
    ]
    if known:
        layout.paragraph(" · ".join(known), size=9, color="#536A79", after=14)


def section(layout: _Layout, key: str) -> None:
    from game_market_intel.publication.audience_layout import language_sources

    if key != PLAY_SECTION:
        return
    sources = language_sources(layout)
    play = [
        (index, s)
        for index, s in enumerate(sources, 1)
        if isinstance(s, SubjectPlayReading)
    ]
    if not play:
        return
    language = layout.p.report_language
    layout.paragraph(
        words(
            language, "Play modes and player limits", "游玩方式与人数", "遊玩方式與人數"
        ),
        size=13,
        keep_after=150,
    )
    layout.paragraph(
        words(
            language,
            "IGDB lists each platform separately. Co-op and total player limits "
            "differ; missing or zero limits remain unknown. Unlisted features and "
            "current online service availability cannot be confirmed.",
            "IGDB 按平台记载游玩方式。合作人数上限与总人数上限不同；"
            "缺失或零值仍属未知。"
            "未列出的特征及当前联机服务可用性无法确认。",
            "IGDB 按平台記載遊玩方式。合作人數上限與總人數上限不同；"
            "缺失或零值仍屬未知。"
            "未列出的特徵及目前連線服務可用性無法確認。",
        ),
        size=9,
        color="#536A79",
        keep_after=110,
    )
    for index, subject in play:
        assert subject.source is not None
        coverage = subject.multiplayer
        groups = play_groups(coverage)
        layout.paragraph(
            subject.source.title + f" [L{index}]",
            size=12,
            keep_after=210 if len(groups) > 3 or coverage.omissions else 150,
            destination="audience-evidence-" + subject.subject_id,
        )
        if not groups:
            layout.paragraph(
                words(
                    language,
                    "No usable play-mode listing was saved; "
                    "single-player-only play is not established.",
                    "未保存可用的游玩方式资料，不能据此判断游戏只能单人游玩。",
                    "未儲存可用的遊玩方式資料，不能據此判斷遊戲只能單人遊玩。",
                ),
                size=10,
            )
        if len(groups) > 3 or coverage.omissions:
            layout.paragraph(
                words(
                    language,
                    f"Overview: {min(3, len(groups))} of {len(groups)} platform "
                    "records in source order; "
                    f"{len(coverage.omissions)} excluded source entries. "
                    "Full coverage is in the evidence appendix.",
                    f"概览按来源顺序展示 {len(groups)} 项平台记录中的"
                    f"前 {min(3, len(groups))} 项；"
                    f"{len(coverage.omissions)} 条来源记录未采用。完整覆盖见证据附录。",
                    f"概覽依來源順序展示 {len(groups)} 項平台紀錄中的"
                    f"前 {min(3, len(groups))} 項；"
                    f"{len(coverage.omissions)} 條來源紀錄未採用。完整涵蓋見證據附錄。",
                ),
                size=9,
                keep_after=125,
                color=layout.accent,
                destination="audience-evidence-" + subject.subject_id,
            )
        for row in groups[:3]:
            platform_table(layout, row)


def evidence(layout: _Layout, subject: SubjectPlayReading) -> None:
    language, coverage = layout.p.report_language, subject.multiplayer
    layout.paragraph(
        words(language, "Saved play structure", "已保存的玩法结构", "已儲存的玩法結構"),
        size=11,
        keep_after=55,
    )
    if layout.p.saved_evidence_url:
        layout.paragraph(
            words(
                language,
                f"{len(coverage.rows)} saved play records; "
                f"{len(coverage.omissions)} excluded entries. "
                "Platform identities, exact limits and missing fields "
                "are available in saved Evidence.",
                f"已保存 {len(coverage.rows)} 条玩法记录，"
                f"另有 {len(coverage.omissions)} 条记录未采用。"
                "平台身份、确切人数上限及缺失字段可在已保存 Evidence 中核对。",
                f"已儲存 {len(coverage.rows)} 條玩法紀錄，"
                f"另有 {len(coverage.omissions)} 條紀錄未採用。"
                "平台身分、確切人數上限及缺失欄位可在已儲存 Evidence 中核對。",
            ),
            size=10,
        )
        # The paired language summary below supplies the shared Evidence link.
    else:
        # Standalone exports retain exact records; no link can replace them.
        for row in coverage.rows:
            layout.paragraph(
                _platform(layout, row)
                + (f" · platform ID {row.platform.id}" if row.platform else "")
                + f" · {row.locator} · ID {row.id}",
                size=10,
                keep_after=55,
            )
            values = [
                key + ": " + ("null" if value is None else str(value).lower())
                for key, value in row.features.model_dump().items()
            ]
            layout.paragraph(" · ".join(values), size=9, after=12)
        for omission in coverage.omissions:
            layout.paragraph(
                f"/multiplayer_modes/{omission.source_index}: {omission.reason}", size=9
            )
        if not coverage.rows:
            layout.paragraph("multiplayer_modes: " + str(coverage.reason), size=9)
    layout.paragraph(
        words(
            language,
            "Return to play modes and player limits",
            "返回游玩方式与人数",
            "返回遊玩方式與人數",
        ),
        size=9,
        color=layout.accent,
        destination=PLAY_SECTION,
        after=14,
    )
