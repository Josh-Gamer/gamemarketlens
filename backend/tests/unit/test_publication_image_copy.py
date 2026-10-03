"""Generic missing-image reader copy must not invent a permission cause."""

from __future__ import annotations

import pytest

from game_market_intel.publication.assets import AssetBundle
from game_market_intel.publication.image_copy import image_status
from game_market_intel.research_reports.report_language import ReportLanguage


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        (
            None,
            "No game images are available for this report. "
            "The complete text report is retained.",
        ),
        (
            "en",
            "No game images are available for this report. "
            "The complete text report is retained.",
        ),
        ("zh-CN", "无游戏图片：此报告暂无可用图片，完整文字报告仍保留。"),
        ("zh-TW", "無遊戲圖片：此報告暫無可用圖片，完整文字報告仍保留。"),
    ],
)
def test_unavailable_image_notice_preserves_internal_status_and_no_requests(
    language: ReportLanguage | None, expected: str
) -> None:
    assets = AssetBundle()
    assert image_status(language, assets.status) == expected
    assert assets.status == "No game images: presentation access is not active."
    assert assets.images == ()
    assert assets.requests == ()
    assert (
        image_status(language, "Unknown supplier notice") == "Unknown supplier notice"
    )
