"""Shared strategic reader data rendered as bounded text and vector figures."""

from __future__ import annotations

from typing import TYPE_CHECKING

from game_market_intel.publication.dates import reader_note_timestamps, reader_timestamp
from game_market_intel.research_reports.strategy_figures import (
    StrategyFigure,
)
from game_market_intel.research_reports.strategy_presentation import (
    CompetitionPresentation,
)

if TYPE_CHECKING:
    from game_market_intel.publication.renderer import _Layout


def _text(layout: _Layout, en: str, cn: str, tw: str) -> str:
    language = layout.p.report_language
    return cn if language == "zh-CN" else tw if language == "zh-TW" else en


def _reference_rows(
    layout: _Layout, keys: tuple[str, ...]
) -> list[list[tuple[str, str, float]]]:
    from reportlab.pdfbase.pdfmetrics import stringWidth  # type: ignore[import-untyped]

    from game_market_intel.publication.renderer import WIDTH

    rows: list[list[tuple[str, str, float]]] = []
    used = 0.0
    for key in keys:
        label = "[" + layout.strategy_citations[key] + "]"
        width = float(stringWidth(label, "GMLText", 8.5)) + 9
        if not rows or used + width > WIDTH:
            rows.append([])
            used = 0.0
        rows[-1].append((label, key, width))
        used += width
    return rows


def _references(layout: _Layout, keys: tuple[str, ...]) -> None:
    from game_market_intel.publication.renderer import M

    for row in _reference_rows(layout, keys):
        layout.ensure(18)
        x = M
        for label, key, width in row:
            layout.line(
                label,
                x,
                layout.y - 9,
                8.5,
                layout.accent,
                destination="strategy-" + key,
            )
            x += width
        layout.y -= 18


def section(layout: _Layout, section_id: str) -> None:
    value = layout.p.strategy
    if value is None:
        return
    language = layout.p.report_language or "en"
    if section_id == "executive_summary":
        layout.paragraph(
            _text(layout, "Strategic research", "战略研究", "策略研究"),
            size=14,
            display=True,
            keep_after=40,
        )
        layout.paragraph(
            ("SYNTHETIC / " if value.synthetic else "")
            + value.scope.purpose
            + " / "
            + value.scope.platform
            + " / "
            + value.scope.region
            + " / "
            + reader_timestamp(value.scope.as_of),
            size=9,
        )
        layout.paragraph(
            _text(
                layout,
                "Selected saved evidence; no source refresh. "
                "Analysis judgements are conditional, not new facts.",
                "仅使用所选已保存证据，未刷新来源。分析判断带有条件，并非新增事实。",
                "僅使用所選已儲存證據，未更新來源。分析判斷帶有條件，並非新增事實。",
            ),
            size=9,
        )
    for row in value.findings:
        finding = row.finding
        summary = section_id == "executive_summary"
        if not (
            finding.section == section_id
            or summary
            and finding.finding_id in value.executive_finding_ids
        ):
            continue
        layout.ensure(100)
        if not summary or finding.section == section_id:
            layout.anchor("strategy-finding-" + finding.finding_id)
        label = (
            _text(layout, "Recommendation", "建议", "建議")
            if finding.kind == "recommendation"
            else _text(layout, "Scenario assumption", "情景假设", "情境假設")
            if finding.kind == "scenario_assumption"
            else _text(layout, "Analysis judgement", "分析判断", "分析判斷")
        )
        confidence = {
            "limited": _text(layout, "limited", "有限", "有限"),
            "moderate": _text(layout, "moderate", "中等", "中等"),
            "strong": _text(layout, "strong", "较强", "較強"),
        }[row.confidence]
        layout.paragraph(label + " / " + confidence, size=9, color=layout.accent)
        layout.paragraph(finding.text.read(language), size=12, display=True)
        layout.paragraph(finding.rationale.read(language))
        for title, wording in (
            (_text(layout, "Condition", "适用条件", "適用條件"), finding.condition),
            (
                _text(layout, "Validation metric", "验证指标", "驗證指標"),
                finding.validation_metric,
            ),
            (
                _text(layout, "Stop condition", "停止条件", "停止條件"),
                finding.stop_condition,
            ),
        ):
            if wording is not None:
                layout.paragraph(title + ": " + wording.read(language), size=10)
        if finding.priority:
            priorities = {
                "high": _text(layout, "High", "高", "高"),
                "medium": _text(layout, "Medium", "中", "中"),
                "low": _text(layout, "Low", "低", "低"),
            }
            layout.paragraph(
                _text(layout, "Priority", "优先级", "優先級")
                + ": "
                + priorities[finding.priority],
                size=10,
            )
        _references(layout, finding.supports)
        if finding.counterevidence:
            layout.paragraph(_text(layout, "Counterevidence", "反证", "反證"), size=9)
            _references(layout, finding.counterevidence)
        layout.paragraph(finding.limitations.read(language), size=9, color="#845820")
        layout.paragraph(
            _text(
                layout, "(AI independent review: ", "（AI 独立审查：", "（AI 獨立審查："
            )
            + row.review.reason.read(language)
            + _text(layout, ")", "）", "）"),
            size=9,
            color="#536A79",
            after=16,
        )
    for figure in value.figures:
        if figure.section == section_id:
            _figure(layout, figure)
    if isinstance(value, CompetitionPresentation):
        from game_market_intel.publication.competition import (
            section as competition_section,
        )

        competition_section(layout, section_id, value)


