"""Report-language provenance, source permission and immutable legacy regressions."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from game_market_intel.research_reports.joint_contract import (
    JointClaim,
    JointFact,
    JointSectionId,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportTranslation,
    TranslationSource,
    TranslationVersion,
    text_digest,
    translation_sources,
)
from tools.verification.publication_fixtures import canonical


def source(*, allowed: bool = True) -> TranslationSource:
    return TranslationSource(
        "fact-123456789abc",
        "Released in 2020; 7/10. https://example.org/game",
        ("fact-123456789abc",),
        allowed,
    )


def presentation(
    original: TranslationSource,
    text: str | None = None,
    *,
    version: TranslationVersion = "joint-report-translation-v3",
) -> JointReportPresentation:
    return JointReportPresentation(
        version=version,
        language="zh-CN",
        translations=(
            ReportTranslation(
                unit_id=original.unit_id,
                original_sha256=original.sha256,
                text=text or "于2020年发行；7/10。 https://example.org/game",
            ),
        ),
        untranslated_unit_ids=(),
        coverage="complete",
    )


def test_translation_preserves_source_hash_and_numeric_url_anchors() -> None:
    original = source()
    translated = presentation(original)
    translated.validate_sources((original,))
    assert original.original.startswith("Released in 2020")
    assert translated.translations[0].text.startswith("于2020年")


@pytest.mark.parametrize(
    "text",
    [
        "于2021年发行；7/10。 https://example.org/game",
        "于2020年发行；8/10。 https://example.org/game",
        "于2020年发行；7/10。 https://evil.example/game",
        "于2020年发行；7/10。 https://example.org/game 100",
    ],
)
def test_translation_rejects_changed_numbers_or_links(text: str) -> None:
    with pytest.raises(ValueError, match="source (anchor|link)"):
        presentation(source(), text).validate_sources((source(),))


@pytest.mark.parametrize(
    "version",
    [
        "joint-report-translation-v1",
        "joint-report-translation-v2",
        "joint-report-translation-v3",
    ],
)
def test_translation_rejects_stale_hash_unknown_missing_and_duplicate_units(
    version: TranslationVersion,
) -> None:
    original = source()
    raw = presentation(original, version=version).model_dump(mode="json")
    raw["translations"][0]["original_sha256"] = text_digest("Other original")
    with pytest.raises(ValueError, match="original"):
        JointReportPresentation.model_validate_json(json.dumps(raw)).validate_sources(
            (original,)
        )
    raw = presentation(original, version=version).model_dump(mode="json")
    raw["translations"][0]["unit_id"] = "fact-ffffffffffff"
    reason = "invalid units" if version == "joint-report-translation-v3" else "exactly"
    with pytest.raises(ValueError, match=reason):
        JointReportPresentation.model_validate_json(json.dumps(raw)).validate_sources(
            (original,)
        )
    raw = presentation(original, version=version).model_dump(mode="json")
    raw["translations"] *= 2
    with pytest.raises(ValidationError):
        JointReportPresentation.model_validate_json(json.dumps(raw))
    empty = JointReportPresentation(
        version=version,
        language="en",
        translations=(),
        untranslated_unit_ids=(),
        coverage="complete",
    )
    with pytest.raises(ValueError, match="exactly"):
        empty.validate_sources((original,))


@pytest.mark.parametrize(
    "version",
    [
        "joint-report-translation-v1",
        "joint-report-translation-v2",
        "joint-report-translation-v3",
    ],
)
def test_unpermitted_text_stays_original_and_is_explicitly_partial(
    version: TranslationVersion,
) -> None:
    original = source(allowed=False)
    value = JointReportPresentation(
        version=version,
        language="zh-TW",
        translations=(),
        untranslated_unit_ids=(original.unit_id,),
        coverage="partial",
    )
    value.validate_sources((original,))
    reason = "invalid units" if version == "joint-report-translation-v3" else "exactly"
    with pytest.raises(ValueError, match=reason):
        presentation(original, version=version).validate_sources((original,))
    if version == "joint-report-translation-v3":
        value.validate_sources((source(),))
        assert value.coverage == "partial"
        assert value.untranslated_unit_ids == (original.unit_id,)
        assert value.translations == ()
    else:
        with pytest.raises(ValueError, match="exactly"):
            value.validate_sources((source(),))


@pytest.mark.parametrize(
    "text", [" ", "\u0000bad", "bad\u202e", "bad\u2066", "bad\ttext"]
)
def test_translation_rejects_blank_controls_and_direction_overrides(text: str) -> None:
    with pytest.raises(ValidationError):
        presentation(source(), text)


def test_duplicate_claims_share_one_translation_and_keep_quote_provenance() -> None:
    fact = JointFact(
        fact_id="fact-123456789abc",
        source_id="src-123456789abc",
        stream="steam_reviews",
        kind="player_text",
        section_id="player_feedback_themes",
        locator="/review/1",
        statement="The combat feels good.",
        language="english",
        polarity="positive",
        model_eligible=True,
    )
    sections: tuple[JointSectionId, ...] = (
        "strengths",
        "executive_summary",
        "player_feedback_themes",
    )
    claims = tuple(
        JointClaim(
            claim_id=f"claim-{index:012x}",
            section_id=section,
            statement=fact.statement,
            fact_ids=(fact.fact_id,),
            classification="quotation",
        )
        for index, section in enumerate(sections)
    )
    units = translation_sources((fact,), claims, None)
    assert len(units) == 1
    assert units[0].original == fact.statement
    assert units[0].fact_ids == (fact.fact_id,)


@pytest.mark.parametrize(
    ("stream", "locator"),
    [
        ("igdb", "json:igdb_game_profile_source_v1#/release_dates"),
        ("wikidata", "json:wikidata_game_profile_source_v1#/publication_dates"),
        ("wikidata", "json:wikidata_game_profile_source_v1#/statement_contexts"),
    ],
)
def test_typed_dates_keep_their_deterministic_reader(stream: str, locator: str) -> None:
    value = JointReportExport.model_validate_json(canonical("bilingual-no-image"))
    fact = next(f for f in value.report.structured_facts if f.kind == "metadata")
    dated = fact.model_copy(update={"stream": stream, "locator": locator})
    assert (
        translation_sources(
            (dated,),
            tuple(
                c for c in value.report.report_claims if c.fact_ids == (fact.fact_id,)
            ),
            None,
        )
        == ()
    )


def test_legacy_canonical_serialization_has_no_new_language_fields() -> None:
    raw = canonical("bilingual-no-image")
    value = JointReportExport.model_validate_json(raw)
    assert value.model_dump_json().encode() == raw
    assert value.descriptor.report_language is None
    assert value.presentation is None
    assert "report_language" not in value.descriptor.model_dump(mode="json")
    assert "presentation" not in value.model_dump(mode="json")


def test_critic_translation_uses_only_the_exact_saved_excerpt() -> None:
    value = JointReportExport.model_validate_json(canonical("reader-boundaries"))
    assert value.critic_evidence is not None
    units = translation_sources(
        value.report.structured_facts,
        value.report.report_claims,
        value.critic_evidence,
    )
    facts = {fact.fact_id: fact for fact in value.report.structured_facts}
    critic_units = [
        unit
        for unit in units
        if unit.unit_id in facts and facts[unit.unit_id].kind == "critic_entry"
    ]
    assert critic_units
    excerpts = {row.snippet for row in value.critic_evidence.projection.reviews}
    assert all(unit.original in excerpts for unit in critic_units)
    assert all(unit.original != facts[unit.unit_id].statement for unit in critic_units)


def test_original_can_be_saved_before_its_independent_translation() -> None:
    raw = json.loads(canonical("bilingual-no-image"))
    original_report = raw["report"]
    raw["descriptor"]["report_language"] = "zh-CN"
    pending = JointReportExport.model_validate_json(json.dumps(raw))
    assert pending.presentation is None
    assert pending.descriptor.report_language == "zh-CN"
    assert pending.report.model_dump(mode="json") == original_report
    raw["descriptor"]["report_language"] = "fr"
    with pytest.raises(ValidationError):
        JointReportExport.model_validate_json(json.dumps(raw))
