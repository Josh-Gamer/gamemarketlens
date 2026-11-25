import { useCallback, useEffect, useRef, useState } from "react";
import Button from "./components/ui/button";
import { LibraryPriceRefresh } from "./LibraryPriceRefresh";
import { useInterfaceLanguage } from "./i18n/InterfaceLanguage";
import type { MarketReply, MarketScope } from "./marketComparisonWire";
import { libraryTimeLabel } from "./presentation/format";
import { useReportWorkflow, type ReportSummaryPresentation } from "./reportWorkflow";
import styles from "./RecentReportsWorkspace.module.css";
import { SavedMarketVersions } from "./SavedMarketVersions";
import { strategyText } from "./strategyReaderText";

export function MarketComparison({ reports, hasMore }: { reports: ReportSummaryPresentation[]; hasMore: boolean }) {
  const workflow = useReportWorkflow(), { language } = useInterfaceLanguage();
  const [baseline, setBaseline] = useState(""), [update, setUpdate] = useState("");
  const [scope, setScope] = useState<MarketScope>("prices");
  const [expanded, setExpanded] = useState(false);
  const [result, setResult] = useState<MarketReply | null>(null);
  const [status, setStatus] = useState<"idle" | "busy" | "unavailable">("idle");
  const pending = useRef<AbortController | null>(null);
  const clear = useCallback(() => {
    pending.current?.abort(); pending.current = null; setResult(null); setStatus("idle");
  }, []);
  useEffect(() => {
    const unregister = workflow.onInvalidation(clear);
    return () => { unregister(); pending.current?.abort(); pending.current = null; };
  }, [workflow, clear]);
  const hasPair = baseline !== update && reports.some(report => report.id === baseline) && reports.some(report => report.id === update);
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  async function compare() {
    if (!workflow.current() || !hasPair || pending.current) return;
    const controller = new AbortController(); pending.current = controller;
    setResult(null); setStatus("busy");
    try {
      const reply = await workflow.compareReports(baseline, update, scope, controller.signal);
      if (pending.current !== controller || !workflow.current()) return;
      setResult(reply.data); setStatus(reply.data ? "idle" : "unavailable");
    } catch {
      if (pending.current === controller && workflow.current()) setStatus("unavailable");
    } finally {
      if (pending.current === controller) pending.current = null;
    }
  }
  function option(r: ReportSummaryPresentation) {
    return <option key={r.id} value={r.id}>{r.title} · {libraryTimeLabel(r.generatedAt, language, true)} · {r.id}</option>;
  }
  if (workflow.kind !== "protected" || !workflow.current()) return null;
  return <details className={styles.marketComparison} onToggle={event => { setExpanded(event.currentTarget.open); if (!event.currentTarget.open) clear(); }}>
    <summary>{t("Compare reports or update prices", "比较报告或更新价格", "比較報告或更新價格")}</summary>
    {reports.length < 2 && <p>{t("Choose one saved report to check for a price update, or two to compare reports.", "选择一份已保存的报告可查看价格更新，选择两份可比较报告。", "選擇一份已儲存的報告可查看價格更新，選擇兩份可比較報告。")}
      {hasMore && <> {t("Load more reports below.", "可在下方加载更多报告。", "可在下方載入更多報告。")}</>}</p>}
    {reports.length > 0 && <>
      <form onSubmit={event => { event.preventDefault(); void compare(); }}>
        <label>{t("Baseline report", "基线报告", "基線報告")}
          <select value={baseline} onChange={event => { clear(); setBaseline(event.target.value); setUpdate(""); }}>
            <option value="">{t("Choose a report", "选择报告", "選擇報告")}</option>{reports.map(option)}
          </select>
        </label>
        <label>{t("Later report", "更新报告", "更新報告")}
          <select value={update} disabled={!baseline} onChange={event => { clear(); setUpdate(event.target.value); }}>
            <option value="">{t("Choose a report", "选择报告", "選擇報告")}</option>{reports.filter(r => r.id !== baseline).map(option)}
          </select>
        </label>
        <label>{t("Compare", "比较范围", "比較範圍")}
          <select value={scope} onChange={event => { clear(); const value = event.target.value; setScope(value === "price_chart" || value === "events" ? value : "prices"); }}>
            <option value="prices">{t("Historical prices", "历史价格", "歷史價格")}</option>
            <option value="price_chart">{t("Price chart", "价格图表", "價格圖表")}</option>
            <option value="events">{t("Reviewed events", "已审查的事件", "已審查的事件")}</option>
          </select>
        </label>
        <Button type="submit" disabled={!hasPair || status === "busy"}>{t("View changes", "查看差异", "查看差異")}</Button>
      </form>
      {expanded && scope !== "events" && reports.some(report => report.id === baseline) && <LibraryPriceRefresh
        key={baseline + "/" + scope} baseline={baseline} scope={scope === "prices" ? "analysis" : "chart"} />}
      {status === "busy" && <p role="status">{t("Reading the saved reports…", "正在读取两份已保存的报告…", "正在讀取兩份已儲存的報告…")}</p>}
      {status === "unavailable" && <p role="alert">{t("The selected reports could not be read. Refresh the library to check which reports are available.", "无法读取所选报告。请刷新资料库查看仍可用的报告。", "無法讀取所選報告。請重新整理資料庫查看仍可用的報告。")}</p>}
      {expanded && baseline && <SavedMarketVersions key={[baseline, update, scope, result?.version_sha256].join("/")} baseline={baseline} preview={result} reports={reports} />}
    </>}
  </details>;
}
