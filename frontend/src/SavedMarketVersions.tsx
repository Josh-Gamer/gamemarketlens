import { useEffect, useRef, useState } from "react";
import Button from "./components/ui/button";
import { useInterfaceLanguage } from "./i18n/InterfaceLanguage";
import { MarketComparisonResults } from "./MarketComparisonResults";
import type { MarketReply, SavedMarketVersion } from "./marketComparisonWire";
import { libraryTimeLabel } from "./presentation/format";
import { useReportWorkflow, type ReportSummaryPresentation } from "./reportWorkflow";
import { strategyText } from "./strategyReaderText";

type Action = { kind: "save" } | { kind: "list"; after: string | null } | { kind: "reopen"; row: SavedMarketVersion };
type Notice = "saved" | "stale" | "unknown_save" | "unavailable" | "disabled" | null;

export function SavedMarketVersions({ baseline, preview, reports }: {
  baseline: string; preview: MarketReply | null; reports: ReportSummaryPresentation[];
}) {
  const workflow = useReportWorkflow(), { language } = useInterfaceLanguage();
  const pending = useRef<AbortController | null>(null);
  const [busy, setBusy] = useState(false), [notice, setNotice] = useState<Notice>(null);
  const [rows, setRows] = useState<SavedMarketVersion[] | null>(null), [cursor, setCursor] = useState<string | null>(null);
  const [opened, setOpened] = useState<{ row: SavedMarketVersion; result: MarketReply } | null>(null);
  useEffect(() => {
    function stop() { pending.current?.abort(); pending.current = null; }
    const unregister = workflow.onInvalidation(() => {
      stop(); setRows(null); setOpened(null); setCursor(null); setNotice(null); setBusy(false);
    });
    return () => { unregister(); stop(); };
  }, [workflow]);
  const t = (en: string, cn: string, tw: string) => strategyText(language, en, cn, tw);
  async function perform(action: Action) {
    if (pending.current || !workflow.current()) return;
    const controller = new AbortController(), signal = controller.signal;
    pending.current = controller; setBusy(true); setNotice(null);
    const active = () => pending.current === controller && workflow.current();
    if (action.kind === "reopen" || action.kind === "list" && action.after === null) setOpened(null);
    try {
      if (action.kind === "list") {
        const reply = await workflow.marketVersions(baseline, action.after, signal);
        if (!active()) return;
        if (!reply.data) { setNotice("unavailable"); return; }
        if (!reply.data.available) { setRows(null); setCursor(null); setNotice("disabled"); return; }
        const page = reply.data;
        setRows(old => action.after === null ? page.versions : [...old ?? [], ...page.versions]); setCursor(page.next_after);
      } else if (action.kind === "reopen") {
        const reply = await workflow.reopenMarketVersion(action.row, signal);
        if (!active()) return;
        if (reply.data) setOpened({ row: action.row, result: reply.data });
        else setNotice(reply.errors.some(e => e.category === "market_version_unavailable" || e.category === "report_not_found") ? "stale" : "unavailable");
      } else if (preview?.version_sha256) {
        const reply = await workflow.saveMarketVersion(baseline, preview.update_id, preview.scope, preview.version_sha256, signal);
        if (!active()) return;
        if (reply.data) { setRows(null); setCursor(null); setOpened(null); setNotice("saved"); }
        else setNotice(reply.errors.some(e => e.category === "market_version_unavailable") ? "stale" : "unknown_save");
      }
    } catch { if (active()) setNotice(action.kind === "save" ? "unknown_save" : "unavailable"); }
    finally { if (active()) { pending.current = null; setBusy(false); } }
  }
  function label(row: SavedMarketVersion) {
    const report = reports.find(r => r.id === row.update_id);
    const scope = row.scope === "prices" ? t("Historical prices", "历史价格", "歷史價格") :
      row.scope === "price_chart" ? t("Price chart", "价格图表", "價格圖表") : t("Reviewed events", "已审查的事件", "已審查的事件");
    return [scope, report?.title ?? row.update_id, libraryTimeLabel(row.saved_at, language, true)].join(" · ");
  }
  const visibleResult = opened?.result ?? preview;
  return <section aria-label={t("Saved comparisons", "已保存的差异", "已儲存的差異")} aria-busy={busy}>
    {!opened && preview?.version_sha256 && <Button type="button" disabled={busy || notice === "saved"} onClick={() => void perform({ kind: "save" })}>
      {t("Save this comparison", "保存这版差异", "儲存這版差異")}</Button>}
    <Button type="button" disabled={busy} onClick={() => void perform({ kind: "list", after: null })}>
      {t("View saved comparisons", "查看已保存的差异", "查看已儲存的差異")}</Button>
    {busy && <p role="status">{t("Checking the library…", "正在查询资料库…", "正在查詢資料庫…")}</p>}
    {notice === "saved" && <p role="status">{t("Comparison saved with the two original reports.", "差异已保存，并已关联两份原报告。", "差異已儲存，並已關聯兩份原報告。")}</p>}
    {notice === "unknown_save" && <p role="alert">{t("Save status is unknown. Check your saved comparisons.", "暂时无法确认是否保存。请查看已保存的差异。", "暫時無法確認是否儲存。請查看已儲存的差異。")}</p>}
    {notice === "stale" && <p role="alert">{t("This version is unavailable. Check both original reports before comparing again.", "此版本已无法读取。请核对两份原报告后重新比较。", "此版本已無法讀取。請核對兩份原報告後重新比較。")}</p>}
    {notice === "disabled" && <p role="status">{t("Saving comparisons is currently unavailable.", "暂时无法保存差异版本。", "暫時無法儲存差異版本。")}</p>}
    {notice === "unavailable" && <p role="alert">{t("The library could not confirm the result. Try reading it again.", "资料库暂时无法确认结果，可再次读取。", "資料庫暫時無法確認結果，可再次讀取。")}</p>}
    {rows && (rows.length === 0 ? <p role="status">{t("No saved comparisons for this baseline report.", "此基线报告还没有已保存的差异。", "此基線報告還沒有已儲存的差異。")}</p> :
      <ul>{rows.map(row => <li key={row.version_sha256}><Button type="button" disabled={busy} onClick={() => void perform({ kind: "reopen", row })}>
        {label(row)}</Button></li>)}</ul>)}
    {cursor && <Button type="button" disabled={busy} onClick={() => void perform({ kind: "list", after: cursor })}>
      {t("Load more comparisons", "加载更多差异版本", "載入更多差異版本")}</Button>}
    {opened && <h3>{label(opened.row)}</h3>}
    {visibleResult && <MarketComparisonResults reply={visibleResult} language={language} />}
  </section>;
}
