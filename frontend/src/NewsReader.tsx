import { useEffect, useRef, type ReactNode } from "react";
import Button from "./components/ui/button";
import type { ReportLanguage } from "./reportLanguage";
import type { NewsCalendar, NewsPresentation, NewsTime } from "./newsWire";
import type { useSavedNews } from "./useSavedNews";
import { strategyText, strategyWord } from "./strategyReaderText";
import { ReportTime } from "./presentation/ReportTime";
import frame from "./ReportCard.module.css";
import styles from "./NewsReader.module.css";

export function NewsOriginalNotes({ hasNews, language, children }: {
  hasNews: boolean; language: ReportLanguage; children: ReactNode;
}) {
  return hasNews ? <details className={styles.originals}><summary>{strategyText(language,
    "Earlier report observations and limitations", "原报告的观察与限制", "原報告的觀察與限制")}</summary>
    {children}</details> : children;
}
export function newsCalendarLabel(value: NewsCalendar) {
  return String(value.year).padStart(4, "0") + (value.month === null ? "" :
    "-" + String(value.month).padStart(2, "0") + (value.day === null ? "" : "-" + String(value.day).padStart(2, "0")));
}
function EventDate({ value, label, language }: { value: NewsTime; label: string; language: ReportLanguage }) {
  return <div><dt>{label}</dt><dd>{value.calendar ? <time dateTime={newsCalendarLabel(value.calendar)}>
    {newsCalendarLabel(value.calendar)}</time> : <>{value.expression} — {strategyText(language,
      "exact date not established", "未确定准确日期", "未確定準確日期")}</>}
    {value.calendar && <span className="gml-report-note"> ({value.expression})</span>}</dd></div>;
}
export function NewsSection({ state, language, prefix, onInspect, subjects = {} }: {
  state: Omit<ReturnType<typeof useSavedNews>, "reviewBusy" | "continueReview"> &
    Partial<Pick<ReturnType<typeof useSavedNews>, "reviewBusy" | "continueReview">>; language: ReportLanguage; prefix: string;
  onInspect: (excerptId: string, eventId: string) => void; subjects?: Record<string, string>;
}) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  const focus = useRef<HTMLDivElement>(null), retryFocus = useRef(false);
  useEffect(() => {
    if (state.busy || !retryFocus.current) return;
    retryFocus.current = false;
    if (document.activeElement === document.body || focus.current?.contains(document.activeElement)) focus.current?.focus();
  }, [state.busy, state.unconfirmed, state.data]);
  const value = state.data?.news;
  const review = state.data?.review_status;
  if (review === "not_run" && !state.busy && !state.unconfirmed && !value) {
    return <p>{t("The independent event review did not run for this report.",
      "本次报告的近期动态未进行独立审查。", "本次報告的近期動態未進行獨立審查。")}</p>;
  }
  if (!review && !state.busy && !state.unconfirmed && !value) {
    return state.data?.news === null ? <p>{t("No event review result was saved with this report.",
      "这份报告未保存近期动态的审查结果。", "這份報告未儲存近期動態的審查結果。")}</p> : null;
  }
  const web = value?.version === "news-reader-v2" ? value.web_collection : [];
  const failed = (value?.collection.filter(c => c.state !== "received").length ?? 0) +
    web.filter(c => c.failure !== null || c.state === "released" || c.pages.some(p => p.state !== "extracted")).length;
  const numbers = new Map(value?.evidence.map((e, i) => [e.evidence.evidence_id, i + 1]));
  const websiteExcerpts = value?.evidence.filter(row => row.capture_extent === "provider_extracted_excerpt") ?? [];
  const citedIds = new Set(value?.events.flatMap(row => row.evidence_ids));
  const subject = (id: string) => {
    const app = value?.collection.find(c => c.subject_id === id)?.steam_app_id;
    return subjects[id] ?? (app ? "Steam app " + app : t("Saved subject", "已保存主体", "已儲存主體"));
  };
  return <div ref={focus} tabIndex={-1} className={styles.reader}>
    <div role="status" aria-live="polite">
      {state.reviewBusy && <p>{t("Checking the event review for this report…", "正在核对这份报告的事件审查进度…", "正在核對這份報告的事件審查進度…")}</p>}
      {state.busy && !state.reviewBusy && <p>{t("Reading saved events… Other report sections remain available.",
        "正在读取已保存事件…其他报告章节仍可阅读。", "正在讀取已儲存事件…其他報告章節仍可閱讀。")}</p>}
      {state.unconfirmed && <div className="gml-report-read-error">
        <p>{t("Recent events could not be confirmed. The rest of this report remains readable; this is not a new research failure.",
          "暂时无法确认近期事件。其他报告内容仍可阅读，这不表示研究生成失败。",
          "暫時無法確認近期事件。其他報告內容仍可閱讀，這不表示研究生成失敗。")}</p>
        <Button disabled={state.busy || !state.canRead} onClick={() => { retryFocus.current = true; void state.refresh(); }}>
          {t("Read saved events again", "重新读取已保存事件", "重新讀取已儲存事件")}</Button>
        <p className="gml-report-note">{t("This only reads saved content. It does not collect sources or call a model.",
          "仅读取已保存内容，不采集来源或调用模型。", "僅讀取已儲存內容，不採集來源或呼叫模型。")}</p>
      </div>}
    </div>
    {review && review !== "published" && review !== "not_run" && !state.unconfirmed && <div>
      <p>{review === "available" ? t("The saved event draft can receive one independent review using its existing evidence.",
        "这份已保存的事件草稿可使用原有证据补做一次独立审查。", "這份已儲存的事件草稿可使用原有證據補做一次獨立審查。") :
        review === "closed" ? t("The review window has closed. Your saved report remains available.",
          "补审已结束，原报告仍可阅读。", "補審已結束，原報告仍可閱讀。") :
        review === "settled" ? t("Usage has been recorded. Check whether the reviewed events can be added to this report.",
          "本次用量已登记，可核对审查结果是否符合收录条件。", "本次用量已登記，可核對審查結果是否符合收錄條件。") :
        t("The review request is registered. You can check its result here.",
          "补审请求已登记，可在此查看结果。", "補審請求已登記，可在此查看結果。")}</p>
      {review !== "closed" && state.continueReview && <Button disabled={state.busy || !state.canRead}
        onClick={() => { retryFocus.current = true; void state.continueReview?.(); }}>
        {review === "available" ? t("Review saved events", "补审已保存事件", "補審已儲存事件") :
          t("Check existing review", "查看本次补审结果", "查看本次補審結果")}</Button>}
    </div>}
    {value && <>
      <p>{t("Events reported in retained source excerpts", "保留来源摘录所述的事件", "保留來源摘錄所述的事件")}</p>
      <p className="gml-report-note">{t(
        "Plans are not completed events. Dates retain source precision and are not replaced by publication or retrieval time. These excerpts do not independently verify the events or publisher.",
        "计划不等于已经发生。日期保留来源精度，不以文章发布时间或采集时间替代。所留摘录不能独立证实事件或发布者身份。",
        "計畫不等於已經發生。日期保留來源精度，不以文章發布時間或擷取時間替代。所留摘錄不能獨立證實事件或發布者身分。")}</p>
      {value.events.some(row => !row.subject_review) && <p className="gml-report-note">{t(
        "These earlier summaries did not separately verify game attribution or links between events. Read them alongside the source excerpts.",
        "这些旧事件摘要未单独核对游戏归属和事件之间的关系，请结合来源摘录阅读。",
        "這些舊事件摘要未單獨核對遊戲歸屬和事件之間的關係，請結合來源摘錄閱讀。")}</p>}
      {(failed > 0 || value.identity_gaps.length > 0) && <p>{t(
        "Coverage is limited: some sources were unavailable or lacked verified identity. Available evidence is retained.",
        "覆盖有限：部分来源不可用或缺少已确认身份。可用证据仍予以保留。",
        "涵蓋有限：部分來源不可用或缺少已確認身分。可用證據仍予以保留。")}</p>}
      {value.version === "news-reader-v2" && value.events.length > 0 &&
        !websiteExcerpts.some(row => citedIds.has(row.evidence.evidence_id)) && <p>{websiteExcerpts.length ? t(
        "The evidence appendix contains official website excerpts. None of the events listed here cites them.",
        "证据附录收录了官网摘录。本节所列动态均未引用这些摘录。", "證據附錄收錄了官網摘錄。本節所列動態均未引用這些摘錄。") : t(
        "This timeline includes no excerpts from official game websites.",
        "本节时间线未收录游戏官网的网页摘录。", "本節時間線未收錄遊戲官網的網頁摘錄。")}</p>}
      {value.events.length === 0 && <p>{value.withheld_events > 0 ? t(
        "The saved events are unavailable under this reading permission.",
        "当前阅读权限下无法展示已保存的动态。", "目前閱讀權限下無法顯示已儲存的動態。") : value.state === "reviewed" ? t(
        "The saved review identified no events eligible for inclusion from the material it examined.",
        "在本次审查所核对的资料中，没有符合收录条件的动态。",
        "在本次審查所核對的資料中，沒有符合收錄條件的動態。") : t(
        "No publishable event is available in this saved material. This does not establish that no event occurred.",
        "这批已保存资料中没有可展示的事件，不代表没有事件发生。",
        "這批已儲存資料中沒有可展示的事件，不代表沒有事件發生。")}</p>}
      <ol className={styles.events}>{value.events.map(row => {
        const e = row.event, related = value.events.find(r => r.event.event_id === e.related_event_id);
        return <li key={e.event_id} className={frame.card} id={prefix + "-news-event-" + e.event_id} tabIndex={-1}>
          <p className="gml-report-note">{row.subject_review ? subject(e.subject_id) :
            t("Earlier event summary", "旧事件摘要", "舊事件摘要")} · {e.state === "reported_plan" ?
            t("Reported plan", "来源所述计划", "來源所述計畫") : e.state === "reported_occurrence" ?
              t("Reported occurrence", "来源称已发生", "來源稱已發生") : t("Status undetermined", "状态未确定", "狀態未確定")}</p>
          <h4>{strategyWord(e.title, language)}</h4><p>{strategyWord(e.summary, language)}</p>
          <dl className={styles.dates}>
            {e.occurred && <EventDate value={e.occurred} label={t("Occurrence", "发生日期", "發生日期")} language={language} />}
            {e.planned && <EventDate value={e.planned} label={t("Planned", "计划日期", "計畫日期")} language={language} />}
            {e.updated && <EventDate value={e.updated} label={t("Updated", "更新日期", "更新日期")} language={language} />}
          </dl>
          {!e.occurred && !e.planned && !e.updated && <p className="gml-report-note">{t(
            "The source does not establish an event date.", "来源未确定事件日期。", "來源未確定事件日期。")}</p>}
          {related && <p>{!row.subject_review ? t("Earlier suggested link (unverified): ", "此前建议的关联（未核实）：", "先前建議的關聯（未核實）：") :
            e.relation === "duplicate_report" ? t("Another report of: ", "同一事件的另一报道：", "同一事件的另一報導：") :
            t("Revision of: ", "修订此前事件：", "修訂先前事件：")}
            <a href={"#" + prefix + "-news-event-" + related.event.event_id} onClick={event => {
              event.preventDefault(); const target = document.getElementById(prefix + "-news-event-" + related.event.event_id);
              target?.focus(); target?.scrollIntoView({ block: "start" });
            }}>{strategyWord(related.event.title, language)}</a>
            {t(" (not independent corroboration)", "（不算独立佐证）", "（不算獨立佐證）")}</p>}
          {row.relation_omitted && <p className="gml-report-note">{t(
            "The saved evidence supports this entry. Its link to another entry is unconfirmed.",
            "现有证据支持这条动态。它与另一条动态的关系尚未证实。",
            "現有證據支持這條動態。它與另一條動態的關係尚未證實。")}</p>}
          {row.review_status === "limited" && <p className="gml-report-note">{t("Evidence limitations: ",
            "证据限制：", "證據限制：")}{strategyWord(row.review_reason, language)}</p>}
          <div className={styles.references}>{t("Source excerpts: ", "来源摘录：", "來源摘錄：")}
            {row.evidence_ids.map(id => <button type="button" key={id} data-report-citation={id}
              onClick={() => onInspect(id, e.event_id)}
              aria-label={t("Read source excerpt ", "阅读来源摘录 ", "閱讀來源摘錄 ") + numbers.get(id)}>
              {"[N" + numbers.get(id) + "]"}</button>)}</div>
          <details><summary>{t("AI review and quoted wording", "AI 审查与引用原文", "AI 審查與引用原文")}</summary>
            {row.review_status === "supported" && <p>{strategyWord(row.review_reason, language)}</p>}
            {e.quotes.map((q, i) => <blockquote key={i}>{q.text}</blockquote>)}
          </details>
        </li>;
      })}</ol>
      <details className={frame.card}><summary>{t("Collection scope and coverage", "采集范围与覆盖情况", "採集範圍與涵蓋情況")}</summary>
        <p className="gml-report-note">{t("Publication window, not an event occurrence window.",
          "以下为文章发布时间窗口，不是事件发生时间窗口。", "以下為文章發布時間範圍，不是事件發生時間範圍。")}</p>
        <ul>{value.collection.map(c => <li key={c.subject_id}>
          <strong>{subject(c.subject_id)}</strong>: <ReportTime value={c.publication_window_start} /> – <ReportTime value={c.publication_window_end} />
          <p>{c.state === "received" ? t("Saved excerpts available to read: ", "可阅读的已保存摘录：", "可閱讀的已儲存摘錄：") + c.visible_excerpt_count :
            c.reason === "news_timeout" || c.reason === "source_wait_expired" ? t("Source waiting time expired.",
              "来源等待超时。", "來源等待逾時。") : c.state === "not_started" ? t("Source collection did not start.",
              "该来源采集未开始。", "該來源採集未開始。") : t("Source collection was unavailable.",
              "该来源未能完成采集。", "該來源未能完成採集。")}</p>
        </li>)}</ul>
        {web.length > 0 && <ul>{web.map(c => <li key={c.kind}>
          <strong>{c.kind === "search" ? t("Web discovery", "网页发现", "網頁發現") :
            t("Web extraction", "网页提取", "網頁擷取")}</strong>
          <p>{c.state === "released" ? t("This request was not dispatched.", "该请求未派发。", "該請求未派發。") :
            c.failure !== null ? t("Collection did not finish; other usable sources remain.",
              "采集未完成，其他可用来源仍予以保留。", "採集未完成，其他可用來源仍予以保留。") :
              c.kind === "search" ? t("Discovery candidates (not evidence): ", "发现的候选页面（不算证据）：",
                "發現的候選頁面（不算證據）：") + c.candidate_count :
                t("Readable excerpts / requested pages: ", "可阅读摘录／请求页面：", "可閱讀摘錄／請求頁面：") +
                c.pages.filter(p => p.evidence_id !== null).length + " / " + c.pages.length}</p>
          {c.pages.some(p => p.state !== "extracted") && <p>{t("Pages without usable text: ",
            "没有可用正文的页面：", "沒有可用正文的頁面：")}{c.pages.filter(p => p.state !== "extracted").length}</p>}
        </li>)}</ul>}
        {value.identity_gaps.length > 0 && <p>{t("Subjects without a verified news identity: ",
          "缺少已确认新闻身份的主体数：", "缺少已確認新聞身分的主體數：")}{value.identity_gaps.length}</p>}
        {value.review_coverage === "incomplete" && <p>{t("AI review did not cover all retained input.",
          "AI 审查未覆盖全部保留输入。", "AI 審查未涵蓋全部保留輸入。")}</p>}
        {value.excluded_events > 0 && <p>{t("Events excluded by review: ", "审查后未收录的事件数：", "審查後未收錄的事件數：")}{value.excluded_events}</p>}
        {value.withheld_events > 0 && <p>{t("Events unavailable for this reading permission: ",
          "当前阅读许可下不可展示的事件数：", "目前閱讀許可下不可展示的事件數：")}{value.withheld_events}</p>}
        <p>{t("Saved: ", "保存时间：", "儲存時間：")}<ReportTime value={value.completed_at} /></p>
      </details>
    </>}
  </div>;
}
function NewsExcerptBody({ rows, index, language }: {
  rows: NewsPresentation["evidence"]; index: number; language: ReportLanguage;
}) {
  const row = rows[index];
  const passage = <blockquote>{row.evidence.statement}</blockquote>;
  if (row.capture_extent !== "provider_extracted_excerpt" || row.locally_truncated) return passage;
  const first = rows.findIndex(other => other.capture_extent === "provider_extracted_excerpt" &&
    !other.locally_truncated && other.evidence.subject_id === row.evidence.subject_id &&
    other.evidence.source_id === row.evidence.source_id && other.evidence.statement === row.evidence.statement);
  if (first === index) return passage;
  const ref = "[N" + (first + 1) + "]";
  return <details data-repeated-excerpt><summary>{strategyText(language,
    "Same excerpt as " + ref, "与 " + ref + " 相同的摘录", "與 " + ref + " 相同的摘錄")}</summary>
    {passage}</details>;
}

