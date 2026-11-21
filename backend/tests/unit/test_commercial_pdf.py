"""Retained commercial chapter, exact evidence and safe legacy exports."""

from __future__ import annotations

import io
import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from pypdf import PdfReader

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.commercial import (
    PublicationCommercial,
    selection,
    valid_selection,
)
from game_market_intel.publication.commercial_layout import title
from game_market_intel.publication.model import Publication, from_joint
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.storage.commercial_read_snapshot import StoredCommercialReadPhase
from tools.verification.strategy_language_fixture import presentation

if TYPE_CHECKING:
    from test_commercial_read_snapshot import capture, read
    from test_strategy_core import NOW
else:
    from tests.unit.test_commercial_read_snapshot import capture, read
    from tests.unit.test_strategy_core import NOW


def publication(
    monkeypatch: pytest.MonkeyPatch, language: ReportLanguage = "en"
) -> tuple[bytes, Publication]:
    raw, stored = capture(monkeypatch)
    value = from_joint(
        raw,
        exported_at=NOW + timedelta(days=400),
        presentation=presentation(raw, language),
        commercial=PublicationCommercial(
            report_id=stored.report_id, presentation=read(raw, stored, "pdf")
        ),
    )
    return raw, value


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_commercial_pdf_keeps_exact_evidence_and_linked_reader_chapter(
    monkeypatch: pytest.MonkeyPatch, language: ReportLanguage, tmp_path: Path
) -> None:
    raw, value = publication(monkeypatch, language)
    assert value.commercial is not None
    before = value.model_dump_json()
    data = render_pdf(value, AssetBundle())
    (tmp_path / (language + ".pdf")).write_bytes(data)
    reader = PdfReader(io.BytesIO(data))
    texts = ["".join(page.extract_text().split()) for page in reader.pages]
    text = "".join(texts)
    assert len(value.sections) == 15
    assert value.sections[2].key == "commercial_context"
    contents = reader.pages[1]
    positions: list[float] = []

    def text_position(
        fragment: str, cm: list[float], tm: list[float], font: Any, size: float
    ) -> None:
        if fragment.strip():
            positions.append(tm[4])

    contents.extract_text(visitor_text=text_position)
    assert positions and all(0 <= x < float(contents.mediabox.width) for x in positions)
    assert "15" in texts[1]
    definition = {
        "en": "Players are owners who played at least once.",
        "zh-CN": "玩家指至少玩过一次的拥有者。",
        "zh-TW": "玩家指至少玩過一次的擁有者。",
    }[language]
    chapter_title = "".join(title(language).split())
    assert any(
        chapter_title in page and "".join(definition.split()) in page for page in texts
    )
    for section in value.sections:
        assert "".join(section.title.split()) in text
    coverage_link = {
        "en": "Coveragenotes(appendix)",
        "zh-CN": "覆盖说明（附录）",
        "zh-TW": "涵蓋說明（附錄）",
    }[language]
    body_pages = [page for page in texts if coverage_link in page]
    assert body_pages
    assert all(
        page.count("UTC·" + coverage_link) == page.count(coverage_link)
        for page in body_pages
    )
    # The third game's four metrics and description used to span pages.
    assert any(all(f"[G{i}]" in page for i in range(11, 16)) for page in body_pages)
    projection = value.commercial.presentation
    expected = []
    for slot in projection.phases:
        assert slot.material is not None
        for subject in slot.material.subjects:
            for metric in subject.metrics:
                expected.append(str(metric.estimate.value))
            if subject.description:
                expected.append("".join(subject.description.text.split()))
    assert expected and all(item in text for item in expected)
    assert "[G1]" in text
    assert any("Gamalytic" in part and "/copiesSold" in part for part in texts)
    destinations = []
    for page in reader.pages:
        for annotation in page.get("/Annots", []):
            link = annotation.get_object()
            if "/Dest" in link:
                page_ref = link["/Dest"][0]
                destinations.append(
                    next(
                        texts[i]
                        for i, target in enumerate(reader.pages)
                        if target.indirect_reference == page_ref
                    )
                )
    assert any("[G1]" in part and "/copiesSold" in part for part in destinations)
    assert any("".join(title(language).split()) in part for part in destinations)
    assert value.model_dump_json() == before
    assert raw == publication(monkeypatch, language)[0]


@pytest.mark.parametrize("state", ["failed", "missing", "legacy"])
def test_commercial_absence_preserves_base_without_claiming_success(
    monkeypatch: pytest.MonkeyPatch, state: str, tmp_path: Path
) -> None:
    raw, stored = capture(monkeypatch, failure="failure" if state == "failed" else None)
    if state == "missing":
        stored = replace(
            stored,
            phases=(
                stored.phases[0],
                StoredCommercialReadPhase("commercial_comparisons", None, None),
            ),
            comparison=None,
        )
    projected = None if state == "legacy" else read(raw, stored, "pdf")
    value = from_joint(
        raw,
        exported_at=NOW + timedelta(days=400),
        commercial=(
            PublicationCommercial(report_id=stored.report_id, presentation=projected)
            if projected is not None
            else None
        ),
    )
    data = render_pdf(value, AssetBundle())
    (tmp_path / (state + ".pdf")).write_bytes(data)
    reader = PdfReader(io.BytesIO(data))
    text = "".join("".join(page.extract_text().split()) for page in reader.pages)
    for section in value.sections:
        assert "".join(section.title.split()) in text
    if state == "missing":
        assert "Nomaterialfromthisplannedparthasbeensaved." in text
        assert "[G1]" in text
    elif state == "failed":
        assert (
            "Thissourcecouldnotbecollected.Othersavedevidenceremainsavailable." in text
        )
        assert all(f"Referencegame{index}" in text for index in (1, 2, 3))
        assert "Savedsubject" not in text
        assert "[G1]" not in text
    else:
        assert "Scaleandplayinvestment" not in text
        assert "[G1]" not in text
    assert len(value.sections) == (14 if state == "legacy" else 15)
    assert not stored.attempt.successful_report
    assert valid_selection(selection(projected))
    if state == "missing":
        assert selection(projected).endswith("commercial_comparisons:not_saved")
    if state == "failed":
        assert value.commercial is not None
        for slot in value.commercial.presentation.phases:
            assert slot.material is not None
            assert all(not row.metrics for row in slot.material.subjects)


@pytest.mark.parametrize(
    "change",
    [
        "report",
        "original",
        "phase_order",
        "duplicate",
        "source",
        "unit",
        "coverage",
    ],
)
def test_commercial_publication_rejects_unbound_or_malformed_material(
    monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    _, value = publication(monkeypatch)
    data = value.model_dump(mode="json")
    c = data["commercial"]
    if change == "report":
        c["report_id"] = "report-000000000099"
    elif change == "original":
        c["presentation"]["original_sha256"] = "0" * 64
    elif change == "phase_order":
        c["presentation"]["phases"].reverse()
    else:
        subject = c["presentation"]["phases"][0]["material"]["subjects"][0]
        metric = subject["metrics"][0]
        if change == "duplicate":
            subject["metrics"][1]["evidence_id"] = metric["evidence_id"]
        elif change == "source":
            metric["source_id"] = "s-gamalytic-999"
        elif change == "unit":
            metric["unit"] = "USD"
        else:
            subject["field_gaps"] = []
    with pytest.raises(ValueError):
        Publication.model_validate_json(json.dumps(data))
