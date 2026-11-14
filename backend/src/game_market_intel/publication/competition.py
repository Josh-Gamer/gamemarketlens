"""B-only vector history, comparison provenance and unresolved price differences."""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from game_market_intel.publication.dates import reader_timestamp
from game_market_intel.publication.strategy import _references, _text
from game_market_intel.research_reports.strategy_history_figures import HistoryFigure
from game_market_intel.research_reports.strategy_presentation import (
    CompetitionPresentation,
)
from game_market_intel.research_reports.strategy_semantic_presentation import (
    SemanticPresentation,
)

if TYPE_CHECKING:
    from game_market_intel.publication.renderer import _Layout


def _role(layout: _Layout, value: str | None) -> str:
    labels = {
        "target": ("Target", "目标", "目標"),
        "direct_competitor": ("Direct competitor", "直接竞品", "直接競品"),
        "experience_reference": ("Experience reference", "体验参照", "體驗參照"),
        "commercial_reference": ("Commercial reference", "商业参照", "商業參照"),
        None: ("Not selected", "未选用", "未選用"),
    }
    return _text(layout, *labels[value])


def section(
    layout: _Layout,
    section_id: str,
    value: CompetitionPresentation | SemanticPresentation,
) -> None:
    language = layout.p.report_language or "en"
    if section_id == "competitor_comparison":
        layout.paragraph(
            _text(
                layout,
                "Comparison scope and candidate selection",
                "比较范围与候选筛选",
                "比較範圍與候選篩選",
            ),
            size=14,
            display=True,
            keep_after=60,
            destinations=("competition-scope",),
        )
        layout.paragraph(
            _text(
                layout,
                "Provider similarity is a discovery hint, "
                "not proof of commercial competition. Profile similarity does not "
                "establish a matching purchase product or edition.",
                "来源推荐的相似性只用于发现候选，不能证明商业竞争关系。档案相似也不代表购买商品或版本相同。",
                "來源推薦的相似性只用於發現候選，不能證明商業競爭關係。檔案相似也不代表購買商品或版本相同。",
            ),
            size=10,
        )
        for subject in value.scope.subjects:
            layout.paragraph(
                subject.title + " / " + _role(layout, subject.role),
                size=11,
                display=True,
                keep_after=50,
            )
            profile = (
                next(
                    (
                        p
                        for p in value.discovery.assessments
                        if subject.identity == f"IGDB:{p.igdb_id}"
                    ),
                    None,
                )
                if value.discovery is not None
                else None
            )
            if profile is not None:
                for title, names in (
                    (_text(layout, "Platforms", "平台", "平台"), profile.platforms),
                    (_text(layout, "Genres", "类型", "類型"), profile.genres),
                    (
                        _text(layout, "Play modes", "游玩方式", "遊玩方式"),
                        profile.game_modes,
                    ),
                ):
                    layout.paragraph(
                        title
                        + ": "
                        + (
                            ", ".join(names)
                            or _text(layout, "Not reported", "未报告", "未報告")
                        ),
                        size=11,
                        after=5,
                    )
            else:
                layout.paragraph(
                    _text(
                        layout,
                        "Comparable profile fields are unavailable.",
                        "可比较的档案字段尚不可用。",
                        "可比較的檔案欄位尚不可用。",
                    ),
                    size=10,
                    color="#536A79",
                )
            _references(
                layout,
                tuple(
                    e.evidence_id
                    for e in value.evidence
                    if e.subject_id == subject.subject_id
                    and e.source_id == "s-profile-" + subject.subject_id
                ),
            )
        layout.paragraph(
            _text(
                layout,
                "Candidate decisions and source basis",
                "候选去留与来源依据",
                "候選去留與來源依據",
            ),
            destination="competition-discovery",
            size=10,
            color=layout.accent,
        )
    if section_id != "pricing_and_promotions":
        return
    for figure in value.history_figures:
        history(layout, figure)
    for conflict in value.conflicts:
        # Keep the normal disagreement, both observations and caveat together.
        layout.ensure(230)
        subject = next(
            s for s in value.scope.subjects if s.subject_id == conflict.subject_id
        )
        layout.paragraph(
            _text(
                layout,
                "Unresolved price disagreement",
                "尚未解决的价格差异",
                "尚未解決的價格差異",
            )
            + " / "
            + subject.title,
            size=12,
            display=True,
            keep_after=65,
            destinations=("strategy-" + conflict.conflict_id,),
        )
        layout.paragraph(
            "Windows / US / Steam / USD / " + reader_timestamp(conflict.observed_at),
            size=9,
        )
        layout.paragraph(
            _text(layout, "Saved quote: ", "已保存报价：", "已儲存報價：")
            + str(conflict.quote_value)
            + " USD",
            size=10,
        )
        layout.paragraph(
            _text(layout, "History observation: ", "历史观察：", "歷史觀察：")
            + str(conflict.history_value)
            + " USD / "
            + conflict.history_locator,
            size=10,
        )
        layout.paragraph(conflict.note.read(language), size=9)
        _references(layout, conflict.evidence_ids)