def _figure(layout: _Layout, figure: StrategyFigure) -> None:
    from game_market_intel.publication.renderer import BOTTOM, TOP, WIDTH, M, _lines

    language = layout.p.report_language or "en"
    height = 160.0 + len(_lines(figure.title.read(language), WIDTH, 14, True)) * 21
    height += len(_lines(figure.caption.read(language), WIDTH, 10)) * 15
    height += len(_lines(figure.limitations.read(language), WIDTH, 9)) * 14
    for row in figure.rows:
        height += len(_lines(row.label, WIDTH, 11, True)) * 17 + 9
        height += (
            71
            if figure.kind == "price_bars" and row.extent is not None
            else len(_lines(row.text or "Unknown / not comparable", WIDTH, 10)) * 15 + 9
        )
        height += len(_reference_rows(layout, row.evidence_ids)) * 18
    layout.ensure(min(TOP - BOTTOM - 130, height))
    layout.anchor("strategy-" + figure.figure_id)
    layout.paragraph(figure.title.read(language), size=14, display=True)
    layout.paragraph(figure.caption.read(language), size=10)
    layout.paragraph(reader_note_timestamps(figure.scope), size=8.5, color="#536A79")
    if figure.kind == "price_bars":
        layout.paragraph(
            _text(layout, "Zero-based axis", "零起点坐标轴", "零起點座標軸")
            + f": 0 - {figure.axis_max} {figure.unit}",
            size=9,
        )
    for row in figure.rows:
        page = layout.page
        row_height = len(_lines(row.label, WIDTH, 11, True)) * 17 + 110
        layout.ensure(min(TOP - BOTTOM, row_height))
        if layout.page != page:
            layout.paragraph(
                figure.title.read(language)
                + _text(layout, " (continued)", "（续）", "（續）"),
                size=11,
                display=True,
            )
        layout.paragraph(row.label, size=11, display=True, keep_after=38)
        if figure.kind == "price_bars" and row.extent is not None:
            layout.ensure(40)
            layout.rect(M, layout.y - 14, WIDTH, 12, "#E4ECF1")
            layout.rect(M, layout.y - 14, WIDTH * row.extent / 1000, 12, "#236179")
            layout.y -= 23
            layout.paragraph(f"{row.value} {figure.unit}", size=10)
            if row.relative_to_target_percent is not None:
                layout.paragraph(
                    _text(
                        layout,
                        "Difference from target: ",
                        "相对目标差异：",
                        "相對目標差異：",
                    )
                    + f"{row.relative_to_target_percent}%",
                    size=9,
                )
        else:
            wording = row.text or _text(
                layout,
                "Unknown / not comparable",
                "未知／不可比较",
                "未知／不可比較",
            )
            for line in _lines(wording, WIDTH, 10):
                page = layout.page
                layout.ensure(15)
                if layout.page != page:
                    layout.paragraph(
                        figure.title.read(language)
                        + _text(layout, " (continued)", "（续）", "（續）"),
                        size=11,
                        display=True,
                    )
                    layout.paragraph(row.label, size=10, display=True)
                layout.line(line, M, layout.y - 10, 10)
                layout.y -= 15
            layout.y -= 9
        _references(layout, row.evidence_ids)
    page = layout.page
    layout.ensure(140)
    if layout.page != page:
        layout.paragraph(
            figure.title.read(language)
            + _text(layout, " (continued)", "（续）", "（續）"),
            size=11,
            display=True,
        )
    layout.paragraph(figure.limitations.read(language), size=9, color="#845820")
    layout.paragraph(
        _text(layout, "Method: ", "方法：", "方法：") + figure.method, size=8
    )
    if figure.kind == "price_bars":
        layout.paragraph(
            _text(
                layout,
                "Bar = price / maximum x 1000 (half-up). Difference = "
                "(price - target) / target x 100. Missing is never zero. "
                "Currency, shop, platform, region and observation time match.",
                "柱长＝价格÷最大值×1000（四舍五入）；差异＝"
                "（价格－目标价格）÷目标价格×100。缺失不视为零。"
                "币种、商店、平台、地区与观察时间一致。",
                "柱長＝價格÷最大值×1000（四捨五入）；差異＝"
                "（價格－目標價格）÷目標價格×100。缺失不視為零。"
                "幣種、商店、平台、地區與觀察時間一致。",
            ),
            size=8,
        )
    layout.paragraph("Dataset SHA-256: " + figure.dataset_sha256, size=7)
    layout.paragraph("Specification SHA-256: " + figure.specification_sha256, size=7)


