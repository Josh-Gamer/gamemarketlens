# GameMarketLens 主对话完整交接报告

**Phase 6G — R4 / R6: PDF Cover Navigation and Metadata Layout Correction, Link-Count Clarification and Current Private-Access Documentation Alignment**

角色：本主对话的中文交接与完成矩阵；属于有日期、有限范围的实施／验收证据，不替代规范契约。核对日期：2026 年 10 月 5 日 UTC。覆盖原 28 项、第 29 项、第 30 项及后续授权修正，原编号不变。最后运行修正基线为 `3f4e302ae3af3599f26d31f083ceb694cc33c670`，对应验收状态提交为 `fa7ddc90b145ada46faf279b78db8ed529de8a10`；本报告这次文档交付的精确提交、CI 及最终状态由[当前交接](../../PROJECT_HANDOFF.md)和[历史台账](../history/milestone_history.md)记录，避免文件自引用未来提交。

## 1. 范围与最终结论

本次 Goal 范围内的实施与适用功能验收已完成，本文按原编号汇总全部 30 项。最终核查复现的《生化危机 7》本体／豪华版旧冲突，以及随后发现的中文准确编号入口误拒，均已按用户要求先修复、通过 CI、上线并完成定向验收，再交付本报告。完成不等于公开注册开放、商业上线、所有历史安全／供应商门槛通过，亦不表示每种游戏、语言和供应商未来都不会失败。

最终执行顺序为：保留第 3 项完成状态 → 完成两处入口差异和图片锁争用 → 完成第 29 项 → 完成第 30 项 → 核对全部 30 项并交付本报告。用户取消的第 14 项固定十款不同游戏综合测试、旧《空洞骑士》剩余九份／十次等自动批次均不恢复。未运行部分是“用户取消，未计通过”。此前阶段暂停点已撤销。

用户手动重试的《空洞骑士》简繁版本已接管核查，已保存、重新打开，并完成对应 PDF 的结构、全页渲染和用户实际 Acrobat 往返点击验收。后续新的生成／翻译由用户安排；最新“半程”措辞提示的另一次真实模型重试是明确非阻塞事项，不以此恢复自动调用。

当前功能文档、精确基线和任务需求分别以[运行基线](runtime-baseline.md)、[来源边界](../product/source-support.md)、[任务索引](research-experience-backlog.md)及各项专题为准。报告中“线上”指实际网页、已保存记录或服务运行证据；模拟／离线、受限数据库、用户亲自点击、CI 和外部配置保存分别记账。

## 2. Phase 6G — R4 / R6

原问题包括 PDF 封面的正文入口可能指向索引而非真正阅读位置、元数据标签与内容间距不足、链接统计口径容易误解，以及文档仍混用旧试用窗口和后来已采用的持续私有访问政策。

运行提交 `b0e624e570569b9b2c257458e0b36ce6181811a0` 完成 v7 分页后导航定位、元数据布局修正和链接说明；[CI 36798296186](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36798296186)通过 9,883 个后端测试（2 个既有跳过）、623 文件双平台类型检查及相应格式／CLI。文档提交 `a1d77c681c67fa3f257119200cd218375f8d1b04` 的 CI 36798466973 另记，不能用文档通过代替运行验收。

- 封面链接在最终分页后解析。优先指向所属正文发现；没有该发现正文时使用已批准的摘要回退。不能误指 Claim index。
- 元数据正文 12 pt，标签保留 4 pt 间距，完整显示使用的配置说明，避免字段挤压。
- “300 个链接”等数字指 **PDF 链接注释数量**，不是唯一目标数、来源数、证据数或独立网址数。同一目标可以有多条注释。
- Wukong 样本：31 页、398,708 字节、309 条内部／47 条外部注释、18 个书签；封面正确到第 3 页所属发现。SHA256：`a71cf5670ad456fa23021e2dcb747338dbcc07bd8d2e230b8d5177661626de9b`。
- Hades II 样本：33 页、445,298 字节、298 条内部／50 条外部注释、18 个书签；三个入口按获准回退定位第 3 页摘要。SHA256：`494020d9e94808421a17e92ec410021cd702b35662ccd64dbe56b6d70d38047c`。
- 两份真实 PDF 共 64 页完成渲染检查，另有 6 组合成文件、213 页及 89 项针对性检查；原报告保留。用户反馈可接受；供网页端 GPT 再读的要求保留为交接事项，不能冒充代理执行的原生阅读器操作。

