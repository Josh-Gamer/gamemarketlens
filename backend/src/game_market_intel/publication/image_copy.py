"""Exact known application image notices; unknown statuses stay unchanged."""

from __future__ import annotations

from game_market_intel.research_reports.report_language import ReportLanguage

COPY: dict[str, tuple[str, str]] = {
    "Artwork has not been prepared. The saved report remains readable.": (
        "图片尚未准备，已保存的报告仍可阅读。",
        "圖片尚未準備，已儲存的報告仍可閱讀。",
    ),
    "Artwork is still being prepared. Export again after its saved status is ready.": (
        "图片仍在准备中；确认图片已保存后，可再次导出。",
        "圖片仍在準備中；確認圖片已儲存後，可再次匯出。",
    ),
    "No suitable artwork was found in the permitted preparation.": (
        "本次获准的图片准备未找到合适图片。",
        "本次獲准的圖片準備未找到合適圖片。",
    ),
    "Artwork could not be retrieved. The saved text report is retained.": (
        "图片获取失败，已保存的文字报告仍保留。",
        "圖片取得失敗，已儲存的文字報告仍保留。",
    ),
    "Artwork could not be saved. The saved text report is retained.": (
        "图片保存失败，已保存的文字报告仍保留。",
        "圖片儲存失敗，已儲存的文字報告仍保留。",
    ),
    "The original artwork permission or retention period has ended.": (
        "原有图片许可或保管期限已结束。",
        "原有圖片許可或保管期限已結束。",
    ),
    "Permission for this artwork has been withdrawn.": (
        "此图片的使用许可已撤销。",
        "此圖片的使用許可已撤銷。",
    ),
    "The artwork attempt has no confirmed saved result. No new acquisition was made.": (
        "尚无法确认此前图片准备的保存结果；本次导出没有重新获取图片。",
        "尚無法確認先前圖片準備的儲存結果；本次匯出沒有重新取得圖片。",
    ),
    "Artwork is unavailable under the current report or source permissions.": (
        "当前报告或来源许可下没有可用图片。",
        "目前報告或來源許可下沒有可用圖片。",
    ),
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
