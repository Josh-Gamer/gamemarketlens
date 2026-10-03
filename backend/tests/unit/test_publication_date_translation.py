"""Localized date labels cannot move conditions or alter source-owned evidence."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from game_market_intel.publication.igdb import release_dates
from game_market_intel.publication.model import from_joint
from game_market_intel.publication.reader import reader_text
from game_market_intel.publication.wikidata import publication_dates, qualifier_text
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
    ReportTranslation,
    translation_sources,
)
from game_market_intel.sources.wikidata_game_profile import WikidataContextSnak
from tools.verification.publication_fixtures import NOW

if TYPE_CHECKING:
    from test_private_source_failures import run
    from test_publication_igdb import ReleaseFixtures
    from test_wikidata_statement_context import ContextFixtures
else:
    from tests.unit.test_private_source_failures import run
    from tests.unit.test_publication_igdb import ReleaseFixtures
    from tests.unit.test_wikidata_statement_context import ContextFixtures


@pytest.mark.parametrize("language", ["zh-CN", "zh-TW"])
@pytest.mark.parametrize("source", ["igdb", "wikidata"])
def test_dates_follow_report_language_but_preserve_the_original_appendix(
    language: ReportLanguage, source: str
) -> None:
    result, _, _ = run(ReleaseFixtures() if source == "igdb" else ContextFixtures())
    assert isinstance(result, JointReportExport)
    raw = result.model_dump(mode="json")
    raw["descriptor"]["report_language"] = language
    original = JointReportExport.model_validate_json(json.dumps(raw))
    canonical = original.model_dump_json().encode()
    units = translation_sources(
        original.report.structured_facts,
        original.report.report_claims,
        original.critic_evidence,
    )
    presentation = JointReportPresentation(
        language=language,
        translations=tuple(
            ReportTranslation(
                unit_id=u.unit_id,
                original_sha256=u.sha256,
                text="合成译文：" + u.original,
            )
            for u in units
            if u.model_eligible
        ),
        untranslated_unit_ids=tuple(u.unit_id for u in units if not u.model_eligible),
        coverage="partial" if any(not u.model_eligible for u in units) else "complete",
    )
    publication = from_joint(canonical, exported_at=NOW, presentation=presentation)
    date_reader = release_dates if source == "igdb" else publication_dates
    date_fact = next(
        f for f in original.report.structured_facts if date_reader(original, f)
    )
    expected = date_reader(original, date_fact, language=language)
    assert expected is not None
    blocks = [b for s in publication.sections for b in s.blocks if b.text == expected]
    assert blocks and all(date_fact.fact_id in b.references for b in blocks)
    assert next(f.text for f in publication.facts if f.key == date_fact.fact_id) == (
        date_fact.statement
    )
    assert reader_text(original, date_fact, exact=True) == date_fact.statement
    assert original.model_dump_json().encode() == canonical
    if source == "igdb":
        assert ("记录" if language == "zh-CN" else "記錄") in expected
        lines = expected.splitlines()
        assert "2020-09-15 UTC" in lines[1] and "平台: Synthetic PC" in lines[1]
        assert "Worldwide" in lines[1] and "Full Release" in lines[1]
        assert "2023-11-14 UTC" in lines[2] and "Synthetic Console" in lines[2]
        assert "Worldwide" not in lines[2] and "Full Release" not in lines[2]
        assert "Third row" not in expected
    else:
        assert ("发行日期" if language == "zh-CN" else "發行日期") in expected
        lines = expected.splitlines()
        assert "2024-03（月精度）" in lines[0]
        assert "Q900" in lines[0] and "Q901" not in lines[0]
        assert "2025-04（月精度）" in lines[1]
        assert "Q901" in lines[1] and "Q900" not in lines[1]
        assert ("未经独立核验" if language == "zh-CN" else "未經獨立核驗") in expected
        assert "P577" not in expected


@pytest.mark.parametrize("language", ["zh-CN", "zh-TW"])
def test_localized_unknown_values_remain_distinct(language: ReportLanguage) -> None:
    unknown = WikidataContextSnak("P400", "somevalue", "wikibase-item", None)
    absent = WikidataContextSnak("P400", "novalue", "wikibase-item", None)
    assert qualifier_text(unknown, language=language) == "平台: 值未知"
    assert qualifier_text(absent, language=language) == (
        "平台: 明确无值" if language == "zh-CN" else "平台: 明確無值"
    )
    unknown_property = WikidataContextSnak(
        "P999999", "somevalue", "wikibase-item", None
    )
    assert qualifier_text(unknown_property, language=language) == "P999999: 值未知"