def history(layout: _Layout, figure: HistoryFigure) -> None:
    from reportlab.pdfbase.pdfmetrics import stringWidth  # type: ignore[import-untyped]

    from game_market_intel.publication.reader import rounded
    from game_market_intel.publication.renderer import WIDTH, M, _lines

    language = layout.p.report_language or "en"
    title = figure.title.read(language)
    notice = _text(
        layout,
        "Dots are observed prices. Lines guide the eye, not estimates between "
        "observations or proof of continuous availability; "
        "missing values break the line.",
        "圆点为已观察价格；连线仅辅助阅读，不估算中间价格或证明持续可购，缺失值处断开。",
        "圓點為已觀察價格；連線僅輔助閱讀，不估算中間價格或證明持續可購，缺失值處斷開。",
    )
    # Keep a normal title, scope, limitation and the vector plot on one page.
    height = 365.0 + len(_lines(title, WIDTH, 14, True)) * 21
    height += len(_lines(figure.limitation.read(language), WIDTH, 9)) * 14
    height += len(_lines(notice, WIDTH, 10)) * 15
    layout.ensure(min(630, height))
    layout.paragraph(
        title,
        size=14,
        display=True,
        keep_after=70,
        destinations=("strategy-" + figure.figure_id,),
    )
    layout.paragraph(
        "Windows / US / Steam / USD / "
        + reader_timestamp(figure.window_start)
        + " - "
        + reader_timestamp(figure.window_end),
        size=9,
    )
    layout.paragraph(notice, size=10)
    layout.paragraph(
        figure.limitation.read(language), size=9, color="#536A79", keep_after=265
    )
    layout.ensure(235)
    places = max(2, 1 - figure.axis_max.adjusted())
    ticks = [rounded(figure.axis_max * Decimal(i) / 4, places) for i in range(5)]
    inset = max(float(stringWidth(label, "GMLText", 8)) for label in ticks) + 12
    bottom, left, width, height = layout.y - 180, M + inset, WIDTH - inset - 12, 155.0
    layout.line(
        _text(layout, "Price (USD)", "价格（USD）", "價格（USD）"),
        M,
        bottom + height + 12,
        9,
        "#536A79",
    )
    canvas = layout.canvas
    canvas.saveState()
    canvas.setStrokeColorRGB(0.32, 0.42, 0.48)
    canvas.setLineWidth(0.7)
    canvas.line(left, bottom, left, bottom + height)
    canvas.line(left, bottom, left + width, bottom)
    for index, label in enumerate(ticks):
        y = bottom + height * index / 4
        canvas.setStrokeColorRGB(0.84, 0.88, 0.90)
        canvas.setLineWidth(0.4)
        canvas.line(left, y, left + width, y)
        layout.line(
            label,
            left - 7 - float(stringWidth(label, "GMLText", 8)),
            y - 3,
            8,
            "#536A79",
        )
    for index in range(3):
        observed = figure.window_start + (figure.window_end - figure.window_start) * (
            index / 2
        )
        x = left + width * index / 2
        canvas.setStrokeColorRGB(0.32, 0.42, 0.48)
        canvas.line(x, bottom, x, bottom - 4)
        for label, offset in (
            (observed.strftime("%Y-%m-%d"), 15),
            (observed.strftime("%H:%M"), 26),
        ):
            label_width = float(stringWidth(label, "GMLText", 8))
            label_x = min(max(x - label_width / 2, left), left + width - label_width)
            layout.line(label, label_x, bottom - offset, 8, "#536A79")
    time_label = _text(layout, "Time (UTC)", "时间（UTC）", "時間（UTC）")
    layout.line(
        time_label,
        left + (width - float(stringWidth(time_label, "GMLText", 9))) / 2,
        bottom - 41,
        9,
        "#536A79",
    )
    # Connect only consecutive known observations, behind their markers. The
    # pre-window baseline and missing values never imply a price interval.
    canvas.setStrokeColorRGB(0.40, 0.61, 0.65)
    canvas.setLineWidth(0.8)
    previous: tuple[float, float] | None = None
    for point in figure.points:
        if point.y is None:
            previous = None
            continue
        current = (left + width * point.x / 1000, bottom + height * point.y / 1000)
        if previous is not None:
            canvas.line(*previous, *current)
        previous = current
    canvas.setFillColorRGB(0.14, 0.38, 0.47)
    canvas.setStrokeColorRGB(0.09, 0.24, 0.29)
    for point in figure.points:
        if point.y is not None:
            # Preserve the exact validated coordinates and every retained point.
            canvas.circle(
                left + width * point.x / 1000,
                bottom + height * point.y / 1000,
                2.4,
                fill=1,
                stroke=1,
            )
    canvas.restoreState()
    layout.y = bottom - 55
    unknown = _text(layout, "Unknown", "未知", "未知")
    layout.paragraph(
        _text(layout, "Observed range: ", "已观察价格范围：", "已觀察價格範圍：")
        + str(
            figure.observed_minimum if figure.observed_minimum is not None else unknown
        )
        + " - "
        + str(
            figure.observed_maximum if figure.observed_maximum is not None else unknown
        )
        + " USD"
        + _text(layout, " / Missing observations: ", "／缺失观察数：", "／缺失觀察數：")
        + str(figure.missing_count),
        size=9,
    )
    _references(layout, (figure.evidence_id,))
    layout.paragraph(
        _text(
            layout,
            "All observations and method",
            "全部观察值与方法",
            "全部觀察值與方法",
        ),
        size=9,
        color=layout.accent,
        destination="strategy-data-" + figure.figure_id,
    )


