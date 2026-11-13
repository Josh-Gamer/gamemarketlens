"""Both figures, review rejection and immutable trilingual PDF projections."""

from __future__ import annotations

import io
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, cast
from uuid import UUID

import pytest
from pypdf import PdfReader
from pypdf.generic import Destination

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.dates import reader_note_timestamps, reader_timestamp
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.renderer import render_pdf
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
    ReportTranslation,
    translation_sources,
)
from game_market_intel.research_reports.strategy_agents import generate_strategy
from game_market_intel.research_reports.strategy_inputs import build_bundle
from game_market_intel.research_reports.strategy_presentation import present_strategy
from game_market_intel.research_reports.strategy_provider import StrategyCostClient
from game_market_intel.storage.postgresql.research_cost import ResearchCostOperation
from tools.verification.strategy_fixtures import originals, request_for
from tools.verification.strategy_wire import Wire

if TYPE_CHECKING:
    from test_strategy_inputs import grants
    from test_strategy_provider import OWNER, Ledger, plan
else:
    from tests.unit.test_strategy_inputs import grants
    from tests.unit.test_strategy_provider import OWNER, Ledger, plan


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_complete_strategic_pdf(language: ReportLanguage, tmp_path: Path) -> None:
    now = datetime(2026, 10, 5, 23, 17, 42, 123456, tzinfo=UTC)
    raw = originals(now)
    request = request_for(raw, now)
    bundle = build_bundle(
        request,
        {row.report_id: content for row, content in zip(request.selections, raw)},
        grants(),
        now=now,
    )
    policy, ledger, wire = plan(), Ledger(), Wire()
    client = StrategyCostClient(
        cast(OpenAIClient, wire),
        ledger,
        ResearchCostOperation(UUID(int=152), OWNER, policy.cost),
        policy,
        check=lambda: None,
    )
    saved = generate_strategy(
        bundle,
        client=client,
        model=policy.cost.model,
        run_id=UUID(int=152),
        clock=lambda: now,
        check=lambda: None,
    )
    reader = present_strategy(saved)
    original = JointReportExport.model_validate_json(raw[0])
    translations = {
        "IGDB lists developers: Fictional Studio.": (
            "IGDB 列出的开发者：Fictional Studio。",
            "IGDB 列出的開發者：Fictional Studio。",
        ),
        "IGDB lists platforms: PC (Microsoft Windows).": (
            "IGDB 列出的平台：PC (Microsoft Windows)。",
            "IGDB 列出的平台：PC (Microsoft Windows)。",
        ),
        "IGDB lists genres: Puzzle. IGDB reports game_type: Main Game.": (
            "IGDB 列出的类型：解谜。IGDB 报告的游戏类型：本体游戏。",
            "IGDB 列出的類型：解謎。IGDB 報告的遊戲類型：本體遊戲。",
        ),
        "IGDB lists game_modes: Co-operative.": (
            "IGDB 列出的游戏模式：合作。",
            "IGDB 列出的遊戲模式：合作。",
        ),
        "A cooperative orchard puzzle with short sessions.": (
            "一款单次游玩时间较短的合作果园解谜游戏。",
            "一款單次遊玩時間較短的合作果園解謎遊戲。",
        ),
    }
    units = translation_sources(
        original.report.structured_facts,
        original.report.report_claims,
        original.critic_evidence,
    )
    presentation = JointReportPresentation(
        language=language,
        translations=tuple(
            ReportTranslation(
                unit_id=unit.unit_id,
                original_sha256=unit.sha256,
                text=unit.original
                if language == "en"
                else translations[unit.original][0 if language == "zh-CN" else 1],
            )
            for unit in units
        ),
        untranslated_unit_ids=(),
        coverage="complete",
    )
    publication = from_joint(
        raw[0], exported_at=now, presentation=presentation, strategy=reader
    )
    assert publication.template_version == "gamemarketlens-joint-a4-v35"
    assert len(publication.sections) == 14
    assert publication.strategy == reader
    original_reader = reader.model_dump_json()
    data = render_pdf(publication, AssetBundle())
    (tmp_path / (language + ".pdf")).write_bytes(data)
    (tmp_path / "reader.json").write_text(reader.model_dump_json(), encoding="utf-8")
    pdf = PdfReader(io.BytesIO(data))
    text = "\n".join(page.extract_text() for page in pdf.pages)
    assert reader.analysis_sha256 in text.replace("\n", "")
    assert reader_timestamp(reader.scope.as_of) in text
    normalized_text = " ".join(text.split())
    observed_label, retrieved_label = {
        "en": ("Observed: ", "Retrieved: "),
        "zh-CN": ("观察于：", "抓取于："),
        "zh-TW": ("觀察於：", "擷取於："),
    }[language]
    for evidence in reader.evidence:
        assert (
            observed_label
            + reader_timestamp(evidence.observed_at)
            + " / "
            + evidence.time_basis
        ) in normalized_text
        assert (
            retrieved_label
            + reader_timestamp(evidence.retrieved_at)
            + " / "
            + evidence.reading_extent
        ) in normalized_text
    assert reader.model_dump_json() == original_reader
    # Exact saved notes are retained separately from formatted reader fields.
    assert now.isoformat() in text
    assert "2026-10-05 23:17 UTC" in text
    for figure in reader.figures:
        assert figure.title.read(language) in text
        assert " ".join(reader_note_timestamps(figure.scope).split()) in normalized_text
        assert figure.dataset_sha256 in text.replace("\n", "")
        assert figure.specification_sha256 in text.replace("\n", "")
        title = next(s.title for s in publication.sections if s.key == figure.section)
        destination = next(
            item
            for item in pdf.outline
            if isinstance(item, Destination) and item.title == title
        )
        page_number = pdf.get_destination_page_number(destination)
        assert page_number is not None
        if figure.kind == "positioning_matrix":
            linked_pages = {
                ref.get_object()["/Dest"][0].idnum
                for ref in pdf.pages[page_number].get("/Annots", [])
                if ref.get_object().get("/Dest") is not None
            }
            assert any(
                page.indirect_reference is not None
                and page.indirect_reference.idnum in linked_pages
                and figure.title.read(language) in page.extract_text()
                for page in pdf.pages[page_number + 1 :]
            )
        else:
            assert figure.title.read(language) in pdf.pages[page_number].extract_text()
    for row in reader.findings:
        assert row.finding.text.read(language) in text.replace("\n", "")
        assert row.finding.limitations.read(language) in text.replace("\n", "")
    assert "unsupported" not in text and len(wire.requests) == 2
    annotations = [
        annotation.get_object()
        for page in pdf.pages
        for annotation in page.get("/Annots", [])
    ]
    assert any(a.get("/Dest") is not None for a in annotations)
    vector_count = 0
    for page in pdf.pages:
        stream = page.get_contents()
        assert stream is not None
        vector_count += stream.get_data().count(b" re ")
    assert vector_count >= 3
    wrong = reader.model_copy(update={"synthetic": False})
    with pytest.raises(ValueError, match="Strategic publication original mismatch"):
        from_joint(raw[0], exported_at=now, strategy=wrong)
