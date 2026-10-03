"""Exact known application image notices; unknown statuses stay unchanged."""

from __future__ import annotations

from game_market_intel.research_reports.report_language import ReportLanguage

COPY: dict[str, tuple[str, str]] = {
    "No game images: presentation access is not active.": (
        "无游戏图片：此报告暂无可用图片，完整文字报告仍保留。",
        "無遊戲圖片：此報告暫無可用圖片，完整文字報告仍保留。",
    ),
    "No game images: invalid image selection.": (
        "无游戏图片：图片选择无效。",
        "無遊戲圖片：圖片選擇無效。",
    ),
    "No game images: the one-use visual preparation has already been consumed.": (
        "无游戏图片：本次图片准备凭据已使用。",
        "無遊戲圖片：本次圖片準備憑據已使用。",
    ),
    "IGDB presentation images; research coverage is unchanged.": (
        "IGDB 展示图片；研究覆盖范围不变。",
        "IGDB 展示圖片；研究涵蓋範圍不變。",
    ),
    "No suitable IGDB image was available.": (
        "没有合适的 IGDB 图片。",
        "沒有合適的 IGDB 圖片。",
    ),
    "Game images unavailable; complete text report retained. No retry was made.": (
        "游戏图片不可用，完整文字报告仍保留；未重试加载图片。",
        "遊戲圖片不可用，完整文字報告仍保留；未重試載入圖片。",
    ),
    "No game images: brand-only edition.": (
        "无游戏图片：仅展示品牌视觉。",
        "無遊戲圖片：僅展示品牌視覺。",
    ),
    "Private saved game images.": (
        "当前报告已保存的游戏图片。",
        "目前報告已儲存的遊戲圖片。",
    ),
}


def image_status(language: ReportLanguage | None, status: str) -> str:
    if language in (None, "en"):
        if status == "No game images: presentation access is not active.":
            return (
                "No game images are available for this report. "
                "The complete text report is retained."
            )
        return status
    if status not in COPY:
        return status
    return COPY[status][0 if language == "zh-CN" else 1]
