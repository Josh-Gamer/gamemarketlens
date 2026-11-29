"""Application-owned PDF copy; source text is never passed through this catalog."""

from __future__ import annotations

from game_market_intel.research_reports.report_language import ReportLanguage

# English is the legacy presentation. Only explicit application labels use this map.
COPY: dict[str, tuple[str, str]] = {
    "Return to chapter note": ("返回章节说明", "返回章節說明"),
    "Release dates recorded by IGDB": ("IGDB 记录的发行日期", "IGDB 記錄的發行日期"),
    "Source date label": ("来源日期标签", "來源日期標籤"),
    "Platform": ("平台", "平台"),
    "Region": ("地区", "地區"),
    "Release status": ("发行状态", "發行狀態"),
    "Release date and conditions were not retained.": (
        "未保留发行日期及条件。",
        "未保留發行日期及條件。",
    ),
    (
        "Only release fields retained in this observation are shown. "
        "Source wording is preserved; these dates were not independently verified. "
        "Exact saved wording remains in the evidence appendix."
    ): (
        "仅显示本次观察保留的发行字段。来源用语保持原样；这些日期未经独立核验。"
        "证据附录保留完整原文。",
        "僅顯示本次觀察保留的發行欄位。來源用語保持原樣；這些日期未經獨立核驗。"
        "證據附錄保留完整原文。",
    ),
    "year": ("年", "年"),
    "month": ("月", "月"),
    "day": ("日", "日"),
    "hour": ("小时", "小時"),
    "minute": ("分钟", "分鐘"),
    "second": ("秒", "秒"),
    "source precision {precision}": ("来源精度 {precision}", "來源精度 {precision}"),
    "{date} ({precision} precision)": (
        "{date}（{precision}精度）",
        "{date}（{precision}精度）",
    ),
    "; source calendar: {calendar}": (
        "；来源历法：{calendar}",
        "；來源曆法：{calendar}",
    ),
    "; source uncertainty before/after: {before}/{after}; source timezone: {zone}": (
        "；来源不确定范围（前/后）：{before}/{after}；来源时区：{zone}",
        "；來源不確定範圍（前/後）：{before}/{after}；來源時區：{zone}",
    ),
    "Unknown value": ("值未知", "值未知"),
    "Explicitly no value": ("明确无值", "明確無值"),
    "Unresolved item {qid}": ("未解析条目 {qid}", "未解析條目 {qid}"),
    "Publication date: ": ("发行日期：", "發行日期："),
    "; conditions not retained": ("；未保留适用条件", "；未保留適用條件"),
    "; preferred statement": ("；优先陈述", "；優先陳述"),
    "; {count} listed reference(s).": (
        "；列有 {count} 条参考资料。",
        "；列有 {count} 條參考資料。",
    ),
    "; no reference retained.": ("；未保留参考资料。", "；未保留參考資料。"),
    "; date-specific platforms, places and references not retained.": (
        "；未保留该日期对应的平台、地点和参考资料。",
        "；未保留該日期對應的平台、地點和參考資料。",
    ),
    (
        "Dates and conditions are recorded by Wikidata, not independently verified. "
        "References listed by Wikidata were not independently opened. "
        "Exact saved wording and source metadata remain in the evidence appendix."
    ): (
        "日期和条件由 Wikidata 记录，未经独立核验。"
        "Wikidata 列出的参考资料未被独立打开。证据附录保留完整原文和来源元数据。",
        "日期和條件由 Wikidata 記錄，未經獨立核驗。"
        "Wikidata 列出的參考資料未被獨立開啟。證據附錄保留完整原文和來源中繼資料。",
    ),
    "country": ("国家", "國家"),
    "publication place": ("发行地点", "發行地點"),
    "platform": ("平台", "平台"),
    "role": ("角色", "角色"),
    "language": ("语言", "語言"),
    "format": ("格式", "格式"),
    "applies to": ("适用于", "適用於"),
    "follows": ("前作", "前作"),
    "followed by": ("后作", "後作"),
    "stated in": ("记载于", "記載於"),
    "imported from": ("导入自", "匯入自"),
    "start": ("开始", "開始"),
    "end": ("结束", "結束"),
    "point in time": ("时间点", "時間點"),
    "retrieved": ("采集时间", "採集時間"),
    "reference URL": ("参考链接", "參考連結"),
    "import URL": ("导入链接", "匯入連結"),
    "series ordinal": ("系列顺序", "系列順序"),
    "Steam AppID": ("Steam AppID", "Steam AppID"),
    "IGDB numeric ID": ("IGDB 数字编号", "IGDB 數字編號"),
    "JOINT RESEARCH": ("联合游戏研究", "聯合遊戲研究"),
    "English": (
        "英文",
        "英文",
    ),
    "Simplified Chinese": (
        "简体中文",
        "簡體中文",
    ),
    "positive": (
        "好评",
        "好評",
    ),
    "negative": (
        "差评",
        "負評",
    ),
    "{review_language} {polarity}: {retained} retained, {cited} cited.": (
        "{review_language} / {polarity}：保留 {retained} 条，引用 {cited} 条。",
        "{review_language} / {polarity}：保留 {retained} 則，引用 {cited} 則。",
    ),
    (
        "Research subject: {title}. Steam edition: {edition}. Store "
        "information, player reviews and prices describe this edition; "
        "available media reviews describe the selected game."
    ): (
        (
            "研究对象：{title}。Steam 版本：{edition}。"
            "商店信息、玩家评价和价格描述该版本；可用媒体评测描述所选游戏。"
        ),
        (
            "研究對象：{title}。Steam 版本：{edition}。"
            "商店資訊、玩家評價和價格描述該版本；可用媒體評測描述所選遊戲。"
        ),
    ),
    (
        "This is a small, selected Steam review sample, not an overall "
        "approval rate or a representative player survey."
    ): (
        ("这是规模较小的精选 Steam 评价样本，不能代表总体好评率或玩家群体。"),
        ("這是規模較小的精選 Steam 評價樣本，不能代表整體好評率或玩家群體。"),
    ),
    (
        "Only the first page of each language and rating group is "
        "considered: up to 20 reviews received and 4 retained per group. "
        "Missing groups do not mean that no players hold that view."
    ): (
        (
            "每种语言和评价分组只采集第一页：每组最多接收 20 条、保留 4"
            " 条。缺失分组不意味着没有玩家持该观点。"
        ),
        (
            "每種語言和評價分組只採集第一頁：每組最多接收 20 則、保留 4"
            " 則。缺失分組不意味著沒有玩家持該觀點。"
        ),
    ),
    (
        "Review language does not establish a player's nationality or "
        "market. Selected quotations may omit other retained views."
    ): (
        ("评价语言不能用于判断玩家国籍或所属市场。精选引用可能未涵盖其他已保留观点。"),
        ("評價語言不能用於判斷玩家國籍或所屬市場。精選引用可能未涵蓋其他已保留觀點。"),
    ),
    (
        "Media review sample: {received} received, {excluded} excluded, "
        "{retained} retained."
    ): (
        ("媒体评测样本：接收 {received} 条、排除 {excluded} 条、保留 {retained} 条。"),
        ("媒體評測樣本：接收 {received} 則、排除 {excluded} 則、保留 {retained} 則。"),
    ),
    (
        "The first 10 rows of each score-ordered page are inspected. Up to "
        "5 reviews per score group and 10 outlets are retained; up to 3 "
        "excerpts per group are selected."
    ): (
        (
            "每个按评分排序的页面检查前 10 条记录。每个评分分组最多保留 "
            "5 篇评测，共最多 10 家媒体；每组选取最多 3 段摘要。"
        ),
        (
            "每個按評分排序的頁面檢查前 10 條記錄。每個評分分組最多保留 "
            "5 篇評測，共最多 10 家媒體；每組選取最多 3 段摘要。"
        ),
    ),
    (
        "Higher and lower groups describe score order, not positive and "
        "negative sentiment. Media reviews across platforms do not "
        "establish player satisfaction or sales."
    ): (
        (
            "高分组与低分组表示评分排序，不代表正面或负面情绪。跨平台媒体评测"
            "不能证明玩家满意度或销量。"
        ),
        (
            "高分組與低分組表示評分排序，不代表正面或負面情緒。跨平台媒體評測"
            "不能證明玩家滿意度或銷量。"
        ),
    ),
    (
        "Average scores use a 100-point scale; recommendations use a "
        "percentage. Their denominators are unknown, and the listed review "
        "count cannot substitute for them."
    ): (
        (
            "平均分使用百分制，推荐率使用百分比。其统计分母未知，不能用列出的"
            "评测数量替代。"
        ),
        (
            "平均分使用百分制，推薦率使用百分比。其統計分母未知，不能用列出的"
            "評測數量替代。"
        ),
    ),
    "Source update: {time}.": (
        "来源更新时间：{time}。",
        "來源更新時間：{time}。",
    ),
    "Synthetic demonstration": ("合成演示", "合成示範"),
    "Derived from saved research": ("基于已保存研究", "根據已儲存研究"),
    "Original source": ("原始来源", "原始來源"),
    "Executive brief": ("研究概要", "研究概要"),
    "RESEARCH EDITION": ("研究报告", "研究報告"),
    "GAME / MARKET / EVIDENCE": ("游戏 / 市场 / 证据", "遊戲 / 市場 / 證據"),
    "Joint game evidence / {coverage} coverage": (
        "联合游戏证据 / {coverage}",
        "聯合遊戲證據 / {coverage}",
    ),
    "Original research: {time}": ("原始研究时间：{time}", "原始研究時間：{time}"),
    "SYNTHETIC DEMONSTRATION / invented research and test visuals": (
        "合成演示 / 虚构研究与测试图片",
        "合成示範 / 虛構研究與測試圖片",
    ),
    "Full game title in Game profile": (
        "在游戏档案查看完整名称",
        "在遊戲檔案查看完整名稱",
    ),
    "Source-listed platforms": ("来源所列平台", "來源所列平台"),
    "Source-listed platforms (release not independently verified)": (
        "来源所列平台（发行状态未经独立核验）",
        "來源所列平台（發行狀態未經獨立核驗）",
    ),
    "Unknown field": ("未知字段", "未知欄位"),
    "Reviewed edition": ("审查阅读版", "審查閱讀版"),
    "Unknown": ("未知", "未知"),
    "Developer": ("开发者", "開發者"),
    "Publisher": ("发行商", "發行商"),
    "First release": ("首次发行", "首次發行"),
    "More in Game profile": ("更多内容见游戏档案", "更多內容見遊戲檔案"),
    "Releases not independently verified. ": (
        "发行状态未经独立核验。",
        "發行狀態未經獨立核驗。",
    ),
    "Complete metadata in Game profile": ("完整资料见游戏档案", "完整資料見遊戲檔案"),
    "In a nutshell": ("研究摘要", "研究摘要"),
    "Selected highlights. Complete findings and qualifications in chapter 01.": (
        "以下为精选要点，完整结论与限制见第 01 章。",
        "以下為精選重點，完整結論與限制見第 01 章。",
    ),
    (
        "Read the complete Executive summary in chapter 01 for "
        "findings with their full qualifications."
    ): (
        "请阅读第 01 章的完整研究摘要，了解结论及其限制。",
        "請閱讀第 01 章的完整研究摘要，了解結論及其限制。",
    ),
    "Read complete finding": ("查看完整结论", "查看完整結論"),
    "Scope & limitations": ("范围与限制", "範圍與限制"),
    "The research at a glance": ("研究概览", "研究概覽"),
    "THE RESEARCH AT A GLANCE": ("研究概览", "研究概覽"),
    "Inside the report": ("报告目录", "報告目錄"),
    "{count} chapters / saved evidence / explicit limitations": (
        "{count} 个章节 / 已保存证据 / 明确局限",
        "{count} 個章節 / 已儲存證據 / 明確局限",
    ),
    "Supplier estimates and coverage": ("供应商估算与覆盖", "供應商估算與涵蓋"),
    "Geography and language coverage": ("地域与语言覆盖", "地域與語言涵蓋"),
    "Evidence available": ("有可用证据", "有可用證據"),
    "Analysis with cited sources": ("本章分析附有依据", "本章分析附有依據"),
    "See limitations": ("请查看局限", "請查看局限"),
    "Sources & evidence appendix": ("来源与证据附录", "來源與證據附錄"),
    "Publication details & visual provenance": (
        "出版信息与图片来源",
        "出版資訊與圖片來源",
    ),
    "Evidence limits and checks": ("证据局限与核查", "證據局限與核查"),
    "Sources & evidence": ("来源与证据", "來源與證據"),
    "Saved source outcomes": ("已保存的来源结果", "已儲存的來源結果"),
    "Original saved note / ": ("已保存的原始说明 / ", "已儲存的原始說明 / "),
    "Claim index / original ownership": ("结论索引与原始归属", "結論索引與原始歸屬"),
    "Owned chapter: ": ("所属章节：", "所屬章節："),
    "Locator: ": ("原始位置：", "原始位置："),
    "Claims: ": ("引用结论：", "引用結論："),
    "Source: ": ("来源：", "來源："),
    "Evidence only; not selected as a claim": (
        "仅保留为证据，未选为结论",
        "僅保留為證據，未選為結論",
    ),
    "Publication & provenance": ("出版信息与溯源", "出版資訊與溯源"),
    "Original research": ("原始研究时间", "原始研究時間"),
    "PDF exported": ("PDF 导出时间", "PDF 匯出時間"),
    "Template": ("模板", "範本"),
    "Brand": ("品牌", "品牌"),
    "Fonts": ("字体", "字型"),
    "Canonical JSON SHA-256": ("原始 JSON SHA-256", "原始 JSON SHA-256"),
    "Original saved note: see Sources & evidence.": (
        "原始说明见“来源与证据”附录。",
        "原始說明見「來源與證據」附錄。",
    ),
    ("Screenshot {index} / presentation asset; not additional market evidence."): (
        "截图 {index} / 仅供展示，不增加市场证据。",
        "螢幕擷取畫面 {index} / 僅供展示，不增加市場證據。",
    ),
    (
        "All retained facts are listed below. Claim IDs identify cited facts; "
        "evidence-only entries were retained without becoming a selected claim. "
        "This appendix is a public presentation of evidence, not an internal "
        "execution trace."
    ): (
        "以下列出全部保留事实。结论编号对应其引用的事实；仅作为证据的条目未被选为结论。本附录展示证据，不包含内部执行日志。",
        "以下列出全部保留事實。結論編號對應其引用的事實；僅作為證據的項目未被選為結論。本附錄展示證據，不包含內部執行記錄。",
    ),
    (
        "Each saved claim retains its ID, classification, chapter and exact "
        "fact/source mapping. Structured observations use reader projections; "
        "their exact fields follow below. Original claim strings remain in the "
        "canonical JSON and Evidence view."
    ): (
        (
            "每条已保存结论保留编号、分类、所属章节及确切的事实与来源对应关系。结"
            "构化观察以便于阅读的形式呈现，精确字段见下文。原始结论文本保留在原始"
            " JSON 和证据视图中。"
        ),
        (
            "每條已儲存結論保留編號、分類、所屬章節及確切的事實與來源對應關係。結"
            "構化觀察以便於閱讀的形式呈現，精確欄位見下文。原始結論文字保留在原始"
            " JSON 和證據檢視中。"
        ),
    ),
    (
        "The canonical JSON and Markdown remain the immutable originals. Export "
        "time does not refresh research, price quotes, source rights or report "
        "acceptance. No new model research call, report slot or fee operation is "
        "created; rendering and optional image requests still consume "
        "computing/network resources."
    ): (
        (
            "原始 JSON 和 Markdown 保持不变。导出不会刷新研究、报"
            "价、来源许可或报告验收状态，也不会新增模型研究调用、报告名额或计费操"
            "作；排版与可选图片请求仍会使用计算和网络资源。"
        ),
        (
            "原始 JSON 和 Markdown 保持不變。匯出不會更新研究、報"
            "價、來源許可或報告驗收狀態，也不會新增模型研究呼叫、報告名額或計費操"
            "作；排版與可選圖片請求仍會使用運算和網路資源。"
        ),
    ),
    (
        "Image availability is separate from six-stream research coverage. IGDB "
        "is the retrieval service; it is not asserted to own all image "
        "copyrights. Image retention follows the report's applicable image "
        "permission. Exporting does not extend that permission or guarantee "
        "recovery of unsaved image bytes."
    ): (
        (
            "图片可用性与六条证据流的研究覆盖分别计算。IGDB 提供图片获取服务"
            "，不代表其拥有全部图片版权。图片保留遵循报告适用的图片许可。导出不会"
            "延长该许可，也不保证恢复未保存的图片文件。"
        ),
        (
            "圖片可用性與六條證據流的研究涵蓋分別計算。IGDB 提供圖片取得服務"
            "，不代表其擁有全部圖片著作權。圖片保留遵循報告適用的圖片許可。匯出"
            "不會延長該許可，也不保證復原未儲存的圖片檔案。"
        ),
    ),
    "; retrieved ": (
        "；采集时间：",
        "；採集時間：",
    ),
    "Status: ": ("状态：", "狀態："),
    "available": ("有可用证据", "有可用證據"),
    "insufficient_evidence": ("证据不足", "證據不足"),
    "not_collected": ("未采集", "未採集"),
    "source_unavailable": ("来源不可用", "來源不可用"),
    "conflicting_sources": ("来源存在冲突", "來源存在衝突"),
    "complete": ("完整覆盖", "完整涵蓋"),
    "limited": ("有限覆盖", "有限涵蓋"),
    "partial": ("部分覆盖", "部分涵蓋"),
    (
        "Coverage is {coverage}. Source availability does not establish complete "
        "market knowledge. Export adds no research and does not refresh facts."
    ): (
        "证据覆盖：{coverage}。来源可用并不代表已全面了解市场。导出不会新增研究或刷新事实。",
        "證據涵蓋：{coverage}。來源可用並不代表已全面了解市場。匯出不會新增研究或更新事實。",
    ),
}

