"""Reader impact from saved projections only; no execution or accounting changes."""

from __future__ import annotations

from game_market_intel.publication.analysis_exclusion_notes import (
    REASONS,
    exclusion_notes,
)
from game_market_intel.publication.copy import chapter_title
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import (
    ReportLanguage,
    TranslationSource,
)
from game_market_intel.research_reports.strategy_presentation import (
    CompetitionPresentation,
    StrategyPresentation,
)
from game_market_intel.research_reports.strategy_semantic_presentation import (
    SemanticPresentation,
)

# Each saved exclusion reason has one reader kind. A single translation
# version can add permission and coverage notes for both passages and reviews.
MAX_READING_NOTES = len(REASONS) + 2 * 2


def label(language: ReportLanguage | None, en: str, cn: str, tw: str) -> str:
    return cn if language == "zh-CN" else tw if language == "zh-TW" else en


def analysis_notes(
    value: StrategyPresentation | CompetitionPresentation | SemanticPresentation | None,
    language: ReportLanguage | None,
) -> tuple[tuple[str, str], ...]:
    if isinstance(value, SemanticPresentation):
        return exclusion_notes(value.exclusions, language)
    if value is None or not value.excluded_findings:
        return ()
    n = value.excluded_findings
    summary = (
        label(
            language,
            f"{n} analysis {'finding was' if n == 1 else 'findings were'} "
            "not included.",
            f"{n} 条分析未收录。",
            f"{n} 條分析未收錄。",
        )
        if n
        else label(
            language,
            "Some analysis notes were not included.",
            "部分分析说明未收录。",
            "部分分析說明未收錄。",
        )
    )
    explanation = (
        label(
            language,
            "These findings were left out of the saved reading version. "
            "This record does not give their chapters or individual reasons. "
            "The remaining analysis and its evidence are available.",
            "这些分析未纳入已保存的阅读版本。该记录未提供对应章节和逐条原因；其余分析及证据仍可阅读。",
            "這些分析未納入已儲存的閱讀版本。該記錄未提供對應章節和逐條原因；其餘分析及證據仍可閱讀。",
        )
        if n
        else label(
            language,
            "This saved version does not include every proposed analysis note. "
            "Its record does not identify which notes were omitted. "
            "Available findings and evidence are retained below.",
            "此版本未收录全部拟议分析说明，保存记录未指明具体条目。可用分析和证据仍保留在下文。",
            "此版本未收錄全部擬議分析說明，儲存記錄未指明具體條目。可用分析和證據仍保留在下文。",
        )
    )
    return ((summary, explanation),)


def translation_notes(
    value: JointReportExport,
    missing: tuple[TranslationSource, ...],
    language: ReportLanguage | None,
) -> tuple[tuple[str, str], ...]:
    facts = {fact.fact_id: fact for fact in value.report.structured_facts}
    groups: dict[tuple[str, bool], list[TranslationSource]] = {}
    for unit in missing:
        fact = facts.get(unit.unit_id)
        reason = (
            "permission"
            if not unit.model_eligible
            else "unavailable"
            if value.presentation is not None
            and value.presentation.version == "joint-report-translation-v3"
            else "older"
        )
        review = fact is not None and fact.kind in {"player_text", "critic_entry"}
        groups.setdefault((reason, review), []).append(unit)
    notes = []
    for (reason, review), units in groups.items():
        n = len(units)
        summary = (
            label(
                language,
                f"{n} review {'excerpt remains' if n == 1 else 'excerpts remain'} "
                "in the original language.",
                f"{n} 段评论保留原文。",
                f"{n} 段評論保留原文。",
            )
            if review
            else label(
                language,
                f"{n} {'passage remains' if n == 1 else 'passages remain'} "
                "in the original language.",
                f"{n} 段文字保留原文。",
                f"{n} 段文字保留原文。",
            )
        )
        ids = {unit.unit_id for unit in units}
        sections = [
            chapter_title(language, section.section_id, section.title)
            for section in value.report.sections
            if ids.intersection(section.fact_ids)
            or any(
                claim.section_id == section.section_id and claim.claim_id in ids
                for claim in value.report.report_claims
            )
            or (
                section.section_id == "professional_critic_evaluation"
                and any(
                    fact.fact_id in ids and fact.kind == "critic_entry"
                    for fact in facts.values()
                )
            )
        ]
        explanation = (
            label(
                language,
                "These sources do not permit model translation. "
                "Their original wording is retained.",
                "这些来源不允许模型翻译，因此保留原文。",
                "這些來源不允許模型翻譯，因此保留原文。",
            )
            if reason == "permission"
            else label(
                language,
                "This older saved language version does not include translations "
                "for these passages. Their original wording is retained.",
                "此旧版语言记录没有包含这些段落的译文，因此保留原文。",
                "此舊版語言記錄沒有包含這些段落的譯文，因此保留原文。",
            )
            if reason == "older"
            else label(
                language,
                "No checked translation was retained for these passages. "
                "To avoid changing their meaning, the original wording is shown. "
                "The saved record does not distinguish an omitted translation "
                "from one rejected during checking.",
                "这些段落没有可用的已核对译文。为避免改变原意，显示原文；"
                "保存记录未区分译文缺失与译文被拒绝的具体原因。",
                "這些段落沒有可用的已核對譯文。為避免改變原意，顯示原文；"
                "儲存記錄未區分譯文缺失與譯文被拒絕的具體原因。",
            )
        )
        notes.append(
            (
                summary,
                " / ".join(sections) + " — " + explanation if sections else explanation,
            )
        )
    return tuple(notes)