export function NewsEvidenceSection({ value, language, prefix, onReturn }: {
  value: NewsPresentation; language: ReportLanguage;
  prefix: string; onReturn: (excerptId: string) => void;
}) {
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  if (!value.evidence.length) return null;
  return <section className={styles.reader} aria-label={t("Event source excerpts", "事件来源摘录", "事件來源摘錄")}>
    <h3>{t("Event source excerpts", "事件来源摘录", "事件來源摘錄")}</h3>
    <p className="gml-report-note">{t("Only bounded excerpts were saved. Links may lead to external publishers; the complete articles were not captured.",
      "仅保存有限摘录。链接可能指向外部发布者，未保存完整文章。",
      "僅儲存有限摘錄。連結可能指向外部發布者，未儲存完整文章。")}</p>
    {value.evidence.map((r, i) => <article key={r.evidence.evidence_id} className={frame.card}
      id={prefix + "-news-evidence-" + r.evidence.evidence_id} tabIndex={-1}>
      <h4>{"[N" + (i + 1) + "] " + r.source_title}</h4>
      <p>{r.evidence.attribution}{r.source_author && " · " + r.source_author}</p>
      <dl className={styles.dates}><div><dt>{t("Article published", "文章发布时间", "文章發布時間")}</dt>
        <dd>{r.published_at === null ? t("Unknown", "未知", "未知") : <ReportTime value={r.published_at} />}</dd></div>
        <div><dt>{t("Excerpt retrieved", "摘录采集时间", "摘錄擷取時間")}</dt>
          <dd><ReportTime value={r.evidence.retrieved_at} /></dd></div></dl>
      {r.capture_extent === "provider_extracted_excerpt" && <p className="gml-report-note">{t(
        "The heading comes from search discovery; authorship and publication time have not been verified.",
        "标题来自搜索发现资料；作者与发布时间未经核实。", "標題來自搜尋發現資料；作者與發布時間未經核實。")}</p>}
      <NewsExcerptBody rows={value.evidence} index={i} language={language} />
      {r.locally_truncated && <p className="gml-report-note">{t("The retained excerpt was shortened locally.",
        "保存的摘录已在本地截短。", "儲存的摘錄已在本地截短。")}</p>}
      <p><a href={r.evidence.source_url} target="_blank" rel="noopener noreferrer">{t("Open source article",
        "打开来源文章", "開啟來源文章")}</a></p>
      <Button onClick={() => onReturn(r.evidence.evidence_id)}>{t("Return to recent events", "返回近期事件", "返回近期事件")}</Button>
    </article>)}
  </section>;
}
