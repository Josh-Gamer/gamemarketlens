"""One independent translation attempt over a completed, immutable report."""

from __future__ import annotations

import json
from collections.abc import Callable
from importlib.resources import files

from pydantic import Field

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.original_report_language import (
    matching_language_units,
)
from game_market_intel.research_reports.providers.openai_provider import (
    OpenAIClient,
    _parse,
)
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ModelReportTranslation,
    ReportLanguage,
    ReportTranslation,
    translation_sources,
    validate_translation,
)
from game_market_intel.research_reports.translation_anchors import protect_translation
from game_market_intel.sources.itad_projection import Closed

TRANSLATION_PROMPT_VERSION = "joint-report-translation-v1"
TRANSLATION_INPUT_BYTES = 262_144


def translation_instructions() -> str:
    """Load the packaged prompt only for an explicit translation attempt."""
    return (
        files("game_market_intel.research_reports.providers.prompts")
        .joinpath("joint_report_translation_v1.txt")
        .read_text(encoding="utf-8")
    )


class JointTranslationContent(Closed):
    translations: tuple[ModelReportTranslation, ...] = Field(max_length=64)


def translate_joint_report(
    original: JointReportExport,
    language: ReportLanguage,
    *,
    client: OpenAIClient | None,
    model: str,
    before_stage: Callable[[], None],
) -> JointReportPresentation:
    """Return presentation only; failure cannot mutate the retained research.

    Admission, durable recovery and accounting belong to the operation owner.
    This function neither publishes a report nor retries a provider request.
    """
    if language not in ("en", "zh-CN", "zh-TW"):
        raise ValueError("Unsupported report language.")
    original = JointReportExport.model_validate_json(original.model_dump_json())
    units = translation_sources(
        original.report.structured_facts,
        original.report.report_claims,
        original.critic_evidence,
    )
    if len(units) > 64:
        raise ValueError("Translation has too many reader units.")
    same_language = matching_language_units(original, language)
    copied = tuple(
        ReportTranslation(
            unit_id=unit.unit_id, original_sha256=unit.sha256, text=unit.original
        )
        for unit in units
        if unit.model_eligible and unit.unit_id in same_language
    )
    allowed = {
        unit.unit_id: unit
        for unit in units
        if unit.model_eligible and unit.unit_id not in same_language
    }
    missing = tuple(unit.unit_id for unit in units if not unit.model_eligible)
    if not allowed:
        result = JointReportPresentation(
            language=language,
            translations=copied,
            untranslated_unit_ids=missing,
            coverage="partial" if missing else "complete",
        )
        result.validate_sources(units)
        return result
    protected = {key: protect_translation(unit) for key, unit in allowed.items()}
    payload = json.dumps(
        {
            "report_language": language,
            "translation_units": [
                {
                    "unit_id": key,
                    "original": unit.original,
                    "protected_anchors": [
                        {"token": token, "value": value}
                        for token, value in unit.anchors
                    ],
                }
                for key, unit in protected.items()
            ],
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    if len(payload.encode("utf-8")) > TRANSLATION_INPUT_BYTES:
        raise ValueError("Translation input exceeds its bounded request.")
    if client is None:
        raise ValueError("Eligible translation requires an admitted model client.")
    instructions = translation_instructions()
    before_stage()
    translated = _parse(
        client,
        model=model,
        instructions=instructions,
        input_text=payload,
        text_format=JointTranslationContent,
        expected_type=JointTranslationContent,
        stage="joint translation",
    )
    ids = tuple(row.unit_id for row in translated.translations)
    if len(set(ids)) != len(ids) or not set(ids) <= allowed.keys():
        raise ValueError("Translation output differs from its original units.")
    restored: list[ReportTranslation] = []
    for row in translated.translations:
        protected_unit = protected[row.unit_id]
        try:
            candidate = ReportTranslation(
                unit_id=row.unit_id,
                original_sha256=allowed[row.unit_id].sha256,
                text=protected_unit.restore(row.text),
            )
            validate_translation(candidate, allowed[row.unit_id])
        except ValueError:
            # Only a source-bound unit's presentation failure is local. Identity,
            # permission, dispatch and cost failures are outside this handler.
            # Never publish its invalid text or silently claim full coverage.
            continue
        restored.append(candidate)
    accepted = {row.unit_id: row for row in (*copied, *restored)}
    absent = {unit.unit_id for unit in units if unit.unit_id not in accepted}
    for unit in units:
        if unit.unit_id.startswith("claim-") and set(unit.fact_ids) & absent:
            accepted.pop(unit.unit_id, None)
    missing = tuple(unit.unit_id for unit in units if unit.unit_id not in accepted)
    result = JointReportPresentation(
        language=language,
        translations=tuple(
            accepted[unit.unit_id] for unit in units if unit.unit_id in accepted
        ),
        untranslated_unit_ids=missing,
        coverage="partial" if missing else "complete",
    )
    result.validate_sources(units)
    return result
