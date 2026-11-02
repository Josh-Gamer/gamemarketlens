"""Play PDF content and references share the protected reader's exact values."""

from __future__ import annotations

import io
import json
from datetime import datetime
from typing import TYPE_CHECKING

import pytest
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.model import Publication
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.sources.igdb_multiplayer_modes import project_igdb_multiplayer

if TYPE_CHECKING:
    from test_audience_pdf import audience_publication
else:
    from tests.unit.test_audience_pdf import audience_publication


def play_publication(
    monkeypatch: pytest.MonkeyPatch,
    language: ReportLanguage = "en",
    *,
    count: int = 2,
    compact: bool = False,
) -> Publication:
    base = audience_publication(monkeypatch, language)
    data = base.model_dump(mode="json")
    audience = data["commercial"]["presentation"]["audience"]["material"]
    source = audience["subjects"][0]["source"]
    rows = [
        {
            "id": index + 1,
            "game": source["igdb_id"],
            "platform": {"id": index + 1, "name": f"Platform {index + 1}"},
            "offlinecoop": True,
            "offlinecoopmax": 2,
            "offlinemax": 4,
            "onlinecoop": None,
            "onlinecoopmax": 0,
            "onlinemax": 0,
        }
        for index in range(count)
    ]
    coverage = project_igdb_multiplayer(
        {"multiplayer_modes": rows},
        source["igdb_id"],
        datetime.fromisoformat(source["retrieved_at"]),
    )
    audience["version"] = "audience-language-reader-v2"
    audience["subjects"][0]["multiplayer"] = coverage.model_dump(mode="json")
    if compact:
        data["saved_evidence_url"] = (
            "https://gamemarketlens.com/reports/"
            + base.report_id
            + "?language="
            + language
            + "#evidence"
        )
    return Publication.model_validate_json(json.dumps(data))


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("compact", [False, True])
def test_play_pdf_keeps_platform_modes_zero_unknowns_and_evidence_destinations(
    monkeypatch: pytest.MonkeyPatch,
    language: ReportLanguage,
    compact: bool,
) -> None:
    value = play_publication(monkeypatch, language, compact=compact)
    reader = PdfReader(io.BytesIO(render_pdf(value, AssetBundle())))
    text = "\n".join(page.extract_text() for page in reader.pages)
    assert "Platform 1" in text and "Platform 2" in text
    assert ("2 players" if language == "en" else "2 人") in text
    assert ("4 players" if language == "en" else "4 人") in text
    # Zero owners elsewhere in the report are valid. This assertion concerns
    # player ceilings only, not unrelated commercial metrics.
    table_text = text.split("Platform 1", 1)[1].split("Platform 2", 1)[0]
    assert "0 players" not in table_text and "0 人" not in table_text
    if compact:
        assert "offlinecoopmax: 2" not in text
        links = [
            str(link.get_object().get("/A", {}).get("/URI", ""))
            for page in reader.pages
            for link in page.get("/Annots", [])
        ]
        assert value.saved_evidence_url in links
    else:
        assert "onlinecoopmax: 0" in text
        assert "onlinecoop: null" in text
    assert all(page.extract_text().strip() for page in reader.pages), (
        "Every PDF page must retain readable content."
    )