def evidence(layout: _Layout) -> None:
    value = layout.p.strategy
    if value is None:
        return
    layout.heading(
        _text(layout, "Strategic evidence", "战略分析证据", "策略分析證據"),
        key="strategic-evidence",
    )
    layout.paragraph("Analysis SHA-256: " + value.analysis_sha256, size=8)
    layout.paragraph(
        _text(
            layout,
            "Rejected or undisplayable findings: ",
            "已拒绝或不可展示的结论：",
            "已拒絕或不可展示的結論：",
        )
        + str(value.excluded_findings),
        size=9,
    )
    for subject in value.scope.subjects:
        layout.paragraph(
            subject.title + " / " + subject.role + " / " + subject.selection_reason,
            size=9,
        )
    if isinstance(value, CompetitionPresentation):
        from game_market_intel.publication.competition import (
            evidence as competition_evidence,
        )

        competition_evidence(layout, value)
    for row in value.evidence:
        subject = next(
            s for s in value.scope.subjects if s.subject_id == row.subject_id
        )
        layout.ensure(110)
        layout.anchor("strategy-" + row.evidence_id)
        layout.paragraph(
            "[" + layout.strategy_citations[row.evidence_id] + "] " + subject.title,
            size=11,
            display=True,
        )
        layout.paragraph("Evidence ID: " + row.evidence_id, size=8)
        layout.paragraph(row.attribution + " / " + row.nature, size=9)
        layout.paragraph(row.source_url, size=8, url=row.source_url)
        layout.paragraph(
            _text(layout, "Observed: ", "观察于：", "觀察於：")
            + reader_timestamp(row.observed_at)
            + " / "
            + row.time_basis,
            size=8,
        )
        layout.paragraph(
            _text(layout, "Retrieved: ", "抓取于：", "擷取於：")
            + reader_timestamp(row.retrieved_at)
            + " / "
            + row.reading_extent,
            size=8,
        )
        layout.paragraph(row.statement, size=9)
        layout.paragraph(row.original_fact_id + " / " + row.locator, size=8)
        layout.paragraph("Original SHA-256: " + row.original_sha256, size=7)
        layout.paragraph("Content SHA-256: " + row.content_sha256, size=7)
        if isinstance(value, CompetitionPresentation):
            from game_market_intel.publication.competition import evidence_returns

            evidence_returns(layout, value, row.evidence_id)
        for finding in value.findings:
            if row.evidence_id in (
                *finding.finding.supports,
                *finding.finding.counterevidence,
            ):
                layout.paragraph(
                    _text(layout, "Return to finding: ", "返回结论：", "返回結論：")
                    + finding.finding.finding_id,
                    size=8,
                    destination="strategy-finding-" + finding.finding.finding_id,
                )
        for figure in value.figures:
            if any(row.evidence_id in item.evidence_ids for item in figure.rows):
                layout.paragraph(
                    _text(layout, "Return to figure: ", "返回图表：", "返回圖表：")
                    + figure.figure_id,
                    size=8,
                    destination="strategy-" + figure.figure_id,
                )
