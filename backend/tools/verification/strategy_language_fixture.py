"""Pure trilingual fixture shared by offline saved-report verification."""

from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import (
    JointReportPresentation,
    ReportLanguage,
    ReportTranslation,
    translation_sources,
)

WORDS = {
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


def wording(original: str, language: ReportLanguage) -> str:
    return original if language == "en" else WORDS[original][language == "zh-TW"]


def presentation(raw: bytes, language: ReportLanguage) -> JointReportPresentation:
    original = JointReportExport.model_validate_json(raw)
    return JointReportPresentation(
        language=language,
        translations=tuple(
            ReportTranslation(
                unit_id=unit.unit_id,
                original_sha256=unit.sha256,
                text=wording(unit.original, language),
            )
            for unit in translation_sources(
                original.report.structured_facts,
                original.report.report_claims,
                original.critic_evidence,
            )
        ),
        untranslated_unit_ids=(),
        coverage="complete",
    )
