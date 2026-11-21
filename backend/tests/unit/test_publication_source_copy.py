"""Application source codes are readable without changing source-owned values."""

from datetime import UTC, datetime
from typing import get_args

import pytest
from test_joint_native_sources import AgeGateFixture, run, selected
from test_joint_neutral_identity import JointFixtures
from test_publication_evidence_translation import localized

from game_market_intel.publication.guidance import localized_guidance
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.source_copy import (
    REASON_COPY,
    STREAM_COPY,
    reason_label,
    scope_label,
    stream_label,
)
from game_market_intel.research_reports.joint_contract import OutcomeReason, Stream
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import ReportLanguage
from tools.verification.publication_fixtures import canonical


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_source_codes_cover_closed_contract_and_preserve_unknowns(
    language: ReportLanguage,
) -> None:
    assert set(REASON_COPY) == set(get_args(OutcomeReason))
    assert set(STREAM_COPY) == set(get_args(Stream))
    assert all(reason_label(language, reason) != reason for reason in REASON_COPY)
    assert scope_label(language, None) == ("Unknown" if language == "en" else "未知")
    assert (
        scope_label(language, "provider_native")
        == {
            "en": "As recorded by the source",
            "zh-CN": "按来源条目记录",
            "zh-TW": "按來源條目記錄",
        }[language]
    )
    for source_value in ("US", "USD", "Windows", "Provider_Native", "unspecified"):
        assert scope_label(language, source_value) == source_value


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("en", "The source deferred this request (exact response not retained)"),
        ("zh-CN", "来源暂缓处理本次请求（未留存原始响应）"),
        ("zh-TW", "來源暫緩處理本次請求（未留存原始回應）"),
    ],
)
def test_saved_wikidata_deferral_does_not_guess_wire_reason(
    language: ReportLanguage, expected: str
) -> None:
    fixture = JointFixtures()
    fixture.failures["wikidata"] = 429
    exported = run(selected(steam=False), fixture)
    raw, translation = localized(exported.model_dump_json().encode(), language)
    saved = JointReportExport.model_validate_json(raw)
    original = saved.model_dump_json()
    report = saved.model_copy(update={"presentation": translation})
    section = next(
        row
        for row in report.report.sections
        if row.section_id == "evidence_and_limitations"
    )
    notes = localized_guidance(report, section)
    assert any("Wikidata" in note and expected in note for note in notes)
    assert saved.outcomes[1].reason == "transient_rate_limit"
    assert saved.model_dump_json() == original


@pytest.mark.parametrize("language", [None, "en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize("status", [302, 503])
def test_saved_store_access_notice_follows_only_recorded_age_gate(
    language: ReportLanguage | None, status: int
) -> None:
    fixture = AgeGateFixture()
    fixture.failures["steam_store"] = status
    saved = run(selected(), fixture)
    raw = saved.model_dump_json().encode()
    bound_raw, presentation = localized(raw, language) if language else (raw, None)
    publication = from_joint(
        bound_raw, exported_at=datetime.now(UTC), presentation=presentation
    )
    chapter = next(s for s in publication.sections if s.key == "product_positioning")
    notice = reason_label(language or "en", "age_gate", "steam_store")
    assert sum(block.text == notice for block in chapter.blocks) == (status == 302)
    if status == 302:
        outcome = saved.outcomes[2]
        appendix = next(
            b
            for b in publication.outcomes
            if b.label == stream_label(language or "en", "steam_store")
        )
        assert appendix.text.startswith(notice)
        assert "age_gate" not in appendix.text
        assert all(
            note in appendix.text
            for note in outcome.limitations
            if note != outcome.reason
        )
        assert (outcome.reason, outcome.disposition) == ("age_gate", "missing")
    assert saved.model_dump_json().encode() == raw


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_scope_guidance_preserves_saved_values_and_outcome_uncertainty(
    language: ReportLanguage,
) -> None:
    raw, presentation = localized(canonical("reader-boundaries"), language)
    saved = JointReportExport.model_validate_json(raw)
    sources = tuple(
        source.model_copy(update={"platform": "provider_native", "region": None})
        if source.stream == "igdb"
        else source
        for source in saved.report.source_records
    )
    outcomes = list(saved.outcomes)
    outcomes[0] = outcomes[0].model_copy(
        update={"received_count": None, "excluded_count": 0, "retained_count": 1}
    )
    value = saved.model_copy(
        update={
            "presentation": presentation,
            "outcomes": tuple(outcomes),
            "report": saved.report.model_copy(update={"source_records": sources}),
        }
    )
    before = value.model_dump_json()
    sections = {section.section_id: section for section in value.report.sections}
    profile = localized_guidance(value, sections["game_profile"])
    assert any(scope_label(language, "provider_native") in row for row in profile)
    assert all("provider_native" not in row for row in profile)
    rows = localized_guidance(value, sections["evidence_and_limitations"])
    expected = (
        "received Unknown, excluded 0, retained 1"
        if language == "en"
        else "收到 未知，排除 0，保留 1"
    )
    assert any(expected in row for row in rows)
    assert value.model_dump_json() == before
    assert saved.model_dump_json().encode() == raw
