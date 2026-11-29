"""Closed reader wording for typed critic, price and research-scope facts."""

from __future__ import annotations

from game_market_intel.research_reports.report_language import ReportLanguage

# Provider names, dates, numbers and identifiers are interpolated without translation.
COPY: dict[str, tuple[str, str, str]] = {
    "unknown": ("Unknown", "未知", "未知"),
    "critic_attribution": (
        "Where no individual author is included in the saved material, "
        "the outlet attribution is retained.",
        "如已保存资料中无个人作者信息，默认保留媒体署名。",
        "如已儲存資料中無個人作者資訊，預設保留媒體署名。",
    ),
    "translation_legacy_gap": (
        "Translation is partial: this older saved translation omits some retained "
        "reader excerpts. Their originals remain in the evidence appendix.",
        "翻译部分完成：此旧版译文遗漏了部分已保留的正文摘录，原文仍可在证据附录中查看。",
        "翻譯部分完成：此舊版譯文遺漏了部分已保留的正文摘錄，原文仍可在證據附錄中查看。",
    ),
    "translation_validation_gap": (
        "Translation is partial: some passages could not be verified. "
        "Valid translations remain available; "
        "originals remain in the evidence appendix.",
        "翻译部分完成：部分段落未通过核验；已验证的译文仍可阅读，原文保留在证据附录中。",
        "翻譯部分完成：部分段落未通過核驗；已驗證的譯文仍可閱讀，原文保留在證據附錄中。",
    ),
    "translation_permission_gap": (
        "Translation is partial: some sources do not permit model translation. "
        "Their originals remain in the evidence appendix.",
        "翻译部分完成：部分来源不允许模型翻译，原文仍可在证据附录中查看。",
        "翻譯部分完成：部分來源不允許模型翻譯，原文仍可在證據附錄中查看。",
    ),
    "unspecified": ("Unspecified", "未注明", "未註明"),
    "scale_unknown": ("scale unknown", "评分量表未知", "評分量表未知"),
    "no_excerpt": (
        "No eligible excerpt retained as a fact.",
        "未保留可作为事实引用的摘录。",
        "未保留可作為事實引用的摘錄。",
    ),
    "original_excerpt_in_appendix": (
        "This excerpt is untranslated; read the original in the evidence appendix.",
        "本条摘录未翻译；请通过证据链接查看附录原文。",
        "本則摘錄未翻譯；請透過證據連結查看附錄原文。",
    ),
    "original_metadata_in_appendix": (
        "Read the retained metadata and its conditions in the evidence appendix.",
        "请通过证据链接查看附录中的来源信息及其适用条件。",
        "請透過證據連結查看附錄中的來源資訊及其適用條件。",
    ),
    "metadata_context_note": (
        "Source-listed items; labels are preserved as supplied. "
        "Applicable conditions and reference details remain in the original "
        "evidence appendix. These references were not independently opened.",
        "以上为来源所列条目，名称保留来源用语。适用条件和参考资料详情见证据链接中的"
        "附录原文；这些参考资料未经独立打开核验。",
        "以上為來源所列條目，名稱保留來源用語。適用條件和參考資料詳情見證據連結中的"
        "附錄原文；這些參考資料未經獨立開啟核驗。",
    ),
    "developers": ("Developers", "开发商", "開發商"),
    "publishers": ("Publishers", "发行商", "發行商"),
    "platforms": ("Platforms", "平台", "平台"),
    "platform_selection": (
        "This list shows {shown} of the {total} platforms in the saved IGDB record.",
        "此处列出 IGDB 存档所载 {total} 个平台中的 {shown} 个。",
        "此處列出 IGDB 存檔所載 {total} 個平台中的 {shown} 個。",
    ),
    "genres": ("Genres", "类型", "類型"),
    "series": ("Series", "系列", "系列"),
    "game_modes": ("Game modes", "游戏模式", "遊戲模式"),
    "themes": ("Themes", "主题", "主題"),
    "player_perspectives": ("Player perspectives", "玩家视角", "玩家視角"),
    "game_type": ("Game type", "游戏类型", "遊戲類型"),
    "game_status": ("Release status", "发行状态", "發行狀態"),
    "base_metadata": (
        "Base-game metadata: {title}",
        "游戏本体资料：{title}",
        "遊戲本體資料：{title}",
    ),
    "igdb_metadata_note": (
        "IGDB-listed fields; source values are preserved. "
        "Read the exact saved statement and limitations in the evidence appendix.",
        "全文的 IGDB 字段值保留来源用语。原始表述和局限见证据附录。",
        "全文的 IGDB 欄位值保留來源用語。原始表述和局限見證據附錄。",
    ),
    "unresolved_item": (
        "Unresolved item {qid}",
        "未解析条目 {qid}",
        "未解析條目 {qid}",
    ),
    "critic_detail": (
        "Original numeric verdict: {verdict}; "
        "normalized score: {normalized} / 100 "
        "(display rounded to one decimal). Published: "
        "{published}. Platforms: {platforms}. "
        "Original language: {review_language}.",
        "原始评分：{verdict}；标准化评分：{normalized} "
        "/ 100（显示值四舍五入至一位小数）。"
        "发布日期：{published}。平台：{platforms}。原文语言：{review_language}。",
        "原始評分：{verdict}；標準化評分：{normalized} "
        "/ 100（顯示值四捨五入至一位小數）。"
        "發布日期：{published}。平台：{platforms}。原文語言：{review_language}。",
    ),
    "offer_detail": (
        "Country: US. Offer: {currency} {price}; regular: "
        "{regular_currency} {regular}; "
        "supplier discount: {discount}%; voucher: None.\nDRM: "
        "{drm}. Platforms: {platforms}.\n"
        "Supplier observed: {observed}. Expiry: {expiry}.",
        "国家：US。报价：{currency} {price}；原价：{regular_currency} {regular}；"
        "来源所列折扣：{discount}%；优惠券：无。\nDRM：{drm}。平台：{platforms}。\n"
        "来源观察时间：{observed}。到期时间：{expiry}。",
        "國家：US。報價：{currency} {price}；原價：{regular_currency} {regular}；"
        "來源所列折扣：{discount}%；優惠券：無。\nDRM：{drm}。平台：{platforms}。\n"
        "來源觀察時間：{observed}。到期時間：{expiry}。",
    ),
    "offer_note": (
        " Dated US / USD / Windows offer; no checkout "
        "guarantee. Display rounded to two "
        "decimals; see Pricing for terms and limitations.",
        " 这是特定日期的 US / USD / Windows 报价，不保证结账价格。"
        "显示值四舍五入至两位小数；条款与局限见定价章节。",
        " 這是特定日期的 US / USD / Windows 報價，不保證結帳價格。"
        "顯示值四捨五入至兩位小數；條款與局限見定價章節。",
    ),
    "metric_detail": (
        "OpenCritic {label}: {display}; denominator unknown; mixed-platform aggregate. "
        "Display rounded to two decimals.",
        "OpenCritic {label}：{display}；分母未知；跨平台汇总。"
        "显示值四舍五入至两位小数。",
        "OpenCritic {label}：{display}；分母未知；跨平台彙總。"
        "顯示值四捨五入至兩位小數。",
    ),
    "top_critic_average": ("Top Critic Average", "顶级媒体平均分", "頂級媒體平均分"),
    "all_numeric_review_average": (
        "All numeric review average",
        "全部数字评分平均分",
        "全部數字評分平均分",
    ),
    "critics_recommend_percent": ("Critics recommend", "媒体推荐比例", "媒體推薦比例"),
    "structured_limit": (
        "Reader presentation is limited for this saved structured observation. "
        "Retained ID: {fact}; locator: {locator}. Inspect this fact in Evidence "
        "and the canonical JSON/Markdown originals.",
        "这条已保存的结构化观察仅提供有限展示。保留编号：{fact}；定位信息：{locator}。"
        "详情见证据附录及原始 JSON/Markdown。",
        "這條已儲存的結構化觀察僅提供有限展示。保留編號：{fact}；定位資訊：{locator}。"
        "詳情見證據附錄及原始 JSON/Markdown。",
    ),
    "critic_heading": (
        "Professional critics / mixed-platform aggregates",
        "专业媒体评价 / 跨平台汇总",
        "專業媒體評價 / 跨平台彙總",
    ),
    "critic_summary": (
        "Top Critic Average: {top} / 100. All numeric review "
        "average: {all_average} / 100. "
        "Critics recommend: {recommend}%. Display rounded to two decimals; "
        "exact stored metrics are in the evidence appendix. "
        "All / Top Critic reviews: {all_count} / "
        "{top_count}. Numeric-score and recommendation denominators are unknown. These "
        "metrics do not measure player sentiment, sales or commercial success.",
        "顶级媒体平均分：{top} / 100。全部数字评分平均分：{all_average} / 100。"
        "媒体推荐比例：{recommend}%。显示值四舍五入至两位小数"
        "；保存的精确指标见证据附录。"
        "全部 / 顶级媒体评测数：{all_count} / "
        "{top_count}。数字评分和推荐比例的分母未知。"
        "这些指标不衡量玩家情绪、销量或商业成功。",
        "頂級媒體平均分：{top} / 100。全部數字評分平均分：{all_average} / 100。"
        "媒體推薦比例：{recommend}%。顯示值四捨五入至兩位小數"
        "；儲存的精確指標見證據附錄。"
        "全部 / 頂級媒體評測數：{all_count} / "
        "{top_count}。數字評分和推薦比例的分母未知。"
        "這些指標不衡量玩家情緒、銷量或商業成功。",
    ),
    "sample_heading": ("Sample and dates", "样本与日期", "樣本與日期"),
    "review_dates": (
        "Publication dates of saved reviews · {period} ({dated}/{total} dated).",
        "已保存媒体评论的发布日期为 {period}（{total} 条中有 {dated} 条注明日期）。",
        "已儲存媒體評論的發表日期為 {period}（{total} 則中有 {dated} 則註明日期）。",
    ),
    "review_dates_unknown": (
        "The saved reviews have no recorded publication dates.",
        "已保存的媒体评论均未注明发布日期。",
        "已儲存的媒體評論均未註明發表日期。",
    ),
    "critic_sample": (
        "Retrieved: {retrieved}; supplier update: {updated}. "
        "Returned / retained / excluded: "
        "{returned} / {retained} / {excluded}. Source-listed "
        "game platforms: {platforms}. "
        "First score-descending and score-ascending pages "
        "only; one per outlet. High/low "
        "means score order, not sentiment. Not a "
        "representative sample; no full article was read. ",
        "采集时间：{retrieved}；来源更新时间：{updated}。返回 / 保留 / 排除条数："
        "{returned} / {retained} / {excluded}。来源所列游戏平台：{platforms}。"
        "仅包含评分降序和升序的第一页，每家媒体一条。高低指评分顺序，不代表情绪。"
        "样本不具代表性；未阅读全文。",
        "採集時間：{retrieved}；來源更新時間：{updated}。傳回 / 保留 / 排除筆數："
        "{returned} / {retained} / {excluded}。來源所列遊戲平台：{platforms}。"
        "僅包含評分降序和升序的第一頁，每家媒體一條。高低指評分順序，不代表情緒。"
        "樣本不具代表性；未閱讀全文。",
    ),
    "higher": ("Selected higher-score excerpt", "所选高分摘录", "所選高分摘錄"),
    "lower": ("Selected lower-score excerpt", "所选低分摘录", "所選低分摘錄"),
    "unselected": (
        "Retained evidence; not selected as an excerpt",
        "已保留证据，未选为摘录",
        "已保留證據，未選為摘錄",
    ),
    "observation": ("observation", "观察", "觀察"),
    "quotation": ("quotation", "引用", "引用"),
    "analysis_inference": ("analysis inference", "分析推断", "分析推斷"),
    "price_heading": (
        "Dated offers / US · USD · Windows base game",
        "特定日期报价 / US · USD · Windows 游戏本体",
        "特定日期報價 / US · USD · Windows 遊戲本體",
    ),
    "price_scope": (
        "ITAD catalog mapping does not independently verify "
        "equivalent shop SKUs or editions. "
        "No currency conversion, ranking or current checkout "
        "guarantee. Retrieval: {retrieved}. "
        "PDF export does not refresh prices. Prices are "
        "rounded to two decimals for display; "
        "the JSON export retains supplier precision.",
        "ITAD 目录映射未独立核验各商店的商品编号或版本是否等同"
        "。未换算货币、未排名，也不保证当前结账价格。"
        "采集时间：{retrieved}。导出 PDF "
        "不会更新价格。显示价格四舍五入至两位小数；JSON 保留来源精度。",
        "ITAD 目錄映射未獨立核驗各商店的商品編號或版本是否等同"
        "。未換算貨幣、未排名，也不保證目前結帳價格。"
        "採集時間：{retrieved}。匯出 PDF "
        "不會更新價格。顯示價格四捨五入至兩位小數；JSON 保留來源精度。",
    ),
    "stale_offer": (
        "Quote is more than seven days older than retrieval; "
        "freshness is not independently verified.",
        "报价时间比采集时间早七天以上；时效性未经独立核验。",
        "報價時間比採集時間早七天以上；時效性未經獨立核驗。",
    ),
    "excluded_offer": ("Excluded offer", "已排除报价", "已排除報價"),
    "shop_reason": (
        "Shop {shop}: {reason}",
        "商店 {shop}：{reason}",
        "商店 {shop}：{reason}",
    ),
    "voucher_condition": ("voucher_condition", "需要优惠券", "需要優惠券"),
    "windows_unconfirmed": (
        "windows_unconfirmed",
        "未确认支持 Windows",
        "未確認支援 Windows",
    ),
    "expired": ("expired", "已过期", "已過期"),
    "future_timestamp": (
        "future_timestamp",
        "报价时间晚于采集时间",
        "報價時間晚於採集時間",
    ),
    "stale_timestamp": ("stale_timestamp", "报价时间过早", "報價時間過早"),
    "player_heading": (
        "Bounded player evidence",
        "有限范围的玩家证据",
        "有限範圍的玩家證據",
    ),
    "player_scope": (
        "English / Simplified Chinese and positive / negative strata remain separate. "
        "First 20 candidates and at most four retained per "
        "stratum. Selected claims and "
        "retained evidence are distinct; this sample is not an overall approval rate.",
        "英文 / 简体中文和正面 / 负面分层分别保留。每层取前 20 条候选，最多保留四条。"
        "所选结论与保留证据分别记录；此样本不代表整体好评率。",
        "英文 / 簡體中文和正面 / 負面分層分別保留。每層取前 20 條候選，最多保留四條。"
        "所選結論與保留證據分別記錄；此樣本不代表整體好評率。",
    ),
    "scope_heading": ("Research scope", "研究范围", "研究範圍"),
    "edition_prices": (
        "Prices below are for the base game {base}. No "
        "verified price for {selected} is available.",
        "以下价格属于游戏本体 {base}。未取得所选版本 {selected} 的已核验价格。",
        "以下價格屬於遊戲本體 {base}。未取得所選版本 {selected} 的已核驗價格。",
    ),
    "edition_chapter": (
        "Selected edition: {selected}. Verified base game: "
        "{base}. This chapter includes "
        "base-game evidence; it does not establish "
        "edition-exclusive features or prices.",
        "所选版本：{selected}。已核验游戏本体：{base}。本章包含游戏本体证据，"
        "不能据此确定所选版本独有的功能或价格。",
        "所選版本：{selected}。已核驗遊戲本體：{base}。本章包含遊戲本體證據，"
        "不能據此確定所選版本獨有的功能或價格。",
    ),
    "base_top_critic": (
        "Base-game Top Critic Average",
        "游戏本体顶级媒体平均分",
        "遊戲本體頂級媒體平均分",
    ),
    "metric_scope": (
        "/ 100 · mixed platforms · denominator unknown · rounded",
        "/ 100 · 跨平台 · 分母未知 · 已四舍五入",
        "/ 100 · 跨平台 · 分母未知 · 已四捨五入",
    ),
    "dated_offer": (" dated offer", " 特定日期报价", " 特定日期報價"),
    "base_dated_offer": (
        " base-game dated offer",
        " 游戏本体特定日期报价",
        " 遊戲本體特定日期報價",
    ),
    "checkout_note": (
        "US · {observed} · not a checkout guarantee",
        "US · {observed} · 不保证结账价格",
        "US · {observed} · 不保證結帳價格",
    ),
    "requested_streams": (
        "Requested streams: {streams}; locale: {locale}",
        "请求的证据流：{streams}；资料语言：{locale}",
        "請求的證據流：{streams}；資料語言：{locale}",
    ),
    "edition_scope": (
        "; selected edition: {selected}; verified base game: "
        "{base}. Shared evidence is "
        "labelled by subject. Base-game prices do not "
        "establish the selected edition's price.",
        "；所选版本：{selected}；已核验游戏本体：{base}。共用证据按研究对象标注。"
        "游戏本体价格不能证明所选版本的价格。",
        "；所選版本：{selected}；已核驗遊戲本體：{base}。共用證據按研究對象標註。"
        "遊戲本體價格不能證明所選版本的價格。",
    ),
    "selected_scope": (
        "; selected-game scope.",
        "；研究所选游戏。",
        "；研究所選遊戲。",
    ),
    "catalog_scope": (
        " Supported catalog: five provider groups, six streams.",
        " 支持的来源目录：五个提供商组、六条证据流。",
        " 支援的來源目錄：五個提供商組、六條證據流。",
    ),
}


def evidence_text(language: ReportLanguage | None, key: str, **values: str) -> str:
    index = 0 if language in (None, "en") else 1 if language == "zh-CN" else 2
    return COPY[key][index].format(**values)
