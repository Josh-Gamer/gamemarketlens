"""Known supplier score placeholders and saved-image captions are reader copy."""

from __future__ import annotations

import pytest

from game_market_intel.publication.image_copy import image_status
from game_market_intel.publication.reader import critic_exact, critic_text
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.sources.opencritic_critic import OpenCriticReview
from tools.verification.publication_fixtures import canonical


@pytest.fixture(scope="module")
def critic() -> OpenCriticReview:
    saved = JointReportExport.model_validate_json(canonical("reader-boundaries"))
    assert saved.critic_evidence is not None
    return next(
        row
        for row in saved.critic_evidence.projection.reviews
        if row.score_format_short_name == "x / 5"
    )


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
@pytest.mark.parametrize(
    ("scale", "expected"),
    [
        ("x / 5", "4 / 5"),
        ("x.x/10.0", "4 /10.0"),
        ("x.5/5 stars", "4 /5 stars"),
        ("x/100", "4 /100"),
        ("x%", "4%"),
        ("x.x %", "4%"),
        ("x.5%", "4%"),
        ("x / 10 points", "4 x / 10 points"),
        ("Custom x label", "4 Custom x label"),
        ("x + 5", "4 x + 5"),
    ],
)
def test_known_score_templates_keep_supplied_denominator_and_exact_appendix(
    critic: OpenCriticReview, language: ReportLanguage, scale: str, expected: str
) -> None:
    row = critic.model_copy(update={"score_format_short_name": scale})
    before = row.model_dump_json()
    body = critic_text(row, eligible=True, language=language)
    assert expected in body
    assert "4 / 20" not in body
    assert f"short format: {scale}." in critic_exact(row)
    assert row.model_dump_json() == before


def test_missing_score_does_not_turn_template_into_a_verdict(
    critic: OpenCriticReview,
) -> None:
    row = critic.model_copy(
        update={"original_numeric_score": None, "score_format_short_name": "x / 5"}
    )
    assert "Unknown x / 5" in critic_text(row, eligible=False, language="en")


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("en", "Private saved game images."),
        ("zh-CN", "当前报告已保存的游戏图片。"),
        ("zh-TW", "目前報告已儲存的遊戲圖片。"),
    ],
)
def test_saved_image_caption_has_exact_localized_copy(
    language: ReportLanguage, expected: str
) -> None:
    assert image_status(language, "Private saved game images.") == expected
    assert (
        image_status(language, "Unknown supplier notice") == "Unknown supplier notice"
    )