私有访问文档已对齐后来实际采用的持续私有成员策略；旧窗口、旧五槽位与后续八个指定测试账户豁免须按生效时间理解。早期未观察部署的记录保留其当时状态，后续线上祖先包含该修正并不补造那次部署观察。原 R4 缺失的首次 Generate 响应亦没有因后来成功而恢复。详见[PDF 专题](reader-facing-research-pdf.md#september30-cover-navigation-and-metadata-follow-up)。

## 3. 全部 30 项完成矩阵

下列“完成”均限定在对应来源／产品范围及已约定验收内。共享交付凭据见第 4 节；各专题保留原失败与更细的测试记录。没有重排或删除任何原编号。

### 1. 登录品牌与登录域名

原登录体验与网站品牌不一致，域名切换还必须保留账户归属。已采用 GameMarketLens 品牌和 `login.gamemarketlens.com`，执行保账户的 issuer／域名迁移与独立回读，未重建账户或覆盖已有报告。品牌界面与真实登录检查完成；后来第 29 项补齐三语言及透明底深青色 G。交付与上线完成，见[登录体验](login-library-research-ux.md)和[域名迁移](auth0-account-domain-migration.md)。

### 2. 报告库管理与删除入口

将管理／删除集中到报告库，研究页保留清晰的报告库导航。删除有显式确认／取消、所有者隔离及硬失效清理；不会把语言版本错误算成新增独立报告。相关离线交互、键盘／焦点和已有线上库阅读验收通过。未为最后核对擅自删除用户报告。

### 3. 版本研究与购买价格

**保留已完成状态。** 版本保持自身编号、名称和类型，只有准确来源编号及明确关系才能关联本体。Steam App、Package、Bundle 分别处理；本体价格不冒充豪华版，版本证据、本体证据、购买商品的主体明确区分。保留组成、币种、市场、采集时间；未知市场和未取得价格如实显示。

Denshattack 豪华版（IGDB 410845；本体 361826；Steam 2524850）完成选择、核验、购买确认、一次英文生成、保存、重新打开与 27 页 PDF。核对 bundle 79451 及两个本游戏附加内容；混合其他游戏的 84521／80604 被拒绝。该次观测基础 package 907398 为 USD 14.99、豪华 bundle 为 USD 23.47，属于当时快照，未知国家未伪标。中文界面下确认购买仍保留所选英文报告语言。

报告 `d67bb2dae711`，PDF 405,098 字节，SHA256 `b58df6bc79897e6d5c9c461a54f265e605c7f8411977af2c68c1b491b2345a01`。受限 PG／HTTP 往返、18 组响应式检查、用户确认的真实 200% 和线上确认完成。实际库存 5→6 同时提供了豁免容量的既有证据，没有为证明容量再生成报告。详见[版本与购买](edition-base-research.md#october5-final-item3-acceptance)。最后补齐的《生化危机 7》本体／豪华版身份误判修正见第 5.4 节和[补充验收](resident-evil7-identity-followup.md)，保留本项此前的版本／价格成果。

### 4. 选择及生成后的定位

选择后定位准备区，生成成功后聚焦报告标题。已保存报告重新打开也保持明确的阅读起点。Steam 原生《空洞骑士》真实生成的 H2 聚焦及《原神》重开标题定位通过；子报告／补充路径的焦点行为另有模拟检查，不把模拟写为额外真实生成。

### 5. 折叠其他搜索结果

完成选定后的其他结果折叠，保留用户可重新展开、重新选择的路径，降低准备区与结果堆叠造成的干扰。共享 UI 回归、响应式、键盘操作验收通过，不改变身份准入。

### 6. 准备区自动图片

在获准身份和有限图片 claim 下自动显示准备图片，不要求为显示图片先生成报告。r6pv0035／SC6 完成生产采用与独立回读；真实《原神》准备区自动显示 1920×1080 图、生成按钮可用、库存保持 2/5。准备图片与已保存报告缓存为不同保管对象，不能混用它们的验收。见[准备图片](preparation-artwork.md)。

### 7. Steam 补充流程与年龄检查

支持经准确映射的 IGDB／Wikidata／Steam 原生身份。年龄限制在模型／保存前提示，结束该次尝试，再提供插件补充、明确继续缺少商店正文的研究或取消。不会自动填写年龄、登录或挑战。

2026-10-05 用户在已安装 Chrome 插件执行真实 Send，网站确认收到，再生成并保存 MGS Delta 报告 `8a7360c5a611`。本次商店流使用补充内容 2 条记录，服务器商店请求／响应计数均为 0。**收到、生成、保存是三种不同证据**，此次都已按各自记录核对。见[原生补充](native-steam-supplement.md)、[年龄决策](steam-access-choice.md)。

### 8. 可选补充说明

已明确补充 Steam 商品正文是可选步骤，缺少该正文不等于其他来源也不能使用；Steam 玩家评价属于独立来源。检查／接收页面不自动生成报告，需用户显式生成。相关本地、网页与后续真实补充路径验收通过。

### 9. 中文标题及研究方法排版

修正中文标题标点及 Methodology 换行。真实桌面中文页面与 320／390／640 CSS 像素检查通过；不再通过挤压文字容纳导航。共享 UI 交付及单独方法页修正已上线。

### 10. PDF 文件名

下载名按游戏／语言／原研究日期生成，不向读者暴露不友好的报告编号。内部 ID 和兼容回退仍保留，不改变归属、版本或保存的研究时间。实际下载与命名已检查；命名正确不自动等于原生 Save As 已验收。见[导出文件名与图片](report-export-filenames-screenshots.md)。

### 11. 读者可理解的备注、证据状态与日期

玩家／媒体说明改为可读表述，网页详细限制按需展开，保留来源与原始证据。Wikidata 日期使用对应观察语义；IGDB 发布时间在网页和 PDF 使用易读行，避免把内部字段与元数据直接倾倒给读者。专门 PDF、网页展开／隐藏、中文版本归属说明和无网络交互检查通过。已交付上线；见[证据备注](reader-evidence-notes.md)、[Wikidata 日期](readable-wikidata-dates.md)、[IGDB 日期](readable-igdb-dates.md)。

### 12. 报告图片与无图导出

获准情况下使用有限图片，既定上限为 1 张主图＋2 张截图、总计 3 张及 8 MiB；没有图片仍能完整阅读、保存、导出。51 页合成验收、真实 19 页无图《空洞骑士》、后来 71 页简繁 PDF 及 27 页 Denshattack PDF 分别记录。缺图报告没有伪造图片；后续 SC12 修复了读缓存的锁竞争，未补造旧失效 claim 的图。

### 13. 繁体界面与字体

完成 1,372 个界面键及真正的地区字体资源，400／500／600／700 使用实际字重，未靠伪粗体替代。三语言切换、18 组响应式及用户设定的真实 200% 检查通过。大陆与台湾译名有语义区别，第 30 项没有把简繁机械转换当成地区正式译名。见[繁体与字体](traditional-interface-typography.md)。

### 14. 同一报告的三语言版本与 PDF 原文

一份已保存研究可有英语、简体、繁体呈现版本。添加／重试／重新翻译只使用已保存且获准的文本，保留原报告、证据和原研究日期；新修订完整校验后才生效，失败不覆盖已有成功译文。切换、刷新、重开不调用模型，也不新增独立报告。

补齐未被叙述引用但应展示的媒体摘录，包括 Fintendo、33bits 等；原文缺失的 Azralynn 不捏造。时间改为可读且注明 UTC，缺个人作者的说明集中一次。AI 标识和正文／附录往返链接保留。

《空洞骑士》简繁同一处 `protected_anchor` 失败、后续手动成功、PDF 71 页及实际 Acrobat 点击见第 5 节。固定十款游戏测试和旧自动批次已取消，不计通过。最新半程措辞的又一次模型重试由用户安排、非阻塞。详见[报告语言专题](report-language-translations.md)。

### 15. 英／简／繁名称统一搜索

不再要求先选“搜索语言”，输入名称语言独立于界面语言。经来源支持的有限中文查询、主作品优先、标点／空格及地区正式译名后续由第 30 项统一加强。普通／私有研究共用核心路径；具体来源权限差异仍保留。已交付并有多组真实搜索结果。

### 16. 首屏 JavaScript

研究工作区延迟加载，保留草稿和报告状态。该次测量的受保护首屏 JS 较原 946.97 kB 降低 19.3%，gzip 较 295.21 kB 降低 15.9%。这些是当时构建对比，不是对后续所有版本的永久体积承诺。焦点、重排、草稿／报告回归及 CI／上线通过。见[延迟研究入口](deferred-research-entry.md)。

### 17. 主作品召回与可选别名健壮性

修正可选别名异常导致整条有效身份丢失、主作品被更新／同名干扰项挤压的问题。无效可选别名可被排除并说明，准确核心 ID 校验仍严格。真实 genshin／Genshin Impact／原神主作品优先；同名与更新候选仍保留，排序不充当身份核验。第 30 项进一步降低了对供应商文本搜索的依赖。

### 18. 名称、别名和中文生成路径

修正 Wikidata 语言字段大小写及统一名称查找，避免同一作品因中英文入口不同而误报。用户《刺客信条：大革命》成功反馈按用户报告记录；后续 MGS Delta、Mirage 另有代理实际线上核对，不能用一个游戏概括所有中文名称。两处入口一致性修正详见第 5 节。

### 19. 来源原生身份

从强依赖 IGDB 的入口扩展到已授权的 Wikidata／Steam 原生身份。r4ni0032／SC4、Wikidata 首响应 1.5 MiB 的 r4wb0033／SC5 及原生图 r6nv0034／SC6 均按独立采用／回读记录推进。Wikidata《原神》与不依赖 IGDB／Wikidata 证据的 Steam 原生《空洞骑士》真实保存通过；后者取得商店／玩家／价格数据并如实列出缺章。只有已验证 IGDB 绑定才可使用相应获准图，不伪造 IGDB 身份。见[原生采用](provider-native-adoption.md)、[私有真实验收](private-account-acceptance-october2.md)。

### 20. 检查会话时继续阅读

同一用户的普通状态检查期间保留正在看的内容、滚动及焦点，禁止需要认证的操作；真正退出、失效、换账户仍硬清理。116 项针对性测试与 320／390／640 检查通过。不能把“阅读不中断”解释为延长会话或放松隔离。见[阅读连续性](session-reading-continuity.md)。

### 21. 报告库封面

使用已验证 cover，缺少时使用已验证 artwork，再缺少则统一居中占位。桌面 120×160、移动 84×112 CSS 像素，保留比例、来源约束和不额外生成报告的行为。

早期线上只证明缓存图可读，旧“新封面 cache miss 待验收”已由后续有界证据收尾：SC12 后真实库中四张 264×352 图以 200 交付；另一次同一关联请求完整记录了 cache miss→获准取图→校验→持久写入→200。两份证据的关联范围分别说明于第 5 节，未捏造日志没有的 report ID。见[封面](library-cover-thumbnails.md)、[尺寸修正](library-cover-thumbnails.md#october2-popup-and-cover-layout)。

### 22. 插件品牌、三语言与宽度

GameMarketLens 插件具备英／简／繁选择、明确 Check／Send 和本地化反馈；语言切换不抓取、不发送、不新增权限。修正原生 Chrome 弹窗过窄，保持有限宽度、可读按钮和操作后焦点。60 项本地检查、构建及模拟重排完成；用户确认实际 Chrome 三语言／宽度和实际 Edge 三语言显示正常，Chrome 真实 Send 另有第 7 项证据。没有声称执行了 Edge Send。

`webextension/dist/` 是生成目录，继续 Git ignore 正确。源码、清单、图标和锁文件受版本控制；构建得到 `dist/chromium`，测试包是 `dist/chromium-test`。拉取 Git 不会自动更新浏览器加载的包，需重新构建并重新加载。CI 构建不等于发布下载附件，未新增商店发布或 GitHub 安装包。详见[扩展指南](../../webextension/README.md)。

### 23. 来源 URL 与冲突提示

兼容合法的 IGDB 双连字符及 OpenCritic 尾斜杠，三语言提示区分不支持、待确认和真实冲突。God of War 2018 的真实准备流程通过；不通过删除安全校验让未知链接过关。见[来源身份处理](source-identity-resolution.md)。最终《生化危机 7》补充修正还区分了两种相反方向的编号冲突，保留真实冲突拒绝；本体、豪华版与简繁 QID 入口的线上结果见第 5.4 节。

### 24. Steam 原生确认与插件接收

增加准确 Steam AppID 的查看／核验／确认流程，复用已验证映射；修正 Steam 商品页桌面与响应式重复同值字段造成误拒。收到插件消息只代表接收，不代表已经保存。MGS Delta 最初同 AppID 因标题别名遗漏误拒已修复，并完成真实发送后生成／保存。不同 AppID、错误来源与失效配对继续被拒绝。

### 25. 宽图与黑底视觉

修正图片类别兼容和宽截图回退，使用真实比例 contain，保留有限选择而不无界重试 CDN。真实《光与影：33号远征队》1280×720 非黑图在 456×256.5 区域显示、标题及 6 个绑定完整、库存 3/5 不变；86 个局部案例及 CI／上线通过。见[宽图验收](preparation-wide-images.md)。

### 26. 发现失败恢复与中文名称补充

r7dr0036／SC7 提供操作员有界、追加式恢复，r8da0037／SC8 恢复获准原生来源及一次来源派生 Wikidata 补充查询。原失败、真实计量、恢复记录与未知 token 清理结果均保留。真实简体有／无空格、繁体、英文《33号远征队》定位 Q126462072／IGDB305152。后来“食蛇者”与 Mirage 问题纳入本项／第 30 项有关部分，没有新造第 29 项来混装搜索故障。

### 27. 账户页、邮箱、菜单与加载状态

一次点击进入正常登录；账户页按当前设备时区显示可读时间。未知浏览器／系统分类不再展示，也不因此额外收集信息。语言菜单沿用主题／登录菜单的既有视觉，移除重复“账户与安全”菜单项和易混淆“更换登录凭据”按钮。

非模态菜单修复打开时约 7.5 px 的全页横移，英文状态文字居中且宽度稳定。加载区只保留单份状态、自然布局，修复重复大片占位和页脚截断。账户页与状态菜单显示同一可信邮箱，长邮箱可换行，检查／退出／换账户不泄漏前一账户。完成 18 组重排、41 个区域检查、用户设定真实 200% 及线上核查。见[账户体验](account-login-experience.md)。

### 28. 八个指定长期测试账户与产品豁免

保留原三个及用户新建／验证的五个账户，共八个准确绑定，不再创建或重绑。豁免现有及未来公众产品限制，界面和后端一致：不执行／显示五份上限；普通账户仍保留实际限制，未知资格不猜豁免。认证、账户隔离、供应商硬限制与真实计量／费用继续适用，公众注册维持关闭。

2026-10-04 05:57:53Z 采用、05:59:22Z 独立回读：8 个槽位、8 个成员、8 条审计，既有摘要不变；凭据进程 05:59:56Z 关闭。合成 12 报告及并发／普通账户限制检查、最后新账户普通登录和后来既有真实 5→6 库存通过。账户 2／3 当时错误密码的原始原因无法证实，不能断言 Auth0 把正确密码存错；4／5 正常登录成功。见[测试账户策略](test-account-product-policy.md)。

### 29. Auth0 登录页三语言及网站语言同步

**外部配置、网站交付、实际登录分别完成：**

1. 目标租户 `dev-te4jlf78n2vyb8mg` 的 New Universal Login 已保存并重新读取：`en`、`zh-CN`、`zh-TW`，默认 `en`。未删除其他获准语言；标题、说明、输入标签、按钮及验证提示的自定义文案不再固定英文。保留域名、连接、安全配置、账户和关闭的公众注册。
2. 网站统一从**界面语言**映射 `ui_locales`，覆盖导航、账户与失效后重登。只允许支持值，缺失／无效回退英文；保留 state、nonce、PKCE、回调与返回位置。报告语言不参与选择。普通研究没有另一条独立 Auth0 链路，相关共同入口及私有入口按实际实现检查。
3. 实际英／简／繁 identifier、password 页面和三次正常回跳通过。Chrome 首选英文时，显式简／繁仍正确生效。使用既有保存凭据，回到网站语言保留，未为此生成报告或调用模型。后来搜索验收中自然发生 401，简体重新登录与回跳也实际通过。
4. 25 个 App 入口／回退相关离线案例；实际 18 组 320／390／640 CSS 像素 identifier／password 布局、键盘 Tab、焦点、空邮箱本地化验证通过。本窄切片没有新增必须独立验证的真实 200% 门槛，**不声称此次另测了 200%**。
5. 黑底 G 已换为透明底深青色品牌 SVG，线上 `https://gamemarketlens.com/gmi-login-mark.svg` 返回 200。没有为语言升级套餐或修改密码。

提交、CI 与精确部署见第 4 节；详细配置保存和三语言证据见[Auth0 专题](auth0-login-languages.md)。

### 30. 多语言搜索召回与相似度评估

原问题是中文正式名无法被供应商直接文本搜索召回；Wikidata 的中文“幻象”不能代替大陆官方“幻景”，IGDB 也缺相应中文别名。已核对[育碧大陆正式名](https://zh-cn.ubisoft.com/acm/)与[台湾正式名](https://www.ubisoft.com/zh-tw/game/assassins-creed/mirage)，建立带地区、来源依据及准确 QID／IGDB ID 的审阅别名。

统一 Unicode／全半角、大小写、标点和空格处理，同时保留数字、Δ 和版本语义，不把 1-2 合成 12。准确命中审阅目录时，直接按已验证 ID 向供应商取得原生记录，避免供应商“搜不搜得到中文”决定是否可发现。普通／私有／仅 IGDB 路径共用核心；模糊或冲突名字不擅自绑定。一次请求替换原查询、保留 21 秒总界限和既有一次受限 Wiki 补充预算，没有在 HTTP 层偷偷增加无计量查询。诊断记录规范化／分支／无结果／超时／过滤／冲突，排除私有输入与原响应。

线上已检查三个简体拼写、台湾名在英文界面、英文在繁体界面，以及全角英文。均定位 Q113675008／IGDB215060，独立 DLC 保持分离；库存 3 不变，没有生成报告／模型调用。**现有目录只有两条 Mirage 地区名称，基础架构可扩展，不保证所有中文俗称都能召回。**

隔离 PostgreSQL 18.6／pg_trgm 1.6 实测：36 个查询、31 个别名／15 个主体、20,000 个规模填充行。30 个目标中准确规范化基线首位／前五为 22/30，四种相似度方案为 28/30；排除 3 个固有歧义后分别为 20/27、25/27。但 24 个目标查询增加了其他游戏／版本候选，6 个负例中 2 个也产生候选。候选召回改善不等于身份正确。

暖缓存、1 CPU／384 MiB／隔离无外网容器下，非空 GIN 查询 p50／p95 为 0.308／0.623 ms；B-tree 0.059／0.138 ms，GiST 2.811／4.938 ms，排序变体 2.906／5.868 ms，真正 KNN 3.385／5.971 ms。空 GIN 压力路径约 25 ms，未作生产优化。样本很小、名称经过构造，结果不代表线上吞吐或长尾覆盖。

决定：**本次不在生产启用 pg_trgm**。目前小目录采用有依据的准确别名及原生 ID 路径更合适；未来大目录可重新评估 GIN，任何模糊结果也只能是候选。已交付可复现实验 SQL，容器停止；未迁移生产、改角色权限、新增付费服务或调用模型。详见[第 30 项专题](multilingual-discovery-improvements.md)。

## 4. 关键交付索引

以下为材料提交而非后来状态整理提交。每行精确部署的观察和更完整测试口径均在对应专题／台账；不将新文档日期视为再次运行验收。

| 范围 | 材料提交 | 实际 CI | 精确 Render Live |
| --- | --- | --- | --- |
| 首轮登录／报告库／焦点／说明 | ac2fa027d02d91027355907a20f701db701002f2 | [36807127852](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36807127852) | dep-dauslf3ncjis73ct71sg |
| 登录域名 | e3aa7c8de54ac416a8a28d2226017f15ee43abf1 | [36810565210](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36810565210) | 见域名切换独立采用记录 |
| 文件名／截图 | 42eea375850c7d9bbf26ed1593efe61782a942aa | [36816191724](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36816191724) | 后续纠正部署已观察，详见专题 |
| 繁体／字体 | 2d33f3fdef262d3edfc171be5b7e40ea552786c8 | [36823948244](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36823948244) | dep-dauvpvff3r2c738ceca0 |
| 统一名称输入 | 1d60a5b13b8eff51f1f17c8e45862b78253cbb57 | [36830791500](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36830791500) | dep-dav0ub60tbcc73e910ig |
| 别名语言字段 | 198b30dac9db2f4b0ed03dfca969fcead2dd6f1a | [36835094772](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36835094772) | dep-dav1fqu0tbcc73e9p2d0 |
| 主作品优先 | 571e65c4e1b9abfc21b0b97a6ba4f23d53380e36 | [36841261211](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36841261211) | dep-dav2bc0ae00c73fge9i0 |
| 原生身份基础 | ea3247e4ccd7f64a867905d829f98ae6f7d073c1 | [36868761406](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36868761406) | dep-dav63lu417fc7383f1og |
| 首屏延迟加载 | fcbcec8abd26a585b5df313e93cb405485ab9985 | [36902576862](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36902576862) | dep-dava140473hc73ahnkf0 |
| 阅读连续性 | 9976bb797fb48b5b2963728abbacd81d3fc27b4f | [36914007794](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36914007794) | dep-davbbrmq1p3s73d36lvg |
| 准备图片 | cc45814ce1f5f468df935e5d79fe967b9f760df4 | [36922713464](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36922713464) | dep-davcdi2vcj2c7383jp30 |
| IGDB 可读日期 | e6ec8613cbe4cbd805452046fb577d8a7a60941c | [36934336802](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36934336802) | dep-davdt8oae00c73dfd4bg |
| 库封面 | 3c455c08eb50da3778e9221e476f3b8475dc9e6a | [36939763391](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36939763391) | dep-davemttg1s2s73fk3rp0 |
| 插件三语言 | dec4515eaf97fe8998b2aa26d8615ada6ae16f00 | [36943086907](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36943086907) | dep-davf8m0473hc73f33lv0 |
| 原生补充 | 8b767560b59be92b0a3e939dc5a99309988bb518 | [36947694996](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36947694996) | dep-davg510jo6nc738io28g |
| 模型前年龄决策 | 967a3e647b13ecc35711b6b099cbe124de36a84e | [36956123952](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36956123952) | dep-davhj98ae00c73dj10ug |
| 弹窗／库尺寸 | 636dc29ba20508c7bb5306c90ce306c3f67d0441 | [36966492994](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36966492994) | dep-davjn1ojo6nc738lv600 |
| 来源 URL | 14f287fbe1799990b53bd28f066197659029748d | [36971477294](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36971477294) | dep-davkkoojo6nc738mpbq0 |
| Steam 确认 | 151f8dc0200d29b130308a89a0d662d30899876c | [36982138473](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36982138473) | dep-davmg55g1s2s73fr8t90 |
| Steam 重复同值 | c4681b8bffdb65157bee4bc48ae80a6dd6c78b32 | [36987204907](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/36987204907) | dep-davnabojo6nc738pf1f0 |
| 宽图 | d0c28e5e5e231c65deacdf0965a8b5d237f87d44 | [37050437628](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/37050437628) | dep-davvug0jo6nc7394u4fg |
| 账户菜单／加载 | daae54af59c7d642e70ae16f3a1e3d103c37bd07 | [37184485138](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/37184485138) | dep-db0vp18jo6nc73a258j0 |
| 三类模型存储 | cb7c32fc54511fcf54be2897441e6fe283d0758e | [37197049303](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/37197049303) | dep-db135aoae00c73f3kcp0 |
| 邮箱／实际容量文案 | 49690a95ed26570e015a347acb60b263cd9d01c0 | [37200157394](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/37200157394) | dep-db141h0jo6nc73a5ndvg |
| 第 3 项最终 | 52cc8fdd3c4a864685b963cb9a65225d674a4115 | [37263157119](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/37263157119) | dep-db1ihajm8hqs73e2hap0，10-05 04:35:16Z |
| 两处入口差异 | e64d152df5f8a9d9bcabd2bffe828687ba33bbe2 | [37269052501](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/37269052501) | dep-db1jnmgae00c73fjuang，05:57:11Z |
| 最新半程措辞 | 31af4278a75427e6800398eb897edbcfc6043bc0 | [37274550932](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/37274550932) | dep-db1kkpqvcj2c73abct00，06:59:07Z |
| 图片读锁修复 | f3141d66c25bc7bcd77120bc4964f16c14aecd9a | [37283326858](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/37283326858) | dep-db1lvttg1s2s739psej0，08:31:07Z |
| 第 29 项 | 5544bbdf8185535916ad19f175f1c137fde01233 | [37294124257](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/37294124257) | dep-db1nid5ckfvc73dubhpg，10:18:49Z |
| IGDB／价格误判 | f725d6fd690de042ea513be4d2ed86f7188dc8d8 | [37303813136](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/37303813136) | dep-db1opktckfvc73dvqk6g，11:42:32Z |
| 第 30 项 A | 932d87c798d60652c29f096f9b5a0b7d085a21a3 | [37308751527](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/37308751527) | dep-db1pfiff3r2c73c9nm1g，12:29:23Z |
| 第 30 项 B | 4ab6a494cef97ce4aaaad01137c85241314e82c7 | [37314820948](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/37314820948) | dep-db1q71dckfvc73e1p2cg，13:20:00Z |
| 第 30 项 C | a569c1485dbd6e0b44a7a1993f61dbbaa32d3ab3 | [37319717236](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/37319717236) | dep-db1qou0jo6nc73atnds0，13:57:49Z |
| RE7 版本映射／提示 | 2446e352c8c51e90dd2130498db9e8e61a62122e | [37331214812](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/37331214812) | dep-db1s498473hc739g097g，15:30Z 观察到 Live |
| RE7 中文 QID 入口 | 3f4e302ae3af3599f26d31f083ceb694cc33c670 | [37336295371](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/37336295371) | dep-db1sj85ckfvc73e5gab0，16:02:19Z |

第 3 项最终 CI 包含 11,223 个后端测试、801 文件双平台类型检查、1,195 个前端／162 个插件测试；第 29 项包含 11,352 个后端、1,232 个前端／162 个插件测试。第 30 项最终 CI 为 11,509 个后端（2 个既有跳过）、813 文件 Linux／win32 类型、1,047 文件格式、Ruff 与离线 CLI；未改变的前端／插件按 scope 跳过，不写为本次重新通过。双平台类型检查不是 Windows 运行时验收，普通 pytest 也不替代受限数据库验证。

## 5. 后续重点故障与实际证据

### 5.1 简繁 protected_anchor 和 PDF

报告 `9e71ed4b983d` 的两次请求均正常返回完整 26 段，且 ID 集合完整；同一媒体摘录的 “2nd halves” 缺失数字 2 的保护标记，被应用保存前校验拦下。因此是译文完整性失败，不能写成 OpenAI 服务未返回或页面语言切换失败。保留校验而非删除数字约束，并修正提示与保护处理。

该次简体使用 2,612 输入／2,172 输出 token，繁体 2,612／2,299；实际费用未知，不由 token 数推造账单。失败保留为结算后失败，不能因后续成功抹除。

用户手动重试后，简体修订 `7c8f0e91-0c3e-4083-b05e-415596f542ff` 于 10-05 04:34:48Z、繁体 `3ddb7a03-aa09-4b0d-a215-44a08c5fccc6` 于 04:35:23Z 已保存并重开；原摘录的 10／15／2 保留。实际“第 2 半段／第 2 部分”尚可改善，因此又上线了更明确“第 2 个半程”的提示；不能将未运行的新译文称为已通过真实措辞验收。

此次确切文件为简体日期 2026-10-04 后缀 (4)、繁体后缀 (3)：

| 文件 | 页数／字节 | SHA256 |
| --- | --- | --- |
| 简体 PDF | 36／539126 | f2bf5d603510c0ca1bbfbec305848a70d89316166211af9f33e2cc567bd6d000 |
| 繁体 PDF | 35／562619 | 18629561409ffc9275e1f4f12f471b880f87702d9e78f4b6ecd8f453d4d31615 |

各有 370 条内部注释，未解析目标为 0，外部链接分别 55／54。全 71 页已渲染查看。用户在 Acrobat 对这两个确切文件点击 XboxEra 摘录→附录→返回，确认“两份均能正确往返”。原生工具不可用／本地浏览器路径拒绝没有被绕过；用户完成的操作就按用户验收记录。本次复核发现旧繁体哈希漏抄 8 位，重新对原文件计算完整 64 位并修正文档；PDF 本身没有重生成或改动。

### 5.2 图片原因、诊断和锁争用

早期缺图只能定位到准备／交付阶段，没有首次失败细因；**该历史原因仍未知**。增强诊断后保留 request ID、有限阶段／原因、HTTP 状态、耗时和计数，区分取图失败与 token 撤销失败，排除秘密与图片正文。

后续明确诊断的缓存读锁竞争由 SC12 修复。r6vc0042／gml-security-v12-visual-read 于 10-05 08:43:09Z 采用、08:44:55Z 独立回读，5 个函数与 17 张表的保留摘要符合检查；凭据进程关闭。线上现有库／报告读图成功，旧《空洞骑士》失效图仍 404 而非一律 503，未重填有限 claim。

最后审计只读既有日志，找到请求 `eefd8a92-e305-4b73-83da-027e80511332` 的完整首次准备链：
04:01:50.239716Z cache miss → claim allowed → acquisition → CDN 200（38151 字节）→ image validation → token revoke 200 → 04:01:53.132294Z durable cache store → image_ready（46180 字节）→ 04:01:53.466763Z HTTP 200，总耗时 4317 ms。该日志不含可直接确认的 report ID／asset kind，因此只声称**实际保存图的 miss／acquisition／store／交付链**；四张 264×352 封面是另一项已观察的线上证据，不伪造二者逐条身份关联。

50 条有限字段事件的外部审计摘录为 17,510 字节，SHA256 `2dbcda3435ced3a15d7fcc8d9221ab2967cab28f59823cc9135df93223b20ecb`。没有为此次收尾生成报告、重新取图或删除历史。详见[锁修复](saved-image-read-concurrency.md)。

### 5.3 “食蛇者”、两处入口差异及后续误判

初次 409（10-04 18:35:53Z，诊断 `12d47c08-1d9a-41e5-a684-1d1c4c2cf061`）发生在 steam_store_html 标题核对、模型调用前。中文 Wikidata 单来源路径遗漏已验证同一 AppID 的标题别名，另有私有研究仍创建旧搜索客户端；两者分别修正，不能只改普通模式。

后续入口修正补齐 IGDB 经 Wikidata 获取 Steam 映射时的已验证别名，并统一 remake／remaster／port 在辅助绑定、采集、保存和重新打开时的准入。精确不同 ID、反向冲突及版本关系校验保留；受限 PG 往返和线上准备通过。见[标题召回](provider-title-recall.md)、[入口一致性](provider-entry-parity.md)。

又发现 MGS Delta 的 IGDB 父记录 379 是合法原作关系，被错误当冲突；ITAD 的 Δ 标题因漏用已验证别名被错误排除。这两处误判已修复。修后线上“食蛇者”与英文 Δ 均确认 IGDB250634／Q118645540／Steam2417610，六组来源准备完整、零错误排除，未将原版与重制版合并。

真实补充已保存报告的英文修订为 `17477249-4a57-4374-8bc4-bf4237eb1640`，接收时点 10-05 10:56:33Z；库存 6→7。此成功不抹除原 409，也不保证来源永远可用。

### 5.4 《生化危机 7》本体／豪华版的旧冲突

最终核查仍能复现这条旧问题，因此按用户要求先修复、再交付本报告。Wikidata Q24577667 的三个 P5794／P9043 语句内映射分别指向本体 19562、豪华版 41626、黄金版 57692。原逻辑无法处理英文标题中的冒号，未能从完整映射中识别本体，便把本体、豪华版及 Wiki 记录一并判成冲突。另一处分支把 Wiki→多个 IGDB 的方向误写成 IGDB→多个 Wiki。

现在只把冒号、空格和连字符视为已有标题的分隔符，保留全部数字、名称和版本词；只采用来源已经声明的准确 ID／URL 对，并在准备时重新核对 IGDB URL、类型和反向编号。本体与豪华版不合并，真实歧义继续拒绝；三语言错误提示已纠正方向。英文搜索的八条原始记录保留为七组结果，本体与 Deluxe 均可选择并准备，中文名称搜索也恢复。

首次修复上线后的最后核查又发现：准确 QID 的中文准备入口使用混合大小写语言参数，Wikidata 返回 HTTP 200 却忽略不识别的 zh-CN／zh-Hans，缺失中文标签造成误拒。现已在共享实体传输层转为供应商要求的小写，仅调整出站参数；不改界面／报告语言、选定标题、预算、计量或身份规则。针对性回归覆盖英简繁完整准备、保存范围序列化、错误标题拒绝及两种脚本语言代码。

首次修正 CI 通过 11,534 后端／1,235 前端／162 插件测试；语言参数修正 CI 通过 11,542 后端测试（2 个既有跳过）、814 文件 Linux／win32 类型、1,048 文件格式和离线 CLI。新增 25 个版本映射回归及 8 个语言参数／完整准备案例，局部检查分别为 115 与 107 项；最新后端切片的未改前端／插件按 scope 跳过。

线上本体于 15:32:27Z 取得六条绑定，Deluxe 于 15:33:27Z 保持自身 ID 并取得 IGDB、Steam 商店／玩家、ITAD，OpenCritic 为 no_data。后者不是身份冲突；仍不能把本体证据冒称豪华版独有证据。简体原生 QID 于 16:04:15Z、繁体于 16:05:48Z 分别准备成功（修订 128／129），均为六条绑定、零排除、HTTP 200、report_generated=false。图片及生成按钮准备状态可见，报告库存保持 3，没有新增报告／翻译／模型调用。网站界面和报告语言选择已恢复简体。

原中文 409 诊断 `8d53c925-253f-49e1-870f-88ce59564d54` 保留；后续成功不覆盖失败。繁体准备截图为 JPEG、68,848 字节，SHA256 `b03630a0bfb3ac3fece395f9e44ea0e5e77452dfbc69c537e1879670b882756d`。此次不改布局，不重复无关 PDF 或真实 200% 验收。详见[RE7 专题](resident-evil7-identity-followup.md)。

## 6. 模型、报告、数据库及安全口径

V1.0 上线前，用户批准研究提取、研究综合、独立翻译三类调用 `store=true`，网站计费执行层保持一致。后续实际提供商记录已分别核对完成／store=true；原未保存响应不能追补。翻译追加和重新翻译亦保留原报告、目标语言、修订及失败历史。供应商侧保存不免除本地保管、隐私和账户计量要求。

不能给出本主对话“总花费”或“总调用次数”的虚假总数：可核对的 A1 报告 `3bcc47bd4cfb` 有 3 个已保存语言版本、26 段、5 次观察调用（2 研究＋3 翻译）；独立试验另有 6 次，Denshattack 记录 2 次研究。它们不是同一批次。取消批次的目标数量不是实际调用；A1 某次未完成的 PDF 重开也未计通过。

数据库／安全演进按[运行基线](runtime-baseline.md)逐次独立采用：r5ic0031（保账户登录域名）、r4ni0032／SC4、r4wb0033／SC5、r6nv0034／SC6、r6pv0035、r7dr0036／SC7、r8da0037／SC8、后续翻译 SC9、joint SC10，以及当前图读取 r6vc0042／SC12。测试账户政策采用单独列项。这里没有用 Git 提交替代迁移、外部配置保存或独立回读。

身份、会话、所有者隔离、来源许可、实际成本计量、图片 finite claim／缓存保管、数据保留及恢复边界保持有效。网站公开注册和任意用户研究继续关闭。临时凭据只在批准进程／期限内使用；本报告不含密码、令牌、完整私有输入、原供应商响应或图片正文。

## 7. 明确保留的未通过、取消与未知

- G17AG amended-byte 最终回归仍为 **OMITTED BY USER — NOT PASSED**；generic proof scheduled=0，不存在第六次 generic native proof。DA／6a／6b／W8、商业／供应商／完整公开验收和 Release 等历史门槛不因本 Goal 完成而通过。
- 原《空洞骑士》首次响应缺失、早期图片首次失败原因、首次 007 翻译及早期 schema 失败的缺失细因、账户 2／3 原错误密码原因均保持未知。后来成功不是追溯性原因证明。
- 固定十游戏批次和旧《空洞骑士》自动批次取消，未运行项不计通过。新“半程”提示的真实重试由用户自行安排，非阻塞。
- Edge 三语言是实际用户外观验收；没有 Edge Send 声明。模拟网页弹窗不替代已安装插件，普通重排不替代真实 200%，下载字节不替代原生 Save As，用户原生点击不冒充代理点击。
- 第 30 项未在生产启用 pg_trgm；合成性能不等于线上改善。当前审阅别名目录覆盖有限，不能保证任意译名／俗称召回。
- 最近 Stage C 曾出现 native Git HTTPS 推送中断，经只读允许项诊断后用当次命令范围的已验证代理恢复；未改变系统／Git／DNS 持久配置。根因未证明，失败推送不计成功。本次收尾普通 native fetch 已成功，没有沿用该临时代理。

## 8. 文档维护、交付与接续

本次主要交付就是此报告，同时更新任务索引的失效“待验收”、插件当前指南、搜索工作流对可靠别名的说明、两个旧专题的后续验收入口及繁体 PDF 哈希抄录。保留原有失败和当时未通过记录，以明确后续证据收尾，不追写历史成功。AGENTS、主 README、架构／定位／流程及样本兼容入口经复核；无需改动的来源、权限和产品界限继续由原 owner 管理。

本收尾仅改 Markdown，不改代码、资源、依赖、运行参数、数据库或账户；不重复已有效且未受影响的模型、网页、PDF、200% 或数据库验收。本地运行套件省略，非“再次通过”；webextension README 属于业务 CI 输入，按实际完整 push 分类接受材料 CI，不为了省略 CI 移动文件。采用现有 feature 分支→main 快进→push→紧凑两文件状态更正→第二次 push，无 PR、tag 或 Release。实际最终提交及 CI 结果请读当前交接，不从本文件推测未来 SHA。

给网页端 GPT 的接续要求：先读本报告及当前 pushed main，复用有效证据；可继续核读 PDF 的读者体验与措辞，但不要恢复被取消的批次、扩大已验证语言覆盖、重建八个账户、清空报告或声称公开上线。后续用户报告具体失败时，按准确报告／修订／请求编号检查，保留失败及未知，完成受影响范围的修复、交付和验收。
