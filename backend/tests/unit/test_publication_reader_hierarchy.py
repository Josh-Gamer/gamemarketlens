"""Reader-facing hierarchy, typography and measured axes, with immutable evidence."""

from __future__ import annotations

import io
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import _critic_blocks, from_joint
from game_market_intel.publication.reader import critic_metric_text
from game_market_intel.publication.renderer import (
    BOTTOM,
    TOP,
    WIDTH,
    M,
    _Layout,
    _lines,
    render_pdf,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.strategy_presentation import present_strategy
from tools.verification.competition_reader_fixture import reader_fixture
from tools.verification.strategy_language_fixture import presentation

if TYPE_CHECKING:
    from test_strategy_core import NOW
else:
    from tests.unit.test_strategy_core import NOW


@pytest.mark.parametrize(
    ("dates", "expected"),
    [
        (
            (date(2024, 1, 2), None, date(2021, 5, 6)),
            "2021-05-06 – 2024-01-02 (2/3 dated)",
        ),
        ((date(2024, 1, 2), date(2024, 1, 2)), "2024-01-02 (2/2 dated)"),
        ((None,), "The saved reviews have no recorded publication dates."),
        ((), ""),
    ],
)
def test_critic_sample_uses_only_recorded_publication_dates(
    dates: tuple[date | None, ...], expected: str
) -> None:
    fixture = Path(__file__).resolve().parents[3] / "frontend/src/test/joint-root.json"
    value = JointReportExport.model_validate_json(fixture.read_bytes(), strict=True)
    evidence = value.critic_evidence
    assert evidence is not None
    row = evidence.projection.reviews[0]
    reviews = tuple(row.model_copy(update={"published_date": day}) for day in dates)
    projection = evidence.projection.model_copy(update={"reviews": reviews})
    sample = value.model_copy(
        update={
            "critic_evidence": evidence.model_copy(update={"projection": projection})
        }
    )
    before = sample.model_dump_json()
    text = _critic_blocks(sample, {})[1].text
    if expected:
        assert expected in text.partition("\n")[0]
    else:
        assert text.startswith("Retrieved:")
    assert "Retrieved:" in text and "supplier update:" in text
    assert sample.model_dump_json() == before


def test_only_retained_critic_metrics_are_rounded_in_prose() -> None:
    metrics = (Decimal("89.45945945945945"), Decimal("97.26027397260275"))
    text = (
        "平均为89.45945945945945/100，推荐97.26027397260275%。 "
        "USD 7.49123; ID-89.45945945945945; 2026-10-15."
    )
    result = critic_metric_text(text, metrics)
    assert "平均为89.46/100，推荐97.26%" in result
    assert "USD 7.49123; ID-89.45945945945945; 2026-10-15." in result
    assert critic_metric_text(text, ()) == text
    assert metrics[0] == Decimal("89.45945945945945")


def test_mixed_script_paragraph_keeps_one_font_after_wrapping() -> None:
    raw, _ = reader_fixture()
    layout = _Layout(from_joint(raw, exported_at=NOW), AssetBundle(), "ocean")
    layout.new_page()
    # The Latin continuation must retain the measured CJK font.
    layout.paragraph("中文开头\nLatin continuation\n中文结尾", display=True)
    layout.canvas.save()
    rows: list[tuple[str, str, float]] = []

    def text(
        value: str, cm: list[float], tm: list[float], font: Any, size: float
    ) -> None:
        if value.strip() in {"中文开头", "Latin continuation", "中文结尾"}:
            rows.append((value.strip(), str(font["/BaseFont"]), size))

    PdfReader(io.BytesIO(layout.out.getvalue())).pages[0].extract_text(
        visitor_text=text
    )
    assert len(rows) == 3
    assert len({font for _, font, _ in rows}) == 1
    assert {size for _, _, size in rows} == {11}


def test_mixed_language_wrap_uses_nearby_cjk_boundaries() -> None:
    raw, _ = reader_fixture()
    _Layout(from_joint(raw, exported_at=NOW), AssetBundle(), "ocean")
    text = (
        "这些参考作品与《Hollow Knight》共享侧视与单人等特征，"
        "但产品描述呈现不同侧重：Silksong。"
    )
    rows = _lines(text, 190, 11)
    # The first Latin space must not produce a short line ending at Hollow.
    assert not rows[0].endswith("Hollow")
    assert "Hollow Knight》" in rows[0]
    assert "".join("".join(rows).split()) == "".join(text.split())
    for closing in "，。！？；：、）》」』】":
        lines = _lines("一二三四五" + closing + "中文说明。", 55, 11)
        assert all(not row.startswith(closing) for row in lines)
        assert "".join(lines) == "一二三四五" + closing + "中文说明。"


def test_critic_rounding_covers_cover_analysis_and_ai_notes() -> None:
    raw, saved = reader_fixture()
    reader = present_strategy(saved, now=NOW)
    data = reader.model_dump()
    exact = "89.45945945945945"
    row = data["findings"][0]
    for field in (
        "text",
        "rationale",
        "limitations",
        "condition",
        "validation_metric",
        "stop_condition",
    ):
        if row["finding"][field] is not None:
            row["finding"][field] = {
                key: value + " Critic average: " + exact + "/100."
                for key, value in row["finding"][field].items()
            }
    row["review"]["reason"] = {
        key: value + " Critic average: " + exact + "/100."
        for key, value in row["review"]["reason"].items()
    }
    data["executive_finding_ids"] = (row["finding"]["finding_id"],)
    reader = type(reader).model_validate(data)
    p = from_joint(raw, exported_at=NOW, strategy=reader)
    p = type(p).model_validate({**p.model_dump(), "critic_numbers": (Decimal(exact),)})
    before = p.model_dump_json()
    pages = PdfReader(io.BytesIO(render_pdf(p))).pages
    texts = [page.extract_text() for page in pages]
    assert "Critic average: 89.46/100." in texts[0]
    assert exact not in "".join(texts)
    assert sum("Critic average: 89.46/100." in text for text in texts) >= 3
    assert exact in p.highlights[0].text
    assert p.model_dump_json() == before


@pytest.mark.parametrize("has_strategy", [False, True])
def test_original_summary_remains_without_selected_takeaways(
    has_strategy: bool,
) -> None:
    raw, saved = reader_fixture()
    reader = present_strategy(saved, now=NOW)
    data = reader.model_dump()
    data["executive_finding_ids"] = ()
    reader = type(reader).model_validate(data)
    p = from_joint(raw, exported_at=NOW, strategy=reader if has_strategy else None)
    summary = next(
        section for section in p.sections if section.key == "executive_summary"
    )
    assert summary.blocks
    pdf = PdfReader(io.BytesIO(render_pdf(p)))
    compact = "".join("".join(page.extract_text() for page in pdf.pages).split())
    assert "Summarysupportingobservations" not in compact
    for block in summary.blocks:
        assert "".join(block.text.split()) in compact


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_summary_links_to_details_and_review_is_separate(
    language: ReportLanguage,
) -> None:
    raw, saved = reader_fixture()
    reader = present_strategy(saved, now=NOW)
    before = reader.model_dump_json()
    p = from_joint(
        raw, exported_at=NOW, presentation=presentation(raw, language), strategy=reader
    )
    pdf = PdfReader(io.BytesIO(render_pdf(p)))
    texts = [page.extract_text() for page in pdf.pages]
    compact = "".join("".join(texts).split())
    review_title, axis_price, axis_time = {
        "en": ("AI review notes", "Price (USD)", "Time (UTC)"),
        "zh-CN": ("AI 审查记录", "价格（USD）", "时间（UTC）"),
        "zh-TW": ("AI 審查記錄", "價格（USD）", "時間（UTC）"),
    }[language]
    appendix = next(i for i, t in enumerate(texts) if review_title in t)
    assert not any(
        "AI independent review:" in t or "AI 独立审查：" in t or "AI 獨立審查：" in t
        for t in texts[:appendix]
    )
    for finding in reader.findings:
        assert "".join(finding.finding.rationale.read(language).split()) in compact
        assert "".join(finding.review.reason.read(language).split()) in compact
    chart_page = next(page for page in pdf.pages if axis_price in page.extract_text())
    chart_text = chart_page.extract_text()
    assert axis_time in chart_text and "0.00" in chart_text and "33.00" in chart_text
    assert "2026-09-04" in chart_text and "2026-10-05" in chart_text
    # Every number/date in the chart is printed within the usable page.
    coords: list[tuple[str, float, float, float]] = []

    def text(
        value: str, cm: list[float], tm: list[float], font: Any, size: float
    ) -> None:
        if value.strip():
            coords.append((value.strip(), tm[4], tm[5], size))

    chart_page.extract_text(visitor_text=text)
    for value, x, y, size in coords:
        if value in {
            "0.00",
            "8.25",
            "16.50",
            "24.75",
            "33.00",
            "2026-09-04",
            "2026-10-05",
            axis_time,
            axis_price,
        }:
            assert M <= x < M + WIDTH and BOTTOM <= y <= TOP
            assert size >= 8
    assert reader.model_dump_json() == before