CHAPTERS: dict[str, tuple[str, str]] = {
    "executive_summary": ("执行摘要", "執行摘要"),
    "game_profile": ("游戏档案", "遊戲檔案"),
    "product_positioning": ("产品定位", "產品定位"),
    "core_experience_and_differentiation": ("核心体验与差异化", "核心體驗與差異化"),
    "strengths": ("优势", "優勢"),
    "weaknesses_and_player_pain_points": ("不足与玩家痛点", "不足與玩家痛點"),
    "player_feedback_themes": ("玩家反馈主题", "玩家回饋主題"),
    "professional_critic_evaluation": ("专业媒体评价", "專業媒體評價"),
    "pricing_and_promotions": ("定价与促销", "定價與促銷"),
    "competitor_comparison": ("竞品比较", "競品比較"),
    "recent_developments": ("近期动态", "近期動態"),
    "opportunities_and_risks": ("机会与风险", "機會與風險"),
    "agent_summary_and_next_checks": ("研究总结与后续核查", "研究總結與後續核查"),
    "evidence_and_limitations": ("证据与局限", "證據與局限"),
}


def publication_text(
    language: ReportLanguage | None, english: str, **values: str
) -> str:
    template = (
        english
        if language in (None, "en")
        else COPY[english][0 if language == "zh-CN" else 1]
    )
    return template.format(**values)


def chapter_title(language: ReportLanguage | None, key: str, original: str) -> str:
    return (
        original
        if language in (None, "en")
        else CHAPTERS[key][0 if language == "zh-CN" else 1]
    )