def history_data(layout: _Layout, figure: HistoryFigure) -> None:
    from game_market_intel.publication.renderer import WIDTH, M

    language = layout.p.report_language or "en"
    title = figure.title.read(language)
    layout.paragraph(
        title,
        size=13,
        display=True,
        keep_after=70,
        destinations=("strategy-data-" + figure.figure_id,),
    )
    layout.paragraph(figure.method, size=8)
    layout.paragraph(
        _text(
            layout,
            "No interpolation or zero filling. All retained observations follow.",
            "不插值，不将缺失填为零。以下列出全部保留的观察值。",
            "不插值，不將缺失填為零。以下列出全部保留的觀察值。",
        ),
        size=9,
    )
    layout.paragraph(
        "Windows / US / Steam / USD / "
        + reader_timestamp(figure.window_start)
        + " - "
        + reader_timestamp(figure.window_end),
        size=8,
    )
    unknown = _text(layout, "Unknown", "未知", "未知")
    if figure.baseline_observed_at is not None:
        layout.paragraph(
            _text(
                layout,
                "Pre-window observation (not carried forward): ",
                "窗口前观察（不向后填充）：",
                "視窗前觀察（不向後填補）：",
            )
            + figure.baseline_observed_at.isoformat()
            + " / "
            + str(
                figure.baseline_value if figure.baseline_value is not None else unknown
            )
            + " USD / "
            + str(figure.baseline_locator),
            size=9,
        )
    header_page = -1
    for point in figure.points:
        layout.ensure(63 if layout.page != header_page else 20)
        if layout.page != header_page:
            layout.paragraph(title, size=10, display=True, keep_after=35)
            layout.line("UTC", M, layout.y - 9, 9)
            layout.line("USD", M + WIDTH * 0.57, layout.y - 9, 9)
            layout.line(
                _text(layout, "Source row", "来源行", "來源列"),
                M + WIDTH * 0.8,
                layout.y - 9,
                9,
            )
            layout.y -= 20
            header_page = layout.page
        layout.line(point.observed_at.isoformat(), M, layout.y - 8, 8)
        layout.line(
            str(point.value) if point.value is not None else unknown,
            M + WIDTH * 0.57,
            layout.y - 8,
            8,
        )
        layout.line(point.locator, M + WIDTH * 0.8, layout.y - 8, 8)
        layout.y -= 18
    if layout.p.saved_evidence_url is None:
        layout.paragraph("Dataset SHA-256: " + figure.dataset_sha256, size=7)
        layout.paragraph(
            "Specification SHA-256: " + figure.specification_sha256, size=7
        )
    layout.paragraph(
        _text(layout, "Return to price history", "返回价格历史", "返回價格歷史"),
        size=9,
        color=layout.accent,
        destination="strategy-" + figure.figure_id,
    )


