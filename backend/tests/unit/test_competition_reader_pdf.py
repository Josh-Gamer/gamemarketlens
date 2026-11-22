"""Complete B publication, exact history geometry and immutable reader evidence."""

from __future__ import annotations

import io
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas  # type: ignore[import-untyped]

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.competition import history, history_data
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.notes import reader_notes
from game_market_intel.publication.renderer import WIDTH, M, _Layout, render_pdf
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import (
    ReportLanguage,
)
from game_market_intel.research_reports.strategy_contract import (
    StrategySubject,
    Wording,
    fingerprint,
)
from game_market_intel.research_reports.strategy_presentation import (
    present_strategy,
)
from tools.verification.competition_reader_fixture import reader_fixture
from tools.verification.strategy_fixtures import originals
from tools.verification.strategy_language_fixture import presentation

if TYPE_CHECKING:
    from test_strategy_core import NOW
    from test_strategy_history_figures import START, figure, snapshot
else:
    from tests.unit.test_strategy_core import NOW
    from tests.unit.test_strategy_history_figures import START, figure, snapshot


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_complete_b_pdf_preserves_all_evidence_and_original(
    language: ReportLanguage, tmp_path: Path
) -> None:
    raw, saved = reader_fixture()
    reader = present_strategy(saved, now=NOW)
    assert reader.version == "strategy-reader-v2"
    before = reader.model_dump_json()
    publication = from_joint(
        raw, exported_at=NOW, presentation=presentation(raw, language), strategy=reader
    )
    assert publication.template_version == "gamemarketlens-joint-a4-v42"
    assert len(publication.sections) == 14
    data = render_pdf(publication, AssetBundle())
    (tmp_path / (language + ".pdf")).write_bytes(data)
    pdf = PdfReader(io.BytesIO(data))
    text = "\n".join(page.extract_text() for page in pdf.pages)
    compact = "".join(text.split())
    assert reader.analysis_sha256 in compact
    assert reader.model_dump_json() == before
    target = reader.scope.subjects[0]
    assert isinstance(target, StrategySubject)
    assert publication.canonical_sha256 == target.original_sha256
    assert reader.discovery is not None
    for candidate in reader.discovery.candidates:
        assert candidate.title in text
    for decision in reader.discovery.decisions:
        assert "".join(decision.reason.split()) in compact
    for item in reader.history_figures:
        assert item.dataset_sha256 in compact and item.specification_sha256 in compact
        assert "".join(item.limitation.read(language).split()) in compact
        for point in item.points:
            assert point.observed_at.isoformat() in text
            assert point.locator in text
    for conflict in reader.conflicts:
        assert str(conflict.quote_value) + " USD" in text
        assert str(conflict.history_value) + " USD" in text
        assert "".join(conflict.note.read(language).split()) in compact
    # Links are real PDF destinations, not labels standing in for missing data.
    destinations = [
        a.get_object().get("/Dest")
        for page in pdf.pages
        for a in page.get("/Annots", [])
        if a.get_object().get("/Dest") is not None
    ]
    assert len(destinations) >= len(reader.evidence) * 2
    page_ids = {
        page.indirect_reference.idnum
        for page in pdf.pages
        if page.indirect_reference is not None
    }
    assert all(dest[0].idnum in page_ids for dest in destinations)
    wrong = reader.model_copy(update={"synthetic": False})
    with pytest.raises(ValueError, match="Strategic publication original mismatch"):
        from_joint(raw, exported_at=NOW, strategy=wrong)


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_cited_finding_with_empty_base_chapter(
    language: ReportLanguage, tmp_path: Path
) -> None:
    raw, saved = reader_fixture()
    reader = present_strategy(saved, now=NOW)
    row = reader.findings[0]
    assert row.finding.supports
    # Reproduce the saved reader shape: a cited comparison over an empty base chapter.
    moved = row.finding.model_copy(update={"section": "competitor_comparison"})
    reader = reader.model_copy(
        update={"findings": (row.model_copy(update={"finding": moved}),)}
    )
    publication = from_joint(
        raw, exported_at=NOW, presentation=presentation(raw, language), strategy=reader
    )
    mixed = next(s for s in publication.sections if s.key == "competitor_comparison")
    assert mixed.cited_base_gap and mixed.status == "insufficient_evidence"
    assert mixed.limitation and mixed.limitation.startswith("No qualifying evidence")
    assert not any(s.cited_base_gap for s in publication.sections if s != mixed)
    assert not any(s.cited_base_gap for s in from_joint(raw, exported_at=NOW).sections)

    data = render_pdf(publication, AssetBundle())
    (tmp_path / (language + ".pdf")).write_bytes(data)
    text = "".join(
        "".join(page.extract_text().split())
        for page in PdfReader(io.BytesIO(data)).pages
    )
    label, note = {
        "en": (
            "Analysis with cited sources",
            "no separate observations for this chapter.",
        ),
        "zh-CN": ("本章分析附有依据", "原始报告没有为本章单列来源观察。"),
        "zh-TW": ("本章分析附有依據", "原始報告沒有為本章單列來源觀察。"),
    }[language]
    assert text.count("".join(label.split())) == 2  # Contents and reading chapter.
    assert "".join(note.split()) in text
    assert "".join(mixed.limitation.split()) in text


