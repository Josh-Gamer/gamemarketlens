"""Synthetic figure density and continuation regression."""

import io
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.renderer import _Layout
from game_market_intel.publication.strategy import _figure
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.strategy_figures import figures
from tools.verification.strategy_fixtures import originals

if TYPE_CHECKING:
    from test_strategy_core import bundle as layout_bundle
else:
    from tests.unit.test_strategy_core import bundle as layout_bundle


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_long_figure_repeats_context_without_losing_text(
    language: ReportLanguage, tmp_path: Path
) -> None:
    # Renderer stress only; these rows are not research or a saved projection.
    now = datetime(2026, 10, 5, 23, tzinfo=UTC)
    publication = from_joint(originals(now)[0], exported_at=now)
    publication = publication.model_copy(update={"report_language": language})
    matrix = figures(layout_bundle())[0]
    sentence = "Original fictional layout evidence remains traceable. "
    rows = tuple(
        row.model_copy(
            update={
                "label": row.label + " / " + ("长标题與繁體文字 " * 20),
                "text": sentence * 100,
            }
        )
        for row in matrix.rows
    )
    layout = _Layout(publication, AssetBundle(), "ocean")
    layout.strategy_citations = {
        key: str(index)
        for index, key in enumerate(
            dict.fromkeys(key for row in matrix.rows for key in row.evidence_ids), 1
        )
    }
    layout.new_page()
    _figure(layout, matrix.model_copy(update={"rows": rows}))
    for row in matrix.rows:
        for key in row.evidence_ids:
            layout.anchor("strategy-" + key)
    layout.canvas.save()
    data = layout.out.getvalue()
    (tmp_path / ("long-" + language + ".pdf")).write_bytes(data)
    pdf = PdfReader(io.BytesIO(data))
    text = "".join(page.extract_text() for page in pdf.pages)
    compact = "".join(text.split())
    assert compact.count("".join(sentence.split())) == 300
    assert len(pdf.pages) >= 5
    continuation = {"en": "(continued)", "zh-CN": "（续）", "zh-TW": "（續）"}[language]
    assert continuation in text
    assert all(matrix.title.read(language) in page.extract_text() for page in pdf.pages)
