"""Reader labels for application-owned source codes, never provider prose."""

from game_market_intel.research_reports.joint_contract import OutcomeReason, Stream
from game_market_intel.research_reports.report_language import ReportLanguage

STREAM_COPY: dict[Stream, tuple[str, str, str]] = {
    "igdb": ("IGDB", "IGDB", "IGDB"),
    "wikidata": ("Wikidata", "Wikidata", "Wikidata"),
    "steam_store": ("Steam store", "Steam 商店", "Steam 商店"),
    "steam_reviews": ("Steam player reviews", "Steam 玩家评价", "Steam 玩家評價"),
    "opencritic": ("OpenCritic", "OpenCritic", "OpenCritic"),
    "itad": ("IsThereAnyDeal", "IsThereAnyDeal", "IsThereAnyDeal"),
}
REASON_COPY: dict[OutcomeReason, tuple[str, str, str]] = {
    "substantive_evidence": (
        "Usable evidence retained",
        "已保留可用证据",
        "已保留可用證據",
    ),
    "partial_evidence": (
        "Only partial evidence retained",
        "仅保留部分证据",
        "僅保留部分證據",
    ),
    "not_requested": (
        "Not requested in this research",
        "本次研究未请求",
        "本次研究未請求",
    ),
    "binding_absent": (
        "No game identity linked for this source",
        "未关联此来源的游戏身份",
        "未關聯此來源的遊戲身分",
    ),
    "use_not_admitted": (
        "This source use was not approved",
        "此来源用途未获准",
        "此來源用途未獲准",
    ),
    "not_configured": (
        "Source service not configured",
        "来源服务尚未配置",
        "來源服務尚未設定",
    ),
    "timeout": ("Source request timed out", "来源请求超时", "來源請求逾時"),
    "upstream_unavailable": (
        "Source service unavailable",
        "来源服务不可用",
        "來源服務無法使用",
    ),
    "invalid_upstream_response": (
        "Source response did not meet the expected format",
        "来源响应不符合预期格式",
        "來源回應不符合預期格式",
    ),
    "no_data": ("No usable data returned", "未返回可用资料", "未傳回可用資料"),
    "age_gate": (
        "Source requires an age decision",
        "来源需要年龄访问确认",
        "來源需要年齡存取確認",
    ),
    "transient_rate_limit": (
        "Source temporarily limited requests",
        "来源暂时限制请求频率",
        "來源暫時限制請求頻率",
    ),
    "identity_only": (
        "Game identity only; no substantive evidence",
        "仅确认游戏身份，无实质证据",
        "僅確認遊戲身分，無實質證據",
    ),
    "identity_conflict": (
        "Game identity conflict",
        "游戏身份存在冲突",
        "遊戲身分存在衝突",
    ),
    "binding_unverified": (
        "Linked game identity not verified",
        "关联的游戏身份尚未核验",
        "關聯的遊戲身分尚未核驗",
    ),
    "provider_permission": (
        "Source access not permitted",
        "来源未允许访问",
        "來源未允許存取",
    ),
    "provider_quota": (
        "Source service quota reached",
        "已达到来源服务额度",
        "已達到來源服務額度",
    ),
    "source_queue_busy": (
        "Source not started: queue admission refused",
        "来源尚未开始：本地队列暂未准入",
        "來源尚未開始：本機佇列暫未准入",
    ),
    "source_wait_expired": (
        "Source not started: waiting deadline reached",
        "来源尚未开始：等待期限已到",
        "來源尚未開始：等候期限已到",
    ),
}


def _index(language: ReportLanguage) -> int:
    return {"en": 0, "zh-CN": 1, "zh-TW": 2}[language]


def stream_label(language: ReportLanguage, stream: Stream) -> str:
    return STREAM_COPY[stream][_index(language)]


def reason_label(
    language: ReportLanguage, reason: OutcomeReason, stream: Stream | None = None
) -> str:
    if stream == "steam_store" and reason == "age_gate":
        return (
            "Steam required age verification, so the full store description "
            "could not be collected.",
            "Steam 商店需要验证年龄，本次研究未能取得完整的商店介绍。",
            "Steam 商店需要驗證年齡，本次研究未能取得完整的商店介紹。",
        )[_index(language)]
    # Older Wikidata outcomes also used this code for replica lag and Retry-After.
    if stream == "wikidata" and reason == "transient_rate_limit":
        return (
            "The source deferred this request (exact response not retained)",
            "来源暂缓处理本次请求（未留存原始响应）",
            "來源暫緩處理本次請求（未留存原始回應）",
        )[_index(language)]
    return REASON_COPY[reason][_index(language)]


def scope_label(language: ReportLanguage, value: str | None) -> str:
    if value is None:
        return ("Unknown", "未知", "未知")[_index(language)]
    if value == "provider_native":
        return ("As recorded by the source", "按来源条目记录", "按來源條目記錄")[
            _index(language)
        ]
    return value