def test_player_chapter_without_review_rows_keeps_cited_analysis_note() -> None:
    raw, _ = reader_fixture()
    value = JointReportExport.model_validate_json(raw)
    section = next(
        s for s in value.report.sections if s.section_id == "competitor_comparison"
    ).model_copy(update={"section_id": "player_feedback_themes"})
    without_reviews = value.report.model_copy(
        update={
            "structured_facts": tuple(
                f for f in value.report.structured_facts if f.stream != "steam_reviews"
            )
        }
    )
    value = value.model_copy(update={"report": without_reviews})
    assert any(
        "no separate observations" in note
        for note in reader_notes(value, section, cited_base_gap=True)
    )
    assert all(
        "no separate observations" not in note for note in reader_notes(value, section)
    )


def test_saved_browser_fixture_uses_the_current_reader_projection() -> None:
    root = Path(__file__).resolve().parents[3] / "frontend/src/test"
    archived = (root / "competition-original.json").read_bytes()
    raw, saved = reader_fixture(archived)
    # The reader still binds to the v3 bytes, including their historical digest.
    prior = b'"extractor_prompt_version":"joint-game-evidence-extraction-v3"'
    current = b'"extractor_prompt_version":"joint-game-evidence-extraction-v4"'
    assert archived.count(prior) == 1
    assert originals(NOW)[0] == archived.replace(prior, current, 1)
    assert json.loads(
        (root / "competition-reader.json").read_text(encoding="utf-8")
    ) == (present_strategy(saved, now=NOW).model_dump(mode="json"))
    for language in ("en", "zh-CN", "zh-TW"):
        languages = json.loads(
            (root / "competition-languages.json").read_text(encoding="utf-8")
        )
        assert languages[language] == presentation(raw, language).model_dump(
            mode="json"
        )


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_dense_history_keeps_every_row_and_page_context(
    language: ReportLanguage, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = [(START + timedelta(hours=i), str(i % 37)) for i in range(512)]
    chart = figure(snapshot(rows))
    raw, _ = reader_fixture()
    publication = from_joint(raw, exported_at=NOW).model_copy(
        update={"report_language": language}
    )
    layout = _Layout(publication, AssetBundle(), "ocean")
    layout.strategy_citations = {chart.evidence_id: "1"}
    layout.new_page()
    coordinates: list[tuple[float, float]] = []
    original_circle = Canvas.circle

    def circle(
        self: Canvas, x: float, y: float, *args: object, **kwargs: object
    ) -> None:
        if args == (2.4,):  # Exclude the brand margin's decorative circles.
            coordinates.append((x, y))
        original_circle(self, x, y, *args, **kwargs)

    monkeypatch.setattr(Canvas, "circle", circle)
    history(layout, chart)
    history_data(layout, chart)
    layout.anchor("strategy-" + chart.evidence_id)
    layout.canvas.save()
    data = layout.out.getvalue()
    (tmp_path / ("dense-" + language + ".pdf")).write_bytes(data)
    assert len(coordinates) == 512
    # Infer the plotted horizontal extent from the retained first/last points.
    first_x, last_x = chart.points[0].x, chart.points[-1].x
    width = (coordinates[-1][0] - coordinates[0][0]) * 1000 / (last_x - first_x)
    left = coordinates[0][0] - width * first_x / 1000
    assert M < left < M + 100 and left + width <= M + WIDTH
    for point, (x, y) in zip(chart.points, coordinates, strict=True):
        assert x == pytest.approx(left + width * point.x / 1000)
        assert point.y is not None
        assert y - coordinates[0][1] == pytest.approx(155 * point.y / 1000)
    pdf = PdfReader(io.BytesIO(data))
    pages = [page.extract_text() for page in pdf.pages]
    text = "\n".join(pages)
    assert len(pages) > 10
    for point in chart.points:
        assert text.count(point.observed_at.isoformat()) == 1
    for page in pages:
        if "/events/" in page:
            assert chart.title.read(language) in page
            assert "UTC" in page and "USD" in page
    assert chart.dataset_sha256 in "".join(text.split())
    assert chart.specification_sha256 in "".join(text.split())


@pytest.mark.parametrize("rows", [[], [(START, None)], [(START, "0")]])
def test_empty_missing_and_zero_are_distinct_in_pdf(
    rows: list[tuple[datetime, str | None]], monkeypatch: pytest.MonkeyPatch
) -> None:
    chart = figure(snapshot(rows))
    raw, _ = reader_fixture()
    layout = _Layout(from_joint(raw, exported_at=NOW), AssetBundle(), "ocean")
    layout.strategy_citations = {chart.evidence_id: "1"}
    layout.new_page()
    drawn: list[float] = []
    original_circle = Canvas.circle

    def circle(
        self: Canvas, x: float, y: float, *args: object, **kwargs: object
    ) -> None:
        if args == (2.4,):
            drawn.append(y)
        original_circle(self, x, y, *args, **kwargs)

    monkeypatch.setattr(Canvas, "circle", circle)
    history(layout, chart)
    history_data(layout, chart)
    layout.anchor("strategy-" + chart.evidence_id)
    layout.canvas.save()
    text = "\n".join(
        page.extract_text()
        for page in PdfReader(io.BytesIO(layout.out.getvalue())).pages
    )
    assert len(drawn) == sum(value is not None for _, value in rows)
    # An actual zero is plotted; empty and explicit missing remain unknown.
    assert ("Unknown" in text) == (not rows or rows[0][1] is None)


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_long_history_title_and_precise_amount_stay_within_page(
    language: ReportLanguage, tmp_path: Path
) -> None:
    from reportlab.pdfbase.pdfmetrics import stringWidth  # type: ignore[import-untyped]

    chart = figure(snapshot([(START, "999999999.123456789012")]))
    title = Wording(
        en="Observed price changes for a long fictional product and edition label " * 3,
        zh_cn="长名称合成游戏与具体版本的已观察价格变化，仅用于有界版式验收。" * 4,
        zh_tw="長名稱合成遊戲與特定版本的已觀察價格變化，僅用於有界版式驗收。" * 4,
    )
    value = chart.model_dump(mode="json")
    value["title"] = title.model_dump(mode="json")
    value["specification_sha256"] = fingerprint(
        {key: item for key, item in value.items() if key != "specification_sha256"}
    )
    chart = type(chart).model_validate_json(json.dumps(value))
    raw, _ = reader_fixture()
    publication = from_joint(raw, exported_at=NOW).model_copy(
        update={"report_language": language}
    )
    layout = _Layout(publication, AssetBundle(), "ocean")
    layout.strategy_citations = {chart.evidence_id: "1"}
    layout.new_page()
    history(layout, chart)
    history_data(layout, chart)
    layout.anchor("strategy-" + chart.evidence_id)
    layout.canvas.save()
    data = layout.out.getvalue()
    (tmp_path / ("long-" + language + ".pdf")).write_bytes(data)
    pages = [page.extract_text() for page in PdfReader(io.BytesIO(data)).pages]
    assert any("999999999.123456789012" in page for page in pages)
    assert stringWidth("999999999.123456789012", "GMLText", 8) < WIDTH * (0.8 - 0.57)
    # Preserve table context across pages.
    assert all("USD" in page and "UTC" in page for page in pages if "/events/0" in page)


def test_history_lines_join_only_adjacent_known_observations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chart = figure(
        snapshot(
            [
                (START - timedelta(days=1), "30"),
                (START, "20"),
                (START + timedelta(days=2), "10"),
                (START + timedelta(days=3), None),
                (START + timedelta(days=5), "0"),
                (START + timedelta(days=6), "15"),
                (START + timedelta(days=7), None),
                (START + timedelta(days=8), "5"),
            ]
        )
    )
    before = chart.model_dump_json()
    raw, _ = reader_fixture()
    layout = _Layout(from_joint(raw, exported_at=NOW), AssetBundle(), "ocean")
    layout.strategy_citations = {chart.evidence_id: "1"}
    layout.new_page()
    lines: list[tuple[float, float, float, float]] = []
    original_line = Canvas.line

    def line(self: Canvas, x1: float, y1: float, x2: float, y2: float) -> None:
        lines.append((x1, y1, x2, y2))
        original_line(self, x1, y1, x2, y2)

    monkeypatch.setattr(Canvas, "line", line)
    history(layout, chart)
    # Axes, grid and ticks are orthogonal; only price segments change both coordinates.
    segments = [row for row in lines if row[0] != row[2] and row[1] != row[3]]
    assert len(segments) == 2
    left, bottom, right, _ = lines[1]
    for segment, (a, b) in zip(segments, ((0, 1), (3, 4)), strict=True):
        first, second = chart.points[a], chart.points[b]
        assert first.y is not None and second.y is not None
        assert segment == pytest.approx(
            (
                left + (right - left) * first.x / 1000,
                bottom + 155 * first.y / 1000,
                left + (right - left) * second.x / 1000,
                bottom + 155 * second.y / 1000,
            )
        )
    assert chart.model_dump_json() == before
