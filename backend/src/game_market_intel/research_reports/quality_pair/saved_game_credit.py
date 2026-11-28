"""Source credits shown to both arms of the saved Factorio comparison."""

from game_market_intel.research_reports.report_language import ReportLanguage

from .content import Row

_NAMES = {
    "igdb": ("IGDB catalogue", "IGDB 档案", "IGDB 資料"),
    "opencritic": (
        "Critic review recorded by OpenCritic",
        "OpenCritic 收录的媒体评价",
        "OpenCritic 收錄的媒體評價",
    ),
    "steam_store": ("Steam store description", "Steam 商店简介", "Steam 商店簡介"),
    "itad": (
        "Historical offer recorded by IsThereAnyDeal",
        "IsThereAnyDeal 记录的历史报价",
        "IsThereAnyDeal 記錄的歷史報價",
    ),
}


def credit(unit: Row, evidence: Row, lang: ReportLanguage, reading: Row) -> str | None:
    if (
        not unit["unit_id"].startswith("claim-")
        or len(unit["support"]) != 1
        or unit["contrary"]
    ):
        return None
    record = evidence[unit["support"][0]]
    family = record["stream"]
    index = ("en", "zh-CN", "zh-TW").index(lang)
    if family in _NAMES:
        return _NAMES[family][index]
    if family != "steam_reviews" or unit["classification"] != "quotation":
        return None
    speaker = (
        "One Steam player's comment",
        "一位 Steam 玩家的评论",
        "一位 Steam 玩家的評論",
    )[index]
    display = reading["reading"]
    if not isinstance(display, str) or not isinstance(reading["original"], str):
        return speaker
    source = {"english": "en", "schinese": "zh-CN"}.get(record.get("language"))
    original_has_han = any("\u3400" <= char <= "\u9fff" for char in reading["original"])
    if source and original_has_han != (source == "zh-CN"):
        return speaker
    if source == lang and display == reading["original"]:
        return speaker + (" · original wording", " · 原文", " · 原文")[index]
    if source and source != lang and display != reading["original"]:
        labels = (
            ("translated from English", "译自英文", "譯自英文")
            if source == "en"
            else ("translated from Simplified Chinese", "译自简体中文", "譯自簡體中文")
        )
        return speaker + " · " + labels[index]
    return speaker