def evidence(
    layout: _Layout, value: CompetitionPresentation | SemanticPresentation
) -> None:
    layout.paragraph(
        _text(
            layout,
            "Candidate decisions and source basis",
            "候选去留与来源依据",
            "候選去留與來源依據",
        ),
        size=13,
        display=True,
        keep_after=50,
        destinations=("competition-discovery",),
    )
    discovery = value.discovery
    if discovery is None:
        layout.paragraph(
            _text(
                layout,
                "Discovery evidence is not available for display.",
                "发现候选的证据当前不可展示。",
                "發現候選的證據目前不可展示。",
            ),
            size=10,
        )
    else:
        layout.paragraph(discovery.source_url, size=8, url=discovery.source_url)
        layout.paragraph(reader_timestamp(discovery.retrieved_at), size=9)
        layout.paragraph(
            _text(layout, "Received: ", "收到：", "收到：")
            + str(discovery.received_count)
            + _text(
                layout,
                " / Outside the retained candidate limit: ",
                "／超出候选保留上限：",
                "／超出候選保留上限：",
            )
            + str(discovery.omitted_count),
            size=9,
        )
        if layout.p.saved_evidence_url is None:
            layout.paragraph("Discovery SHA-256: " + discovery.source_sha256, size=7)
        if discovery.state == "not_returned":
            layout.paragraph(
                _text(
                    layout,
                    "The provider did not return a candidate list.",
                    "来源未返回候选列表。",
                    "來源未傳回候選清單。",
                ),
                size=9,
            )
        for candidate in discovery.candidates:
            decision = next(
                d for d in discovery.decisions if d.igdb_id == candidate.igdb_id
            )
            profile = next(
                (a for a in discovery.assessments if a.igdb_id == candidate.igdb_id),
                None,
            )
            layout.paragraph(
                candidate.title + " / " + _role(layout, decision.role),
                size=11,
                display=True,
                keep_after=40,
            )
            layout.paragraph(decision.reason, size=10)
            layout.paragraph(candidate.url, size=8, url=candidate.url)
            layout.paragraph(f"IGDB:{candidate.igdb_id} / {candidate.locator}", size=8)
            if profile is not None:
                layout.paragraph(
                    " / ".join(
                        ", ".join(names)
                        or _text(layout, "Not reported", "未报告", "未報告")
                        for names in (
                            profile.platforms,
                            profile.genres,
                            profile.game_modes,
                        )
                    ),
                    size=9,
                )
                layout.paragraph(profile.source_url, size=8, url=profile.source_url)
                layout.paragraph(reader_timestamp(profile.retrieved_at), size=8)
                if layout.p.saved_evidence_url is None:
                    layout.paragraph(
                        "Profile SHA-256: " + profile.source_sha256, size=7
                    )
            else:
                layout.paragraph(
                    _text(
                        layout,
                        "No displayable exact-ID profile assessment.",
                        "没有可展示的精确 ID 档案评估。",
                        "沒有可展示的精確 ID 檔案評估。",
                    ),
                    size=9,
                )
    layout.paragraph(
        _text(layout, "Return to comparison scope", "返回比较范围", "返回比較範圍"),
        size=9,
        color=layout.accent,
        destination="competition-scope",
    )
    for figure in value.history_figures:
        history_data(layout, figure)


def evidence_returns(
    layout: _Layout,
    value: CompetitionPresentation | SemanticPresentation,
    evidence_id: str,
) -> None:
    for figure in value.history_figures:
        if figure.evidence_id == evidence_id:
            layout.paragraph(
                _text(
                    layout, "Return to price history", "返回价格历史", "返回價格歷史"
                ),
                size=8,
                destination="strategy-" + figure.figure_id,
            )
    for conflict in value.conflicts:
        if evidence_id in conflict.evidence_ids:
            layout.paragraph(
                _text(
                    layout,
                    "Return to price disagreement",
                    "返回价格差异",
                    "返回價格差異",
                ),
                size=8,
                destination="strategy-" + conflict.conflict_id,
            )
    if any(
        e.evidence_id == evidence_id and e.source_id == "s-profile-" + e.subject_id
        for e in value.evidence
    ):
        layout.paragraph(
            _text(layout, "Return to comparison scope", "返回比较范围", "返回比較範圍"),
            size=8,
            destination="competition-scope",
        )
